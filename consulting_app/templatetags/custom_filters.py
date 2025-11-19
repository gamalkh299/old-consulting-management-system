# consulting_app/templatetags/custom_filters.py

from django import template
from django.db.models import Count, Sum

register = template.Library()

@register.filter
def get_total_deliverables(activities):
    """حساب إجمالي المخرجات من قائمة الأنشطة"""
    total = 0
    for activity in activities:
        total += activity.deliverables.count()
    return total

@register.filter
def add_days(date, days):
    """إضافة أيام للتاريخ"""
    from datetime import timedelta
    return date + timedelta(days=int(days))

@register.filter
def get_completion_color(percentage):
    """الحصول على لون حسب النسبة المئوية"""
    if percentage >= 80:
        return '#28a745'
    elif percentage >= 60:
        return '#17a2b8'
    elif percentage >= 40:
        return '#ffc107'
    elif percentage >= 20:
        return '#fd7e14'
    else:
        return '#dc3545'

@register.filter
def multiply(value, arg):
    """ضرب القيمة"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def subtract(value, arg):
    """طرح القيمة"""
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def days_between(end_date, start_date):
    """حساب عدد الأيام بين تاريخين"""
    try:
        delta = end_date - start_date
        return delta.days
    except:
        return 0

@register.filter
def filter_by_type(tasks, task_type):
    """تصفية المهام حسب النوع"""
    return [task for task in tasks if task.task_type == task_type]

@register.filter
def filter_completed(tasks):
    """تصفية المهام المكتملة"""
    return [task for task in tasks if task.is_completed]

@register.filter
def filter_incomplete(tasks):
    """تصفية المهام غير المكتملة"""
    return [task for task in tasks if not task.is_completed]

@register.filter
def sum_hours(tasks, field_name):
    """حساب مجموع الساعات"""
    total = 0
    for task in tasks:
        value = getattr(task, field_name, 0)
        if value:
            total += float(value)
    return total


# consulting_app/templatetags/custom_filters.py
# قم بإنشاء مجلد templatetags داخل مجلد التطبيق إذا لم يكن موجوداً
# وأضف ملف __init__.py فارغ

from django import template

register = template.Library()


@register.filter
def abs_value(value):
    """إرجاع القيمة المطلقة للرقم"""
    try:
        return abs(value)
    except (ValueError, TypeError):
        return value


@register.filter
def mul(value, arg):
    """ضرب القيمة في رقم آخر"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0


@register.filter
def get_file_icon(filename):
    """تحديد أيقونة الملف حسب الامتداد"""
    if not filename:
        return 'file'

    ext = filename.split('.')[-1].lower() if '.' in filename else ''

    icon_mapping = {
        'pdf': 'pdf',
        'doc': 'word', 'docx': 'word',
        'xls': 'excel', 'xlsx': 'excel',
        'ppt': 'powerpoint', 'pptx': 'powerpoint',
        'jpg': 'image', 'jpeg': 'image', 'png': 'image', 'gif': 'image',
        'zip': 'archive', 'rar': 'archive', '7z': 'archive',
        'mp4': 'video', 'avi': 'video',
        'mp3': 'audio', 'wav': 'audio',
        'txt': 'alt',
        'csv': 'csv'
    }

    return icon_mapping.get(ext, 'file')


@register.filter
def percentage_color(value):
    """تحديد اللون حسب النسبة المئوية"""
    try:
        percentage = float(value)
        if percentage >= 80:
            return 'success'
        elif percentage >= 50:
            return 'warning'
        else:
            return 'danger'
    except (ValueError, TypeError):
        return 'secondary'


@register.filter
def days_since(date):
    """حساب عدد الأيام منذ التاريخ المحدد"""
    from django.utils import timezone
    from datetime import datetime

    if not date:
        return 0

    if isinstance(date, datetime):
        date = date.date()

    today = timezone.now().date()
    delta = today - date
    return delta.days


@register.filter
def priority_class(priority_level):
    """تحديد كلاس CSS حسب مستوى الأولوية"""
    if priority_level == 'urgent':
        return 'table-danger'
    elif priority_level == 'high':
        return 'table-warning'
    else:
        return ''


from django import template

register = template.Library()

@register.filter
def rjust(value, arg):
    """Right-justifies the value in a field of a given width."""
    return str(value).rjust(int(arg))

@register.filter
def divisibleby(value, arg):
    """Returns True if the value is divisible by the argument."""
    return int(value) % int(arg) == 0


# consulting_app/templatetags/custom_filters.py

from django import template

register = template.Library()


@register.filter
def abs_value(value):
    """
    إرجاع القيمة المطلقة للرقم
    """
    try:
        return abs(value)
    except (ValueError, TypeError):
        return value


@register.filter
def multiply(value, arg):
    """
    ضرب قيمة في رقم آخر
    """
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return value


@register.filter
def divide(value, arg):
    """
    قسمة قيمة على رقم آخر
    """
    try:
        return float(value) / float(arg)
    except (ValueError, TypeError, ZeroDivisionError):
        return 0


@register.filter
def percentage(value, total):
    """
    حساب النسبة المئوية
    """
    try:
        if total == 0:
            return 0
        return (float(value) / float(total)) * 100
    except (ValueError, TypeError, ZeroDivisionError):
        return 0


@register.filter
def get_item(dictionary, key):
    """
    الحصول على قيمة من قاموس باستخدام مفتاح
    """
    try:
        return dictionary.get(key)
    except:
        return None


@register.filter
def subtract(value, arg):
    """
    طرح رقم من آخر
    """
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return value


@register.filter
def add_days(value, days):
    """
    إضافة أيام إلى تاريخ
    """
    from datetime import timedelta
    try:
        return value + timedelta(days=int(days))
    except (ValueError, TypeError, AttributeError):
        return value


@register.filter
def days_until(value):
    """
    حساب عدد الأيام حتى تاريخ معين
    """
    from django.utils import timezone
    try:
        if not value:
            return 0
        today = timezone.now().date()
        delta = value - today
        return delta.days
    except (ValueError, TypeError, AttributeError):
        return 0


@register.filter
def is_overdue(value):
    """
    التحقق من تجاوز التاريخ
    """
    from django.utils import timezone
    try:
        if not value:
            return False
        today = timezone.now().date()
        return value < today
    except (ValueError, TypeError, AttributeError):
        return False


@register.filter
def get_range(value):
    """
    إنشاء مدى من الأرقام
    """
    try:
        return range(int(value))
    except (ValueError, TypeError):
        return range(0)


@register.filter
def truncate_middle(value, length=30):
    """
    اقتطاع النص من المنتصف
    """
    try:
        value = str(value)
        if len(value) <= length:
            return value

        half = length // 2
        return value[:half - 1] + '...' + value[-(half - 1):]
    except:
        return value


@register.filter
def format_file_size(value):
    """
    تنسيق حجم الملف
    """
    try:
        value = float(value)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if value < 1024.0:
                return f"{value:.1f} {unit}"
            value /= 1024.0
        return f"{value:.1f} TB"
    except (ValueError, TypeError):
        return "0 B"


@register.filter
def get_color_by_percentage(value):
    """
    الحصول على لون بناءً على النسبة المئوية
    """
    try:
        value = float(value)
        if value >= 80:
            return '#28a745'  # أخضر
        elif value >= 60:
            return '#ffc107'  # أصفر
        elif value >= 40:
            return '#fd7e14'  # برتقالي
        else:
            return '#dc3545'  # أحمر
    except (ValueError, TypeError):
        return '#6c757d'  # رمادي


@register.filter
def get_bootstrap_class_by_percentage(value):
    """
    الحصول على كلاس Bootstrap بناءً على النسبة المئوية
    """
    try:
        value = float(value)
        if value >= 80:
            return 'success'
        elif value >= 60:
            return 'warning'
        elif value >= 40:
            return 'info'
        else:
            return 'danger'
    except (ValueError, TypeError):
        return 'secondary'


@register.filter
def get_priority_icon(priority):
    """
    الحصول على أيقونة الأولوية
    """
    icons = {
        'low': 'fas fa-arrow-down text-success',
        'medium': 'fas fa-minus text-warning',
        'high': 'fas fa-arrow-up text-danger',
        'urgent': 'fas fa-exclamation-triangle text-danger'
    }
    return icons.get(priority, 'fas fa-circle text-secondary')


@register.filter
def get_status_badge(status):
    """
    الحصول على شارة الحالة
    """
    badges = {
        'draft': 'badge bg-secondary',
        'pending': 'badge bg-warning',
        'in_progress': 'badge bg-info',
        'completed': 'badge bg-success',
        'approved': 'badge bg-success',
        'rejected': 'badge bg-danger',
        'cancelled': 'badge bg-dark',
        'revision_requested': 'badge bg-warning',
        'under_revision': 'badge bg-info'
    }
    return badges.get(status, 'badge bg-secondary')


@register.filter
def arabic_weekday(date):
    """
    الحصول على اسم اليوم بالعربية
    """
    try:
        weekdays = [
            'الاثنين', 'الثلاثاء', 'الأربعاء',
            'الخميس', 'الجمعة', 'السبت', 'الأحد'
        ]
        return weekdays[date.weekday()]
    except (AttributeError, IndexError):
        return ''


@register.filter
def arabic_month(date):
    """
    الحصول على اسم الشهر بالعربية
    """
    try:
        months = [
            'يناير', 'فبراير', 'مارس', 'أبريل',
            'مايو', 'يونيو', 'يوليو', 'أغسطس',
            'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'
        ]
        return months[date.month - 1]
    except (AttributeError, IndexError):
        return ''


@register.filter
def time_since_arabic(value):
    """
    عرض الوقت المنقضي بالعربية
    """
    from django.utils import timezone
    from datetime import timedelta

    try:
        if not value:
            return ''

        now = timezone.now()
        if timezone.is_naive(value):
            value = timezone.make_aware(value)

        diff = now - value

        if diff.days > 365:
            years = diff.days // 365
            return f'منذ {years} سنة' if years == 1 else f'منذ {years} سنوات'
        elif diff.days > 30:
            months = diff.days // 30
            return f'منذ شهر' if months == 1 else f'منذ {months} شهور'
        elif diff.days > 0:
            return f'منذ يوم' if diff.days == 1 else f'منذ {diff.days} أيام'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'منذ ساعة' if hours == 1 else f'منذ {hours} ساعات'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'منذ دقيقة' if minutes == 1 else f'منذ {minutes} دقائق'
        else:
            return 'الآن'
    except:
        return ''


@register.filter
def default_if_none(value, default):
    """
    إرجاع قيمة افتراضية إذا كانت القيمة None
    """
    return value if value is not None else default


@register.filter
def to_list(value):
    """
    تحويل القيمة إلى قائمة
    """
    try:
        if isinstance(value, list):
            return value
        elif isinstance(value, (tuple, set)):
            return list(value)
        elif isinstance(value, dict):
            return list(value.values())
        elif hasattr(value, '__iter__') and not isinstance(value, str):
            return list(value)
        else:
            return [value]
    except:
        return []


@register.filter
def join_arabic(value, separator=', '):
    """
    دمج عناصر القائمة بفاصل عربي
    """
    try:
        if isinstance(value, str):
            return value
        return separator.join(str(item) for item in value)
    except:
        return ''

