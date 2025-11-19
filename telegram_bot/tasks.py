# telegram_bot/tasks.py

from celery import shared_task
#from consulting_app.telegram_bot import TelegramNotifier
#from consulting_app.models import TelegramNotification
import logging

logger = logging.getLogger(__name__)


@shared_task
def send_telegram_notification(user_id, message, notification_type='system'):
    """إرسال إشعار تيليجرام بشكل غير متزامن"""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()

        user = User.objects.get(id=user_id)

        if not user.telegram_chat_id:
            logger.warning(f"User {user.username} has no telegram_chat_id")
            return False

        # حفظ الإشعار
        notification = TelegramNotification.objects.create(
            user=user,
            chat_id=user.telegram_chat_id,
            notification_type=notification_type,
            message=message
        )

        # إرسال الإشعار
        notifier = TelegramNotifier()
        result = notifier.send_message(user.telegram_chat_id, message)

        if result:
            notification.sent = True
            notification.sent_at = timezone.now()
        else:
            notification.error = "Failed to send"

        notification.save()
        return result

    except Exception as e:
        logger.error(f"Error sending telegram notification: {e}")
        return False


@shared_task
def send_bulk_notifications(user_ids, message, notification_type='system'):
    """إرسال إشعارات جماعية"""
    success_count = 0

    for user_id in user_ids:
        if send_telegram_notification.delay(user_id, message, notification_type):
            success_count += 1

    return success_count