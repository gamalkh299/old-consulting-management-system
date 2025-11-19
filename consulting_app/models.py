# consulting_app/models.py - النسخة المصححة الكاملة

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)


class User(AbstractUser):
    USER_TYPES = [
        ('admin', 'مدير النظام'),
        ('manager', 'مدير الاستشارات'),
        ('consultant', 'مستشار'),
        ('assistant', 'مساند'),
    ]

    user_type = models.CharField(max_length=20, choices=USER_TYPES, default='consultant')
    phone = models.CharField(max_length=20, blank=True)
    profile_image = models.ImageField(upload_to='profiles/', blank=True)
    # إضافة حقل Telegram Chat ID
    telegram_chat_id = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name='Telegram Chat ID',
        help_text='معرف المحادثة في تيليجرام لاستقبال الإشعارات'
    )

    class Meta:
        verbose_name = 'مستخدم'
        verbose_name_plural = 'المستخدمين'


class Organization(models.Model):
    name = models.CharField(max_length=200, verbose_name='اسم الجهة')
    description = models.TextField(blank=True, verbose_name='وصف الجهة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'جهة'
        verbose_name_plural = 'الجهات'

    def __str__(self):
        return self.name


class ColorRange(models.Model):
    name = models.CharField(max_length=50, verbose_name='اسم المدى')
    min_value = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)])
    max_value = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)])
    color = models.CharField(max_length=7, default='#ffffff')

    class Meta:
        verbose_name = 'مدى الألوان'
        verbose_name_plural = 'مدى الألوان'

    def __str__(self):
        return f"{self.name} ({self.min_value}% - {self.max_value}%)"


class Project(models.Model):
    title = models.CharField(max_length=200, verbose_name='عنوان المشروع')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, verbose_name='الجهة')
    consultant = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'user_type': 'consultant'},
                                   verbose_name='المستشار')
    start_date = models.DateField(verbose_name='تاريخ البدء')
    end_date = models.DateField(verbose_name='تاريخ الانتهاء')
    description = models.TextField(blank=True, verbose_name='وصف المشروع')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مشروع'
        verbose_name_plural = 'المشاريع'

    def __str__(self):
        return f"{self.title} - {self.organization.name}"


    '''
    def get_completion_percentage(self):
        """حساب نسبة إنجاز المشروع بناءً على المحاور الرئيسية"""
        main_axes = self.main_axes.all()

        if not main_axes.exists():
            return 0

        total_weight = sum(axis.weight for axis in main_axes)
        weighted_completion = sum(
            axis.weight * axis.get_completion_percentage() / 100
            for axis in main_axes
        )

        return (weighted_completion / total_weight * 100) if total_weight > 0 else 0
    '''
    calculated_progress = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name='نسبة التقدم الكلية %'
    )
    last_progress_update = models.DateTimeField(
        auto_now=True,
        verbose_name='آخر تحديث للتقدم'
    )

    def calculate_and_save_progress(self):
        """حساب وحفظ نسبة تقدم المشروع الكلية"""
        main_axes = self.main_axes.all()

        if not main_axes.exists():
            self.calculated_progress = 0
            self.save(update_fields=['calculated_progress', 'last_progress_update'])
            return 0

        # حساب مجموع (وزن المحور الرئيسي × نسبة تقدمه)
        total_weight = 0
        weighted_progress = 0

        for axis in main_axes:
            axis_progress = axis.calculate_and_save_progress()
            weighted_progress += (axis.weight * axis_progress) / 100
            total_weight += axis.weight

        if total_weight > 0:
            self.calculated_progress = min((weighted_progress / total_weight) * 100, 100)
        else:
            self.calculated_progress = 0

        self.save(update_fields=['calculated_progress', 'last_progress_update'])
        return self.calculated_progress

    def get_completion_percentage(self):
        """الحصول على نسبة الإنجاز المحفوظة"""
        return self.calculated_progress

    def update_all_progress(self):
        """تحديث جميع نسب التقدم للمشروع بشكل هرمي"""
        # البدء من الأسفل للأعلى
        for axis in self.main_axes.all():
            for sub_axis in axis.sub_axes.all():
                sub_axis.calculate_and_save_progress()
            axis.calculate_and_save_progress()

        # حساب تقدم المشروع الكلي
        return self.calculate_and_save_progress()


class MainAxis(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='main_axes', verbose_name='المشروع')
    title = models.CharField(max_length=200, verbose_name='عنوان المحور الرئيسي')
    description = models.TextField(blank=True, verbose_name='وصف المحور')
    weight = models.DecimalField(max_digits=5, decimal_places=2,
                                 validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name='الوزن %')
    order = models.IntegerField(default=0, verbose_name='الترتيب')
    calculated_progress = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name='نسبة التقدم المحسوبة %'
    )
    last_progress_update = models.DateTimeField(
        auto_now=True,
        verbose_name='آخر تحديث للتقدم'
    )


    class Meta:
        verbose_name = 'محور رئيسي'
        verbose_name_plural = 'المحاور الرئيسية'
        ordering = ['order']

    def __str__(self):
        return f"{self.title} - {self.project.title}"



    def recalculate_completion(self):
        """إعادة حساب نسبة إنجاز المحور الرئيسي بناءً على المخرجات المعتمدة"""
        approved_deliverables = Deliverable.objects.filter(
            activity__sub_axis__main_axis=self,
            approval_status='approved'
        )

        if not approved_deliverables.exists():
            return 0

        # حساب مجموع المساهمات
        total_contribution = sum(d.contribution_to_main_axis for d in approved_deliverables)

        # حساب الوزن الكلي المتوقع (مجموع أوزان جميع المخرجات × أوزان المحاور الفرعية)
        all_deliverables = Deliverable.objects.filter(
            activity__sub_axis__main_axis=self
        )

        expected_total = 0
        for deliverable in all_deliverables:
            sub_axis_weight = deliverable.activity.sub_axis.weight
            expected_total += (deliverable.weight * sub_axis_weight) / 100

        # حساب النسبة المئوية
        if expected_total > 0:
            completion_percentage = (total_contribution / expected_total) * 100
        else:
            completion_percentage = 0

        return min(completion_percentage, 100)  # التأكد من عدم تجاوز 100%


    def calculate_and_save_progress(self):
        """حساب وحفظ نسبة تقدم المحور الرئيسي"""
        sub_axes = self.sub_axes.all()

        if not sub_axes.exists():
            self.calculated_progress = 0
            self.save(update_fields=['calculated_progress', 'last_progress_update'])
            return 0

        # حساب مجموع (وزن المحور الفرعي × نسبة تقدمه)
        total_weight = 0
        weighted_progress = 0

        for sub_axis in sub_axes:
            sub_axis_progress = sub_axis.calculate_and_save_progress()
            weighted_progress += (sub_axis.weight * sub_axis_progress) / 100
            total_weight += sub_axis.weight

        if total_weight > 0:
            self.calculated_progress = min((weighted_progress / total_weight) * 100, 100)
        else:
            self.calculated_progress = 0

        self.save(update_fields=['calculated_progress', 'last_progress_update'])
        return self.calculated_progress

    def get_completion_percentage(self):
        """الحصول على نسبة الإنجاز المحفوظة"""
        return self.calculated_progress


class SubAxis(models.Model):
    main_axis = models.ForeignKey(MainAxis, on_delete=models.CASCADE, related_name='sub_axes',
                                  verbose_name='المحور الرئيسي')
    title = models.CharField(max_length=200, verbose_name='عنوان المحور الفرعي')
    description = models.TextField(blank=True, verbose_name='وصف المحور')
    weight = models.DecimalField(max_digits=5, decimal_places=2,
                                 validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name='الوزن %')
    order = models.IntegerField(default=0, verbose_name='الترتيب')

    class Meta:
        verbose_name = 'محور فرعي'
        verbose_name_plural = 'المحاور الفرعية'
        ordering = ['order']

    def __str__(self):
        return f"{self.title} - {self.main_axis.title}"

    def get_completion_percentage(self):
        deliverables = Deliverable.objects.filter(activity__sub_axis=self)
        if not deliverables.exists():
            return 0

        total_weight = sum(d.weight for d in deliverables)
        completed_weight = sum(d.weight * (d.completion_percentage / 100) for d in deliverables)

        return (completed_weight / total_weight * 100) if total_weight > 0 else 0
    '''
    def get_completion_percentage(self):
        """حساب نسبة إنجاز المحور الفرعي بناءً على المخرجات المعتمدة"""
        approved_deliverables = Deliverable.objects.filter(
            activity__sub_axis=self,
            approval_status='approved'
        )

        all_deliverables = Deliverable.objects.filter(
            activity__sub_axis=self
        )

        if not all_deliverables.exists():
            return 0

        total_weight = sum(d.weight for d in all_deliverables)
        approved_weight = sum(d.weight for d in approved_deliverables)

        return (approved_weight / total_weight * 100) if total_weight > 0 else 0
    '''
    calculated_progress = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name='نسبة التقدم المحسوبة %'
    )
    last_progress_update = models.DateTimeField(
        auto_now=True,
        verbose_name='آخر تحديث للتقدم'
    )

    def calculate_and_save_progress(self):
        """حساب وحفظ نسبة تقدم المحور الفرعي - يحسب فقط المخرجات المعتمدة"""
        # الحصول على جميع المخرجات التابعة للأنشطة في هذا المحور الفرعي
        all_deliverables = Deliverable.objects.filter(
            activity__sub_axis=self
        )

        if not all_deliverables.exists():
            self.calculated_progress = 0
            self.save(update_fields=['calculated_progress', 'last_progress_update'])
            return 0

        # حساب التقدم بناءً على المخرجات المعتمدة فقط
        total_weight = sum(d.weight for d in all_deliverables)

        # حساب وزن المخرجات المعتمدة فقط
        approved_deliverables = all_deliverables.filter(approval_status='approved')
        approved_weight = sum(d.weight for d in approved_deliverables)

        if total_weight > 0:
            # النسبة = (مجموع أوزان المخرجات المعتمدة / مجموع أوزان جميع المخرجات) × 100
            self.calculated_progress = min((approved_weight / total_weight) * 100, 100)
        else:
            self.calculated_progress = 0

        self.save(update_fields=['calculated_progress', 'last_progress_update'])
        return self.calculated_progress

    def get_completion_percentage(self):
        """الحصول على نسبة الإنجاز المحفوظة"""
        return self.calculated_progress


class Activity(models.Model):
    sub_axis = models.ForeignKey(SubAxis, on_delete=models.CASCADE, related_name='activities',
                                 verbose_name='المحور الفرعي')
    title = models.CharField(max_length=200, verbose_name='عنوان النشاط')
    description = models.TextField(blank=True, verbose_name='وصف النشاط')
    start_date = models.DateField(verbose_name='تاريخ البدء')
    end_date = models.DateField(verbose_name='تاريخ الانتهاء')
    order = models.IntegerField(default=0, verbose_name='الترتيب')

    class Meta:
        verbose_name = 'نشاط'
        verbose_name_plural = 'الأنشطة'
        ordering = ['order']

    def __str__(self):
        return f"{self.title} - {self.sub_axis.title} - {self.sub_axis.main_axis.project.title}"

    calculated_progress = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name='نسبة تقدم النشاط %'
    )

    def calculate_progress(self):
        """حساب نسبة تقدم النشاط من المخرجات المعتمدة فقط"""
        all_deliverables = self.deliverables.all()

        if not all_deliverables.exists():
            return 0

        # حساب الوزن الكلي لجميع المخرجات
        total_weight = sum(d.weight for d in all_deliverables)

        # حساب وزن المخرجات المعتمدة فقط
        approved_deliverables = all_deliverables.filter(approval_status='approved')
        approved_weight = sum(d.weight for d in approved_deliverables)

        if total_weight > 0:
            self.calculated_progress = min((approved_weight / total_weight) * 100, 100)
        else:
            self.calculated_progress = 0

        self.save(update_fields=['calculated_progress'])
        return self.calculated_progress

    def get_completion_percentage(self):
        """الحصول على نسبة الإنجاز"""
        return self.calculated_progress


class Deliverable(models.Model):
    APPROVAL_STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('pending', 'بانتظار الاعتماد'),
        ('approved', 'معتمد'),
        ('revision_requested', 'طلب تعديل'),
        ('under_revision', 'جاري التعديل'),
        ('rejected', 'مرفوض')
    ]

    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name='deliverables', verbose_name='النشاط')
    title = models.CharField(max_length=200, verbose_name='عنوان المخرج')
    description = models.TextField(blank=True, verbose_name='وصف المخرج')
    weight = models.DecimalField(max_digits=5, decimal_places=2,
                                 validators=[MinValueValidator(0), MaxValueValidator(100)], verbose_name='الوزن %')
    main_responsible = models.ForeignKey(User, on_delete=models.CASCADE, related_name='main_deliverables',
                                         verbose_name='المسؤول الرئيسي')
    executing_consultant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='executing_deliverables',
                                             verbose_name='المستشار المنفذ')
    start_date = models.DateField(verbose_name='تاريخ البدء')
    end_date = models.DateField(verbose_name='تاريخ الانتهاء')
    completion_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0,
                                                validators=[MinValueValidator(0), MaxValueValidator(100)],
                                                verbose_name='نسبة الانجاز %')

    # الحقول الجديدة للاعتماد
    approval_status = models.CharField(max_length=20, choices=APPROVAL_STATUS_CHOICES,
                                       default='draft', verbose_name='حالة الاعتماد')
    submitted_for_approval = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ طلب الاعتماد')
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='approved_deliverables', verbose_name='معتمد من')
    approval_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الاعتماد')
    rejection_reason = models.TextField(blank=True, verbose_name='سبب الرفض')
    revision_notes = models.TextField(blank=True, verbose_name='ملاحظات التعديل')
    revision_requested_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                              related_name='revision_requests', verbose_name='طلب التعديل من')
    revision_requested_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ طلب التعديل')
    last_status_update = models.DateTimeField(auto_now=True, verbose_name='آخر تحديث للحالة')

    # حقل لتتبع النسبة المساهمة في إنجاز المحور الرئيسي
    contribution_to_main_axis = models.DecimalField(max_digits=10, decimal_places=4, default=0,
                                                    verbose_name='المساهمة في المحور الرئيسي %')

    class Meta:
        verbose_name = 'مخرج'
        verbose_name_plural = 'المخرجات'

    def __str__(self):
        consultant_name = self.executing_consultant.get_full_name() or self.executing_consultant.username
        return f"{self.title} - {self.activity.title} - {consultant_name}"
        #return f"{self.title} - {self.activity.title}"

    def submit_for_approval(self, user=None):
        '''تقديم المخرج للاعتماد'''
        self.approval_status = 'pending'
        self.submitted_for_approval = timezone.now()
        self.save()

        # إرسال إشعار للمدير
        self._send_approval_notification()

        # إرسال إشعار تيليجرام
        self._send_telegram_notification()

    def _send_telegram_notification(self):
        '''إرسال إشعار تيليجرام للمدير'''
        from .telegram_bot import TelegramNotifier

        notifier = TelegramNotifier()

        # الحصول على مدراء النظام
        managers = User.objects.filter(
            user_type__in=['manager', 'admin'],
            telegram_chat_id__isnull=False
        ).exclude(telegram_chat_id='')

        for manager in managers:
            try:
                notifier.send_deliverable_approval_request(
                    deliverable=self,
                    manager_chat_id=manager.telegram_chat_id
                )
            except Exception as e:
                logger.error(f"Failed to send Telegram notification to {manager.username}: {str(e)}")

    def approve(self, user):
        '''اعتماد المخرج وإرسال إشعار'''
        self.approval_status = 'approved'
        self.approved_by = user
        self.approval_date = timezone.now()
        self.save()

        # إرسال إشعار للمستشار
        if self.executing_consultant.telegram_chat_id:
            from .telegram_bot import TelegramNotifier
            notifier = TelegramNotifier()
            notifier.send_deliverable_approved(self, self.executing_consultant.telegram_chat_id)

        # تحديث نسبة الإنجاز
        self.update_main_axis_completion()

        self._send_status_notification('approved')

    def reject(self, user, reason):
        '''رفض المخرج وإرسال إشعار'''
        self.approval_status = 'rejected'
        self.rejection_reason = reason
        self.save()
        self._send_status_notification('rejected')

        # إرسال إشعار للمستشار
        if self.executing_consultant.telegram_chat_id:
            from .telegram_bot import TelegramNotifier
            notifier = TelegramNotifier()
            notifier.send_deliverable_rejected(self, self.executing_consultant.telegram_chat_id)

    def request_revision(self, user, notes):
        '''طلب تعديل وإرسال إشعار'''
        self.approval_status = 'revision_requested'
        self.revision_requested_by = user
        self.revision_requested_date = timezone.now()
        self.revision_notes = notes
        self.save()

        self._send_status_notification('revision_requested')


        # إرسال إشعار للمستشار
        if self.executing_consultant.telegram_chat_id:
            from .telegram_bot import TelegramNotifier
            notifier = TelegramNotifier()
            notifier.send_deliverable_revision_requested(self, self.executing_consultant.telegram_chat_id)

    def start_revision(self):
        '''بدء التعديل وإرسال إشعار للمدير'''
        self.approval_status = 'under_revision'
        self.save()

        # إرسال إشعار للمدراء
        from django.contrib.auth import get_user_model
        from .telegram_bot import TelegramNotifier

        User = get_user_model()
        notifier = TelegramNotifier()

        managers = User.objects.filter(
            user_type__in=['manager', 'admin'],
            telegram_chat_id__isnull=False
        )

        for manager in managers:
            notifier.send_deliverable_under_revision(self, manager.telegram_chat_id)





    def update_main_axis_completion(self):
        """تحديث نسبة إنجاز المحور الرئيسي عند اعتماد المخرج"""
        if self.approval_status != 'approved':
            return

        # حساب المساهمة: وزن المخرج × وزن المحور الفرعي
        sub_axis = self.activity.sub_axis
        main_axis = sub_axis.main_axis

        # المساهمة = (وزن المخرج × وزن المحور الفرعي) / 100
        contribution = (self.weight * sub_axis.weight) / 100
        self.contribution_to_main_axis = contribution
        self.save()

        # إعادة حساب نسبة إنجاز المحور الرئيسي
        main_axis.recalculate_completion()

    def _send_approval_notification(self):
        """إرسال إشعار طلب الاعتماد"""
        from .models import Note
        managers = User.objects.filter(user_type='manager')
        for manager in managers:
            Note.objects.create(
                sender=self.executing_consultant,
                recipient=manager,
                subject=f'طلب اعتماد مخرج: {self.title}',
                content=f'''تم تقديم المخرج التالي للاعتماد:

المخرج: {self.title}
النشاط: {self.activity.title}
المحور الفرعي: {self.activity.sub_axis.title}
المحور الرئيسي: {self.activity.sub_axis.main_axis.title}
المشروع: {self.activity.sub_axis.main_axis.project.title}

المستشار المنفذ: {self.executing_consultant.get_full_name()}
نسبة الإنجاز: {self.completion_percentage}%

يرجى مراجعة المخرج واعتماده أو طلب التعديلات اللازمة.'''
            )

    def _send_status_notification(self, status):
        """إرسال إشعار بتغيير الحالة"""
        from .models import Note

        status_messages = {
            'approved': 'تم اعتماد المخرج',
            'revision_requested': 'يحتاج المخرج إلى تعديل',
            'rejected': 'تم رفض المخرج'
        }

        content = f'''
{status_messages.get(status, 'تم تحديث حالة المخرج')}

المخرج: {self.title}
المشروع: {self.activity.sub_axis.main_axis.project.title}
'''

        if status == 'revision_requested' and self.revision_notes:
            content += f'\n\nملاحظات التعديل:\n{self.revision_notes}'
        elif status == 'rejected' and self.rejection_reason:
            content += f'\n\nسبب الرفض:\n{self.rejection_reason}'

        Note.objects.create(
            sender=self.approved_by or self.revision_requested_by,
            recipient=self.executing_consultant,
            subject=f'{status_messages.get(status)}: {self.title}',
            content=content
        )


class DeliverableAssistant(models.Model):
    deliverable = models.ForeignKey(Deliverable, on_delete=models.CASCADE, related_name='assistants',
                                    verbose_name='المخرج')
    assistant = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='المساند')

    class Meta:
        verbose_name = 'مساند المخرج'
        verbose_name_plural = 'مساندين المخرجات'
        unique_together = ['deliverable', 'assistant']


class EmergencyTask(models.Model):
    STATUS_CHOICES = [
        ('pending', 'قيد الانتظار'),
        ('in_progress', 'جاري التنفيذ'),
        ('completed', 'مكتمل'),
        ('cancelled', 'ملغي'),
    ]

    PRIORITY_CHOICES = [
        ('low', 'منخفض'),
        ('medium', 'متوسط'),
        ('high', 'عالي')
    ]

    title = models.CharField(max_length=200, verbose_name='عنوان المهمة')
    description = models.TextField(verbose_name='وصف المهمة')
    consultant = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'user_type': 'consultant'},
                                   verbose_name='المستشار')
    assigned_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assigned_tasks',
                                    verbose_name='المسند من')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', verbose_name='الأولوية')
    due_date = models.DateField(verbose_name='تاريخ الاستحقاق')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'مهمة طارئة'
        verbose_name_plural = 'المهام الطارئة'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.consultant.get_full_name()}"


class Note(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notes', verbose_name='المرسل')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_notes',
                                  verbose_name='المستقبل')
    subject = models.CharField(max_length=200, verbose_name='الموضوع')
    content = models.TextField(verbose_name='المحتوى')
    is_read = models.BooleanField(default=False, verbose_name='مقروء')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'ملاحظة'
        verbose_name_plural = 'الملاحظات'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subject} - {self.sender.get_full_name()} إلى {self.recipient.get_full_name()}"


class WeeklyPlan(models.Model):
    consultant = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'user_type': 'consultant'},
                                   verbose_name='المستشار')
    week_start = models.DateField(verbose_name='بداية الأسبوع')
    week_end = models.DateField(verbose_name='نهاية الأسبوع')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'خطة أسبوعية'
        verbose_name_plural = 'الخطط الأسبوعية'
        unique_together = ['consultant', 'week_start']

    def __str__(self):
        return f"خطة {self.consultant.get_full_name()} - {self.week_start}"


class DailyTask(models.Model):
    TASK_TYPES = [
        ('task', 'مهمة عادية'),
        ('meeting', 'اجتماع'),
        ('deliverable', 'تسليم مخرج'),
        ('creative', 'مهمة إبداعية'),
        ('review', 'مراجعة'),
        ('research', 'بحث ودراسة')
    ]

    PRIORITY_CHOICES = [
        ('low', 'منخفض'),
        ('medium', 'متوسط'),
        ('high', 'عالي')
    ]

    weekly_plan = models.ForeignKey(WeeklyPlan, on_delete=models.CASCADE, related_name='daily_tasks',
                                    verbose_name='الخطة الأسبوعية')
    deliverable = models.ForeignKey(Deliverable, on_delete=models.CASCADE, null=True, blank=True,
                                    verbose_name='المخرج المرتبط')
    task_type = models.CharField(max_length=20, choices=TASK_TYPES, verbose_name='نوع المهمة')
    title = models.CharField(max_length=200, verbose_name='عنوان المهمة')
    description = models.TextField(blank=True, verbose_name='الوصف')
    date = models.DateField(verbose_name='التاريخ')
    is_completed = models.BooleanField(default=False, verbose_name='مكتمل')
    completion_score = models.DecimalField(max_digits=5, decimal_places=2, default=0,
                                           validators=[MinValueValidator(0), MaxValueValidator(100)],
                                           verbose_name='نقاط الانجاز')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', verbose_name='الأولوية')
    estimated_hours = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True,
                                          verbose_name='الساعات المقدرة')
    actual_hours = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True,
                                       verbose_name='الساعات الفعلية')
    requires_approval = models.BooleanField(default=False, verbose_name='يتطلب اعتماد')
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='approved_tasks', verbose_name='معتمد من')
    approval_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الاعتماد')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مهمة يومية'
        verbose_name_plural = 'المهام اليومية'
        ordering = ['date']

    def __str__(self):
        return f"{self.title} - {self.date}"


class UploadedFile(models.Model):
    daily_task = models.ForeignKey(DailyTask, on_delete=models.CASCADE, related_name='files',
                                   verbose_name='المهمة اليومية')
    file = models.FileField(upload_to='uploads/', verbose_name='الملف')
    title = models.CharField(max_length=200, verbose_name='عنوان الملف')
    description = models.TextField(blank=True, verbose_name='وصف الملف')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'ملف مرفوع'
        verbose_name_plural = 'الملفات المرفوعة'
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.title} - {self.daily_task.title}"


class MeetingMinutes(models.Model):
    daily_task = models.OneToOneField(DailyTask, on_delete=models.CASCADE, related_name='meeting_minutes',
                                      verbose_name='المهمة اليومية')
    attendees = models.TextField(verbose_name='الحضور')
    agenda = models.TextField(verbose_name='جدول الأعمال')
    discussions = models.TextField(verbose_name='المناقشات')
    decisions = models.TextField(verbose_name='القرارات')
    action_items = models.TextField(verbose_name='بنود العمل')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'محضر اجتماع'
        verbose_name_plural = 'محاضر الاجتماعات'

    def __str__(self):
        return f"محضر {self.daily_task.title}"


class MonthlyPlan(models.Model):
    consultant = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'user_type': 'consultant'},
                                   verbose_name='المستشار')
    month = models.DateField(verbose_name='الشهر')
    goals = models.TextField(verbose_name='أهداف الشهر')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'خطة شهرية'
        verbose_name_plural = 'الخطط الشهرية'
        unique_together = ['consultant', 'month']

    def __str__(self):
        return f"خطة {self.consultant.get_full_name()} - {self.month.strftime('%B %Y')}"

    def get_completion_percentage(self):
        from datetime import timedelta
        month_end = (self.month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)

        daily_tasks = DailyTask.objects.filter(
            weekly_plan__consultant=self.consultant,
            date__gte=self.month,
            date__lte=month_end
        )

        if not daily_tasks.exists():
            return 0

        completed = daily_tasks.filter(is_completed=True).count()
        total = daily_tasks.count()

        return (completed / total * 100) if total > 0 else 0


class AssistanceRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'قيد الانتظار'),
        ('assigned', 'تم التعيين'),
        ('in_progress', 'جاري العمل'),
        ('completed', 'مكتمل'),
        ('cancelled', 'ملغي')
    ]

    PRIORITY_CHOICES = [
        ('low', 'منخفض'),
        ('medium', 'متوسط'),
        ('high', 'عالي'),
        ('urgent', 'عاجل')
    ]

    requesting_consultant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='requested_assistance',
                                              verbose_name='المستشار الطالب')
    assigned_consultant = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='assigned_assistance', verbose_name='المستشار المساعد')
    deliverable = models.ForeignKey(Deliverable, on_delete=models.CASCADE, null=True, blank=True,
                                    verbose_name='المخرج المرتبط')
    title = models.CharField(max_length=200, verbose_name='عنوان المساعدة')
    description = models.TextField(verbose_name='وصف المساعدة المطلوبة')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', verbose_name='الأولوية')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة')
    due_date = models.DateField(verbose_name='تاريخ الاستحقاق')
    created_at = models.DateTimeField(auto_now_add=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    manager_notes = models.TextField(blank=True, verbose_name='ملاحظات المدير')

    class Meta:
        verbose_name = 'طلب مساعدة'
        verbose_name_plural = 'طلبات المساعدة'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.requesting_consultant.get_full_name()}"


class TaskApproval(models.Model):
    STATUS_CHOICES = [
        ('pending', 'قيد المراجعة'),
        ('approved', 'معتمد'),
        ('rejected', 'مرفوض'),
        ('needs_revision', 'يحتاج تعديل')
    ]

    daily_task = models.OneToOneField(DailyTask, on_delete=models.CASCADE, related_name='approval',
                                      verbose_name='المهمة اليومية')
    submitted_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='submitted_approvals',
                                     verbose_name='مُقدم من')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='reviewed_approvals', verbose_name='مُراجع من')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة')
    submission_notes = models.TextField(blank=True, verbose_name='ملاحظات التسليم')
    review_notes = models.TextField(blank=True, verbose_name='ملاحظات المراجعة')
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'اعتماد مهمة'
        verbose_name_plural = 'اعتمادات المهام'
        ordering = ['-submitted_at']

    def __str__(self):
        return f"اعتماد {self.daily_task.title} - {self.status}"


# إضافة نموذج لتتبع تاريخ حالات المخرج
class DeliverableStatusHistory(models.Model):
    deliverable = models.ForeignKey(Deliverable, on_delete=models.CASCADE,
                                    related_name='status_history', verbose_name='المخرج')
    status = models.CharField(max_length=20, choices=Deliverable.APPROVAL_STATUS_CHOICES,
                              verbose_name='الحالة')
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                   verbose_name='تم التغيير بواسطة')
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ التغيير')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')

    class Meta:
        verbose_name = 'تاريخ حالة المخرج'
        verbose_name_plural = 'تاريخ حالات المخرجات'
        ordering = ['-changed_at']

    def __str__(self):
        return f"{self.deliverable.title} - {self.get_status_display()} - {self.changed_at}"


# إضافة نموذج لملفات المخرجات مع حالات الاعتماد
class DeliverableFile(models.Model):
    FILE_STATUS_CHOICES = [
        ('pending', 'بانتظار المراجعة'),
        ('approved', 'معتمد'),
        ('rejected', 'مرفوض'),
        ('revision_requested', 'يحتاج تعديل')
    ]

    deliverable = models.ForeignKey(Deliverable, on_delete=models.CASCADE,
                                    related_name='deliverable_files', verbose_name='المخرج')
    file = models.FileField(upload_to='deliverables/', verbose_name='الملف')
    title = models.CharField(max_length=200, verbose_name='عنوان الملف')
    description = models.TextField(blank=True, verbose_name='وصف الملف')
    version = models.IntegerField(default=1, verbose_name='الإصدار')
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE,
                                    related_name='uploaded_deliverable_files', verbose_name='رفع بواسطة')
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الرفع')

    # حقول الاعتماد
    file_status = models.CharField(max_length=20, choices=FILE_STATUS_CHOICES,
                                   default='pending', verbose_name='حالة الملف')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='reviewed_deliverable_files', verbose_name='تمت المراجعة بواسطة')
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ المراجعة')
    review_notes = models.TextField(blank=True, verbose_name='ملاحظات المراجعة')

    class Meta:
        verbose_name = 'ملف مخرج'
        verbose_name_plural = 'ملفات المخرجات'
        ordering = ['-version', '-uploaded_at']

    def __str__(self):
        return f"{self.title} - v{self.version} - {self.deliverable.title}"

    def get_file_icon(self):
        """تحديد أيقونة الملف حسب النوع"""
        if self.file:
            ext = self.file.name.split('.')[-1].lower()
            icon_mapping = {
                'pdf': 'pdf',
                'doc': 'word', 'docx': 'word',
                'xls': 'excel', 'xlsx': 'excel',
                'ppt': 'powerpoint', 'pptx': 'powerpoint',
                'jpg': 'image', 'jpeg': 'image', 'png': 'image',
                'zip': 'archive', 'rar': 'archive'
            }
            return icon_mapping.get(ext, 'file')
        return 'file'


# إضافة Signal لتحديث التقدم عند تغيير المخرجات
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender=Deliverable)
def update_progress_on_deliverable_change(sender, instance, **kwargs):
    """تحديث نسب التقدم عند تغيير مخرج - يحدث فقط عند اعتماد المخرج"""
    if instance.activity and instance.activity.sub_axis:
        # تحديث تقدم النشاط
        instance.activity.calculate_progress()

        # تحديث تقدم المحور الفرعي
        sub_axis = instance.activity.sub_axis
        sub_axis.calculate_and_save_progress()

        # تحديث تقدم المحور الرئيسي
        main_axis = sub_axis.main_axis
        main_axis.calculate_and_save_progress()

        # تحديث تقدم المشروع
        project = main_axis.project
        project.calculate_and_save_progress()

