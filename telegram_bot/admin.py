
from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.admin.views.decorators import staff_member_required
from .models import TelegramLog, TelegramNotification


@admin.register(TelegramLog)
class TelegramLogAdmin(admin.ModelAdmin):
    """إدارة سجلات التيليجرام"""
    list_display = ['chat_id', 'username', 'command', 'status', 'created_at']
    list_filter = ['status', 'command', 'created_at']
    search_fields = ['chat_id', 'username', 'message']
    readonly_fields = ['chat_id', 'username', 'command', 'message', 'status', 'error_message', 'created_at']
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(TelegramNotification)
class TelegramNotificationAdmin(admin.ModelAdmin):
    """إدارة إشعارات التيليجرام"""
    list_display = ['user', 'chat_id', 'notification_type', 'sent', 'sent_status', 'created_at']
    list_filter = ['sent', 'notification_type', 'created_at']
    search_fields = ['user__username', 'chat_id', 'message']
    readonly_fields = ['created_at', 'sent_at']
    date_hierarchy = 'created_at'

    actions = ['resend_notifications', 'mark_as_sent', 'mark_as_not_sent']

    def sent_status(self, obj):
        """عرض حالة الإرسال بشكل جميل"""
        if obj.sent:
            return '✅ تم الإرسال'
        elif obj.error:
            return '❌ فشل'
        else:
            return '⏳ قيد الانتظار'

    sent_status.short_description = 'الحالة'

    def resend_notifications(self, request, queryset):
        """إعادة إرسال الإشعارات الفاشلة"""
        try:
            from consulting_app.telegram_bot import TelegramNotifier
        except ImportError:
            messages.error(request, 'لم يتم العثور على ملف telegram_bot.py')
            return

        notifier = TelegramNotifier()
        success_count = 0
        failed_count = 0

        for notification in queryset.filter(sent=False):
            try:
                result = notifier.send_message(
                    notification.chat_id,
                    notification.message
                )
                if result:
                    notification.sent = True
                    notification.sent_at = timezone.now()
                    notification.error = ''
                    notification.save()
                    success_count += 1
                else:
                    failed_count += 1
            except Exception as e:
                notification.error = str(e)
                notification.save()
                failed_count += 1

        if success_count > 0:
            messages.success(
                request,
                f'✅ تم إعادة إرسال {success_count} إشعار بنجاح'
            )
        if failed_count > 0:
            messages.warning(
                request,
                f'⚠️ فشل إرسال {failed_count} إشعار'
            )

    resend_notifications.short_description = "إعادة إرسال الإشعارات المحددة"

    def mark_as_sent(self, request, queryset):
        """تحديد الإشعارات كمرسلة"""
        updated = queryset.update(sent=True, sent_at=timezone.now())
        messages.success(request, f'تم تحديد {updated} إشعار كمرسل')

    mark_as_sent.short_description = "تحديد كمرسل"

    def mark_as_not_sent(self, request, queryset):
        """تحديد الإشعارات كغير مرسلة"""
        updated = queryset.update(sent=False, sent_at=None)
        messages.success(request, f'تم تحديد {updated} إشعار كغير مرسل')

    mark_as_not_sent.short_description = "تحديد كغير مرسل"


# إنشاء صفحة مخصصة لإدارة البوت
@staff_member_required
def telegram_bot_control(request):
    """صفحة التحكم في البوت"""
    from consulting_app.management.commands.run_telegram_bot import DjangoTelegramBot

    context = {
        'title': 'إدارة Telegram Bot',
        'site_header': 'نظام إدارة الاستشارات',
        'site_title': 'إدارة البوت',
    }

    # إحصائيات
    context['total_logs'] = TelegramLog.objects.count()
    context['successful_logs'] = TelegramLog.objects.filter(status='success').count()
    context['failed_logs'] = TelegramLog.objects.filter(status='failed').count()

    context['total_notifications'] = TelegramNotification.objects.count()
    context['sent_notifications'] = TelegramNotification.objects.filter(sent=True).count()
    context['pending_notifications'] = TelegramNotification.objects.filter(sent=False).count()

    # آخر السجلات
    context['recent_logs'] = TelegramLog.objects.order_by('-created_at')[:10]
    context['recent_notifications'] = TelegramNotification.objects.order_by('-created_at')[:10]

    # معالجة الإجراءات
    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'test_bot':
            # اختبار البوت
            try:
                from consulting_app.telegram_bot import TelegramNotifier
                notifier = TelegramNotifier()

                # إرسال رسالة اختبار للمدراء
                from django.contrib.auth import get_user_model
                User = get_user_model()

                managers = User.objects.filter(
                    user_type__in=['manager', 'admin'],
                    telegram_chat_id__isnull=False
                ).exclude(telegram_chat_id='')

                if managers.exists():
                    for manager in managers:
                        notifier.send_message(
                            manager.telegram_chat_id,
                            "🔔 رسالة اختبار من لوحة التحكم"
                        )
                    messages.success(request, 'تم إرسال رسالة الاختبار')
                else:
                    messages.warning(request, 'لا يوجد مدراء لديهم Telegram Chat ID')

            except Exception as e:
                messages.error(request, f'خطأ: {str(e)}')

        elif action == 'clear_logs':
            # مسح السجلات القديمة
            old_date = timezone.now() - timezone.timedelta(days=30)
            deleted = TelegramLog.objects.filter(created_at__lt=old_date).delete()
            messages.success(request, f'تم حذف {deleted[0]} سجل قديم')

        elif action == 'resend_pending':
            # إعادة إرسال الإشعارات المعلقة
            pending = TelegramNotification.objects.filter(sent=False)
            if pending.exists():
                from consulting_app.telegram_bot import TelegramNotifier
                notifier = TelegramNotifier()
                success_count = 0

                for notification in pending:
                    try:
                        result = notifier.send_message(
                            notification.chat_id,
                            notification.message
                        )
                        if result:
                            notification.sent = True
                            notification.sent_at = timezone.now()
                            notification.save()
                            success_count += 1
                    except:
                        pass

                messages.success(request, f'تم إرسال {success_count} إشعار')
            else:
                messages.info(request, 'لا توجد إشعارات معلقة')

        return redirect('admin:telegram_bot_control')

    return render(request, 'admin/telegram_bot_control.html', context)


# إضافة URLs مخصصة للإدارة
def get_admin_urls(urls):
    """إضافة URLs مخصصة لإدارة البوت"""
    custom_urls = [
        path('telegram-bot/control/', telegram_bot_control, name='telegram_bot_control'),
        path('telegram-bot/send-test/', send_test_notification, name='send_test_notification'),
        path('telegram-bot/stats/', bot_statistics, name='bot_statistics'),
    ]
    return custom_urls + urls


# API endpoints للإدارة
@staff_member_required
def send_test_notification(request):
    """إرسال إشعار تجريبي"""
    if request.method == 'POST':
        chat_id = request.POST.get('chat_id')
        message = request.POST.get('message', 'رسالة تجريبية من لوحة التحكم')

        try:
            from consulting_app.telegram_bot import TelegramNotifier
            notifier = TelegramNotifier()
            result = notifier.send_message(chat_id, message)

            if result:
                return JsonResponse({'success': True, 'message': 'تم الإرسال بنجاح'})
            else:
                return JsonResponse({'success': False, 'message': 'فشل الإرسال'})

        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})

    return JsonResponse({'success': False, 'message': 'Method not allowed'})


@staff_member_required
def bot_statistics(request):
    """إحصائيات البوت"""
    from django.db.models import Count, Q
    from django.contrib.auth import get_user_model

    User = get_user_model()

    stats = {
        'total_users_linked': User.objects.filter(
            telegram_chat_id__isnull=False
        ).exclude(telegram_chat_id='').count(),

        'logs_by_command': list(
            TelegramLog.objects.values('command').annotate(
                count=Count('id')
            ).order_by('-count')[:5]
        ),

        'logs_by_status': list(
            TelegramLog.objects.values('status').annotate(
                count=Count('id')
            )
        ),

        'notifications_by_type': list(
            TelegramNotification.objects.values('notification_type').annotate(
                count=Count('id')
            ).order_by('-count')
        ),

        'daily_activity': list(
            TelegramLog.objects.extra(
                select={'day': 'date(created_at)'}
            ).values('day').annotate(
                count=Count('id')
            ).order_by('-day')[:7]
        ),
    }

    return JsonResponse(stats)


# تعديل كلاس AdminSite إذا لزم الأمر
class TelegramBotAdminSite(admin.AdminSite):
    """موقع إدارة مخصص للبوت"""
    site_header = 'إدارة Telegram Bot'
    site_title = 'Telegram Bot'
    index_title = 'لوحة التحكم'

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('telegram-bot/control/', self.admin_view(telegram_bot_control), name='telegram_bot_control'),
            path('telegram-bot/send-test/', self.admin_view(send_test_notification), name='send_test_notification'),
            path('telegram-bot/stats/', self.admin_view(bot_statistics), name='bot_statistics'),
        ]
        return custom_urls + urls

# إنشاء موقع إدارة مخصص (اختياري)
# telegram_bot_admin_site = TelegramBotAdminSite(name='telegram_bot_admin')
# telegram_bot_