# consulting_app/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import *


class DailyTaskForm(forms.ModelForm):
    class Meta:
        model = DailyTask
        fields = ['deliverable', 'task_type', 'title', 'description', 'date']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان المهمة'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف المهمة'}),
            'task_type': forms.Select(attrs={'class': 'form-control'}),
            'deliverable': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'deliverable': 'المخرج المرتبط',
            'task_type': 'نوع المهمة',
            'title': 'عنوان المهمة',
            'description': 'الوصف',
            'date': 'التاريخ',
        }


class UploadedFileForm(forms.ModelForm):
    class Meta:
        model = UploadedFile
        fields = ['file', 'title', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان الملف'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف الملف'}),
            'file': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'file': 'الملف',
            'title': 'عنوان الملف',
            'description': 'وصف الملف',
        }


class MeetingMinutesForm(forms.ModelForm):
    class Meta:
        model = MeetingMinutes
        fields = ['attendees', 'agenda', 'discussions', 'decisions', 'action_items']
        widgets = {
            'attendees': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'أسماء الحضور'}),
            'agenda': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'جدول الأعمال'}),
            'discussions': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'المناقشات'}),
            'decisions': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'القرارات المتخذة'}),
            'action_items': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'بنود العمل والمتابعة'}),
        }
        labels = {
            'attendees': 'الحضور',
            'agenda': 'جدول الأعمال',
            'discussions': 'المناقشات',
            'decisions': 'القرارات',
            'action_items': 'بنود العمل',
        }


class EmergencyTaskForm(forms.ModelForm):
    class Meta:
        model = EmergencyTask
        fields = ['title', 'description', 'consultant', 'priority', 'due_date']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان المهمة'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'وصف المهمة'}),
            'consultant': forms.Select(attrs={'class': 'form-control'}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }
        labels = {
            'title': 'عنوان المهمة',
            'description': 'وصف المهمة',
            'consultant': 'المستشار',
            'priority': 'الأولوية',
            'due_date': 'تاريخ الاستحقاق',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['consultant'].queryset = User.objects.filter(user_type='consultant')


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ['recipient', 'subject', 'content']
        widgets = {
            'recipient': forms.Select(attrs={'class': 'form-control'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'موضوع الملاحظة'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'محتوى الملاحظة'}),
        }
        labels = {
            'recipient': 'المرسل إليه',
            'subject': 'الموضوع',
            'content': 'المحتوى',
        }


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['title', 'organization', 'consultant', 'start_date', 'end_date', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان المشروع'}),
            'organization': forms.Select(attrs={'class': 'form-control'}),
            'consultant': forms.Select(attrs={'class': 'form-control'}),
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'end_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'وصف المشروع'}),
        }
        labels = {
            'title': 'عنوان المشروع',
            'organization': 'الجهة',
            'consultant': 'المستشار',
            'start_date': 'تاريخ البدء',
            'end_date': 'تاريخ الانتهاء',
            'description': 'وصف المشروع',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['consultant'].queryset = User.objects.filter(user_type='consultant')


class MainAxisForm(forms.ModelForm):
    class Meta:
        model = MainAxis
        fields = ['title', 'description', 'weight', 'order']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان المحور الرئيسي'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف المحور'}),
            'weight': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100', 'step': '0.01'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
        }
        labels = {
            'title': 'عنوان المحور',
            'description': 'وصف المحور',
            'weight': 'الوزن (%)',
            'order': 'الترتيب',
        }


class SubAxisForm(forms.ModelForm):
    class Meta:
        model = SubAxis
        fields = ['title', 'description', 'weight', 'order']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان المحور الفرعي'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف المحور'}),
            'weight': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100', 'step': '0.01'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
        }
        labels = {
            'title': 'عنوان المحور',
            'description': 'وصف المحور',
            'weight': 'الوزن (%)',
            'order': 'الترتيب',
        }


class ActivityForm(forms.ModelForm):
    class Meta:
        model = Activity
        fields = ['title', 'description', 'start_date', 'end_date', 'order']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان النشاط'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف النشاط'}),
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'end_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
        }
        labels = {
            'title': 'عنوان النشاط',
            'description': 'وصف النشاط',
            'start_date': 'تاريخ البدء',
            'end_date': 'تاريخ الانتهاء',
            'order': 'الترتيب',
        }


class DeliverableForm(forms.ModelForm):
    class Meta:
        model = Deliverable
        fields = ['title', 'description', 'weight', 'main_responsible', 'executing_consultant', 'start_date',
                  'end_date']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان المخرج'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف المخرج'}),
            'weight': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100', 'step': '0.01'}),
            'main_responsible': forms.Select(attrs={'class': 'form-control'}),
            'executing_consultant': forms.Select(attrs={'class': 'form-control'}),
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'end_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }
        labels = {
            'title': 'عنوان المخرج',
            'description': 'وصف المخرج',
            'weight': 'الوزن (%)',
            'main_responsible': 'المسؤول الرئيسي',
            'executing_consultant': 'المستشار المنفذ',
            'start_date': 'تاريخ البدء',
            'end_date': 'تاريخ الانتهاء',
        }


class OrganizationForm(forms.ModelForm):
    class Meta:
        model = Organization
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم الجهة'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'وصف الجهة'}),
        }
        labels = {
            'name': 'اسم الجهة',
            'description': 'وصف الجهة',
        }


class CustomUserForm(UserCreationForm):
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'user_type', 'phone']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم المستخدم'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'البريد الإلكتروني'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'الاسم الأول'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم العائلة'}),
            'user_type': forms.Select(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'رقم الهاتف'}),
        }
        labels = {
            'username': 'اسم المستخدم',
            'email': 'البريد الإلكتروني',
            'first_name': 'الاسم الأول',
            'last_name': 'اسم العائلة',
            'user_type': 'نوع المستخدم',
            'phone': 'رقم الهاتف',
        }


class ColorRangeForm(forms.ModelForm):
    class Meta:
        model = ColorRange
        fields = ['name', 'min_value', 'max_value', 'color']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم المدى'}),
            'min_value': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100'}),
            'max_value': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100'}),
            'color': forms.TextInput(attrs={'class': 'form-control', 'type': 'color'}),
        }
        labels = {
            'name': 'اسم المدى',
            'min_value': 'القيمة الدنيا (%)',
            'max_value': 'القيمة العليا (%)',
            'color': 'اللون',
        }

# إضافة Forms للمخرجات

from django import forms

class DeliverableApprovalForm(forms.Form):
    action = forms.ChoiceField(
        choices=[
            ('approve', 'اعتماد'),
            ('revision', 'طلب تعديل'),
            ('reject', 'رفض')
        ],
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label='الإجراء'
    )
    notes = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'ملاحظات عامة (اختياري)'
        }),
        required=False,
        label='ملاحظات'
    )
    revision_notes = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'اكتب ملاحظات التعديل المطلوبة...'
        }),
        required=False,
        label='ملاحظات التعديل'
    )
    rejection_reason = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'اكتب سبب الرفض...'
        }),
        required=False,
        label='سبب الرفض'
    )


class DeliverableFileForm(forms.ModelForm):
    class Meta:
        model = DeliverableFile
        fields = ['file', 'title', 'description']
        widgets = {
            'file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان الملف'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'وصف الملف (اختياري)'})
        }
        labels = {
            'file': 'الملف',
            'title': 'عنوان الملف',
            'description': 'الوصف'
        }