# telegram_bot/bot_service.py

import asyncio
import threading
from django.conf import settings
from telegram.ext import Application
import logging

logger = logging.getLogger(__name__)


class BotService:
    """خدمة البوت المدمجة مع Django"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'initialized'):
            self.application = None
            self.loop = None
            self.thread = None
            self.running = False
            self.initialized = True

    @classmethod
    def start_bot(cls):
        """بدء البوت"""
        instance = cls()
        instance._run()

    def _run(self):
        """تشغيل البوت في حلقة أحداث منفصلة"""
        try:
            # إنشاء حلقة أحداث جديدة
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

            # إنشاء التطبيق
            self.application = Application.builder().token(
                settings.TELEGRAM_BOT_TOKEN
            ).build()

            # إضافة المعالجات
            self._setup_handlers()

            # بدء البوت
            self.running = True
            logger.info("Telegram bot service started")

            # تشغيل البوت
            self.loop.run_until_complete(
                self.application.run_polling()
            )

        except Exception as e:
            logger.error(f"Bot service error: {e}")
        finally:
            self.running = False
            if self.loop:
                self.loop.close()

    def _setup_handlers(self):
        """إعداد معالجات الأوامر"""
        from consulting_app.management.commands.run_telegram_bot import DjangoTelegramBot

        bot = DjangoTelegramBot()

        self.application.add_handler(
            CommandHandler("start", bot.start)
        )
        self.application.add_handler(
            CommandHandler("link", bot.link_account)
        )
        self.application.add_handler(
            CommandHandler("status", bot.status)
        )

    @classmethod
    def stop_bot(cls):
        """إيقاف البوت"""
        instance = cls()
        if instance.running and instance.application:
            instance.running = False
            asyncio.run_coroutine_threadsafe(
                instance.application.stop(),
                instance.loop
            )
            logger.info("Telegram bot service stopped")

    @classmethod
    def restart_bot(cls):
        """إعادة تشغيل البوت"""
        cls.stop_bot()
        time.sleep(2)
        cls.start_bot()

    @classmethod
    def is_running(cls):
        """التحقق من حالة البوت"""
        instance = cls()
        return instance.running
