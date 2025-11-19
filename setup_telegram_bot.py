from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from consulting_management.telegram_bot import TelegramNotifier

User = get_user_model()


class Command(BaseCommand):
    help = 'Setup Telegram bot and test notifications'

    def add_arguments(self, parser):
        parser.add_argument(
            '--test',
            action='store_true',
            help='Send test message to all managers',
        )
        parser.add_argument(
            '--set-chat-id',
            type=str,
            help='Set Telegram chat ID for a user (format: username:chat_id)',
        )

    def handle(self, *args, **options):
        notifier = TelegramNotifier()

        if options['set_chat_id']:
            username, chat_id = options['set_chat_id'].split(':')
            try:
                user = User.objects.get(username=username)
                user.telegram_chat_id = chat_id
                user.save()
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Successfully set Telegram chat ID for {username}'
                    )
                )

                # إرسال رسالة ترحيب
                test_message = f"""
✅ <b>تم الربط بنجاح!</b>

مرحباً {user.get_full_name()}،
تم ربط حسابك في نظام إدارة المخرجات بتيليجرام بنجاح.
ستصلك الإشعارات المهمة على هذه المحادثة.
"""
                notifier.send_message(chat_id, test_message)

            except User.DoesNotExist:
                self.stdout.write(
                    self.style.ERROR(f'User {username} not found')
                )

        if options['test']:
            managers = User.objects.filter(
                user_type__in=['manager', 'admin'],
                telegram_chat_id__isnull=False
            )

            test_message = """
🔔 <b>رسالة تجريبية</b>

هذه رسالة تجريبية من نظام إدارة المخرجات.
إذا وصلتك هذه الرسالة، فإن الإشعارات تعمل بشكل صحيح.
"""

            for manager in managers:
                success = notifier.send_message(
                    manager.telegram_chat_id,
                    test_message
                )
                if success:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Test message sent to {manager.username}'
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(
                            f'Failed to send message to {manager.username}'
                        )
                    )

