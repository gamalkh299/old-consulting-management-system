# ================================================
# 1. إنشاء Django Management Command
# ================================================
# consulting_app/management/commands/run_telegram_bot.py

from django.core.management.base import BaseCommand
from django.conf import settings
import logging
import asyncio
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from django.contrib.auth import get_user_model
from consulting_app.models import Deliverable, User
from consulting_app.telegram_bot import TelegramNotifier

logger = logging.getLogger('telegram_bot')


class Command(BaseCommand):
    help = 'Run Telegram Bot for Consulting Management System'

    def add_arguments(self, parser):
        parser.add_argument(
            '--webhook',
            action='store_true',
            help='Use webhook instead of polling',
        )
        parser.add_argument(
            '--port',
            type=int,
            default=8443,
            help='Port for webhook (default: 8443)',
        )

    def handle(self, *args, **options):
        """تشغيل البوت من خلال Django"""
        self.stdout.write(self.style.SUCCESS('Starting Telegram Bot...'))

        bot_handler = DjangoTelegramBot()

        if options['webhook']:
            bot_handler.run_webhook(port=options['port'])
        else:
            bot_handler.run_polling()


class DjangoTelegramBot:
    """البوت المدمج مع Django"""

    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.application = None
        self.User = get_user_model()

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """أمر البداية"""
        user = update.effective_user
        chat_id = update.effective_chat.id

        message = f"""
مرحباً {user.first_name}! 👋

أنا بوت نظام إدارة المخرجات والاستشارات.

Chat ID الخاص بك: `{chat_id}`

الأوامر المتاحة:
/getchatid - الحصول على Chat ID
/link username - ربط حسابك
/status - عرض الحالة
/help - المساعدة
        """

        await update.message.reply_text(message, parse_mode='Markdown')

        # تسجيل في قاعدة البيانات
        from consulting_app.models import TelegramLog
        TelegramLog.objects.create(
            chat_id=str(chat_id),
            username=user.username,
            command='/start',
            status='success'
        )

    async def link_account(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """ربط الحساب"""
        chat_id = str(update.effective_chat.id)

        if not context.args:
            await update.message.reply_text(
                "⚠️ الرجاء إدخال اسم المستخدم\nمثال: /link username"
            )
            return

        username = context.args[0]

        try:
            user = self.User.objects.get(username=username)
            user.telegram_chat_id = chat_id
            user.save()

            await update.message.reply_text(
                f"✅ تم ربط حسابك بنجاح!\n"
                f"المستخدم: {user.get_full_name()}"
            )

            # إرسال إشعار ترحيبي
            notifier = TelegramNotifier()
            notifier.send_welcome_message(chat_id, user)

        except self.User.DoesNotExist:
            await update.message.reply_text(
                f"❌ لم يتم العثور على المستخدم: {username}"
            )

    async def status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """عرض الحالة"""
        chat_id = str(update.effective_chat.id)

        try:
            user = self.User.objects.get(telegram_chat_id=chat_id)

            # إحصائيات المستخدم
            if user.user_type in ['manager', 'admin']:
                pending = Deliverable.objects.filter(
                    approval_status='pending'
                ).count()

                message = f"""
📊 حالة النظام:

👤 المستخدم: {user.get_full_name()}
🏢 النوع: {user.get_user_type_display()}

📋 الإحصائيات:
• مخرجات بانتظار الاعتماد: {pending}
                """
            else:
                deliverables = Deliverable.objects.filter(
                    executing_consultant=user
                )

                message = f"""
📊 إحصائياتك:

👤 المستخدم: {user.get_full_name()}

📋 المخرجات:
• معتمدة: {deliverables.filter(approval_status='approved').count()}
• بانتظار: {deliverables.filter(approval_status='pending').count()}
• تحت التعديل: {deliverables.filter(approval_status__in=['revision_requested', 'under_revision']).count()}
                """

            await update.message.reply_text(message)

        except self.User.DoesNotExist:
            await update.message.reply_text(
                "❌ لا يوجد حساب مربوط\n"
                "استخدم /link username لربط حسابك"
            )

    def run_polling(self):
        """تشغيل البوت بوضع Polling"""
        application = Application.builder().token(self.token).build()

        # إضافة المعالجات
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CommandHandler("link", self.link_account))
        application.add_handler(CommandHandler("status", self.status))

        # بدء البوت
        application.run_polling()

    def run_webhook(self, port=8443):
        """تشغيل البوت بوضع Webhook"""
        application = Application.builder().token(self.token).build()

        # إضافة المعالجات
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CommandHandler("link", self.link_account))
        application.add_handler(CommandHandler("status", self.status))

        # إعداد Webhook
        webhook_url = f"{settings.TELEGRAM_WEBHOOK_URL}/telegram-webhook/"

        application.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path="telegram-webhook/",
            webhook_url=webhook_url
        )
