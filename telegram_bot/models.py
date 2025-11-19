# consulting_app/models.py - إضافة هذا النموذج
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

# الحصول على نموذج المستخدم بطريقة صحيحة
User = get_user_model()
class TelegramLog(models.Model):
    """سجل أنشطة التيليجرام"""

    chat_id = models.CharField(max_length=50)
    username = models.CharField(max_length=100, blank=True, null=True)
    command = models.CharField(max_length=50)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=[
        ('success', 'نجح'),
        ('failed', 'فشل'),
        ('error', 'خطأ')
    ])
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'سجل تيليجرام'
        verbose_name_plural = 'سجلات تيليجرام'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.chat_id} - {self.command} - {self.created_at}"


class TelegramNotification(models.Model):
    """الإشعارات المرسلة عبر تيليجرام"""

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    chat_id = models.CharField(max_length=50)
    notification_type = models.CharField(max_length=50, choices=[
        ('deliverable_approval', 'طلب اعتماد مخرج'),
        ('status_update', 'تحديث حالة'),
        ('task_assigned', 'مهمة مسندة'),
        ('reminder', 'تذكير'),
        ('system', 'نظام')
    ])
    message = models.TextField()
    sent = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'إشعار تيليجرام'
        verbose_name_plural = 'إشعارات تيليجرام'
        ordering = ['-created_at']
