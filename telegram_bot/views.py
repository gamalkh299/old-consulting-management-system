from django.views import View
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import json
import logging
from telegram import Update
from .bot_service import BotService

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class TelegramWebhookView(View):
    """معالج Webhook للتيليجرام"""

    def post(self, request):
        """استقبال تحديثات من تيليجرام"""
        try:
            # قراءة البيانات
            data = json.loads(request.body.decode('utf-8'))

            # إنشاء Update object
            update = Update.de_json(data, BotService()._instance.application.bot)

            # معالجة التحديث
            BotService()._instance.application.process_update(update)

            return HttpResponse(status=200)

        except Exception as e:
            logger.error(f"Webhook error: {e}")
            return HttpResponse(status=500)