# telegram_bot_handler.py
# ملف لتشغيل بوت التيليجرام والتعامل مع الأوامر

import logging
import os
import django
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# إعداد Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'consulting_management.settings')
django.setup()

from django.contrib.auth import get_user_model
from django.conf import settings

User = get_user_model()

# إعداد logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# رمز البوت
BOT_TOKEN = settings.TELEGRAM_BOT_TOKEN
print(BOT_TOKEN)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالج أمر /start"""
    user = update.effective_user
    chat_id = update.effective_chat.id

    welcome_message = f"""
مرحباً {user.first_name}! 👋

أنا بوت نظام إدارة المخرجات والاستشارات.

🔹 لربط حسابك، استخدم الأمر: /link username
🔹 للحصول على Chat ID، استخدم: /getchatid
🔹 للمساعدة، استخدم: /help

Chat ID الخاص بك: `{chat_id}`
    """

    await update.message.reply_text(
        welcome_message,
        parse_mode='Markdown'
    )


async def get_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالج أمر /getchatid"""
    chat_id = update.effective_chat.id

    message = f"""
🆔 Chat ID الخاص بك:

`{chat_id}`

📋 انسخ هذا الرقم واستخدمه في نظام إدارة المخرجات لربط حسابك.
    """

    await update.message.reply_text(
        message,
        parse_mode='Markdown'
    )


async def link_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ربط حساب المستخدم"""
    chat_id = update.effective_chat.id

    if not context.args:
        await update.message.reply_text(
            "⚠️ الرجاء إدخال اسم المستخدم الخاص بك في النظام.\n"
            "مثال: /link ahmed_ali"
        )
        return

    username = context.args[0]

    try:
        # البحث عن المستخدم في قاعدة البيانات
        user = User.objects.get(username=username)

        # التحقق من عدم ربط Chat ID بحساب آخر
        existing_user = User.objects.filter(telegram_chat_id=str(chat_id)).exclude(id=user.id).first()
        if existing_user:
            await update.message.reply_text(
                f"⚠️ هذا Chat ID مربوط بالفعل بحساب آخر ({existing_user.username})."
            )
            return

        # ربط Chat ID بالحساب
        user.telegram_chat_id = str(chat_id)
        user.save()

        success_message = f"""
✅ تم الربط بنجاح!

👤 الحساب: {user.get_full_name()}
🏢 النوع: {user.get_user_type_display()}
📧 البريد: {user.email}

ستصلك الإشعارات التالية:
• طلبات اعتماد المخرجات (للمدراء)
• تحديثات حالة المخرجات
• المهام الطارئة
• الملاحظات المهمة
        """

        await update.message.reply_text(success_message)

    except User.DoesNotExist:
        await update.message.reply_text(
            f"❌ لم يتم العثور على مستخدم بالاسم: {username}\n"
            "تأكد من كتابة اسم المستخدم بشكل صحيح."
        )
    except Exception as e:
        logger.error(f"Error linking account: {str(e)}")
        await update.message.reply_text(
            "❌ حدث خطأ أثناء ربط الحساب. الرجاء المحاولة لاحقاً."
        )


async def unlink_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """إلغاء ربط الحساب"""
    chat_id = str(update.effective_chat.id)

    try:
        user = User.objects.get(telegram_chat_id=chat_id)
        user.telegram_chat_id = None
        user.save()

        await update.message.reply_text(
            f"✅ تم إلغاء ربط حسابك ({user.username}) بنجاح."
        )
    except User.DoesNotExist:
        await update.message.reply_text(
            "⚠️ لا يوجد حساب مربوط بهذا Chat ID."
        )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض حالة الربط"""
    chat_id = str(update.effective_chat.id)

    try:
        user = User.objects.get(telegram_chat_id=chat_id)

        # جلب إحصائيات سريعة
        from consulting_app.models import Deliverable

        if user.user_type in ['manager', 'admin']:
            pending_count = Deliverable.objects.filter(
                approval_status='pending'
            ).count()

            status_message = f"""
📊 حالة الحساب:

👤 المستخدم: {user.get_full_name()}
🏢 النوع: {user.get_user_type_display()}
✅ الحساب مربوط

📋 إحصائيات:
• مخرجات بانتظار الاعتماد: {pending_count}
            """
        else:
            my_deliverables = Deliverable.objects.filter(
                executing_consultant=user
            )
            pending = my_deliverables.filter(approval_status='pending').count()
            approved = my_deliverables.filter(approval_status='approved').count()
            revision = my_deliverables.filter(
                approval_status__in=['revision_requested', 'under_revision']
            ).count()

            status_message = f"""
📊 حالة الحساب:

👤 المستخدم: {user.get_full_name()}
🏢 النوع: {user.get_user_type_display()}
✅ الحساب مربوط

📋 إحصائيات مخرجاتك:
• بانتظار الاعتماد: {pending}
• معتمدة: {approved}
• تحت التعديل: {revision}
            """

        await update.message.reply_text(status_message)

    except User.DoesNotExist:
        await update.message.reply_text(
            "❌ لا يوجد حساب مربوط بهذا Chat ID.\n"
            "استخدم /link username لربط حسابك."
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض قائمة الأوامر المتاحة"""
    help_text = """
📚 الأوامر المتاحة:

🔹 /start - بدء المحادثة مع البوت
🔹 /getchatid - الحصول على Chat ID الخاص بك
🔹 /link username - ربط حسابك في النظام
🔹 /unlink - إلغاء ربط الحساب
🔹 /status - عرض حالة حسابك وإحصائيات
🔹 /help - عرض هذه المساعدة

📌 ملاحظات:
• يجب أن يكون لديك حساب في نظام إدارة المخرجات
• استخدم اسم المستخدم الخاص بك في النظام عند الربط
• ستصلك الإشعارات تلقائياً بعد الربط
    """

    await update.message.reply_text(help_text)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالج الرسائل العادية"""
    await update.message.reply_text(
        "🤖 استخدم الأوامر المتاحة للتفاعل مع البوت.\n"
        "اكتب /help لعرض قائمة الأوامر."
    )


def main() -> None:
    """تشغيل البوت"""
    # إنشاء التطبيق
    application = Application.builder().token(BOT_TOKEN).build()

    # إضافة معالجات الأوامر
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("getchatid", get_chat_id))
    application.add_handler(CommandHandler("link", link_account))
    application.add_handler(CommandHandler("unlink", unlink_account))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("help", help_command))

    # معالج الرسائل العادية
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # بدء البوت
    logger.info("Starting bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()

# ==========================================
# ملف requirements.txt - إضافة المكتبات المطلوبة
# ==========================================
"""
# إضافة هذه المكتبات إلى requirements.txt
python-telegram-bot==20.7
requests==2.31.0
"""

# ==========================================
# ملف .env - إضافة متغيرات البيئة
# ==========================================
"""
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=YOUR_BOT_TOKEN_HERE
TELEGRAM_ENABLED=True

# قائمة Chat IDs للمدراء (اختياري)
TELEGRAM_MANAGER_CHAT_IDS=123456789,987654321
"""

# ==========================================
# إضافة إلى urls.py
# ==========================================
"""
# في consulting_app/urls.py، أضف:
path('telegram-settings/', views.telegram_settings, name='telegram_settings'),
path('api/test-telegram/', views.test_telegram_notification, name='test_telegram_notification'),
"""

# ==========================================
# Migration لإضافة حقل telegram_chat_id
# ==========================================
"""
# قم بإنشاء migration جديدة:
python manage.py makemigrations -n add_telegram_chat_id

# في ملف Migration الناتج:
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('consulting_app', 'XXXX_previous_migration'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='telegram_chat_id',
            field=models.CharField(
                blank=True, 
                max_length=50, 
                null=True, 
                verbose_name='Telegram Chat ID',
                help_text='معرف المحادثة في تيليجرام لاستقبال الإشعارات'
            ),
        ),
    ]

# تطبيق Migration:
python manage.py migrate
"""

# ==========================================
# خطوات إنشاء البوت في تيليجرام
# ==========================================
"""
1. افتح تيليجرام وابحث عن @BotFather
2. أرسل /newbot
3. اختر اسم للبوت (مثل: Project Deliverables Bot)
4. اختر username للبوت (مثل: project_deliverables_bot)
5. ستحصل على رمز البوت (Bot Token)
6. ضع الرمز في ملف .env

لتشغيل البوت:
python telegram_bot_handler.py
"""

# ==========================================
# إضافة زر تيليجرام في قائمة المستخدم
# ==========================================
"""
<!-- في base.html - إضافة في قائمة المستخدم -->
<li class="nav-item">
    <a class="nav-link" href="{% url 'telegram_settings' %}">
        <i class="fab fa-telegram-plane me-1"></i>
        إعدادات تيليجرام
        {% if not user.telegram_chat_id %}
            <span class="badge bg-warning ms-1">غير مربوط</span>
        {% endif %}
    </a>
</li>
"""