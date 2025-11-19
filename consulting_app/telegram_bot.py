import requests
import logging
from django.conf import settings
from django.utils import timezone
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """
    كلاس شامل لإرسال جميع أنواع الإشعارات عبر تيليجرام
    """

    def __init__(self):
        self.bot_token = getattr(settings, 'TELEGRAM_BOT_TOKEN', None)
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    def send_message(self, chat_id, message, parse_mode='HTML', disable_notification=False):
        """إرسال رسالة عامة"""
        if not self.bot_token:
            logger.warning("Telegram Bot Token not configured")
            return False

        try:
            url = f"{self.base_url}/sendMessage"
            data = {
                'chat_id': chat_id,
                'text': message,
                'parse_mode': parse_mode,
                'disable_notification': disable_notification
            }

            response = requests.post(url, json=data, timeout=10)

            if response.status_code == 200:
                logger.info(f"Telegram notification sent to {chat_id}")
                self._log_notification(chat_id, message, 'sent')
                return True
            else:
                logger.error(f"Failed to send Telegram notification: {response.text}")
                self._log_notification(chat_id, message, 'failed', response.text)
                return False

        except Exception as e:
            logger.error(f"Error sending Telegram notification: {str(e)}")
            self._log_notification(chat_id, message, 'error', str(e))
            return False

    def _log_notification(self, chat_id, message, status, error=''):
        """تسجيل الإشعار في قاعدة البيانات"""
        try:
            from telegram_bot.models import TelegramNotification
            from django.contrib.auth import get_user_model
            User = get_user_model()

            user = User.objects.filter(telegram_chat_id=chat_id).first()
            if user:
                TelegramNotification.objects.create(
                    user=user,
                    chat_id=chat_id,
                    message=message[:500],  # حد أقصى 500 حرف
                    sent=(status == 'sent'),
                    sent_at=timezone.now() if status == 'sent' else None,
                    error=error[:200] if error else '',
                    notification_type='system'
                )
        except Exception as e:
            logger.error(f"Error logging notification: {e}")

    # ================================================
    # 1. إشعارات طلب اعتماد المخرجات
    # ================================================

    def send_deliverable_approval_request(self, deliverable, manager_chat_id):
        """إشعار طلب اعتماد مخرج جديد"""

        # حساب الأيام المتبقية
        days_remaining = (deliverable.end_date - timezone.now().date()).days
        urgency = "🔴 عاجل" if days_remaining <= 2 else "🟡 هام" if days_remaining <= 7 else "🟢 عادي"

        message = f"""
{urgency} <b>طلب اعتماد مخرج جديد</b>

📋 <b>المخرج:</b> {deliverable.title}
👤 <b>المستشار المنفذ:</b> {deliverable.executing_consultant.get_full_name()}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}

📊 <b>التفاصيل:</b>
• النشاط: {deliverable.activity.title}
• المحور الفرعي: {deliverable.activity.sub_axis.title}
• المحور الرئيسي: {deliverable.activity.sub_axis.main_axis.title}
• نسبة الإنجاز: {deliverable.completion_percentage}%
• الوزن: {deliverable.weight}%

📅 <b>التواريخ:</b>
• تاريخ البدء: {deliverable.start_date.strftime('%Y-%m-%d')}
• تاريخ الانتهاء: {deliverable.end_date.strftime('%Y-%m-%d')}
• الأيام المتبقية: {days_remaining} يوم

⏰ <b>تم الطلب:</b> {timezone.now().strftime('%Y-%m-%d %H:%M')}

🔗 <b>الإجراء المطلوب:</b> مراجعة واعتماد المخرج

#طلب_اعتماد #مخرج_{deliverable.id}
"""

        return self.send_message(manager_chat_id, message)

    # ================================================
    # 2. إشعارات تحديث حالة المخرجات
    # ================================================

    def send_deliverable_approved(self, deliverable, consultant_chat_id):
        """إشعار اعتماد المخرج"""
        message = f"""
✅ <b>تم اعتماد المخرج</b>

تهانينا! تم اعتماد المخرج بنجاح.

📋 <b>المخرج:</b> {deliverable.title}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}
✔️ <b>معتمد من:</b> {deliverable.approved_by.get_full_name() if deliverable.approved_by else 'المدير'}
📅 <b>تاريخ الاعتماد:</b> {deliverable.approval_date.strftime('%Y-%m-%d %H:%M') if deliverable.approval_date else timezone.now().strftime('%Y-%m-%d %H:%M')}

💪 استمر في العمل الرائع!

#مخرج_معتمد #نجاح
"""
        return self.send_message(consultant_chat_id, message)

    def send_deliverable_rejected(self, deliverable, consultant_chat_id):
        """إشعار رفض المخرج"""
        message = f"""
❌ <b>تم رفض المخرج</b>

للأسف، تم رفض المخرج ويحتاج إلى مراجعة.

📋 <b>المخرج:</b> {deliverable.title}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}

📝 <b>سبب الرفض:</b>
{deliverable.rejection_reason if deliverable.rejection_reason else 'لم يتم تحديد السبب'}

🔄 <b>الإجراء المطلوب:</b>
• مراجعة سبب الرفض
• إجراء التعديلات المطلوبة
• إعادة التقديم للاعتماد

#مخرج_مرفوض #يحتاج_تعديل
"""
        return self.send_message(consultant_chat_id, message)

    def send_deliverable_revision_requested(self, deliverable, consultant_chat_id):
        """إشعار طلب تعديل المخرج"""
        message = f"""
📝 <b>طلب تعديل على المخرج</b>

يحتاج المخرج إلى بعض التعديلات قبل الاعتماد.

📋 <b>المخرج:</b> {deliverable.title}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}
👤 <b>طلب التعديل من:</b> {deliverable.revision_requested_by.get_full_name() if deliverable.revision_requested_by else 'المدير'}

📝 <b>ملاحظات التعديل:</b>
{deliverable.revision_notes if deliverable.revision_notes else 'لا توجد ملاحظات محددة'}

⏰ <b>الموعد النهائي:</b> {deliverable.end_date.strftime('%Y-%m-%d')}

🔄 <b>الخطوات التالية:</b>
1. مراجعة الملاحظات بعناية
2. إجراء التعديلات المطلوبة
3. تحديث حالة المخرج إلى "جاري التعديل"
4. إعادة التقديم بعد الانتهاء

#طلب_تعديل #مخرج_{deliverable.id}
"""
        return self.send_message(consultant_chat_id, message)

    def send_deliverable_under_revision(self, deliverable, manager_chat_id):
        """إشعار بدء التعديل على المخرج"""
        message = f"""
🔄 <b>بدء التعديل على المخرج</b>

بدأ المستشار في تعديل المخرج حسب الملاحظات.

📋 <b>المخرج:</b> {deliverable.title}
👤 <b>المستشار:</b> {deliverable.executing_consultant.get_full_name()}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}

⏰ <b>بدء التعديل:</b> {timezone.now().strftime('%Y-%m-%d %H:%M')}

سيتم إشعارك عند الانتهاء من التعديلات وإعادة التقديم.

#جاري_التعديل
"""
        return self.send_message(manager_chat_id, message)

    # ================================================
    # 3. إشعارات المهام الطارئة
    # ================================================

    def send_emergency_task_assigned(self, task, consultant_chat_id):
        """إشعار تعيين مهمة طارئة"""
        priority_emoji = {
            'low': '🟢',
            'medium': '🟡',
            'high': '🔴'
        }

        message = f"""
🚨 <b>مهمة طارئة جديدة</b>

{priority_emoji.get(task.priority, '⚪')} الأولوية: {task.get_priority_display()}

📋 <b>المهمة:</b> {task.title}

📝 <b>الوصف:</b>
{task.description}

👤 <b>مسندة من:</b> {task.assigned_by.get_full_name()}
📅 <b>الموعد النهائي:</b> {task.due_date.strftime('%Y-%m-%d')}

⚠️ يرجى البدء في تنفيذ المهمة في أقرب وقت ممكن.

#مهمة_طارئة #عاجل
"""
        return self.send_message(consultant_chat_id, message)

    # ================================================
    # 4. إشعارات الملاحظات والرسائل
    # ================================================

    def send_note_notification(self, note):
        """إشعار ملاحظة جديدة"""
        if not note.recipient.telegram_chat_id:
            return False

        importance = "🔴 هام جداً" if "عاجل" in note.subject or "هام" in note.subject else "📌"

        message = f"""
{importance} <b>ملاحظة جديدة</b>

📧 <b>من:</b> {note.sender.get_full_name()}
📋 <b>الموضوع:</b> {note.subject}

💬 <b>المحتوى:</b>
{note.content[:500]}{'...' if len(note.content) > 500 else ''}

📅 <b>التاريخ:</b> {note.created_at.strftime('%Y-%m-%d %H:%M')}

💡 يمكنك الرد من خلال النظام.

#ملاحظة_جديدة
"""
        return self.send_message(note.recipient.telegram_chat_id, message)

    # ================================================
    # 5. تذكيرات المواعيد النهائية
    # ================================================

    def send_deadline_reminder(self, deliverable, consultant_chat_id, days_remaining):
        """تذكير بالموعد النهائي للمخرج"""

        urgency_level = "🔴 عاجل جداً" if days_remaining <= 1 else "🟡 تنبيه هام" if days_remaining <= 3 else "🟢 تذكير"

        message = f"""
⏰ {urgency_level} - <b>تذكير بالموعد النهائي</b>

📋 <b>المخرج:</b> {deliverable.title}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}

📅 <b>الموعد النهائي:</b> {deliverable.end_date.strftime('%Y-%m-%d')}
⏳ <b>الوقت المتبقي:</b> {days_remaining} {'يوم' if days_remaining == 1 else 'أيام'}

📊 <b>الحالة الحالية:</b>
• نسبة الإنجاز: {deliverable.completion_percentage}%
• حالة الاعتماد: {deliverable.get_approval_status_display()}

{'⚠️ <b>تنبيه:</b> يرجى الإسراع في إنجاز المخرج!' if days_remaining <= 3 else '💪 استمر في العمل الجيد!'}

#تذكير_موعد #مخرج_{deliverable.id}
"""

        # تعطيل الإشعار الصوتي للتذكيرات غير العاجلة
        disable_notification = days_remaining > 3

        return self.send_message(consultant_chat_id, message, disable_notification=disable_notification)

    def send_overdue_notification(self, deliverable, consultant_chat_id):
        """إشعار تجاوز الموعد النهائي"""
        days_overdue = (timezone.now().date() - deliverable.end_date).days

        message = f"""
🚨 <b>تجاوز الموعد النهائي!</b>

📋 <b>المخرج:</b> {deliverable.title}
📁 <b>المشروع:</b> {deliverable.activity.sub_axis.main_axis.project.title}

❌ <b>الموعد النهائي كان:</b> {deliverable.end_date.strftime('%Y-%m-%d')}
📅 <b>متأخر بـ:</b> {days_overdue} {'يوم' if days_overdue == 1 else 'أيام'}

📊 <b>الحالة:</b>
• نسبة الإنجاز: {deliverable.completion_percentage}%
• حالة الاعتماد: {deliverable.get_approval_status_display()}

⚠️ <b>إجراء عاجل مطلوب!</b>
يرجى التواصل مع المدير وتحديث حالة المخرج فوراً.

#متأخر #عاجل_جداً
"""
        return self.send_message(consultant_chat_id, message)

    # ================================================
    # 6. إشعارات إضافية
    # ================================================

    def send_weekly_summary(self, user_chat_id, summary_data):
        """ملخص أسبوعي للمستشار"""
        message = f"""
📊 <b>الملخص الأسبوعي</b>

أسبوع: {summary_data['week_start']} - {summary_data['week_end']}

✅ <b>الإنجازات:</b>
• مخرجات معتمدة: {summary_data['approved_count']}
• مهام منجزة: {summary_data['completed_tasks']}
• نسبة الإنجاز الكلية: {summary_data['overall_progress']}%

📋 <b>قيد العمل:</b>
• مخرجات بانتظار الاعتماد: {summary_data['pending_count']}
• مخرجات تحت التعديل: {summary_data['revision_count']}

⏰ <b>قادم هذا الأسبوع:</b>
• مواعيد نهائية: {summary_data['upcoming_deadlines']}
• اجتماعات: {summary_data['meetings_count']}

💪 {'أداء ممتاز! استمر' if summary_data['overall_progress'] >= 80 else 'بحاجة لمزيد من الجهد' if summary_data['overall_progress'] < 50 else 'أداء جيد'}

#ملخص_أسبوعي
"""
        return self.send_message(user_chat_id, message, disable_notification=True)

    def send_assistance_request_notification(self, request, manager_chat_id):
        """إشعار طلب مساعدة"""
        message = f"""
🤝 <b>طلب مساعدة جديد</b>

👤 <b>من:</b> {request.requesting_consultant.get_full_name()}
📋 <b>العنوان:</b> {request.title}

📝 <b>الوصف:</b>
{request.description[:300]}{'...' if len(request.description) > 300 else ''}

🎯 <b>الأولوية:</b> {request.get_priority_display()}
📅 <b>الموعد المطلوب:</b> {request.due_date.strftime('%Y-%m-%d')}

يرجى تعيين مستشار للمساعدة في أقرب وقت.

#طلب_مساعدة
"""
        return self.send_message(manager_chat_id, message)

    def send_meeting_reminder(self, meeting, participant_chat_id):
        """تذكير باجتماع"""
        message = f"""
📅 <b>تذكير باجتماع</b>

🎯 <b>الموضوع:</b> {meeting.title}
📍 <b>المكان:</b> {meeting.location if hasattr(meeting, 'location') else 'سيتم التحديد'}
⏰ <b>الوقت:</b> {meeting.datetime.strftime('%Y-%m-%d %H:%M')}

👥 <b>المشاركون:</b>
{meeting.attendees if hasattr(meeting, 'attendees') else 'سيتم التحديد'}

📋 <b>جدول الأعمال:</b>
{meeting.agenda if hasattr(meeting, 'agenda') else 'سيتم الإرسال لاحقاً'}

تأكد من الحضور في الوقت المحدد.

#اجتماع #تذكير
"""
        return self.send_message(participant_chat_id, message)

