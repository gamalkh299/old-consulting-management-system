# telegram_bot/apps.py

from django.apps import AppConfig
import threading
import logging

logger = logging.getLogger(__name__)


class TelegramBotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'telegram_bot'

    def ready(self):
        """بدء البوت عند تشغيل Django"""
        from django.conf import settings

        if getattr(settings, 'TELEGRAM_BOT_AUTO_START', False):
            # تشغيل البوت في thread منفصل
            from .bot_service import BotService

            bot_thread = threading.Thread(
                target=BotService.start_bot,
                daemon=True
            )
            bot_thread.start()
            logger.info("Telegram bot started in background thread")