# consulting_app/management/commands/setup_initial_data.py
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from consulting_app.models import *

User = get_user_model()


class Command(BaseCommand):
    help = 'إعداد البيانات الأولية للنظام'

    def handle(self, *args, **options):
        self.stdout.write('إعداد البيانات الأولية...')

        # إنشاء مدى الألوان
        self.setup_color_ranges()

        # إنشاء الجهات
        self.setup_organizations()

        # إنشاء المستخدمين
        self.setup_users()

        self.stdout.write(self.style.SUCCESS('تم إعداد البيانات الأولية بنجاح'))

    def setup_color_ranges(self):
        self.stdout.write('إعداد مدى الألوان...')

        color_ranges = [
            {'name': 'أحمر', 'min_value': 0, 'max_value': 59, 'color': '#dc3545'},
            {'name': 'أصفر', 'min_value': 60, 'max_value': 79, 'color': '#ffc107'},
            {'name': 'أخضر', 'min_value': 80, 'max_value': 100, 'color': '#28a745'},
        ]

        for range_data in color_ranges:
            ColorRange.objects.get_or_create(
                name=range_data['name'],
                defaults=range_data
            )

    def setup_organizations(self):
        self.stdout.write('إعداد الجهات...')

        organizations = [
            'مكتب سمو ولي العهد',
            'مجلس محمد بن حمد الشرقي',
            'مؤسسة الفجيرة لتنمية المناطق',
            'أكاديمية الفجيرة للفنون الجميلة',
            'نادي الفجيرة للفنون القتالية',
            'هيئة الفجيرة للبيئة',
            'أوركسترا الفجيرة',
            'مدرسة الخط والزخرفة',
            'هيئة الفجيرة للثقافة والإعلام',
            'مركز الفجيرة للمغامرات',
            'جامعة الفجيرة',
            'مبادرة البدر',
            'شؤون المقابر',
            'الدائرة المالية',
            'دائرة الموارد البشرية',
        ]

        for org_name in organizations:
            Organization.objects.get_or_create(
                name=org_name,
                defaults={'description': f'وصف {org_name}'}
            )

    def setup_users(self):
        self.stdout.write('إعداد المستخدمين...')

        # مدير النظام
        if not User.objects.filter(username='admin').exists():
            admin_user = User.objects.create_user(
                username='admin',
                email='admin@consulting.com',
                password='admin123',
                first_name='مدير',
                last_name='النظام',
                user_type='admin',
                is_staff=True,
                is_superuser=True
            )
            self.stdout.write(f'تم إنشاء مدير النظام: {admin_user.username}')

        # مدير الاستشارات
        if not User.objects.filter(username='manager').exists():
            manager_user = User.objects.create_user(
                username='manager',
                email='manager@consulting.com',
                password='manager123',
                first_name='مدير',
                last_name='الاستشارات',
                user_type='manager'
            )
            self.stdout.write(f'تم إنشاء مدير الاستشارات: {manager_user.username}')

        # المستشارين
        consultants = [
            {'username': 'samar_mohamed', 'first_name': 'سمر', 'last_name': 'محمد'},
            {'username': 'mahmoud_elsayed', 'first_name': 'محمود', 'last_name': 'السيد'},
            {'username': 'abdulkarim_saleh', 'first_name': 'عبد الكريم', 'last_name': 'صالح'},
            {'username': 'fadi_fawzi', 'first_name': 'فادي', 'last_name': 'فوزي'},
            {'username': 'moataz_fathy', 'first_name': 'معتز', 'last_name': 'فتحي'},
            {'username': 'mohamed_ezzat', 'first_name': 'محمد', 'last_name': 'عزت'},
            {'username': 'ibrahim_naeem', 'first_name': 'ابراهيم', 'last_name': 'نعيم'},
            {'username': 'mowaffaq_rawashda', 'first_name': 'موفق', 'last_name': 'الرواشده'},
            {'username': 'manaf_fawaz', 'first_name': 'مناف', 'last_name': 'فواز'},
            {'username': 'nabhan_murad', 'first_name': 'نبهان', 'last_name': 'مراد'},
            {'username': 'murad_mohamed', 'first_name': 'مراد', 'last_name': 'محمد'},
            {'username': 'moatasem_mohamed', 'first_name': 'معتصم', 'last_name': 'محمد'},
            {'username': 'hussam_mohamed', 'first_name': 'حسام', 'last_name': 'محمد'},
            {'username': 'israa_monem', 'first_name': 'اسراء', 'last_name': 'منعم'},
            {'username': 'moayed_ibrahim', 'first_name': 'مؤيد', 'last_name': 'إبراهيم'},
            {'username': 'menna_allah', 'first_name': 'منة الله', 'last_name': ''},
        ]

        for consultant_data in consultants:
            if not User.objects.filter(username=consultant_data['username']).exists():
                consultant = User.objects.create_user(
                    username=consultant_data['username'],
                    email=f"{consultant_data['username']}@consulting.com",
                    password='consultant123',
                    first_name=consultant_data['first_name'],
                    last_name=consultant_data['last_name'],
                    user_type='consultant'
                )
                self.stdout.write(f'تم إنشاء المستشار: {consultant.get_full_name()}')


# requirements.txt

# إرشادات التشغيل
"""
إرشادات تشغيل نظام إدارة الاستشارات:

1. إنشاء المشروع:
django-admin startproject consulting_management
cd consulting_management
python manage.py startapp consulting_app

2. نسخ الملفات:
- انسخ محتوى ملف settings.py إلى consulting_management/settings.py
- انسخ محتوى ملف models.py إلى consulting_app/models.py
- انسخ محتوى ملف admin.py إلى consulting_app/admin.py
- انسخ محتوى ملف views.py إلى consulting_app/views.py
- انسخ محتوى ملف forms.py إلى consulting_app/forms.py
- انسخ محتوى ملف urls.py الرئيسي إلى consulting_management/urls.py
- أنشئ ملف consulting_app/urls.py وانسخ محتوى urls.py الفرعي إليه

3. إنشاء المجلدات:
mkdir templates
mkdir static
mkdir media
mkdir consulting_app/management
mkdir consulting_app/management/commands

4. نسخ القوالب:
- انسخ محتوى base.html إلى templates/base.html
- انسخ محتوى القوالب الأخرى إلى مجلد templates/

5. إنشاء ملف البيانات الأولية:
- انسخ محتوى setup_initial_data.py إلى consulting_app/management/commands/setup_initial_data.py
- أنشئ ملف __init__.py فارغ في consulting_app/management/
- أنشئ ملف __init__.py فارغ في consulting_app/management/commands/

6. تشغيل النظام:
pip install -r requirements.txt
python manage.py makemigrations
python manage.py migrate
python manage.py setup_initial_data
python manage.py runserver

7. بيانات الدخول الافتراضية:
- مدير النظام: admin / admin123
- مدير الاستشارات: manager / manager123
- أي مستشار: [اسم المستخدم] / consultant123

8. الخصائص المطلوبة:
✅ نظام المصادقة بثلاث مستويات صلاحيات
✅ إدارة المشاريع والمحاور والأنشطة والمخرجات
✅ التقويم الأسبوعي للمستشارين
✅ مؤشرات الأداء الدائرية مع الألوان
✅ المهام الطارئة والملاحظات
✅ رفع الملفات ومحاضر الاجتماعات
✅ نظام الوزن والنسب المئوية
✅ التصميم باللغة العربية وخط تجوال
✅ الألوان المؤسسية المطلوبة
✅ لوحات التحكم المختلفة لكل نوع مستخدم

ملاحظات إضافية:
- يمكنك تخصيص التصميم أكثر في ملف base.html
- إضافة المزيد من القوالب حسب الحاجة
- تطوير ميزات إضافية مثل الجانت تشارت التفاعلي
- إضافة التقارير المفصلة والإحصائيات
"""