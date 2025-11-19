from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Q, Avg
from .forms import *


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'اسم المستخدم أو كلمة المرور غير صحيحة')
    return render(request, 'login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard(request):
    user = request.user

    if user.user_type == 'admin':
        return render(request, 'admin_dashboard.html', {
            'total_projects': Project.objects.count(),
            'total_consultants': User.objects.filter(user_type='consultant').count(),
            'total_organizations': Organization.objects.count(),
            'recent_activities': DailyTask.objects.select_related('weekly_plan__consultant').order_by('-created_at')[
                                 :10]
        })

    elif user.user_type == 'manager':
        projects = Project.objects.select_related('organization', 'consultant').all()
        consultants = User.objects.filter(user_type='consultant')

        # إحصائيات المشاريع
        project_stats = []
        for project in projects:
            completion = project.get_completion_percentage()
            project_stats.append({
                'project': project,
                'completion': completion,
                'color': get_indicator_color(completion)
            })

        # إحصائيات المستشارين
        consultant_stats = []
        for consultant in consultants:
            consultant_projects = Project.objects.filter(consultant=consultant)
            avg_completion = sum(p.get_completion_percentage() for p in consultant_projects) / len(
                consultant_projects) if consultant_projects else 0
            consultant_stats.append({
                'consultant': consultant,
                'projects_count': consultant_projects.count(),
                'avg_completion': avg_completion,
                'color': get_indicator_color(avg_completion)
            })

        return render(request, 'manager_dashboard.html', {
            'project_stats': project_stats,
            'consultant_stats': consultant_stats,
            'emergency_tasks': EmergencyTask.objects.filter(status='pending').order_by('-created_at')[:5],
            'unread_notes': Note.objects.filter(recipient=user, is_read=False).count(),
            'recent_uploads': UploadedFile.objects.select_related('daily_task__weekly_plan__consultant').order_by(
                '-uploaded_at')[:10]
        })

    elif user.user_type == 'consultant':
        return consultant_dashboard(request)


@login_required
def consultant_dashboard(request):
    user = request.user

    if user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    # الحصول على جميع المشاريع المرتبطة بالمستشار
    # المشاريع التي المستشار مسؤول عنها مباشرة
    primary_projects = Project.objects.filter(consultant=user)

    # المشاريع التي المستشار منفذ أو مسؤول رئيسي فيها عبر المخرجات
    participating_projects = Project.objects.filter(
        Q(main_axes__sub_axes__activities__deliverables__executing_consultant=user) |
        Q(main_axes__sub_axes__activities__deliverables__main_responsible=user) |
        Q(main_axes__sub_axes__activities__deliverables__assistants__assistant=user)
    ).exclude(consultant=user).distinct()

    # دمج جميع المشاريع بطريقة صحيحة
    all_project_ids = set()
    all_project_ids.update(primary_projects.values_list('id', flat=True))
    all_project_ids.update(participating_projects.values_list('id', flat=True))

    all_projects = Project.objects.filter(id__in=all_project_ids).select_related('organization', 'consultant')

    # إحصائيات المشاريع
    projects_stats = []
    total_project_completion = 0
    total_deliverables_all = 0
    completed_deliverables_all = 0
    in_progress_deliverables_all = 0
    pending_deliverables_all = 0

    for project in all_projects:
        # حساب نسبة الإنجاز الكلية للمشروع
        project_completion = project.get_completion_percentage()
        total_project_completion += project_completion

        # المخرجات الخاصة بالمستشار في هذا المشروع
        my_deliverables = Deliverable.objects.filter(
            activity__sub_axis__main_axis__project=project
        ).filter(
            Q(executing_consultant=user) |
            Q(main_responsible=user) |
            Q(assistants__assistant=user)
        ).distinct()

        # إحصائيات المخرجات للمشروع
        total_deliverables = my_deliverables.count()
        completed_deliverables = my_deliverables.filter(completion_percentage=100).count()
        in_progress_deliverables = my_deliverables.filter(
            completion_percentage__gt=0,
            completion_percentage__lt=100
        ).count()
        pending_deliverables = my_deliverables.filter(completion_percentage=0).count()

        # تجميع الإحصائيات الكلية
        total_deliverables_all += total_deliverables
        completed_deliverables_all += completed_deliverables
        in_progress_deliverables_all += in_progress_deliverables
        pending_deliverables_all += pending_deliverables

        # المحاور الرئيسية للمشروع (أول 3 فقط للعرض السريع)
        main_axes_stats = []
        for axis in project.main_axes.all()[:3]:
            completion = axis.get_completion_percentage()
            main_axes_stats.append({
                'axis': axis,
                'completion': completion,
                'color': get_indicator_color(completion),
                'sub_axes_count': axis.sub_axes.count()
            })

        # تحديد دور المستشار في المشروع
        role = []
        is_primary = False

        if project.consultant == user:
            role.append('مستشار رئيسي')
            is_primary = True

        if my_deliverables.filter(executing_consultant=user).exists():
            role.append('منفذ')
        if my_deliverables.filter(main_responsible=user).exists():
            role.append('مسؤول رئيسي')
        if my_deliverables.filter(assistants__assistant=user).exists():
            role.append('مساند')

        # إذا لم يكن له دور محدد في المخرجات ولكنه المستشار الرئيسي
        if not role and is_primary:
            role = ['مستشار رئيسي']
        elif not role:
            role = ['مشارك']

        # حساب الأيام المتبقية
        today = timezone.now().date()
        days_remaining = (project.end_date - today).days if project.end_date > today else 0
        is_overdue = days_remaining < 0

        projects_stats.append({
            'project': project,
            'completion': project_completion,
            'color': get_indicator_color(project_completion),
            'main_axes': main_axes_stats,
            'total_deliverables': total_deliverables,
            'completed_deliverables': completed_deliverables,
            'in_progress_deliverables': in_progress_deliverables,
            'pending_deliverables': pending_deliverables,
            'days_remaining': days_remaining,
            'is_overdue': is_overdue,
            'role': ' / '.join(role),
            'is_primary': is_primary
        })

    # ترتيب المشاريع (المشاريع الرئيسية أولاً)
    projects_stats.sort(key=lambda x: (not x['is_primary'], -x['completion']))

    # حساب متوسط الإنجاز الكلي
    avg_project_completion = total_project_completion / len(all_projects) if all_projects else 0

    # إحصائيات عامة للمشاريع
    general_project_stats = {
        'total_projects': all_projects.count(),
        'primary_projects': primary_projects.count(),
        'participating_projects': participating_projects.count(),
        'avg_completion': avg_project_completion,
        'avg_color': get_indicator_color(avg_project_completion),
        'total_deliverables': total_deliverables_all,
        'completed_deliverables': completed_deliverables_all,
        'in_progress_deliverables': in_progress_deliverables_all,
        'pending_deliverables': pending_deliverables_all
    }

    # الأسبوع الحالي
    today = timezone.now().date()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    weekly_plan, created = WeeklyPlan.objects.get_or_create(
        consultant=user,
        week_start=week_start,
        defaults={'week_end': week_end}
    )

    # المهام اليومية للأسبوع
    daily_tasks = DailyTask.objects.filter(weekly_plan=weekly_plan).order_by('date')

    # تنظيم المهام حسب النوع
    tasks_by_type = {
        'meetings': daily_tasks.filter(task_type='meeting'),
        'deliverables': daily_tasks.filter(task_type='deliverable'),
        'creative': daily_tasks.filter(task_type='creative'),
        'regular': daily_tasks.filter(task_type='task')
    }

    # الخطة الشهرية
    current_month = today.replace(day=1)
    monthly_plan, created = MonthlyPlan.objects.get_or_create(
        consultant=user,
        month=current_month,
        defaults={'goals': 'أهداف الشهر'}
    )

    # المهام الجديدة المستلمة
    new_tasks = EmergencyTask.objects.filter(
        consultant=user,
        status='pending'
    ).order_by('-created_at')[:5]

    # طلبات المساعدة المرسلة
    assistance_requests_sent = AssistanceRequest.objects.filter(
        requesting_consultant=user
    ).order_by('-created_at')[:5]

    # طلبات المساعدة المستلمة
    assistance_requests_received = AssistanceRequest.objects.filter(
        assigned_consultant=user,
        status__in=['assigned', 'in_progress']
    ).order_by('-created_at')[:5]

    # المهام التي تحتاج اعتماد
    pending_approvals = TaskApproval.objects.filter(
        submitted_by=user,
        status='pending'
    ).order_by('-submitted_at')[:5]

    # حساب الإنجاز اليومي/الأسبوعي/الشهري
    performance_metrics = calculate_performance_metrics(user)

    # تنظيم المهام حسب الأيام للتقويم المصغر
    days_tasks = {}
    for i in range(7):
        day = week_start + timedelta(days=i)
        days_tasks[day] = daily_tasks.filter(date=day)

    context = {
        'projects_stats': projects_stats,
        'general_project_stats': general_project_stats,
        'weekly_plan': weekly_plan,
        'daily_tasks': daily_tasks,
        'days_tasks': days_tasks,
        'tasks_by_type': tasks_by_type,
        'monthly_plan': monthly_plan,
        'monthly_completion': monthly_plan.get_completion_percentage(),
        'new_tasks': new_tasks,
        'assistance_requests_sent': assistance_requests_sent,
        'assistance_requests_received': assistance_requests_received,
        'pending_approvals': pending_approvals,
        'performance_metrics': performance_metrics,
        'today': today,
        'week_start': week_start,
        'week_end': week_end,
        'unread_notes': Note.objects.filter(recipient=user, is_read=False).count()
    }

    return render(request, 'consultant_dashboard.html', context)

def get_indicator_color(percentage):
    """تحديد لون المؤشر بناءً على النسبة المئوية"""
    color_ranges = ColorRange.objects.order_by('min_value')
    for color_range in color_ranges:
        if color_range.min_value <= percentage <= color_range.max_value:
            return color_range.color
    return '#6d6d6d'  # لون افتراضي


# تحديث views.py - دالة project_detail

@login_required
def project_detail(request, project_id):
    """عرض تفاصيل المشروع مع الجانت تشارت وجدول المخرجات"""
    project = get_object_or_404(Project, id=project_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant' and project.consultant != request.user:
        messages.error(request, 'ليس لديك صلاحية لعرض هذا المشروع')
        return redirect('dashboard')

    # تحديث جميع نسب التقدم للمشروع
    project.update_all_progress()

    # الحصول على المحاور الرئيسية مع نسب التقدم المحدثة
    main_axes = project.main_axes.all().order_by('order')

    # إحصائيات المحاور مع التقدم المحسوب
    axes_stats = []
    for axis in main_axes:
        # استخدام نسبة التقدم المحفوظة وتحويلها لـ float
        completion = float(axis.calculated_progress)

        # المحاور الفرعية
        sub_axes_data = []
        for sub_axis in axis.sub_axes.all().order_by('order'):
            # استخدام نسبة التقدم المحفوظة للمحور الفرعي وتحويلها لـ float
            sub_completion = float(sub_axis.calculated_progress)

            # الأنشطة لكل محور فرعي
            activities_data = []
            for activity in sub_axis.activities.all().order_by('order'):
                # حساب نسبة إنجاز النشاط من المخرجات
                activity_completion = activity.calculate_progress()

                deliverables = activity.deliverables.all()

                activities_data.append({
                    'activity': activity,
                    'completion': float(activity_completion),
                    'color': get_indicator_color(float(activity_completion)),
                    'deliverables': deliverables,
                    'deliverables_count': deliverables.count(),
                    'completed_deliverables': deliverables.filter(completion_percentage=100).count(),
                    'total_weight': sum(float(d.weight) for d in deliverables),
                    'weighted_completion': sum(float(d.weight) * float(d.completion_percentage) for d in
                                               deliverables) / 100 if deliverables else 0
                })

            sub_axes_data.append({
                'sub_axis': sub_axis,
                'completion': sub_completion,
                'color': get_indicator_color(sub_completion),
                'activities': activities_data,
                'total_weight': float(sub_axis.weight),
                'activities_count': sub_axis.activities.count(),
                'deliverables_count': Deliverable.objects.filter(activity__sub_axis=sub_axis).count()
            })

        axes_stats.append({
            'axis': axis,
            'completion': completion,
            'color': get_indicator_color(completion),
            'sub_axes': sub_axes_data,
            'total_weight': float(axis.weight),
            'sub_axes_count': axis.sub_axes.count(),
            'total_deliverables': Deliverable.objects.filter(activity__sub_axis__main_axis=axis).count()
        })

    # حساب rowspan للجدول
    for axis_data in axes_stats:
        total_rows = 0
        for sub_axis_data in axis_data['sub_axes']:
            sub_axis_rows = 0
            for activity_data in sub_axis_data['activities']:
                if activity_data['deliverables']:
                    sub_axis_rows += len(activity_data['deliverables'])
                else:
                    sub_axis_rows += 1
            sub_axis_data['total_rows'] = sub_axis_rows
            total_rows += sub_axis_rows
        axis_data['total_rows'] = total_rows

    # إحصائيات عامة للمشروع - استخدام النسبة المحفوظة وتحويلها لـ float
    project_completion = float(project.calculated_progress)

    # حساب الأيام المتبقية
    today = timezone.now().date()
    days_remaining = (project.end_date - today).days if project.end_date > today else 0
    total_days = (project.end_date - project.start_date).days
    days_elapsed = (today - project.start_date).days if today > project.start_date else 0
    time_progress = (days_elapsed / total_days * 100) if total_days > 0 else 0

    # إحصائيات المخرجات
    all_deliverables = Deliverable.objects.filter(
        activity__sub_axis__main_axis__project=project
    ).select_related(
        'activity__sub_axis__main_axis',
        'main_responsible',
        'executing_consultant'
    ).prefetch_related('assistants__assistant')

    total_deliverables = all_deliverables.count()
    completed_deliverables = all_deliverables.filter(completion_percentage=100).count()
    in_progress_deliverables = all_deliverables.filter(
        completion_percentage__gt=0,
        completion_percentage__lt=100
    ).count()
    pending_deliverables = all_deliverables.filter(completion_percentage=0).count()

    # حساب التقدم حسب الوزن
    if total_deliverables > 0:
        total_weight = sum(float(d.weight) for d in all_deliverables)
        weighted_completed = sum(float(d.weight) for d in all_deliverables.filter(completion_percentage=100))
        weighted_completion_rate = (weighted_completed / total_weight * 100) if total_weight > 0 else 0
    else:
        weighted_completion_rate = 0

    # المخرجات مع الملفات المرفقة
    deliverables_with_files = []
    for deliverable in all_deliverables:
        files = UploadedFile.objects.filter(
            daily_task__deliverable=deliverable
        ).select_related('daily_task__weekly_plan__consultant').order_by('-uploaded_at')

        files_data = []
        for file in files:
            file_data = {
                'id': file.id,
                'title': file.title,
                'description': file.description,
                'file': file.file,
                'uploaded_at': file.uploaded_at,
                'daily_task': file.daily_task,
                'get_file_icon': get_file_icon(file.file.name) if file.file else 'file',
                'approval_status': getattr(file, 'approval_status', 'pending'),
                'reviewed_by': getattr(file, 'reviewed_by', None)
            }
            files_data.append(file_data)

        deliverables_with_files.append({
            'id': deliverable.id,
            'title': deliverable.title,
            'activity': deliverable.activity,
            'executing_consultant': deliverable.executing_consultant,
            'assistants': deliverable.assistants.all(),
            'files': files_data,
            'weight': deliverable.weight,
            'completion_percentage': float(deliverable.completion_percentage)
        })

    # المخرجات القادمة (الأسبوع القادم)
    next_week = today + timedelta(days=7)
    upcoming_deliverables = all_deliverables.filter(
        end_date__gte=today,
        end_date__lte=next_week
    ).order_by('end_date')[:5]

    # المخرجات المتأخرة
    overdue_deliverables = all_deliverables.filter(
        end_date__lt=today,
        completion_percentage__lt=100
    ).order_by('end_date')

    # آخر التحديثات
    recent_tasks = DailyTask.objects.filter(
        deliverable__activity__sub_axis__main_axis__project=project
    ).select_related('weekly_plan__consultant').order_by('-date')[:10]

    # الملفات المرفوعة مؤخراً
    recent_files = UploadedFile.objects.filter(
        daily_task__deliverable__activity__sub_axis__main_axis__project=project
    ).select_related('daily_task__weekly_plan__consultant').order_by('-uploaded_at')[:5]

    # فريق العمل
    team_members = set()
    for deliverable in all_deliverables:
        team_members.add(deliverable.main_responsible)
        team_members.add(deliverable.executing_consultant)
        for assistant in deliverable.assistants.all():
            team_members.add(assistant.assistant)
    team_members.discard(None)

    # إحصائيات التقدم التفصيلية
    # تحويل project_completion إلى float لتجنب مشاكل النوع
    project_completion_float = float(project_completion)
    simple_progress = (completed_deliverables / total_deliverables * 100) if total_deliverables > 0 else 0

    progress_details = {
        'by_axis': [],
        'overall_weighted': project_completion_float,
        'overall_simple': simple_progress,
        'weighted_vs_simple_diff': abs(project_completion_float - simple_progress)
    }

    for axis_data in axes_stats:
        axis_detail = {
            'title': axis_data['axis'].title,
            'weight': float(axis_data['axis'].weight),
            'progress': float(axis_data['completion']),
            'contribution_to_project': (float(axis_data['axis'].weight) * float(axis_data['completion'])) / 100,
            'sub_axes': []
        }

        for sub_axis_data in axis_data['sub_axes']:
            sub_detail = {
                'title': sub_axis_data['sub_axis'].title,
                'weight': float(sub_axis_data['sub_axis'].weight),
                'progress': float(sub_axis_data['completion']),
                'contribution_to_axis': (float(sub_axis_data['sub_axis'].weight) * float(
                    sub_axis_data['completion'])) / 100
            }
            axis_detail['sub_axes'].append(sub_detail)

        progress_details['by_axis'].append(axis_detail)

    context = {
        'project': project,
        'axes_stats': axes_stats,
        'project_completion': project_completion,
        'project_color': get_indicator_color(project_completion),
        'days_remaining': days_remaining,
        'days_elapsed': days_elapsed,
        'total_days': total_days,
        'time_progress': time_progress,
        'total_deliverables': total_deliverables,
        'completed_deliverables': completed_deliverables,
        'in_progress_deliverables': in_progress_deliverables,
        'pending_deliverables': pending_deliverables,
        'weighted_completion_rate': weighted_completion_rate,
        'deliverables_with_files': deliverables_with_files,
        'upcoming_deliverables': upcoming_deliverables,
        'overdue_deliverables': overdue_deliverables,
        'recent_tasks': recent_tasks,
        'recent_files': recent_files,
        'team_members': team_members,
        'progress_details': progress_details,
        'last_progress_update': project.last_progress_update,
        'can_edit': request.user.user_type in ['admin', 'manager']
    }

    return render(request, 'projects/project_detail.html', context)


# دالة لتحديث التقدم يدوياً (يمكن استدعاؤها من واجهة المدير)
@login_required
def update_project_progress(request, project_id):
    """تحديث نسب التقدم للمشروع يدوياً"""
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'غير مصرح لك بهذا الإجراء')
        return redirect('project_detail', project_id=project_id)

    project = get_object_or_404(Project, id=project_id)

    # تحديث جميع نسب التقدم
    updated_progress = project.update_all_progress()

    messages.success(request, f'تم تحديث نسب التقدم للمشروع. النسبة الحالية: {updated_progress:.1f}%')

    return redirect('project_detail', project_id=project_id)


# دالة API لجلب تفاصيل التقدم
@login_required
def api_project_progress_details(request, project_id):
    """API للحصول على تفاصيل تقدم المشروع"""
    project = get_object_or_404(Project, id=project_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant' and project.consultant != request.user:
        return JsonResponse({'error': 'غير مصرح'}, status=403)

    # تحديث التقدم
    project.update_all_progress()

    # جمع البيانات
    data = {
        'project': {
            'id': project.id,
            'title': project.title,
            'progress': float(project.calculated_progress),
            'last_update': project.last_progress_update.isoformat() if project.last_progress_update else None
        },
        'axes': []
    }

    for axis in project.main_axes.all():
        axis_data = {
            'id': axis.id,
            'title': axis.title,
            'weight': float(axis.weight),
            'progress': float(axis.calculated_progress),
            'sub_axes': []
        }

        for sub_axis in axis.sub_axes.all():
            sub_axis_data = {
                'id': sub_axis.id,
                'title': sub_axis.title,
                'weight': float(sub_axis.weight),
                'progress': float(sub_axis.calculated_progress),
                'activities': []
            }

            for activity in sub_axis.activities.all():
                activity_data = {
                    'id': activity.id,
                    'title': activity.title,
                    'progress': float(activity.calculated_progress),
                    'deliverables': []
                }

                for deliverable in activity.deliverables.all():
                    deliverable_data = {
                        'id': deliverable.id,
                        'title': deliverable.title,
                        'weight': float(deliverable.weight),
                        'completion': float(deliverable.completion_percentage)
                    }
                    activity_data['deliverables'].append(deliverable_data)

                sub_axis_data['activities'].append(activity_data)

            axis_data['sub_axes'].append(sub_axis_data)

        data['axes'].append(axis_data)

    return JsonResponse(data)


def get_file_icon(filename):
    """تحديد أيقونة الملف حسب الامتداد"""
    ext = filename.split('.')[-1].lower() if '.' in filename else ''

    icon_mapping = {
        'pdf': 'pdf',
        'doc': 'word',
        'docx': 'word',
        'xls': 'excel',
        'xlsx': 'excel',
        'ppt': 'powerpoint',
        'pptx': 'powerpoint',
        'jpg': 'image',
        'jpeg': 'image',
        'png': 'image',
        'gif': 'image',
        'zip': 'archive',
        'rar': 'archive',
        '7z': 'archive',
        'mp4': 'video',
        'avi': 'video',
        'mp3': 'audio',
        'wav': 'audio',
        'txt': 'alt',
        'csv': 'csv'
    }

    return icon_mapping.get(ext, 'file')


@login_required
@csrf_exempt
def update_file_status(request):
    """تحديث حالة اعتماد الملف"""
    if request.user.user_type not in ['admin', 'manager']:
        return JsonResponse({'error': 'غير مصرح'}, status=403)

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            file_id = data.get('file_id')
            status = data.get('status')
            notes = data.get('notes', '')

            file_obj = UploadedFile.objects.get(id=file_id)

            # إضافة حقول الاعتماد (يمكن إضافتها للنموذج)
            # file_obj.approval_status = status
            # file_obj.reviewed_by = request.user
            # file_obj.review_notes = notes
            # file_obj.reviewed_at = timezone.now()
            # file_obj.save()

            # إرسال إشعار للمستشار
            if file_obj.daily_task and file_obj.daily_task.weekly_plan:
                consultant = file_obj.daily_task.weekly_plan.consultant

                status_messages = {
                    'approved': 'تم اعتماد الملف',
                    'rejected': 'تم رفض الملف',
                    'revision': 'يحتاج الملف إلى تعديل',
                    'pending': 'تم إلغاء حالة الاعتماد'
                }

                Note.objects.create(
                    sender=request.user,
                    recipient=consultant,
                    subject=f'{status_messages.get(status, "تحديث حالة الملف")}: {file_obj.title}',
                    content=f'''
                    {status_messages.get(status, "تم تحديث حالة الملف")}

                    الملف: {file_obj.title}
                    المهمة: {file_obj.daily_task.title}

                    {f"ملاحظات المراجعة: {notes}" if notes else ""}
                    '''
                )

            return JsonResponse({
                'success': True,
                'message': 'تم تحديث حالة الملف بنجاح'
            })

        except UploadedFile.DoesNotExist:
            return JsonResponse({'error': 'الملف غير موجود'}, status=404)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
def weekly_calendar(request):
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    # الحصول على الأسبوع المطلوب
    week_param = request.GET.get('week')
    if week_param:
        week_start = datetime.strptime(week_param, '%Y-%m-%d').date()
    else:
        today = timezone.now().date()
        week_start = today - timedelta(days=today.weekday())

    week_end = week_start + timedelta(days=6)

    weekly_plan, created = WeeklyPlan.objects.get_or_create(
        consultant=request.user,
        week_start=week_start,
        defaults={'week_end': week_end}
    )

    # المهام اليومية
    daily_tasks = DailyTask.objects.filter(weekly_plan=weekly_plan).select_related(
        'deliverable',
        'deliverable__activity__sub_axis__main_axis__project'
    ).prefetch_related('files').order_by('date', 'priority')

    # تنظيم المهام حسب الأيام
    days_tasks = {}
    for i in range(7):
        day = week_start + timedelta(days=i)
        days_tasks[day] = daily_tasks.filter(date=day)

    # الأسابيع السابقة واللاحقة
    prev_week = week_start - timedelta(days=7)
    next_week = week_start + timedelta(days=7)

    # الحصول على المشاريع والمخرجات المتاحة للمستشار
    # المشاريع التي المستشار مسؤول عنها مباشرة
    direct_projects = Project.objects.filter(
        consultant=request.user
    ).prefetch_related(
        'main_axes__sub_axes__activities__deliverables'
    )

    # المشاريع التي المستشار منفذ أو مسؤول رئيسي فيها عبر المخرجات
    from django.db.models import Q
    deliverable_projects = Project.objects.filter(
        Q(main_axes__sub_axes__activities__deliverables__executing_consultant=request.user) |
        Q(main_axes__sub_axes__activities__deliverables__main_responsible=request.user) |
        Q(main_axes__sub_axes__activities__deliverables__assistants__assistant=request.user)
    ).distinct().prefetch_related(
        'main_axes__sub_axes__activities__deliverables'
    )

    # دمج جميع المشاريع
    all_project_ids = set()
    all_project_ids.update(direct_projects.values_list('id', flat=True))
    all_project_ids.update(deliverable_projects.values_list('id', flat=True))

    user_projects = Project.objects.filter(
        id__in=all_project_ids
    ).prefetch_related(
        'main_axes__sub_axes__activities__deliverables__executing_consultant',
        'main_axes__sub_axes__activities__deliverables__main_responsible'
    ).order_by('title')

    # حساب إحصائيات المهام
    total_tasks = daily_tasks.count()
    completed_tasks = daily_tasks.filter(is_completed=True).count()
    in_progress_tasks = daily_tasks.filter(
        is_completed=False,
        completion_score__gt=0
    ).count()
    pending_tasks = daily_tasks.filter(
        is_completed=False,
        completion_score=0
    ).count()

    # الملفات المرفوعة هذا الأسبوع
    uploaded_files = []
    for task in daily_tasks:
        for file in task.files.all():
            uploaded_files.append({
                'file': file,
                'task': task
            })

    # المهام القادمة (التي لم تبدأ بعد)
    upcoming_tasks = daily_tasks.filter(
        date__gt=timezone.now().date(),
        is_completed=False
    ).order_by('date')[:5]

    context = {
        'weekly_plan': weekly_plan,
        'days_tasks': days_tasks,
        'daily_tasks': daily_tasks,
        'week_start': week_start,
        'week_end': week_end,
        'prev_week': prev_week,
        'next_week': next_week,
        'today': timezone.now().date(),
        'user_projects': user_projects,
        'total_tasks': total_tasks,
        'completed_tasks': completed_tasks,
        'in_progress_tasks': in_progress_tasks,
        'pending_tasks': pending_tasks,
        'uploaded_files': uploaded_files,
        'upcoming_tasks': upcoming_tasks,
    }

    return render(request, 'calendar/weekly_calendar.html', context)

@login_required
def add_daily_task(request):
    if request.method == 'POST':
        form = DailyTaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)

            # الحصول على الخطة الأسبوعية
            task_date = task.date
            week_start = task_date - timedelta(days=task_date.weekday())
            week_end = week_start + timedelta(days=6)

            weekly_plan, created = WeeklyPlan.objects.get_or_create(
                consultant=request.user,
                week_start=week_start,
                defaults={'week_end': week_end}
            )

            task.weekly_plan = weekly_plan
            task.save()

            messages.success(request, 'تم إضافة المهمة بنجاح')
            return redirect('weekly_calendar')
    else:
        # تمرير التاريخ المحدد
        initial_date = request.GET.get('date')
        form = DailyTaskForm(initial={'date': initial_date} if initial_date else None)

    # الحصول على المخرجات المتاحة للمستشار
    consultant_deliverables = Deliverable.objects.filter(
        executing_consultant=request.user
    ).select_related('activity__sub_axis__main_axis__project')

    return render(request, 'add_daily_task.html', {
        'form': form,
        'consultant_deliverables': consultant_deliverables
    })


@login_required
def update_task_completion(request, task_id):
    if request.method == 'POST':
        task = get_object_or_404(DailyTask, id=task_id)

        if task.weekly_plan.consultant != request.user:
            return JsonResponse({'error': 'غير مسموح'}, status=403)

        completion_score = float(request.POST.get('completion_score', 0))
        task.completion_score = completion_score
        task.is_completed = completion_score > 0
        task.save()

        # تحديث نسبة إنجاز المخرج
        if task.deliverable:
            deliverable_tasks = DailyTask.objects.filter(deliverable=task.deliverable)
            total_score = sum(t.completion_score for t in deliverable_tasks)
            task_count = deliverable_tasks.count()

            if task_count > 0:
                task.deliverable.completion_percentage = min(total_score / task_count, 100)
                task.deliverable.save()

        return JsonResponse({'success': True})

    return JsonResponse({'error': 'طلب غير صحيح'}, status=400)


@login_required
def upload_file(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id)

    if task.weekly_plan.consultant != request.user:
        messages.error(request, 'غير مسموح')
        return redirect('weekly_calendar')

    if request.method == 'POST':
        form = UploadedFileForm(request.POST, request.FILES)
        if form.is_valid():
            file_obj = form.save(commit=False)
            file_obj.daily_task = task
            file_obj.save()

            messages.success(request, 'تم رفع الملف بنجاح')
            return redirect('weekly_calendar')
    else:
        form = UploadedFileForm()

    return render(request, 'upload_file.html', {
        'form': form,
        'task': task
    })


@login_required
def add_meeting_minutes(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id)

    if task.weekly_plan.consultant != request.user or task.task_type != 'meeting':
        messages.error(request, 'غير مسموح')
        return redirect('weekly_calendar')

    if request.method == 'POST':
        form = MeetingMinutesForm(request.POST)
        if form.is_valid():
            minutes = form.save(commit=False)
            minutes.daily_task = task
            minutes.save()

            messages.success(request, 'تم حفظ محضر الاجتماع بنجاح')
            return redirect('weekly_calendar')
    else:
        form = MeetingMinutesForm()

    return render(request, 'add_meeting_minutes.html', {
        'form': form,
        'task': task
    })


@login_required
def emergency_tasks(request):
    if request.user.user_type == 'consultant':
        tasks = EmergencyTask.objects.filter(consultant=request.user).order_by('-created_at')
    else:
        tasks = EmergencyTask.objects.all().order_by('-created_at')

    return render(request, 'emergency_tasks.html', {
        'tasks': tasks
    })


@login_required
def add_emergency_task(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة مهام طارئة')
        return redirect('dashboard')

    if request.method == 'POST':
        form = EmergencyTaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.assigned_by = request.user
            task.save()

            messages.success(request, 'تم إضافة المهمة الطارئة بنجاح')
            return redirect('emergency_tasks')
    else:
        form = EmergencyTaskForm()

    return render(request, 'add_emergency_task.html', {
        'form': form
    })


@login_required
def notes(request):
    sent_notes = Note.objects.filter(sender=request.user).order_by('-created_at')
    received_notes = Note.objects.filter(recipient=request.user).order_by('-created_at')

    return render(request, 'notes.html', {
        'sent_notes': sent_notes,
        'received_notes': received_notes
    })


@login_required
def send_note(request):
    if request.method == 'POST':
        form = NoteForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False)
            note.sender = request.user
            note.save()

            messages.success(request, 'تم إرسال الملاحظة بنجاح')
            return redirect('notes')
    else:
        form = NoteForm()

    return render(request, 'send_note.html', {
        'form': form
    })


@login_required
def mark_note_read(request, note_id):
    note = get_object_or_404(Note, id=note_id, recipient=request.user)
    note.is_read = True
    note.save()
    return JsonResponse({'success': True})


@login_required
def gantt_chart_data(request, project_id):
    project = get_object_or_404(Project, id=project_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant' and project.consultant != request.user:
        return JsonResponse({'error': 'غير مسموح'}, status=403)

    activities = Activity.objects.filter(
        sub_axis__main_axis__project=project
    ).select_related('sub_axis__main_axis')

    gantt_data = []
    for activity in activities:
        gantt_data.append({
            'id': activity.id,
            'name': activity.title,
            'start': activity.start_date.isoformat(),
            'end': activity.end_date.isoformat(),
            'progress': activity.sub_axis.get_completion_percentage() / 100,
            'group': activity.sub_axis.main_axis.title
        })

    return JsonResponse({'data': gantt_data})


@login_required
def reports(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لعرض التقارير')
        return redirect('dashboard')

    # إحصائيات عامة
    total_projects = Project.objects.count()
    total_consultants = User.objects.filter(user_type='consultant').count()

    # تقدم المشاريع
    projects_progress = []
    for project in Project.objects.select_related('consultant', 'organization'):
        completion = project.get_completion_percentage()
        projects_progress.append({
            'project': project,
            'completion': completion,
            'color': get_indicator_color(completion)
        })

    # تقدم المستشارين
    consultants_progress = []
    for consultant in User.objects.filter(user_type='consultant'):
        consultant_projects = Project.objects.filter(consultant=consultant)
        if consultant_projects.exists():
            avg_completion = sum(
                p.get_completion_percentage() for p in consultant_projects) / consultant_projects.count()
            consultants_progress.append({
                'consultant': consultant,
                'avg_completion': avg_completion,
                'projects_count': consultant_projects.count(),
                'color': get_indicator_color(avg_completion)
            })

    return render(request, 'reports.html', {
        'total_projects': total_projects,
        'total_consultants': total_consultants,
        'projects_progress': projects_progress,
        'consultants_progress': consultants_progress
    })


@login_required
def annual_gantt(request):
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    # الحصول على مشروع المستشار
    consultant_project = Project.objects.filter(consultant=request.user).first()

    if not consultant_project:
        messages.warning(request, 'لم يتم تعيين مشروع لك بعد')
        return redirect('dashboard')

    # الحصول على جميع الأنشطة
    activities = Activity.objects.filter(
        sub_axis__main_axis__project=consultant_project
    ).select_related('sub_axis__main_axis').order_by('start_date')

    return render(request, 'annual_gantt.html', {
        'project': consultant_project,
        'activities': activities
    })


# إضافة هذه الدوال إلى ملف views.py الموجود

# تحديث URLs المفقودة أولاً
@login_required
def manage_projects(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإدارة المشاريع')
        return redirect('dashboard')

    projects = Project.objects.select_related('organization', 'consultant').all()

    # إحصائيات المشاريع
    project_stats = []
    for project in projects:
        completion = project.get_completion_percentage()
        project_stats.append({
            'project': project,
            'completion': completion,
            'color': get_indicator_color(completion),
            'main_axes_count': project.main_axes.count(),
            'deliverables_count': Deliverable.objects.filter(activity__sub_axis__main_axis__project=project).count()
        })

    return render(request, 'management/manage_projects.html', {
        'project_stats': project_stats
    })


@login_required
def add_project(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة مشاريع')
        return redirect('dashboard')

    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save()
            messages.success(request, 'تم إضافة المشروع بنجاح')
            return redirect('manage_projects')
    else:
        form = ProjectForm()

    return render(request, 'projects/add_project.html', {
        'form': form
    })


@login_required
def edit_project(request, project_id):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لتعديل المشاريع')
        return redirect('dashboard')

    project = get_object_or_404(Project, id=project_id)

    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث المشروع بنجاح')
            return redirect('manage_projects')
    else:
        form = ProjectForm(instance=project)

    return render(request, 'projects/edit_project.html', {
        'form': form,
        'project': project
    })


@login_required
def manage_users(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإدارة المستخدمين')
        return redirect('dashboard')

    users = User.objects.all().order_by('user_type', 'first_name')

    return render(request, 'management/manage_users.html', {
        'users': users
    })


@login_required
def add_user(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإضافة مستخدمين')
        return redirect('dashboard')

    if request.method == 'POST':
        form = CustomUserForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'تم إضافة المستخدم {user.get_full_name()} بنجاح')
            return redirect('manage_users')
    else:
        form = CustomUserForm()

    return render(request, 'management/add_user.html', {
        'form': form
    })


@login_required
def manage_organizations(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإدارة الجهات')
        return redirect('dashboard')

    organizations = Organization.objects.all().order_by('name')

    return render(request, 'management/manage_organizations.html', {
        'organizations': organizations
    })


@login_required
def add_organization(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة جهات')
        return redirect('dashboard')

    if request.method == 'POST':
        form = OrganizationForm(request.POST)
        if form.is_valid():
            organization = form.save()
            messages.success(request, f'تم إضافة الجهة {organization.name} بنجاح')
            return redirect('manage_organizations')
    else:
        form = OrganizationForm()

    return render(request, 'management/add_organization.html', {
        'form': form
    })


@login_required
def add_main_axis(request, project_id):
    project = get_object_or_404(Project, id=project_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة محاور')
        return redirect('dashboard')

    if request.method == 'POST':
        form = MainAxisForm(request.POST)
        if form.is_valid():
            axis = form.save(commit=False)
            axis.project = project
            axis.save()
            messages.success(request, 'تم إضافة المحور الرئيسي بنجاح')
            return redirect('project_detail', project_id=project.id)
    else:
        form = MainAxisForm()

    return render(request, 'projects/add_main_axis.html', {
        'form': form,
        'project': project
    })


@login_required
def add_sub_axis(request, axis_id):
    main_axis = get_object_or_404(MainAxis, id=axis_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة محاور فرعية')
        return redirect('dashboard')

    if request.method == 'POST':
        form = SubAxisForm(request.POST)
        if form.is_valid():
            sub_axis = form.save(commit=False)
            sub_axis.main_axis = main_axis
            sub_axis.save()
            messages.success(request, 'تم إضافة المحور الفرعي بنجاح')
            return redirect('project_detail', project_id=main_axis.project.id)
    else:
        form = SubAxisForm()

    return render(request, 'projects/add_sub_axis.html', {
        'form': form,
        'main_axis': main_axis
    })


@login_required
def add_activity(request, sub_axis_id):
    sub_axis = get_object_or_404(SubAxis, id=sub_axis_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة أنشطة')
        return redirect('dashboard')

    if request.method == 'POST':
        form = ActivityForm(request.POST)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.sub_axis = sub_axis
            activity.save()
            messages.success(request, 'تم إضافة النشاط بنجاح')
            return redirect('project_detail', project_id=sub_axis.main_axis.project.id)
    else:
        form = ActivityForm()

    return render(request, 'projects/add_activity.html', {
        'form': form,
        'sub_axis': sub_axis
    })


@login_required
def add_deliverable(request, activity_id):
    activity = get_object_or_404(Activity, id=activity_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة مخرجات')
        return redirect('dashboard')

    if request.method == 'POST':
        form = DeliverableForm(request.POST)
        if form.is_valid():
            deliverable = form.save(commit=False)
            deliverable.activity = activity
            deliverable.save()
            messages.success(request, 'تم إضافة المخرج بنجاح')
            return redirect('project_detail', project_id=activity.sub_axis.main_axis.project.id)
    else:
        form = DeliverableForm()

    return render(request, 'projects/add_deliverable.html', {
        'form': form,
        'activity': activity
    })


@login_required
def system_settings(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإعدادات النظام')
        return redirect('dashboard')

    color_ranges = ColorRange.objects.all().order_by('min_value')

    return render(request, 'management/system_settings.html', {
        'color_ranges': color_ranges
    })


@login_required
def manage_color_ranges(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإدارة مدى الألوان')
        return redirect('dashboard')

    if request.method == 'POST':
        form = ColorRangeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم إضافة مدى الألوان بنجاح')
            return redirect('system_settings')
    else:
        form = ColorRangeForm()

    color_ranges = ColorRange.objects.all().order_by('min_value')

    return render(request, 'management/color_ranges.html', {
        'form': form,
        'color_ranges': color_ranges
    })


@login_required
def consultant_performance(request, consultant_id):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لعرض أداء المستشارين')
        return redirect('dashboard')

    consultant = get_object_or_404(User, id=consultant_id, user_type='consultant')

    # مشاريع المستشار
    projects = Project.objects.filter(consultant=consultant)

    # إحصائيات الأداء
    performance_data = []
    for project in projects:
        completion = project.get_completion_percentage()
        performance_data.append({
            'project': project,
            'completion': completion,
            'color': get_indicator_color(completion)
        })

    # المهام المكتملة هذا الشهر
    from datetime import datetime
    this_month = datetime.now().replace(day=1)
    completed_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        is_completed=True,
        date__gte=this_month
    ).count()

    # متوسط نقاط الإنجاز
    from django.db.models import Avg
    avg_completion = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        is_completed=True
    ).aggregate(avg_score=Avg('completion_score'))['avg_score'] or 0

    return render(request, 'reports/consultant_performance.html', {
        'consultant': consultant,
        'performance_data': performance_data,
        'completed_tasks': completed_tasks,
        'avg_completion': avg_completion
    })


@login_required
def export_report(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لتصدير التقارير')
        return redirect('dashboard')

    import csv
    from django.http import HttpResponse

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="consultant_report.csv"'
    response.write('\ufeff')  # BOM for UTF-8

    writer = csv.writer(response)
    writer.writerow(['المستشار', 'المشروع', 'نسبة الإنجاز', 'المهام المكتملة'])

    consultants = User.objects.filter(user_type='consultant')
    for consultant in consultants:
        projects = Project.objects.filter(consultant=consultant)
        for project in projects:
            completion = project.get_completion_percentage()
            completed_tasks = DailyTask.objects.filter(
                weekly_plan__consultant=consultant,
                is_completed=True
            ).count()

            writer.writerow([
                consultant.get_full_name(),
                project.title,
                f"{completion:.1f}%",
                completed_tasks
            ])

    return response



def get_file_icon(filename):
    """تحديد أيقونة الملف حسب الامتداد"""
    if not filename:
        return 'alt'

    ext = filename.split('.')[-1].lower() if '.' in filename else ''

    icon_mapping = {
        'pdf': 'pdf',
        'doc': 'word',
        'docx': 'word',
        'xls': 'excel',
        'xlsx': 'excel',
        'ppt': 'powerpoint',
        'pptx': 'powerpoint',
        'jpg': 'image',
        'jpeg': 'image',
        'png': 'image',
        'gif': 'image',
        'zip': 'archive',
        'rar': 'archive',
        '7z': 'archive',
        'mp4': 'video',
        'avi': 'video',
        'mp3': 'audio',
        'wav': 'audio',
        'txt': 'alt',
        'csv': 'csv'
    }

    return icon_mapping.get(ext, 'alt')


@login_required
def manage_projects(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإدارة المشاريع')
        return redirect('dashboard')

    projects = Project.objects.select_related('organization', 'consultant').all()

    # إحصائيات المشاريع
    project_stats = []
    for project in projects:
        completion = project.get_completion_percentage()
        project_stats.append({
            'project': project,
            'completion': completion,
            'color': get_indicator_color(completion),
            'main_axes_count': project.main_axes.count(),
            'deliverables_count': Deliverable.objects.filter(activity__sub_axis__main_axis__project=project).count()
        })

    return render(request, 'management/manage_projects.html', {
        'project_stats': project_stats
    })


@login_required
def add_project(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة مشاريع')
        return redirect('dashboard')

    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save()
            messages.success(request, 'تم إضافة المشروع بنجاح')
            return redirect('manage_projects')
    else:
        form = ProjectForm()

    return render(request, 'projects/add_project.html', {
        'form': form
    })


@login_required
def edit_project(request, project_id):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لتعديل المشاريع')
        return redirect('dashboard')

    project = get_object_or_404(Project, id=project_id)

    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث المشروع بنجاح')
            return redirect('manage_projects')
    else:
        form = ProjectForm(instance=project)

    return render(request, 'projects/edit_project.html', {
        'form': form,
        'project': project
    })


@login_required
def manage_users(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإدارة المستخدمين')
        return redirect('dashboard')

    users = User.objects.all().order_by('user_type', 'first_name')

    return render(request, 'management/manage_users.html', {
        'users': users
    })


@login_required
def add_user(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإضافة مستخدمين')
        return redirect('dashboard')

    if request.method == 'POST':
        form = CustomUserForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'تم إضافة المستخدم {user.get_full_name()} بنجاح')
            return redirect('manage_users')
    else:
        form = CustomUserForm()

    return render(request, 'management/add_user.html', {
        'form': form
    })


@login_required
def manage_organizations(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإدارة الجهات')
        return redirect('dashboard')

    organizations = Organization.objects.all().order_by('name')

    return render(request, 'management/manage_organizations.html', {
        'organizations': organizations
    })


@login_required
def add_organization(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة جهات')
        return redirect('dashboard')

    if request.method == 'POST':
        form = OrganizationForm(request.POST)
        if form.is_valid():
            organization = form.save()
            messages.success(request, f'تم إضافة الجهة {organization.name} بنجاح')
            return redirect('manage_organizations')
    else:
        form = OrganizationForm()

    return render(request, 'management/add_organization.html', {
        'form': form
    })


@login_required
def add_main_axis(request, project_id):
    project = get_object_or_404(Project, id=project_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة محاور')
        return redirect('dashboard')

    if request.method == 'POST':
        form = MainAxisForm(request.POST)
        if form.is_valid():
            axis = form.save(commit=False)
            axis.project = project
            axis.save()
            messages.success(request, 'تم إضافة المحور الرئيسي بنجاح')
            return redirect('project_detail', project_id=project.id)
    else:
        form = MainAxisForm()

    return render(request, 'projects/add_main_axis.html', {
        'form': form,
        'project': project
    })


@login_required
def add_sub_axis(request, axis_id):
    main_axis = get_object_or_404(MainAxis, id=axis_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة محاور فرعية')
        return redirect('dashboard')

    if request.method == 'POST':
        form = SubAxisForm(request.POST)
        if form.is_valid():
            sub_axis = form.save(commit=False)
            sub_axis.main_axis = main_axis
            sub_axis.save()
            messages.success(request, 'تم إضافة المحور الفرعي بنجاح')
            return redirect('project_detail', project_id=main_axis.project.id)
    else:
        form = SubAxisForm()

    return render(request, 'projects/add_sub_axis.html', {
        'form': form,
        'main_axis': main_axis
    })


@login_required
def add_activity(request, sub_axis_id):
    sub_axis = get_object_or_404(SubAxis, id=sub_axis_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة أنشطة')
        return redirect('dashboard')

    if request.method == 'POST':
        form = ActivityForm(request.POST)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.sub_axis = sub_axis
            activity.save()
            messages.success(request, 'تم إضافة النشاط بنجاح')
            return redirect('project_detail', project_id=sub_axis.main_axis.project.id)
    else:
        form = ActivityForm()

    return render(request, 'projects/add_activity.html', {
        'form': form,
        'sub_axis': sub_axis
    })


@login_required
def add_deliverable(request, activity_id):
    activity = get_object_or_404(Activity, id=activity_id)

    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لإضافة مخرجات')
        return redirect('dashboard')

    if request.method == 'POST':
        form = DeliverableForm(request.POST)
        if form.is_valid():
            deliverable = form.save(commit=False)
            deliverable.activity = activity
            deliverable.save()
            messages.success(request, 'تم إضافة المخرج بنجاح')
            return redirect('project_detail', project_id=activity.sub_axis.main_axis.project.id)
    else:
        form = DeliverableForm()

    return render(request, 'projects/add_deliverable.html', {
        'form': form,
        'activity': activity
    })


@login_required
def system_settings(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإعدادات النظام')
        return redirect('dashboard')

    color_ranges = ColorRange.objects.all().order_by('min_value')

    return render(request, 'management/system_settings.html', {
        'color_ranges': color_ranges
    })


@login_required
def manage_color_ranges(request):
    if request.user.user_type != 'admin':
        messages.error(request, 'ليس لديك صلاحية لإدارة مدى الألوان')
        return redirect('dashboard')

    if request.method == 'POST':
        form = ColorRangeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم إضافة مدى الألوان بنجاح')
            return redirect('system_settings')
    else:
        form = ColorRangeForm()

    color_ranges = ColorRange.objects.all().order_by('min_value')

    return render(request, 'management/color_ranges.html', {
        'form': form,
        'color_ranges': color_ranges
    })


@login_required
def update_emergency_task_status(request, task_id):
    task = get_object_or_404(EmergencyTask, id=task_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant' and task.consultant != request.user:
        return JsonResponse({'error': 'غير مسموح'}, status=403)

    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(EmergencyTask.STATUS_CHOICES):
            task.status = new_status
            if new_status == 'completed':
                task.completed_at = timezone.now()
            task.save()

            return JsonResponse({'success': True, 'message': 'تم تحديث حالة المهمة'})

    return JsonResponse({'error': 'طلب غير صحيح'}, status=400)


@login_required
def delete_note(request, note_id):
    note = get_object_or_404(Note, id=note_id)

    # التحقق من الصلاحيات
    if note.sender != request.user and note.recipient != request.user:
        return JsonResponse({'error': 'غير مسموح'}, status=403)

    if request.method == 'POST':
        note.delete()
        return JsonResponse({'success': True, 'message': 'تم حذف الملاحظة'})

    return JsonResponse({'error': 'طلب غير صحيح'}, status=400)



# دوال AJAX إضافية لإدارة المخرجات

@login_required
@csrf_exempt
def update_deliverable_status(request):
    """تحديث حالة المخرج عبر AJAX"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            deliverable_id = data.get('deliverable_id')
            action = data.get('action')
            notes = data.get('notes', '')

            deliverable = get_object_or_404(Deliverable, id=deliverable_id)

            # التحقق من الصلاحيات
            if action in ['approve', 'reject', 'request_revision']:
                if request.user.user_type not in ['admin', 'manager']:
                    return JsonResponse({'error': 'غير مصرح'}, status=403)
            elif action in ['submit', 'start_revision']:
                if request.user != deliverable.executing_consultant:
                    return JsonResponse({'error': 'غير مصرح'}, status=403)

            # تنفيذ الإجراء
            if action == 'submit':
                deliverable.submit_for_approval()
                message = 'تم تقديم المخرج للاعتماد'

            elif action == 'approve':
                deliverable.approve(request.user)
                message = 'تم اعتماد المخرج'

            elif action == 'request_revision':
                if not notes:
                    return JsonResponse({'error': 'يرجى كتابة ملاحظات التعديل'}, status=400)
                deliverable.request_revision(request.user, notes)
                message = 'تم طلب تعديل على المخرج'

            elif action == 'start_revision':
                deliverable.start_revision()
                message = 'تم بدء التعديل على المخرج'

            elif action == 'reject':
                if not notes:
                    return JsonResponse({'error': 'يرجى كتابة سبب الرفض'}, status=400)
                deliverable.reject(request.user, notes)
                message = 'تم رفض المخرج'

            else:
                return JsonResponse({'error': 'إجراء غير صالح'}, status=400)

            # تسجيل في التاريخ
            DeliverableStatusHistory.objects.create(
                deliverable=deliverable,
                status=deliverable.approval_status,
                changed_by=request.user,
                notes=notes or message
            )

            return JsonResponse({
                'success': True,
                'message': message,
                'new_status': deliverable.approval_status,
                'new_status_display': deliverable.get_approval_status_display()
            })

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
@csrf_exempt
def request_revision(request):
    """طلب تعديل على المخرج عبر AJAX"""
    if request.user.user_type not in ['admin', 'manager']:
        return JsonResponse({'error': 'غير مصرح'}, status=403)

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            deliverable_id = data.get('deliverable_id') or data.get('file_id')  # للتوافق مع الكود القديم
            notes = data.get('notes')
            priority = data.get('priority', 'normal')
            deadline = data.get('deadline')

            deliverable = get_object_or_404(Deliverable, id=deliverable_id)

            # طلب التعديل
            deliverable.request_revision(request.user, notes)

            # إضافة معلومات إضافية إذا وجدت
            if deadline:
                deliverable.revision_deadline = deadline
                deliverable.save()

            # تسجيل في التاريخ
            DeliverableStatusHistory.objects.create(
                deliverable=deliverable,
                status='revision_requested',
                changed_by=request.user,
                notes=f"طلب تعديل - الأولوية: {priority}\n{notes}"
            )

            # إرسال إشعار مفصل للمستشار
            Note.objects.create(
                sender=request.user,
                recipient=deliverable.executing_consultant,
                subject=f'[{priority}] طلب تعديل على المخرج: {deliverable.title}',
                content=f'''تم طلب تعديل على المخرج:

المخرج: {deliverable.title}
المشروع: {deliverable.activity.sub_axis.main_axis.project.title}
الأولوية: {priority}
{f"الموعد النهائي: {deadline}" if deadline else ""}

ملاحظات التعديل:
{notes}

يرجى البدء في التعديلات المطلوبة في أقرب وقت ممكن.'''
            )

            return JsonResponse({
                'success': True,
                'message': 'تم إرسال طلب التعديل بنجاح'
            })

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
def download_deliverable_file(request, file_id):
    """تحميل ملف المخرج"""
    file_obj = get_object_or_404(DeliverableFile, id=file_id)

    # التحقق من الصلاحيات
    deliverable = file_obj.deliverable
    if request.user.user_type == 'consultant':
        if (request.user != deliverable.executing_consultant and
                request.user != deliverable.main_responsible and
                not deliverable.assistants.filter(assistant=request.user).exists()):
            messages.error(request, 'ليس لديك صلاحية لتحميل هذا الملف')
            return redirect('file_list')

    response = HttpResponse(file_obj.file.read(), content_type='application/octet-stream')
    response[
        'Content-Disposition'] = f'attachment; filename="{file_obj.title}_{file_obj.version}.{file_obj.file.name.split(".")[-1]}"'
    return response

@login_required
def consultant_performance(request, consultant_id):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لعرض أداء المستشارين')
        return redirect('dashboard')

    consultant = get_object_or_404(User, id=consultant_id, user_type='consultant')

    # مشاريع المستشار
    projects = Project.objects.filter(consultant=consultant)

    # إحصائيات الأداء
    performance_data = []
    for project in projects:
        completion = project.get_completion_percentage()
        performance_data.append({
            'project': project,
            'completion': completion,
            'color': get_indicator_color(completion)
        })

    # المهام المكتملة هذا الشهر
    from datetime import datetime
    this_month = datetime.now().replace(day=1)
    completed_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        is_completed=True,
        date__gte=this_month
    ).count()

    # متوسط نقاط الإنجاز
    avg_completion = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        is_completed=True
    ).aggregate(avg_score=Avg('completion_score'))['avg_score'] or 0

    return render(request, 'reports/consultant_performance.html', {
        'consultant': consultant,
        'performance_data': performance_data,
        'completed_tasks': completed_tasks,
        'avg_completion': avg_completion
    })


@login_required
def export_report(request):
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لتصدير التقارير')
        return redirect('dashboard')

    import csv
    from django.http import HttpResponse

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="consultant_report.csv"'
    response.write('\ufeff')  # BOM for UTF-8

    writer = csv.writer(response)
    writer.writerow(['المستشار', 'المشروع', 'نسبة الإنجاز', 'المهام المكتملة'])

    consultants = User.objects.filter(user_type='consultant')
    for consultant in consultants:
        projects = Project.objects.filter(consultant=consultant)
        for project in projects:
            completion = project.get_completion_percentage()
            completed_tasks = DailyTask.objects.filter(
                weekly_plan__consultant=consultant,
                is_completed=True
            ).count()

            writer.writerow([
                consultant.get_full_name(),
                project.title,
                f"{completion:.1f}%",
                completed_tasks
            ])

    return response


@login_required
def consultant_dashboard(request):
    user = request.user

    if user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    # الحصول على المشروع
    consultant_project = Project.objects.filter(consultant=user).first()

    # إحصائيات شاملة للمشروع
    project_stats = {}
    if consultant_project:
        project_completion = consultant_project.get_completion_percentage()

        # المحاور الرئيسية
        main_axes = consultant_project.main_axes.all()
        main_axes_stats = []
        for axis in main_axes:
            completion = axis.get_completion_percentage()
            main_axes_stats.append({
                'axis': axis,
                'completion': completion,
                'color': get_indicator_color(completion),
                'sub_axes_count': axis.sub_axes.count()
            })

        # المحاور الفرعية
        sub_axes = SubAxis.objects.filter(main_axis__project=consultant_project)
        sub_axes_stats = []
        for sub_axis in sub_axes[:5]:  # أول 5 محاور فرعية
            completion = sub_axis.get_completion_percentage()
            sub_axes_stats.append({
                'sub_axis': sub_axis,
                'completion': completion,
                'color': get_indicator_color(completion),
                'activities_count': sub_axis.activities.count()
            })

        # الأنشطة
        activities = Activity.objects.filter(sub_axis__main_axis__project=consultant_project)

        # المخرجات
        deliverables = Deliverable.objects.filter(
            activity__sub_axis__main_axis__project=consultant_project
        ).filter(
            Q(main_responsible=user) | Q(executing_consultant=user)
        )

        deliverables_stats = {
            'total': deliverables.count(),
            'completed': deliverables.filter(completion_percentage=100).count(),
            'in_progress': deliverables.filter(completion_percentage__gt=0, completion_percentage__lt=100).count(),
            'pending': deliverables.filter(completion_percentage=0).count()
        }

        project_stats = {
            'project': consultant_project,
            'completion': project_completion,
            'completion_color': get_indicator_color(project_completion),  # إضافة اللون هنا
            'main_axes': main_axes_stats,
            'sub_axes': sub_axes_stats,
            'activities_count': activities.count(),
            'deliverables': deliverables_stats
        }

    # الأسبوع الحالي
    today = timezone.now().date()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    weekly_plan, created = WeeklyPlan.objects.get_or_create(
        consultant=user,
        week_start=week_start,
        defaults={'week_end': week_end}
    )

    # المهام اليومية للأسبوع
    daily_tasks = DailyTask.objects.filter(weekly_plan=weekly_plan).order_by('date')

    # تنظيم المهام حسب النوع
    tasks_by_type = {
        'meetings': daily_tasks.filter(task_type='meeting'),
        'deliverables': daily_tasks.filter(task_type='deliverable'),
        'creative': daily_tasks.filter(task_type='creative'),
        'regular': daily_tasks.filter(task_type='task')
    }

    # الخطة الشهرية
    current_month = today.replace(day=1)
    monthly_plan, created = MonthlyPlan.objects.get_or_create(
        consultant=user,
        month=current_month,
        defaults={'goals': 'أهداف الشهر'}
    )

    # المهام الجديدة المستلمة
    new_tasks = EmergencyTask.objects.filter(
        consultant=user,
        status='pending'
    ).order_by('-created_at')[:5]

    # طلبات المساعدة المرسلة
    assistance_requests_sent = AssistanceRequest.objects.filter(
        requesting_consultant=user
    ).order_by('-created_at')[:5]

    # طلبات المساعدة المستلمة
    assistance_requests_received = AssistanceRequest.objects.filter(
        assigned_consultant=user,
        status__in=['assigned', 'in_progress']
    ).order_by('-created_at')[:5]

    # المهام التي تحتاج اعتماد
    pending_approvals = TaskApproval.objects.filter(
        submitted_by=user,
        status='pending'
    ).order_by('-submitted_at')[:5]

    # حساب الإنجاز اليومي/الأسبوعي/الشهري
    performance_metrics = calculate_performance_metrics(user)

    # تنظيم المهام حسب الأيام للتقويم المصغر
    days_tasks = {}
    for i in range(7):
        day = week_start + timedelta(days=i)
        days_tasks[day] = daily_tasks.filter(date=day)

    context = {
        'project_stats': project_stats,
        'weekly_plan': weekly_plan,
        'daily_tasks': daily_tasks,
        'days_tasks': days_tasks,
        'tasks_by_type': tasks_by_type,
        'monthly_plan': monthly_plan,
        'monthly_completion': monthly_plan.get_completion_percentage(),
        'new_tasks': new_tasks,
        'assistance_requests_sent': assistance_requests_sent,
        'assistance_requests_received': assistance_requests_received,
        'pending_approvals': pending_approvals,
        'performance_metrics': performance_metrics,
        'today': today,
        'week_start': week_start,
        'week_end': week_end,
        'unread_notes': Note.objects.filter(recipient=user, is_read=False).count()
    }

    return render(request, 'consultant_dashboard.html', context)

def calculate_performance_metrics(consultant):
    """حساب مؤشرات الأداء للمستشار"""
    today = timezone.now().date()

    # الأداء اليومي
    daily_tasks_today = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date=today
    )
    daily_completed = daily_tasks_today.filter(is_completed=True).count()
    daily_total = daily_tasks_today.count()
    daily_percentage = (daily_completed / daily_total * 100) if daily_total > 0 else 0

    # الأداء الأسبوعي
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    weekly_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date__gte=week_start,
        date__lte=week_end
    )
    weekly_completed = weekly_tasks.filter(is_completed=True).count()
    weekly_total = weekly_tasks.count()
    weekly_percentage = (weekly_completed / weekly_total * 100) if weekly_total > 0 else 0

    # الأداء الشهري
    month_start = today.replace(day=1)
    monthly_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date__gte=month_start,
        date__lte=today
    )
    monthly_completed = monthly_tasks.filter(is_completed=True).count()
    monthly_total = monthly_tasks.count()
    monthly_percentage = (monthly_completed / monthly_total * 100) if monthly_total > 0 else 0

    return {
        'daily': {
            'completed': daily_completed,
            'total': daily_total,
            'percentage': daily_percentage,
            'color': get_indicator_color(daily_percentage)
        },
        'weekly': {
            'completed': weekly_completed,
            'total': weekly_total,
            'percentage': weekly_percentage,
            'color': get_indicator_color(weekly_percentage)
        },
        'monthly': {
            'completed': monthly_completed,
            'total': monthly_total,
            'percentage': monthly_percentage,
            'color': get_indicator_color(monthly_percentage)
        }
    }


@login_required
def monthly_plan(request):
    """عرض وإدارة الخطة الشهرية"""
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    from datetime import datetime, timedelta, date

    month_param = request.GET.get('month')
    if month_param:
        month = datetime.strptime(month_param, '%Y-%m').date().replace(day=1)
    else:
        month = timezone.now().date().replace(day=1)

    monthly_plan, created = MonthlyPlan.objects.get_or_create(
        consultant=request.user,
        month=month,
        defaults={'goals': ''}
    )

    # المهام الشهرية
    month_end = (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    monthly_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=request.user,
        date__gte=month,
        date__lte=month_end
    ).order_by('date')

    # تنظيم المهام حسب التاريخ للوصول السريع
    tasks_by_date = {}
    for task in monthly_tasks:
        date_key = task.date
        if date_key not in tasks_by_date:
            tasks_by_date[date_key] = []
        tasks_by_date[date_key].append(task)

    # تنظيم المهام حسب الأسابيع (للتوافق مع الكود القديم)
    weeks_tasks = {}
    for task in monthly_tasks:
        week_start = task.date - timedelta(days=task.date.weekday())
        if week_start not in weeks_tasks:
            weeks_tasks[week_start] = []
        weeks_tasks[week_start].append(task)

    # بناء بيانات التقويم
    calendar_weeks = []

    # حساب أول يوم في الشهر
    first_day = date(month.year, month.month, 1)
    first_weekday = first_day.weekday()  # 0 = الاثنين

    # حساب آخر يوم في الشهر
    if month.month == 12:
        last_day = date(month.year, 12, 31)
    else:
        last_day = date(month.year, month.month + 1, 1) - timedelta(days=1)

    # حساب أيام الشهر السابق
    if month.month == 1:
        prev_month_last = date(month.year - 1, 12, 31)
    else:
        prev_month_last = date(month.year, month.month, 1) - timedelta(days=1)

    # بناء الأسابيع
    current_date = first_day - timedelta(days=first_weekday)  # البداية من الاثنين

    while current_date <= last_day or current_date.weekday() != 0:
        week = []
        for day_in_week in range(7):
            day_data = {
                'day': current_date.day,
                'date': current_date,
                'is_other_month': current_date.month != month.month,
                'is_weekend': current_date.weekday() >= 5,  # السبت والأحد
                'is_today': current_date == timezone.now().date(),
                'tasks': [],
                'completed_count': 0
            }

            # إضافة المهام إذا كان اليوم في الشهر الحالي
            if not day_data['is_other_month'] and current_date in tasks_by_date:
                day_tasks = tasks_by_date[current_date]
                day_data['tasks'] = day_tasks
                day_data['completed_count'] = sum(1 for t in day_tasks if t.is_completed)

            week.append(day_data)
            current_date += timedelta(days=1)

        calendar_weeks.append(week)

        # إذا وصلنا لنهاية الشهر وأكملنا الأسبوع
        if current_date.month != month.month and current_date.weekday() == 0:
            break

    # حساب الإحصائيات
    total_tasks = monthly_tasks.count()
    completed_tasks = monthly_tasks.filter(is_completed=True).count()
    pending_tasks = total_tasks - completed_tasks

    context = {
        'monthly_plan': monthly_plan,
        'month': month,
        'weeks_tasks': weeks_tasks,
        'calendar_weeks': calendar_weeks,
        'completion': monthly_plan.get_completion_percentage(),
        'prev_month': (month - timedelta(days=1)).replace(day=1),
        'next_month': (month.replace(day=28) + timedelta(days=4)).replace(day=1),
        'today': timezone.now().date(),
        'total_tasks': total_tasks,
        'completed_tasks': completed_tasks,
        'pending_tasks': pending_tasks
    }

    pending_tasks = max((total_tasks or 0) - (completed_tasks or 0), 0)
    context["pending_tasks"] = pending_tasks




    return render(request, 'consultant/monthly_plan.html', context)


# أيضاً تأكد من تحديث دالة update_monthly_plan
@login_required
def update_monthly_plan(request):
    """تحديث الخطة الشهرية"""
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    if request.method == 'POST':
        month_str = request.POST.get('month')
        goals = request.POST.get('goals', '')
        notes = request.POST.get('notes', '')

        if month_str:
            from datetime import datetime
            month = datetime.strptime(month_str, '%Y-%m').date().replace(day=1)

            monthly_plan, created = MonthlyPlan.objects.get_or_create(
                consultant=request.user,
                month=month,
                defaults={'goals': goals, 'notes': notes}
            )

            if not created:
                monthly_plan.goals = goals
                monthly_plan.notes = notes
                monthly_plan.save()

            messages.success(request, 'تم تحديث الخطة الشهرية بنجاح')
            return redirect(f'/monthly-plan/?month={month_str}')

    return redirect('monthly_plan')

@login_required
def request_assistance(request):
    """طلب مساعدة من مدير الاستشارات"""
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        deliverable_id = request.POST.get('deliverable_id')
        priority = request.POST.get('priority', 'medium')
        due_date = request.POST.get('due_date')

        assistance_request = AssistanceRequest.objects.create(
            requesting_consultant=request.user,
            title=title,
            description=description,
            deliverable_id=deliverable_id if deliverable_id else None,
            priority=priority,
            due_date=due_date
        )

        # إرسال إشعار للمدير
        managers = User.objects.filter(user_type='manager')
        for manager in managers:
            Note.objects.create(
                sender=request.user,
                recipient=manager,
                subject=f'طلب مساعدة جديد: {title}',
                content=f'تم استلام طلب مساعدة جديد من {request.user.get_full_name()}\n\nالأولوية: {priority}\n\n{description}'
            )

        messages.success(request, 'تم إرسال طلب المساعدة بنجاح')
        return JsonResponse({'success': True, 'request_id': assistance_request.id})

    # حالة GET - عرض نموذج طلب المساعدة
    deliverables = Deliverable.objects.filter(
        Q(main_responsible=request.user) | Q(executing_consultant=request.user)
    )

    context = {
        'deliverables': deliverables
    }

    return render(request, 'consultant/request_assistance.html', context)


@login_required
def submit_task_for_approval(request, task_id):
    """تقديم مهمة للاعتماد"""
    task = get_object_or_404(DailyTask, id=task_id)

    if task.weekly_plan.consultant != request.user:
        messages.error(request, 'غير مسموح')
        return redirect('weekly_calendar')

    if request.method == 'POST':
        submission_notes = request.POST.get('submission_notes', '')

        # إنشاء طلب اعتماد
        approval, created = TaskApproval.objects.get_or_create(
            daily_task=task,
            defaults={
                'submitted_by': request.user,
                'submission_notes': submission_notes,
                'status': 'pending'
            }
        )

        if not created:
            approval.submission_notes = submission_notes
            approval.status = 'pending'
            approval.submitted_at = timezone.now()
            approval.save()

        # إرسال إشعار للمدير
        managers = User.objects.filter(user_type='manager')
        for manager in managers:
            Note.objects.create(
                sender=request.user,
                recipient=manager,
                subject=f'مهمة تحتاج اعتماد: {task.title}',
                content=f'قدم {request.user.get_full_name()} مهمة للاعتماد\n\n{submission_notes}'
            )

        messages.success(request, 'تم تقديم المهمة للاعتماد')
        return redirect('weekly_calendar')

    return render(request, 'consultant/submit_for_approval.html', {
        'task': task
    })


@login_required
def approve_task(request, approval_id):
    """اعتماد المهمة (للمدير)"""
    if request.user.user_type not in ['manager', 'admin']:
        messages.error(request, 'ليس لديك صلاحية للاعتماد')
        return redirect('dashboard')

    approval = get_object_or_404(TaskApproval, id=approval_id)

    if request.method == 'POST':
        action = request.POST.get('action')
        review_notes = request.POST.get('review_notes', '')

        approval.reviewed_by = request.user
        approval.reviewed_at = timezone.now()
        approval.review_notes = review_notes

        if action == 'approve':
            approval.status = 'approved'
            approval.daily_task.approved_by = request.user
            approval.daily_task.approval_date = timezone.now()
            approval.daily_task.save()

            # إشعار للمستشار
            Note.objects.create(
                sender=request.user,
                recipient=approval.submitted_by,
                subject=f'تم اعتماد المهمة: {approval.daily_task.title}',
                content=f'تم اعتماد مهمتك بنجاح\n\n{review_notes}'
            )

            messages.success(request, 'تم اعتماد المهمة')

        elif action == 'reject':
            approval.status = 'rejected'

            Note.objects.create(
                sender=request.user,
                recipient=approval.submitted_by,
                subject=f'تم رفض المهمة: {approval.daily_task.title}',
                content=f'تم رفض المهمة للأسباب التالية:\n\n{review_notes}'
            )

            messages.warning(request, 'تم رفض المهمة')

        elif action == 'revision':
            approval.status = 'needs_revision'

            Note.objects.create(
                sender=request.user,
                recipient=approval.submitted_by,
                subject=f'المهمة تحتاج تعديل: {approval.daily_task.title}',
                content=f'المهمة تحتاج للتعديلات التالية:\n\n{review_notes}'
            )

            messages.info(request, 'تم طلب تعديلات على المهمة')

        approval.save()

        return redirect('pending_approvals')

    return render(request, 'management/approve_task.html', {
        'approval': approval
    })


@login_required
def annual_gantt(request):
    """عرض الجانت تشارت السنوي"""
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    # الحصول على مشروع المستشار
    consultant_project = Project.objects.filter(consultant=request.user).first()

    if not consultant_project:
        messages.warning(request, 'لم يتم تعيين مشروع لك بعد')
        activities = []
    else:
        # الحصول على جميع الأنشطة
        activities = Activity.objects.filter(
            sub_axis__main_axis__project=consultant_project
        ).select_related('sub_axis__main_axis').order_by('start_date')

    # حساب عدد المخرجات
    deliverables_count = 0
    if consultant_project:
        from consulting_app.models import Deliverable
        deliverables_count = Deliverable.objects.filter(
            activity__sub_axis__main_axis__project=consultant_project
        ).count()

    context = {
        'project': consultant_project,
        'activities': activities,
        'deliverables_count': deliverables_count
    }

    return render(request, 'annual_gantt.html', context)


@login_required
def gantt_chart_data(request, project_id):
    """API للحصول على بيانات الجانت تشارت"""
    project = get_object_or_404(Project, id=project_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant' and project.consultant != request.user:
        return JsonResponse({'error': 'غير مسموح'}, status=403)

    # جمع البيانات
    gantt_data = []

    # إضافة المشروع الرئيسي
    gantt_data.append({
        'id': f'project_{project.id}',
        'text': project.title,
        'start_date': project.start_date.strftime('%Y-%m-%d'),
        'end_date': project.end_date.strftime('%Y-%m-%d'),
        'progress': project.get_completion_percentage() / 100,
        'type': 'project',
        'open': True
    })

    # إضافة المحاور الرئيسية
    for main_axis in project.main_axes.all():
        gantt_data.append({
            'id': f'main_{main_axis.id}',
            'text': main_axis.title,
            'parent': f'project_{project.id}',
            'start_date': project.start_date.strftime('%Y-%m-%d'),
            'end_date': project.end_date.strftime('%Y-%m-%d'),
            'progress': main_axis.get_completion_percentage() / 100,
            'type': 'project',
            'open': True
        })

        # إضافة المحاور الفرعية
        for sub_axis in main_axis.sub_axes.all():
            # حساب تواريخ المحور الفرعي من الأنشطة
            activities = sub_axis.activities.all()
            if activities:
                start_date = min(a.start_date for a in activities)
                end_date = max(a.end_date for a in activities)
            else:
                start_date = project.start_date
                end_date = project.end_date

            gantt_data.append({
                'id': f'sub_{sub_axis.id}',
                'text': sub_axis.title,
                'parent': f'main_{main_axis.id}',
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'progress': sub_axis.get_completion_percentage() / 100,
                'type': 'project',
                'open': True
            })

            # إضافة الأنشطة
            for activity in activities:
                # حساب نسبة الإنجاز من المخرجات
                deliverables = activity.deliverables.all()
                if deliverables:
                    total_weight = sum(d.weight for d in deliverables)
                    completed_weight = sum(d.weight * (d.completion_percentage / 100) for d in deliverables)
                    activity_progress = (completed_weight / total_weight) if total_weight > 0 else 0
                else:
                    activity_progress = 0

                gantt_data.append({
                    'id': f'activity_{activity.id}',
                    'text': activity.title,
                    'parent': f'sub_{sub_axis.id}',
                    'start_date': activity.start_date.strftime('%Y-%m-%d'),
                    'end_date': activity.end_date.strftime('%Y-%m-%d'),
                    'progress': activity_progress / 100,
                    'color': get_indicator_color(activity_progress)
                })

                # إضافة المخرجات
                for deliverable in deliverables:
                    gantt_data.append({
                        'id': f'deliverable_{deliverable.id}',
                        'text': deliverable.title,
                        'parent': f'activity_{activity.id}',
                        'start_date': deliverable.start_date.strftime('%Y-%m-%d'),
                        'end_date': deliverable.end_date.strftime('%Y-%m-%d'),
                        'progress': deliverable.completion_percentage / 100,
                        'color': get_indicator_color(deliverable.completion_percentage),
                        'responsible': deliverable.executing_consultant.get_full_name()
                    })

    return JsonResponse({
        'data': gantt_data,
        'links': []  # يمكن إضافة روابط بين المهام إذا لزم
    })


@login_required
def note_detail(request, note_id):
    """عرض تفاصيل الملاحظة"""
    note = get_object_or_404(Note, id=note_id)

    # التحقق من الصلاحيات
    if note.recipient != request.user and note.sender != request.user:
        messages.error(request, 'ليس لديك صلاحية لعرض هذه الملاحظة')
        return redirect('notes')

    # تحديد الملاحظة كمقروءة إذا كان المستخدم هو المستقبل
    if note.recipient == request.user and not note.is_read:
        note.is_read = True
        note.save()

    return render(request, 'notes/note_detail.html', {
        'note': note
    })



@login_required
def request_assistance(request):
    """طلب مساعدة من مدير الاستشارات"""
    if request.method == 'POST':
        form = AssistanceRequestForm(request.POST, user=request.user)
        if form.is_valid():
            assistance_request = form.save(commit=False)
            assistance_request.requesting_consultant = request.user
            assistance_request.save()

            # إرسال إشعار للمدير
            managers = User.objects.filter(user_type='manager')
            for manager in managers:
                Note.objects.create(
                    sender=request.user,
                    recipient=manager,
                    subject=f'طلب مساعدة جديد: {assistance_request.title}',
                    content=f'تم استلام طلب مساعدة جديد من {request.user.get_full_name()}\n\nالأولوية: {assistance_request.get_priority_display()}\n\n{assistance_request.description}'
                )

            messages.success(request, 'تم إرسال طلب المساعدة بنجاح')
            return redirect('consultant_dashboard')
    else:
        form = AssistanceRequestForm(user=request.user)

    return render(request, 'consultant/request_assistance.html', {
        'form': form
    })


@login_required
def task_details(request, task_id):
    """عرض تفاصيل المهمة"""
    task = get_object_or_404(DailyTask, id=task_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant' and task.weekly_plan.consultant != request.user:
        if request.user.user_type not in ['admin', 'manager']:
            messages.error(request, 'ليس لديك صلاحية')
            return redirect('dashboard')

    # الملفات المرفقة
    files = task.files.all()

    # محضر الاجتماع إن وجد
    meeting_minutes = None
    if task.task_type == 'meeting':
        try:
            meeting_minutes = task.meeting_minutes
        except:
            meeting_minutes = None

    # حالة الاعتماد
    approval = None
    try:
        approval = task.approval
    except:
        approval = None

    context = {
        'task': task,
        'files': files,
        'meeting_minutes': meeting_minutes,
        'approval': approval
    }

    return render(request, 'tasks/task_details.html', context)


@login_required
def submit_task_for_approval(request, task_id):
    """تقديم مهمة للاعتماد"""
    task = get_object_or_404(DailyTask, id=task_id)

    if task.weekly_plan.consultant != request.user:
        messages.error(request, 'غير مسموح')
        return redirect('weekly_calendar')

    if request.method == 'POST':
        form = TaskApprovalForm(request.POST)
        if form.is_valid():
            approval, created = TaskApproval.objects.get_or_create(
                daily_task=task,
                defaults={
                    'submitted_by': request.user,
                    'submission_notes': form.cleaned_data['submission_notes'],
                    'status': 'pending'
                }
            )

            if not created:
                approval.submission_notes = form.cleaned_data['submission_notes']
                approval.status = 'pending'
                approval.submitted_at = timezone.now()
                approval.save()

            # إرسال إشعار للمدير
            managers = User.objects.filter(user_type='manager')
            for manager in managers:
                Note.objects.create(
                    sender=request.user,
                    recipient=manager,
                    subject=f'مهمة تحتاج اعتماد: {task.title}',
                    content=f'قدم {request.user.get_full_name()} مهمة للاعتماد\n\n{approval.submission_notes}'
                )

            messages.success(request, 'تم تقديم المهمة للاعتماد')
            return redirect('weekly_calendar')
    else:
        form = TaskApprovalForm()

    return render(request, 'consultant/submit_for_approval.html', {
        'task': task,
        'form': form
    })


@login_required
def approve_task(request, approval_id):
    """اعتماد المهمة (للمدير)"""
    if request.user.user_type not in ['manager', 'admin']:
        messages.error(request, 'ليس لديك صلاحية للاعتماد')
        return redirect('dashboard')

    approval = get_object_or_404(TaskApproval, id=approval_id)

    if request.method == 'POST':
        form = TaskReviewForm(request.POST, instance=approval)
        if form.is_valid():
            action = form.cleaned_data['action']
            approval.reviewed_by = request.user
            approval.reviewed_at = timezone.now()

            if action == 'approve':
                approval.status = 'approved'
                approval.daily_task.approved_by = request.user
                approval.daily_task.approval_date = timezone.now()
                approval.daily_task.save()

                # إشعار للمستشار
                Note.objects.create(
                    sender=request.user,
                    recipient=approval.submitted_by,
                    subject=f'تم اعتماد المهمة: {approval.daily_task.title}',
                    content=f'تم اعتماد مهمتك بنجاح\n\n{approval.review_notes}'
                )

                messages.success(request, 'تم اعتماد المهمة')

            elif action == 'reject':
                approval.status = 'rejected'

                Note.objects.create(
                    sender=request.user,
                    recipient=approval.submitted_by,
                    subject=f'تم رفض المهمة: {approval.daily_task.title}',
                    content=f'تم رفض المهمة للأسباب التالية:\n\n{approval.review_notes}'
                )

                messages.warning(request, 'تم رفض المهمة')

            elif action == 'revision':
                approval.status = 'needs_revision'

                Note.objects.create(
                    sender=request.user,
                    recipient=approval.submitted_by,
                    subject=f'المهمة تحتاج تعديل: {approval.daily_task.title}',
                    content=f'المهمة تحتاج للتعديلات التالية:\n\n{approval.review_notes}'
                )

                messages.info(request, 'تم طلب تعديلات على المهمة')

            approval.save()

            return redirect('pending_approvals')
    else:
        form = TaskReviewForm(instance=approval)

    return render(request, 'management/approve_task.html', {
        'approval': approval,
        'form': form
    })


@login_required
def pending_approvals_list(request):
    """قائمة المهام المعلقة للاعتماد"""
    if request.user.user_type == 'consultant':
        # للمستشار - عرض مهامه المعلقة
        approvals = TaskApproval.objects.filter(
            submitted_by=request.user
        ).order_by('-submitted_at')
    elif request.user.user_type in ['manager', 'admin']:
        # للمدير - عرض جميع المهام المعلقة
        approvals = TaskApproval.objects.filter(
            status='pending'
        ).order_by('-submitted_at')
    else:
        messages.error(request, 'ليس لديك صلاحية')
        return redirect('dashboard')

    return render(request, 'approvals/pending_list.html', {
        'approvals': approvals
    })


@login_required
def assistance_requests_list(request):
    """قائمة طلبات المساعدة"""
    if request.user.user_type == 'consultant':
        # طلبات المستشار
        sent_requests = AssistanceRequest.objects.filter(
            requesting_consultant=request.user
        ).order_by('-created_at')

        received_requests = AssistanceRequest.objects.filter(
            assigned_consultant=request.user
        ).order_by('-created_at')

        context = {
            'sent_requests': sent_requests,
            'received_requests': received_requests
        }
    elif request.user.user_type in ['manager', 'admin']:
        # جميع الطلبات للمدير
        all_requests = AssistanceRequest.objects.all().order_by('-created_at')
        pending_requests = all_requests.filter(status='pending')

        context = {
            'all_requests': all_requests,
            'pending_requests': pending_requests
        }
    else:
        messages.error(request, 'ليس لديك صلاحية')
        return redirect('dashboard')

    return render(request, 'assistance/requests_list.html', context)


@login_required
def assign_assistance(request, request_id):
    """تعيين طلب مساعدة لمستشار آخر"""
    if request.user.user_type not in ['manager', 'admin']:
        messages.error(request, 'ليس لديك صلاحية')
        return redirect('dashboard')

    assistance_request = get_object_or_404(AssistanceRequest, id=request_id)

    if request.method == 'POST':
        consultant_id = request.POST.get('consultant_id')
        manager_notes = request.POST.get('manager_notes', '')

        if consultant_id:
            assigned_consultant = get_object_or_404(User, id=consultant_id, user_type='consultant')

            assistance_request.assigned_consultant = assigned_consultant
            assistance_request.status = 'assigned'
            assistance_request.assigned_at = timezone.now()
            assistance_request.manager_notes = manager_notes
            assistance_request.save()

            # إشعار للمستشار المعين
            Note.objects.create(
                sender=request.user,
                recipient=assigned_consultant,
                subject=f'تم تعيينك لمساعدة في: {assistance_request.title}',
                content=f'تم تعيينك للمساعدة في المهمة التالية:\n\n{assistance_request.description}\n\nملاحظات المدير:\n{manager_notes}'
            )

            # إشعار للمستشار الطالب
            Note.objects.create(
                sender=request.user,
                recipient=assistance_request.requesting_consultant,
                subject=f'تم تعيين مستشار لطلب المساعدة: {assistance_request.title}',
                content=f'تم تعيين {assigned_consultant.get_full_name()} للمساعدة في طلبك'
            )

            messages.success(request, 'تم تعيين المستشار بنجاح')
            return redirect('assistance_requests')

    # الحصول على قائمة المستشارين المتاحين
    available_consultants = User.objects.filter(
        user_type='consultant'
    ).exclude(id=assistance_request.requesting_consultant.id)

    return render(request, 'assistance/assign_consultant.html', {
        'assistance_request': assistance_request,
        'available_consultants': available_consultants
    })


# Add these functions to your views.py file



# API Views for AJAX calls
@login_required
@csrf_exempt
def api_quick_task_add(request):
    """إضافة مهمة سريعة عبر AJAX"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)

            # الحصول على الخطة الأسبوعية
            task_date = datetime.strptime(data.get('date'), '%Y-%m-%d').date()
            week_start = task_date - timedelta(days=task_date.weekday())
            week_end = week_start + timedelta(days=6)

            weekly_plan, created = WeeklyPlan.objects.get_or_create(
                consultant=request.user,
                week_start=week_start,
                defaults={'week_end': week_end}
            )

            # إنشاء المهمة
            task = DailyTask.objects.create(
                weekly_plan=weekly_plan,
                title=data.get('title'),
                description=data.get('description', ''),
                task_type=data.get('task_type', 'task'),
                date=task_date,
                deliverable_id=data.get('deliverable_id') if data.get('deliverable_id') else None,
                priority=data.get('priority', 'medium'),
                estimated_hours=data.get('estimated_hours')
            )

            return JsonResponse({
                'success': True,
                'task_id': task.id,
                'message': 'تم إضافة المهمة بنجاح'
            })

        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
@csrf_exempt
def api_task_status_update(request):
    """تحديث حالة المهمة عبر AJAX"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            task_id = data.get('task_id')

            task = get_object_or_404(DailyTask, id=task_id)

            # التحقق من الصلاحيات
            if task.weekly_plan.consultant != request.user and request.user.user_type not in ['admin', 'manager']:
                return JsonResponse({'error': 'غير مسموح'}, status=403)

            # تحديث البيانات
            if 'is_completed' in data:
                task.is_completed = data['is_completed']

            if 'completion_score' in data:
                task.completion_score = float(data['completion_score'])
                task.is_completed = task.completion_score > 0

            if 'actual_hours' in data:
                task.actual_hours = float(data['actual_hours'])

            task.save()

            # تحديث نسبة إنجاز المخرج إذا كان مرتبطاً
            if task.deliverable:
                update_deliverable_completion(task.deliverable)

            return JsonResponse({
                'success': True,
                'message': 'تم تحديث المهمة بنجاح'
            })

        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
@csrf_exempt
def api_upload_task_file(request):
    """رفع ملف للمهمة عبر AJAX"""
    if request.method == 'POST':
        try:
            task_id = request.POST.get('task_id')
            task = get_object_or_404(DailyTask, id=task_id)

            # التحقق من الصلاحيات
            if task.weekly_plan.consultant != request.user:
                return JsonResponse({'error': 'غير مسموح'}, status=403)

            file = request.FILES.get('file')
            if not file:
                return JsonResponse({'error': 'لم يتم اختيار ملف'}, status=400)

            # إنشاء سجل الملف
            uploaded_file = UploadedFile.objects.create(
                daily_task=task,
                file=file,
                title=request.POST.get('title', file.name),
                description=request.POST.get('description', '')
            )

            return JsonResponse({
                'success': True,
                'file_id': uploaded_file.id,
                'file_name': uploaded_file.title,
                'message': 'تم رفع الملف بنجاح'
            })

        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
def api_dashboard_stats(request):
    """احصائيات لوحة التحكم عبر AJAX"""
    try:
        user = request.user
        stats = {}

        if user.user_type == 'admin':
            stats = {
                'total_projects': Project.objects.count(),
                'total_consultants': User.objects.filter(user_type='consultant').count(),
                'total_organizations': Organization.objects.count(),
                'active_tasks': DailyTask.objects.filter(is_completed=False).count()
            }

        elif user.user_type == 'manager':
            stats = {
                'total_projects': Project.objects.count(),
                'active_projects': Project.objects.filter(
                    end_date__gte=timezone.now().date()
                ).count(),
                'pending_tasks': EmergencyTask.objects.filter(status='pending').count(),
                'consultants_count': User.objects.filter(user_type='consultant').count()
            }

        elif user.user_type == 'consultant':
            consultant_project = Project.objects.filter(consultant=user).first()

            # حساب إحصائيات المستشار
            today = timezone.now().date()
            week_start = today - timedelta(days=today.weekday())

            daily_tasks_today = DailyTask.objects.filter(
                weekly_plan__consultant=user,
                date=today
            )

            weekly_tasks = DailyTask.objects.filter(
                weekly_plan__consultant=user,
                date__gte=week_start,
                date__lte=week_start + timedelta(days=6)
            )

            stats = {
                'project_completion': consultant_project.get_completion_percentage() if consultant_project else 0,
                'daily_tasks_count': daily_tasks_today.count(),
                'daily_tasks_completed': daily_tasks_today.filter(is_completed=True).count(),
                'weekly_tasks_count': weekly_tasks.count(),
                'weekly_tasks_completed': weekly_tasks.filter(is_completed=True).count(),
                'pending_emergency_tasks': EmergencyTask.objects.filter(
                    consultant=user,
                    status='pending'
                ).count(),
                'unread_notes': Note.objects.filter(recipient=user, is_read=False).count()
            }

        return JsonResponse({
            'success': True,
            'stats': stats
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# Helper function
def update_deliverable_completion(deliverable):
    """تحديث نسبة إنجاز المخرج بناءً على المهام المرتبطة"""
    daily_tasks = DailyTask.objects.filter(deliverable=deliverable)

    if daily_tasks.exists():
        total_score = sum(task.completion_score for task in daily_tasks)
        task_count = daily_tasks.count()

        if task_count > 0:
            deliverable.completion_percentage = min(total_score / task_count, 100)
            deliverable.save()

            # تحديث نسبة إنجاز النشاط
            activity = deliverable.activity
            deliverables = activity.deliverables.all()
            if deliverables.exists():
                total_weight = sum(d.weight for d in deliverables)
                completed_weight = sum(d.weight * (d.completion_percentage / 100) for d in deliverables)

                if total_weight > 0:
                    activity_completion = (completed_weight / total_weight * 100)
                    # يمكن حفظ هذه القيمة في حقل جديد في Activity إذا لزم الأمر


# Additional form classes that might be missing
class AssistanceRequestForm(forms.ModelForm):
    class Meta:
        model = AssistanceRequest
        fields = ['title', 'description', 'deliverable', 'priority', 'due_date']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان طلب المساعدة'}),
            'description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'وصف المساعدة المطلوبة'}),
            'deliverable': forms.Select(attrs={'class': 'form-control'}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }
        labels = {
            'title': 'عنوان المساعدة',
            'description': 'وصف المساعدة',
            'deliverable': 'المخرج المرتبط (اختياري)',
            'priority': 'الأولوية',
            'due_date': 'تاريخ الاستحقاق',
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            # تحديد المخرجات المتاحة للمستشار
            self.fields['deliverable'].queryset = Deliverable.objects.filter(
                Q(main_responsible=user) | Q(executing_consultant=user)
            )
            self.fields['deliverable'].required = False


class TaskApprovalForm(forms.ModelForm):
    class Meta:
        model = TaskApproval
        fields = ['submission_notes']
        widgets = {
            'submission_notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'ملاحظات التسليم والمعلومات الإضافية'
            }),
        }
        labels = {
            'submission_notes': 'ملاحظات التسليم',
        }


class TaskReviewForm(forms.ModelForm):
    action = forms.ChoiceField(
        choices=[
            ('approve', 'اعتماد'),
            ('reject', 'رفض'),
            ('revision', 'يحتاج تعديل')
        ],
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label='الإجراء'
    )

    class Meta:
        model = TaskApproval
        fields = ['review_notes']
        widgets = {
            'review_notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'ملاحظات المراجعة'
            }),
        }
        labels = {
            'review_notes': 'ملاحظات المراجعة',
        }


# أضف هذه الدوال إلى ملف views.py

@login_required
def send_note(request):
    """إرسال ملاحظة جديدة"""
    # الحصول على معرف الملاحظة للرد إن وجد
    reply_to_id = request.GET.get('reply_to')
    reply_to = None
    initial_data = {}

    if reply_to_id:
        try:
            reply_to = Note.objects.get(id=reply_to_id)
            initial_data = {
                'recipient': reply_to.sender.id,
                'subject': f'رد: {reply_to.subject}'
            }
        except Note.DoesNotExist:
            pass

    if request.method == 'POST':
        # معالجة إرسال الملاحظة
        recipient_id = request.POST.get('recipient')
        subject = request.POST.get('subject')
        content = request.POST.get('content')
        urgent = request.POST.get('urgent') == 'on'
        request_reply = request.POST.get('request_reply') == 'on'

        if recipient_id and subject and content:
            try:
                recipient = User.objects.get(id=recipient_id)

                # إضافة علامات خاصة للملاحظات العاجلة أو التي تتطلب رد
                if urgent:
                    subject = f'[عاجل] {subject}'
                if request_reply:
                    subject = f'[يتطلب رد] {subject}'

                note = Note.objects.create(
                    sender=request.user,
                    recipient=recipient,
                    subject=subject,
                    content=content
                )

                messages.success(request, f'تم إرسال الملاحظة بنجاح إلى {recipient.get_full_name()}')
                return redirect('notes')

            except User.DoesNotExist:
                messages.error(request, 'المستخدم المحدد غير موجود')
        else:
            messages.error(request, 'يرجى ملء جميع الحقول المطلوبة')

    # الحصول على قائمة المستخدمين
    users = User.objects.exclude(id=request.user.id).order_by('user_type', 'first_name')

    context = {
        'users': users,
        'reply_to': reply_to,
        'initial_data': initial_data
    }

    return render(request, 'notes/send_note.html', context)


@login_required
def assign_assistance(request, request_id):
    """تعيين أو تحويل طلب مساعدة لمستشار"""
    if request.user.user_type not in ['manager', 'admin']:
        messages.error(request, 'ليس لديك صلاحية لتعيين المستشارين')
        return redirect('dashboard')

    assistance_request = get_object_or_404(AssistanceRequest, id=request_id)

    if request.method == 'POST':
        consultant_id = request.POST.get('consultant_id')
        manager_notes = request.POST.get('manager_notes', '')
        new_due_date = request.POST.get('new_due_date')
        priority = request.POST.get('priority')
        send_notification = request.POST.get('send_notification') == 'on'
        notify_requester = request.POST.get('notify_requester') == 'on'

        if consultant_id:
            try:
                new_consultant = User.objects.get(id=consultant_id, user_type='consultant')
                old_consultant = assistance_request.assigned_consultant

                # تحديث طلب المساعدة
                assistance_request.assigned_consultant = new_consultant
                assistance_request.status = 'assigned'
                assistance_request.assigned_at = timezone.now()
                assistance_request.manager_notes = manager_notes

                if new_due_date:
                    assistance_request.due_date = new_due_date

                if priority:
                    assistance_request.priority = priority

                assistance_request.save()

                # إرسال الإشعارات
                if send_notification:
                    # إشعار للمستشار الجديد
                    Note.objects.create(
                        sender=request.user,
                        recipient=new_consultant,
                        subject=f'[مهمة جديدة] تم تعيينك لطلب مساعدة: {assistance_request.title}',
                        content=f'''تم تعيينك للمساعدة في الطلب التالي:

العنوان: {assistance_request.title}
الوصف: {assistance_request.description}
الأولوية: {assistance_request.get_priority_display()}
تاريخ الاستحقاق: {assistance_request.due_date}
الطالب: {assistance_request.requesting_consultant.get_full_name()}

ملاحظات المدير:
{manager_notes if manager_notes else 'لا توجد ملاحظات'}

يرجى البدء في العمل على هذا الطلب في أقرب وقت ممكن.'''
                    )

                    # إشعار للمستشار السابق إن وجد
                    if old_consultant and old_consultant != new_consultant:
                        Note.objects.create(
                            sender=request.user,
                            recipient=old_consultant,
                            subject=f'[تحويل مهمة] تم تحويل طلب المساعدة: {assistance_request.title}',
                            content=f'''تم تحويل طلب المساعدة "{assistance_request.title}" إلى {new_consultant.get_full_name()}.

شكراً لجهودك.'''
                        )

                if notify_requester:
                    # إشعار لصاحب الطلب
                    Note.objects.create(
                        sender=request.user,
                        recipient=assistance_request.requesting_consultant,
                        subject=f'[تحديث] تم تعيين مستشار لطلبك: {assistance_request.title}',
                        content=f'''تم تعيين {new_consultant.get_full_name()} للمساعدة في طلبك.

سيتواصل معك المستشار قريباً للبدء في العمل.

ملاحظات المدير:
{manager_notes if manager_notes else 'لا توجد ملاحظات'}'''
                    )

                if old_consultant and old_consultant != new_consultant:
                    messages.success(request,
                                     f'تم تحويل طلب المساعدة من {old_consultant.get_full_name()} إلى {new_consultant.get_full_name()} بنجاح')
                else:
                    messages.success(request, f'تم تعيين {new_consultant.get_full_name()} لطلب المساعدة بنجاح')

                return redirect('assistance_requests')

            except User.DoesNotExist:
                messages.error(request, 'المستشار المحدد غير موجود')
        else:
            messages.error(request, 'يرجى اختيار مستشار')

    # الحصول على قائمة المستشارين المتاحين
    available_consultants = User.objects.filter(
        user_type='consultant'
    ).exclude(
        id=assistance_request.requesting_consultant.id  # استثناء صاحب الطلب
    ).annotate(
        active_assists_count=Count(
            'assigned_assistance',
            filter=Q(assigned_assistance__status__in=['assigned', 'in_progress'])
        )
    ).order_by('active_assists_count')  # ترتيب حسب الأقل انشغالاً

    context = {
        'assistance_request': assistance_request,
        'available_consultants': available_consultants
    }

    return render(request, 'assistance/assign_consultant.html', context)


@login_required
@csrf_exempt
def transfer_assistance_ajax(request):
    """تحويل طلب مساعدة عبر AJAX"""
    if request.user.user_type not in ['manager', 'admin']:
        return JsonResponse({'error': 'غير مصرح'}, status=403)

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            request_id = data.get('request_id')
            new_consultant_id = data.get('consultant_id')
            notes = data.get('notes', '')

            assistance_request = AssistanceRequest.objects.get(id=request_id)
            new_consultant = User.objects.get(id=new_consultant_id, user_type='consultant')
            old_consultant = assistance_request.assigned_consultant

            # تحديث الطلب
            assistance_request.assigned_consultant = new_consultant
            assistance_request.status = 'assigned'
            assistance_request.assigned_at = timezone.now()
            if notes:
                assistance_request.manager_notes = notes
            assistance_request.save()

            # إرسال إشعارات
            # للمستشار الجديد
            Note.objects.create(
                sender=request.user,
                recipient=new_consultant,
                subject=f'[تحويل] تم تحويل طلب مساعدة إليك',
                content=f'تم تحويل طلب المساعدة "{assistance_request.title}" إليك.\n\n{notes}'
            )

            # للمستشار السابق
            if old_consultant:
                Note.objects.create(
                    sender=request.user,
                    recipient=old_consultant,
                    subject=f'[تحويل] تم تحويل طلب المساعدة',
                    content=f'تم تحويل طلب المساعدة "{assistance_request.title}" إلى {new_consultant.get_full_name()}'
                )

            # لصاحب الطلب
            Note.objects.create(
                sender=request.user,
                recipient=assistance_request.requesting_consultant,
                subject=f'[تحديث] تغيير المستشار المعين',
                content=f'تم تعيين {new_consultant.get_full_name()} للمساعدة في طلبك "{assistance_request.title}"'
            )

            return JsonResponse({
                'success': True,
                'message': f'تم التحويل إلى {new_consultant.get_full_name()}'
            })

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
def quick_assign_consultant(request):
    """تعيين سريع للمستشار من قائمة الطلبات"""
    if request.user.user_type not in ['manager', 'admin']:
        return JsonResponse({'error': 'غير مصرح'}, status=403)

    if request.method == 'POST':
        request_id = request.POST.get('request_id')
        consultant_id = request.POST.get('consultant_id')

        try:
            assistance_request = AssistanceRequest.objects.get(id=request_id)
            consultant = User.objects.get(id=consultant_id, user_type='consultant')

            assistance_request.assigned_consultant = consultant
            assistance_request.status = 'assigned'
            assistance_request.assigned_at = timezone.now()
            assistance_request.save()

            # إشعار سريع
            Note.objects.create(
                sender=request.user,
                recipient=consultant,
                subject=f'[عاجل] مهمة مساعدة جديدة',
                content=f'تم تعيينك لطلب المساعدة: {assistance_request.title}'
            )

            messages.success(request, f'تم تعيين {consultant.get_full_name()} بنجاح')

        except Exception as e:
            messages.error(request, f'خطأ في التعيين: {str(e)}')

    return redirect('assistance_requests')


# تحديث دالة consultant_performance في views.py

@login_required
def consultant_performance(request, consultant_id):
    """عرض تقرير أداء المستشار"""
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لعرض أداء المستشارين')
        return redirect('dashboard')

    consultant = get_object_or_404(User, id=consultant_id, user_type='consultant')

    # مشاريع المستشار
    projects = Project.objects.filter(consultant=consultant)

    # إحصائيات الأداء
    performance_data = []
    for project in projects:
        completion = project.get_completion_percentage()

        # حساب المخرجات
        deliverables = Deliverable.objects.filter(
            activity__sub_axis__main_axis__project=project,
            executing_consultant=consultant
        )
        completed_deliverables = deliverables.filter(completion_percentage=100).count()

        # المهام الشهرية للمشروع
        from datetime import datetime
        this_month = datetime.now().replace(day=1)
        monthly_tasks = DailyTask.objects.filter(
            weekly_plan__consultant=consultant,
            deliverable__activity__sub_axis__main_axis__project=project,
            date__gte=this_month
        ).count()

        performance_data.append({
            'project': project,
            'completion': completion,
            'color': get_indicator_color(completion),
            'deliverables_count': deliverables.count(),
            'completed_deliverables': completed_deliverables,
            'monthly_tasks': monthly_tasks
        })

    # المهام المكتملة هذا الشهر
    from datetime import datetime, timedelta
    this_month = datetime.now().replace(day=1)

    all_tasks_this_month = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date__gte=this_month
    )

    completed_tasks = all_tasks_this_month.filter(is_completed=True).count()
    in_progress_tasks = all_tasks_this_month.filter(
        is_completed=False,
        completion_score__gt=0
    ).count()
    delayed_tasks = all_tasks_this_month.filter(
        is_completed=False,
        date__lt=timezone.now().date()
    ).count()
    cancelled_tasks = 0  # يمكن إضافة حقل للمهام الملغاة إذا لزم

    # متوسط نقاط الإنجاز
    from django.db.models import Avg
    avg_completion = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        is_completed=True
    ).aggregate(avg_score=Avg('completion_score'))['avg_score'] or 0

    # حساب الأداء اليومي والأسبوعي والشهري
    today = timezone.now().date()

    # الأداء اليومي
    daily_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date=today
    )
    daily_completed = daily_tasks.filter(is_completed=True).count()
    daily_total = daily_tasks.count()
    daily_performance = (daily_completed / daily_total * 100) if daily_total > 0 else 0

    # الأداء الأسبوعي
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    weekly_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date__gte=week_start,
        date__lte=week_end
    )
    weekly_completed = weekly_tasks.filter(is_completed=True).count()
    weekly_total = weekly_tasks.count()
    weekly_performance = (weekly_completed / weekly_total * 100) if weekly_total > 0 else 0

    # الأداء الشهري
    monthly_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant,
        date__gte=this_month,
        date__lte=today
    )
    monthly_completed = monthly_tasks.filter(is_completed=True).count()
    monthly_total = monthly_tasks.count()
    monthly_performance = (monthly_completed / monthly_total * 100) if monthly_total > 0 else 0

    # المهام الأخيرة
    recent_tasks = DailyTask.objects.filter(
        weekly_plan__consultant=consultant
    ).order_by('-date')[:10]

    context = {
        'consultant': consultant,
        'performance_data': performance_data,
        'completed_tasks': completed_tasks,
        'in_progress_tasks': in_progress_tasks,
        'delayed_tasks': delayed_tasks,
        'cancelled_tasks': cancelled_tasks,
        'avg_completion': avg_completion,
        'daily_performance': daily_performance,
        'weekly_performance': weekly_performance,
        'monthly_performance': monthly_performance,
        'recent_tasks': recent_tasks
    }

    return render(request, 'reports/consultant_performance.html', context)


# إضافة هذه الدوال إلى views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt


@login_required
def deliverable_approval_list(request):
    """عرض قائمة المخرجات للاعتماد"""
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لعرض هذه الصفحة')
        return redirect('dashboard')

    # فلترة المخرجات حسب الحالة
    status_filter = request.GET.get('status', 'all')
    project_filter = request.GET.get('project')
    consultant_filter = request.GET.get('consultant')

    deliverables = Deliverable.objects.all()

    if status_filter != 'all':
        deliverables = deliverables.filter(approval_status=status_filter)

    if project_filter:
        deliverables = deliverables.filter(
            activity__sub_axis__main_axis__project_id=project_filter
        )

    if consultant_filter:
        deliverables = deliverables.filter(executing_consultant_id=consultant_filter)

    # ترتيب حسب الأولوية
    deliverables = deliverables.select_related(
        'activity__sub_axis__main_axis__project',
        'executing_consultant',
        'approved_by'
    ).order_by('-submitted_for_approval', 'approval_status')

    # إحصائيات
    stats = {
        'total': Deliverable.objects.count(),
        'pending': Deliverable.objects.filter(approval_status='pending').count(),
        'approved': Deliverable.objects.filter(approval_status='approved').count(),
        'revision_requested': Deliverable.objects.filter(approval_status='revision_requested').count(),
        'under_revision': Deliverable.objects.filter(approval_status='under_revision').count(),
        'rejected': Deliverable.objects.filter(approval_status='rejected').count()
    }

    # الحصول على قوائم للفلاتر
    projects = Project.objects.all()
    consultants = User.objects.filter(user_type='consultant')

    context = {
        'deliverables': deliverables,
        'stats': stats,
        'projects': projects,
        'consultants': consultants,
        'current_status': status_filter,
        'current_project': project_filter,
        'current_consultant': consultant_filter
    }

    return render(request, 'deliverables/approval_list.html', context)



    # 7. تحديث دالة الاعتماد في views.py لإرسال إشعار تيليجرام
    # في consulting_app/views.py - تحديث دالة submit_deliverable_for_approval:


@login_required
def submit_deliverable_for_approval(request, deliverable_id):
        deliverable = get_object_or_404(Deliverable, id=deliverable_id)

        # التحقق من الصلاحيات
        if request.user != deliverable.executing_consultant:
            messages.error(request, 'ليس لديك صلاحية لتقديم هذا المخرج')
            return redirect('deliverable_details', deliverable_id=deliverable_id)

        # تقديم المخرج للاعتماد
        deliverable.submit_for_approval(user=request.user)

        # إرسال إشعار تيليجرام
        from telegram_bot import TelegramNotifier
        notifier = TelegramNotifier()

        # إرسال للمدراء الذين لديهم telegram_chat_id
        managers = User.objects.filter(
            user_type__in=['manager', 'admin'],
            telegram_chat_id__isnull=False
        ).exclude(telegram_chat_id='')

        for manager in managers:
            notifier.send_deliverable_approval_request(
                deliverable=deliverable,
                manager_chat_id=manager.telegram_chat_id
            )

        messages.success(request, 'تم تقديم المخرج للاعتماد بنجاح')
        return redirect('deliverable_details', deliverable_id=deliverable_id)

        #return redirect('project_detail', project_id=deliverable.activity.sub_axis.main_axis.project.id)


@login_required
def approve_deliverable(request, deliverable_id):
    """اعتماد المخرج"""
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية للاعتماد')
        return redirect('dashboard')

    deliverable = get_object_or_404(Deliverable, id=deliverable_id)

    if request.method == 'POST':
        action = request.POST.get('action')
        notes = request.POST.get('notes', '')

        if action == 'approve':
            # اعتماد المخرج
            deliverable.approve(request.user)

            # تسجيل في التاريخ
            DeliverableStatusHistory.objects.create(
                deliverable=deliverable,
                status='approved',
                changed_by=request.user,
                notes=notes or 'تم اعتماد المخرج'
            )

            messages.success(request, f'تم اعتماد المخرج "{deliverable.title}" بنجاح')

        elif action == 'revision':
            # طلب تعديل
            revision_notes = request.POST.get('revision_notes')
            if not revision_notes:
                messages.error(request, 'يرجى كتابة ملاحظات التعديل')
                return redirect('approve_deliverable', deliverable_id=deliverable_id)

            deliverable.request_revision(request.user, revision_notes)

            # تسجيل في التاريخ
            DeliverableStatusHistory.objects.create(
                deliverable=deliverable,
                status='revision_requested',
                changed_by=request.user,
                notes=revision_notes
            )

            messages.info(request, f'تم طلب تعديل على المخرج "{deliverable.title}"')

        elif action == 'reject':
            # رفض المخرج
            rejection_reason = request.POST.get('rejection_reason')
            if not rejection_reason:
                messages.error(request, 'يرجى كتابة سبب الرفض')
                return redirect('approve_deliverable', deliverable_id=deliverable_id)

            deliverable.reject(request.user, rejection_reason)

            # تسجيل في التاريخ
            DeliverableStatusHistory.objects.create(
                deliverable=deliverable,
                status='rejected',
                changed_by=request.user,
                notes=rejection_reason
            )

            messages.warning(request, f'تم رفض المخرج "{deliverable.title}"')

        return redirect('deliverable_approval_list')

    # عرض صفحة الاعتماد
    # الحصول على الملفات المرتبطة
    files = deliverable.deliverable_files.all().order_by('-version')

    # تاريخ الحالات
    status_history = deliverable.status_history.all()

    context = {
        'deliverable': deliverable,
        'files': files,
        'status_history': status_history
    }

    return render(request, 'deliverables/approve_deliverable.html', context)


@login_required
def start_deliverable_revision(request, deliverable_id):
    """بدء التعديل على المخرج"""
    deliverable = get_object_or_404(Deliverable, id=deliverable_id)

    # التحقق من الصلاحيات
    if deliverable.executing_consultant != request.user:
        messages.error(request, 'ليس لديك صلاحية للتعديل على هذا المخرج')
        return redirect('dashboard')

    # التحقق من الحالة
    if deliverable.approval_status != 'revision_requested':
        messages.warning(request, 'لا يمكن بدء التعديل على المخرج في حالته الحالية')
        return redirect('project_detail', project_id=deliverable.activity.sub_axis.main_axis.project.id)

    # بدء التعديل
    deliverable.start_revision()

    # تسجيل في التاريخ
    DeliverableStatusHistory.objects.create(
        deliverable=deliverable,
        status='under_revision',
        changed_by=request.user,
        notes='بدء العمل على التعديلات المطلوبة'
    )

    messages.success(request, 'تم بدء التعديل على المخرج')
    return redirect('project_detail', project_id=deliverable.activity.sub_axis.main_axis.project.id)


@login_required
def upload_deliverable_file(request, deliverable_id):
    """رفع ملف للمخرج"""
    deliverable = get_object_or_404(Deliverable, id=deliverable_id)

    # التحقق من الصلاحيات
    if deliverable.executing_consultant != request.user and request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية لرفع ملفات لهذا المخرج')
        return redirect('dashboard')

    if request.method == 'POST':
        file = request.FILES.get('file')
        title = request.POST.get('title')
        description = request.POST.get('description', '')

        if file and title:
            # حساب رقم الإصدار
            last_version = deliverable.deliverable_files.order_by('-version').first()
            new_version = (last_version.version + 1) if last_version else 1

            # إنشاء سجل الملف
            deliverable_file = DeliverableFile.objects.create(
                deliverable=deliverable,
                file=file,
                title=title,
                description=description,
                version=new_version,
                uploaded_by=request.user
            )

            messages.success(request, f'تم رفع الملف "{title}" بنجاح (الإصدار {new_version})')

            # إذا كان المخرج في حالة under_revision، يمكن إعادة تقديمه
            if deliverable.approval_status == 'under_revision':
                messages.info(request, 'يمكنك الآن إعادة تقديم المخرج للاعتماد')

            return redirect('project_detail', project_id=deliverable.activity.sub_axis.main_axis.project.id)
        else:
            messages.error(request, 'يرجى اختيار ملف وكتابة عنوان')

    return render(request, 'deliverables/upload_file.html', {
        'deliverable': deliverable
    })


@login_required
@csrf_exempt
def update_deliverable_file_status(request):
    """تحديث حالة ملف المخرج عبر AJAX"""
    if request.user.user_type not in ['admin', 'manager']:
        return JsonResponse({'error': 'غير مصرح'}, status=403)

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            file_id = data.get('file_id')
            status = data.get('status')
            notes = data.get('notes', '')

            file_obj = DeliverableFile.objects.get(id=file_id)

            # تحديث حالة الملف
            file_obj.file_status = status
            file_obj.reviewed_by = request.user
            file_obj.reviewed_at = timezone.now()
            file_obj.review_notes = notes
            file_obj.save()

            # إرسال إشعار للمستشار
            Note.objects.create(
                sender=request.user,
                recipient=file_obj.uploaded_by,
                subject=f'تحديث حالة الملف: {file_obj.title}',
                content=f'''تم تحديث حالة الملف:

الملف: {file_obj.title}
المخرج: {file_obj.deliverable.title}
الحالة الجديدة: {file_obj.get_file_status_display()}

{f"ملاحظات: {notes}" if notes else ""}'''
            )

            return JsonResponse({
                'success': True,
                'message': 'تم تحديث حالة الملف بنجاح'
            })

        except DeliverableFile.DoesNotExist:
            return JsonResponse({'error': 'الملف غير موجود'}, status=404)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)


@login_required
def deliverable_status_history(request, deliverable_id):
    """عرض تاريخ حالات المخرج"""
    deliverable = get_object_or_404(Deliverable, id=deliverable_id)

    # التحقق من الصلاحيات
    if (deliverable.executing_consultant != request.user and
            deliverable.main_responsible != request.user and
            request.user.user_type not in ['admin', 'manager']):
        messages.error(request, 'ليس لديك صلاحية لعرض هذه الصفحة')
        return redirect('dashboard')

    history = deliverable.status_history.all()

    return render(request, 'deliverables/status_history.html', {
        'deliverable': deliverable,
        'history': history
    })


@login_required
def consultant_deliverables(request):
    """عرض مخرجات المستشار"""
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين')
        return redirect('dashboard')

    # المخرجات التي يعمل عليها المستشار
    deliverables = Deliverable.objects.filter(
        Q(executing_consultant=request.user) |
        Q(main_responsible=request.user)
    ).select_related(
        'activity__sub_axis__main_axis__project'
    ).order_by('approval_status', 'end_date')

    # تصنيف المخرجات حسب الحالة
    deliverables_by_status = {
        'draft': deliverables.filter(approval_status='draft'),
        'pending': deliverables.filter(approval_status='pending'),
        'approved': deliverables.filter(approval_status='approved'),
        'revision_requested': deliverables.filter(approval_status='revision_requested'),
        'under_revision': deliverables.filter(approval_status='under_revision'),
        'rejected': deliverables.filter(approval_status='rejected')
    }

    context = {
        'deliverables': deliverables,
        'deliverables_by_status': deliverables_by_status
    }

    return render(request, 'consultant/my_deliverables.html', context)


# إضافة هذه الدوال إلى views.py

@login_required
def deliverable_details(request, deliverable_id):
    """عرض تفاصيل المخرج"""
    deliverable = get_object_or_404(Deliverable, id=deliverable_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant':
        if (request.user != deliverable.executing_consultant and
                request.user != deliverable.main_responsible and
                not deliverable.assistants.filter(assistant=request.user).exists()):
            messages.error(request, 'ليس لديك صلاحية لعرض هذا المخرج')
            return redirect('file_list')

    # الملفات المرتبطة
    files = deliverable.deliverable_files.all().order_by('-version', '-uploaded_at')

    # تاريخ الحالات
    status_history = deliverable.status_history.all()

    # حساب معلومات إضافية
    project = deliverable.activity.sub_axis.main_axis.project

    # الأيام المتبقية
    today = timezone.now().date()
    days_remaining = (deliverable.end_date - today).days if deliverable.end_date > today else 0

    # التقدم الزمني
    total_days = (deliverable.end_date - deliverable.start_date).days
    elapsed_days = (today - deliverable.start_date).days if today > deliverable.start_date else 0
    time_progress = (elapsed_days / total_days * 100) if total_days > 0 else 0

    context = {
        'deliverable': deliverable,
        'project': project,
        'files': files,
        'status_history': status_history,
        'days_remaining': days_remaining,
        'time_progress': time_progress,
        'can_edit': request.user in [deliverable.executing_consultant,
                                     deliverable.main_responsible] or request.user.user_type in ['admin', 'manager'],
        'can_approve': request.user.user_type in ['admin', 'manager'] and deliverable.approval_status == 'pending',
        'can_submit': request.user == deliverable.executing_consultant and deliverable.approval_status in ['draft',
                                                                                                           'under_revision'],
    }

    return render(request, 'deliverables/deliverable_details.html', context)


@login_required
def export_deliverables(request):
    """تصدير المخرجات إلى Excel أو CSV"""
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية للتصدير')
        return redirect('file_list')

    format_type = request.GET.get('format', 'excel')

    # تطبيق نفس الفلاتر من صفحة القائمة
    status_filter = request.GET.get('status', 'all')
    project_filter = request.GET.get('project')
    consultant_filter = request.GET.get('consultant')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    # البدء بجميع المخرجات
    deliverables = Deliverable.objects.all()

    # تطبيق الفلاتر
    if status_filter != 'all':
        deliverables = deliverables.filter(approval_status=status_filter)

    if project_filter:
        deliverables = deliverables.filter(
            activity__sub_axis__main_axis__project_id=project_filter
        )

    if consultant_filter:
        deliverables = deliverables.filter(executing_consultant_id=consultant_filter)

    if date_from:
        deliverables = deliverables.filter(last_status_update__gte=date_from)

    if date_to:
        deliverables = deliverables.filter(last_status_update__lte=date_to)

    # الترتيب
    deliverables = deliverables.select_related(
        'activity__sub_axis__main_axis__project',
        'executing_consultant',
        'approved_by'
    ).order_by('activity__sub_axis__main_axis__project', 'approval_status')

    if format_type == 'csv':
        import csv
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="deliverables_export.csv"'
        response.write('\ufeff')  # BOM for UTF-8

        writer = csv.writer(response)
        writer.writerow([
            'المشروع', 'المحور الرئيسي', 'المحور الفرعي', 'النشاط',
            'المخرج', 'الوزن%', 'المستشار المنفذ', 'المسؤول الرئيسي',
            'نسبة الإنجاز%', 'الحالة', 'تاريخ البداية', 'تاريخ النهاية',
            'تاريخ الاعتماد', 'معتمد من', 'عدد الملفات'
        ])

        for d in deliverables:
            writer.writerow([
                d.activity.sub_axis.main_axis.project.title,
                d.activity.sub_axis.main_axis.title,
                d.activity.sub_axis.title,
                d.activity.title,
                d.title,
                d.weight,
                d.executing_consultant.get_full_name(),
                d.main_responsible.get_full_name(),
                d.completion_percentage,
                d.get_approval_status_display(),
                d.start_date,
                d.end_date,
                d.approval_date if d.approval_date else '',
                d.approved_by.get_full_name() if d.approved_by else '',
                d.deliverable_files.count()
            ])

        return response

    else:  # Excel
        import openpyxl
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from django.http import HttpResponse

        wb = Workbook()
        ws = wb.active
        ws.title = 'المخرجات'

        # العناوين
        headers = [
            'المشروع', 'المحور الرئيسي', 'المحور الفرعي', 'النشاط',
            'المخرج', 'الوزن%', 'المستشار المنفذ', 'المسؤول الرئيسي',
            'نسبة الإنجاز%', 'الحالة', 'تاريخ البداية', 'تاريخ النهاية',
            'تاريخ الاعتماد', 'معتمد من', 'عدد الملفات', 'ملاحظات'
        ]

        # تنسيق العناوين
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="667EEA", end_color="667EEA", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        # البيانات
        for row_num, d in enumerate(deliverables, 2):
            ws.cell(row=row_num, column=1, value=d.activity.sub_axis.main_axis.project.title)
            ws.cell(row=row_num, column=2, value=d.activity.sub_axis.main_axis.title)
            ws.cell(row=row_num, column=3, value=d.activity.sub_axis.title)
            ws.cell(row=row_num, column=4, value=d.activity.title)
            ws.cell(row=row_num, column=5, value=d.title)
            ws.cell(row=row_num, column=6, value=d.weight)
            ws.cell(row=row_num, column=7, value=d.executing_consultant.get_full_name())
            ws.cell(row=row_num, column=8, value=d.main_responsible.get_full_name())
            ws.cell(row=row_num, column=9, value=d.completion_percentage)

            # تلوين حسب الحالة
            status_cell = ws.cell(row=row_num, column=10, value=d.get_approval_status_display())
            if d.approval_status == 'approved':
                status_cell.fill = PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid")
            elif d.approval_status == 'pending':
                status_cell.fill = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid")
            elif d.approval_status == 'rejected':
                status_cell.fill = PatternFill(start_color="F8D7DA", end_color="F8D7DA", fill_type="solid")

            ws.cell(row=row_num, column=11, value=d.start_date.strftime('%Y-%m-%d'))
            ws.cell(row=row_num, column=12, value=d.end_date.strftime('%Y-%m-%d'))
            ws.cell(row=row_num, column=13, value=d.approval_date.strftime('%Y-%m-%d') if d.approval_date else '')
            ws.cell(row=row_num, column=14, value=d.approved_by.get_full_name() if d.approved_by else '')
            ws.cell(row=row_num, column=15, value=d.deliverable_files.count())
            ws.cell(row=row_num, column=16, value=d.revision_notes or d.rejection_reason or '')

        # ضبط عرض الأعمدة
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width

        # الاستجابة
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="deliverables_export.xlsx"'
        wb.save(response)

        return response


# تحديث دالة download_file الأصلية للتوافق
@login_required
def download_file(request, file_id):
    """دالة للتوافق مع الكود القديم - تحويل إلى DeliverableFile"""
    # محاولة البحث في UploadedFile أولاً (للتوافق القديم)
    try:
        old_file = UploadedFile.objects.get(id=file_id)
        response = HttpResponse(old_file.file.read(), content_type='application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{old_file.title}"'
        return response
    except UploadedFile.DoesNotExist:
        pass

    # البحث في DeliverableFile
    try:
        new_file = DeliverableFile.objects.get(id=file_id)
        return download_deliverable_file(request, file_id)
    except DeliverableFile.DoesNotExist:
        messages.error(request, 'الملف غير موجود')
        return redirect('file_list')


# إضافة هذه الدوال إلى views.py

@login_required
def deliverable_details(request, deliverable_id):
    """عرض تفاصيل المخرج"""
    deliverable = get_object_or_404(Deliverable, id=deliverable_id)

    # التحقق من الصلاحيات
    if request.user.user_type == 'consultant':
        if (request.user != deliverable.executing_consultant and
                request.user != deliverable.main_responsible and
                not deliverable.assistants.filter(assistant=request.user).exists()):
            messages.error(request, 'ليس لديك صلاحية لعرض هذا المخرج')
            return redirect('file_list')

    # الملفات المرتبطة
    files = deliverable.deliverable_files.all().order_by('-version', '-uploaded_at')

    # تاريخ الحالات
    status_history = deliverable.status_history.all()

    # حساب معلومات إضافية
    project = deliverable.activity.sub_axis.main_axis.project

    # الأيام المتبقية
    today = timezone.now().date()
    days_remaining = (deliverable.end_date - today).days if deliverable.end_date > today else 0
    days_overdue = abs((deliverable.end_date - today).days) if deliverable.end_date < today else 0

    # التقدم الزمني
    total_days = (deliverable.end_date - deliverable.start_date).days
    elapsed_days = (today - deliverable.start_date).days if today > deliverable.start_date else 0
    time_progress = (elapsed_days / total_days * 100) if total_days > 0 else 0

    context = {
        'deliverable': deliverable,
        'project': project,
        'files': files,
        'status_history': status_history,
        'days_remaining': days_remaining,
        'days_overdue': days_overdue,
        'time_progress': time_progress,
        'can_edit': request.user in [deliverable.executing_consultant,
                                     deliverable.main_responsible] or request.user.user_type in ['admin', 'manager'],
        'can_approve': request.user.user_type in ['admin', 'manager'] and deliverable.approval_status == 'pending',
        'can_submit': request.user == deliverable.executing_consultant and deliverable.approval_status in ['draft',
                                                                                                           'under_revision'],
    }

    return render(request, 'deliverables/deliverable_details.html', context)


@login_required
def export_deliverables(request):
    """تصدير المخرجات إلى Excel أو CSV"""
    if request.user.user_type not in ['admin', 'manager']:
        messages.error(request, 'ليس لديك صلاحية للتصدير')
        return redirect('file_list')

    format_type = request.GET.get('format', 'excel')

    # تطبيق نفس الفلاتر من صفحة القائمة
    status_filter = request.GET.get('status', 'all')
    project_filter = request.GET.get('project')
    consultant_filter = request.GET.get('consultant')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    # البدء بجميع المخرجات
    deliverables = Deliverable.objects.all()

    # تطبيق الفلاتر
    if status_filter != 'all':
        deliverables = deliverables.filter(approval_status=status_filter)

    if project_filter:
        deliverables = deliverables.filter(
            activity__sub_axis__main_axis__project_id=project_filter
        )

    if consultant_filter:
        deliverables = deliverables.filter(executing_consultant_id=consultant_filter)

    if date_from:
        deliverables = deliverables.filter(last_status_update__gte=date_from)

    if date_to:
        deliverables = deliverables.filter(last_status_update__lte=date_to)

    # الترتيب
    deliverables = deliverables.select_related(
        'activity__sub_axis__main_axis__project',
        'executing_consultant',
        'approved_by'
    ).order_by('activity__sub_axis__main_axis__project', 'approval_status')

    if format_type == 'csv':
        import csv
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="deliverables_export.csv"'
        response.write('\ufeff')  # BOM for UTF-8

        writer = csv.writer(response)
        writer.writerow([
            'المشروع', 'المحور الرئيسي', 'المحور الفرعي', 'النشاط',
            'المخرج', 'الوزن%', 'المستشار المنفذ', 'المسؤول الرئيسي',
            'نسبة الإنجاز%', 'الحالة', 'تاريخ البداية', 'تاريخ النهاية',
            'تاريخ الاعتماد', 'معتمد من', 'عدد الملفات'
        ])

        for d in deliverables:
            writer.writerow([
                d.activity.sub_axis.main_axis.project.title,
                d.activity.sub_axis.main_axis.title,
                d.activity.sub_axis.title,
                d.activity.title,
                d.title,
                d.weight,
                d.executing_consultant.get_full_name(),
                d.main_responsible.get_full_name(),
                d.completion_percentage,
                d.get_approval_status_display(),
                d.start_date,
                d.end_date,
                d.approval_date if d.approval_date else '',
                d.approved_by.get_full_name() if d.approved_by else '',
                d.deliverable_files.count()
            ])

        return response

    else:  # Excel
        import openpyxl
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from django.http import HttpResponse

        wb = Workbook()
        ws = wb.active
        ws.title = 'المخرجات'

        # العناوين
        headers = [
            'المشروع', 'المحور الرئيسي', 'المحور الفرعي', 'النشاط',
            'المخرج', 'الوزن%', 'المستشار المنفذ', 'المسؤول الرئيسي',
            'نسبة الإنجاز%', 'الحالة', 'تاريخ البداية', 'تاريخ النهاية',
            'تاريخ الاعتماد', 'معتمد من', 'عدد الملفات', 'ملاحظات'
        ]

        # تنسيق العناوين
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="667EEA", end_color="667EEA", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        # البيانات
        for row_num, d in enumerate(deliverables, 2):
            ws.cell(row=row_num, column=1, value=d.activity.sub_axis.main_axis.project.title)
            ws.cell(row=row_num, column=2, value=d.activity.sub_axis.main_axis.title)
            ws.cell(row=row_num, column=3, value=d.activity.sub_axis.title)
            ws.cell(row=row_num, column=4, value=d.activity.title)
            ws.cell(row=row_num, column=5, value=d.title)
            ws.cell(row=row_num, column=6, value=d.weight)
            ws.cell(row=row_num, column=7, value=d.executing_consultant.get_full_name())
            ws.cell(row=row_num, column=8, value=d.main_responsible.get_full_name())
            ws.cell(row=row_num, column=9, value=d.completion_percentage)

            # تلوين حسب الحالة
            status_cell = ws.cell(row=row_num, column=10, value=d.get_approval_status_display())
            if d.approval_status == 'approved':
                status_cell.fill = PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid")
            elif d.approval_status == 'pending':
                status_cell.fill = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid")
            elif d.approval_status == 'rejected':
                status_cell.fill = PatternFill(start_color="F8D7DA", end_color="F8D7DA", fill_type="solid")

            ws.cell(row=row_num, column=11, value=d.start_date.strftime('%Y-%m-%d'))
            ws.cell(row=row_num, column=12, value=d.end_date.strftime('%Y-%m-%d'))
            ws.cell(row=row_num, column=13, value=d.approval_date.strftime('%Y-%m-%d') if d.approval_date else '')
            ws.cell(row=row_num, column=14, value=d.approved_by.get_full_name() if d.approved_by else '')
            ws.cell(row=row_num, column=15, value=d.deliverable_files.count())
            ws.cell(row=row_num, column=16, value=d.revision_notes or d.rejection_reason or '')

        # ضبط عرض الأعمدة
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width

        # الاستجابة
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="deliverables_export.xlsx"'
        wb.save(response)

        return response


# تحديث دالة download_file الأصلية للتوافق
@login_required
def download_file(request, file_id):
    """دالة للتوافق مع الكود القديم - تحويل إلى DeliverableFile"""
    # محاولة البحث في UploadedFile أولاً (للتوافق القديم)
    try:
        old_file = UploadedFile.objects.get(id=file_id)
        response = HttpResponse(old_file.file.read(), content_type='application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{old_file.title}"'
        return response
    except UploadedFile.DoesNotExist:
        pass

    # البحث في DeliverableFile
    try:
        new_file = DeliverableFile.objects.get(id=file_id)
        return download_deliverable_file(request, file_id)
    except DeliverableFile.DoesNotExist:
        messages.error(request, 'الملف غير موجود')
        return redirect('file_list')


@login_required
def consultant_projects(request):
    """عرض جميع المشاريع المعينة للمستشار"""

    # التحقق من أن المستخدم مستشار
    if request.user.user_type != 'consultant':
        messages.error(request, 'هذه الصفحة مخصصة للمستشارين فقط')
        return redirect('dashboard')

    # الحصول على جميع المشاريع المعينة للمستشار
    # المشاريع التي المستشار مسؤول عنها مباشرة
    direct_projects = Project.objects.filter(consultant=request.user)

    # المشاريع التي المستشار منفذ أو مسؤول رئيسي فيها عبر المخرجات
    deliverable_projects = Project.objects.filter(
        Q(main_axes__sub_axes__activities__deliverables__executing_consultant=request.user) |
        Q(main_axes__sub_axes__activities__deliverables__main_responsible=request.user) |
        Q(main_axes__sub_axes__activities__deliverables__assistants__assistant=request.user)
    ).exclude(consultant=request.user).distinct()

    # دمج جميع المشاريع بطريقة صحيحة
    all_project_ids = set()
    all_project_ids.update(direct_projects.values_list('id', flat=True))
    all_project_ids.update(deliverable_projects.values_list('id', flat=True))

    all_projects = Project.objects.filter(id__in=all_project_ids).select_related('organization', 'consultant')

    # إحصائيات لكل مشروع
    projects_data = []
    for project in all_projects:
        # حساب نسبة الإنجاز الكلية للمشروع
        project_completion = project.get_completion_percentage()

        # المخرجات الخاصة بالمستشار في هذا المشروع
        my_deliverables = Deliverable.objects.filter(
            activity__sub_axis__main_axis__project=project
        ).filter(
            Q(executing_consultant=request.user) |
            Q(main_responsible=request.user) |
            Q(assistants__assistant=request.user)
        ).distinct()

        # إحصائيات المخرجات
        total_my_deliverables = my_deliverables.count()
        completed_my_deliverables = my_deliverables.filter(completion_percentage=100).count()
        pending_my_deliverables = my_deliverables.filter(completion_percentage=0).count()
        in_progress_my_deliverables = my_deliverables.filter(
            completion_percentage__gt=0,
            completion_percentage__lt=100
        ).count()

        # المخرجات التي تحتاج اعتماد
        pending_approval = my_deliverables.filter(approval_status='pending').count()
        revision_requested = my_deliverables.filter(approval_status='revision_requested').count()

        # حساب متوسط إنجاز المستشار في هذا المشروع
        from django.db.models import Avg
        avg_my_completion = my_deliverables.aggregate(
            avg_completion=Avg('completion_percentage')
        )['avg_completion'] or 0

        # الأيام المتبقية للمشروع
        today = timezone.now().date()
        days_remaining = (project.end_date - today).days if project.end_date > today else 0
        is_overdue = days_remaining < 0
        days_overdue = abs(days_remaining) if is_overdue else 0

        # حساب التقدم الزمني
        total_days = (project.end_date - project.start_date).days
        elapsed_days = (today - project.start_date).days if today > project.start_date else 0
        time_progress = (elapsed_days / total_days * 100) if total_days > 0 else 0

        # دور المستشار في المشروع
        role = []
        is_primary = False

        if project.consultant == request.user:
            role.append('مستشار رئيسي')
            is_primary = True

        if my_deliverables.filter(executing_consultant=request.user).exists():
            role.append('منفذ')
        if my_deliverables.filter(main_responsible=request.user).exists():
            role.append('مسؤول رئيسي')
        if my_deliverables.filter(assistants__assistant=request.user).exists():
            role.append('مساند')

        # إذا لم يكن له دور محدد في المخرجات ولكنه المستشار الرئيسي
        if not role and is_primary:
            role = ['مستشار رئيسي']
        elif not role:
            role = ['مشارك']

        projects_data.append({
            'project': project,
            'completion': project_completion,
            'my_completion': avg_my_completion,
            'color': get_indicator_color(project_completion),
            'my_color': get_indicator_color(avg_my_completion),
            'total_deliverables': total_my_deliverables,
            'completed_deliverables': completed_my_deliverables,
            'pending_deliverables': pending_my_deliverables,
            'in_progress_deliverables': in_progress_my_deliverables,
            'pending_approval': pending_approval,
            'revision_requested': revision_requested,
            'days_remaining': days_remaining,
            'days_overdue': days_overdue,
            'is_overdue': is_overdue,
            'time_progress': time_progress,
            'role': ' / '.join(role),
            'is_primary': is_primary
        })

    # ترتيب المشاريع (المشاريع الرئيسية أولاً، ثم حسب نسبة الإنجاز)
    projects_data.sort(key=lambda x: (not x['is_primary'], -x['my_completion']))

    # إحصائيات عامة
    total_projects = len(projects_data)
    primary_projects = direct_projects.count()
    participating_projects = deliverable_projects.count()

    # حساب متوسط الإنجاز الكلي
    avg_completion = sum(p['my_completion'] for p in projects_data) / total_projects if total_projects > 0 else 0

    context = {
        'projects_data': projects_data,
        'total_projects': total_projects,
        'primary_projects': primary_projects,
        'participating_projects': participating_projects,
        'avg_completion': avg_completion,
        'avg_color': get_indicator_color(avg_completion)
    }

    return render(request, 'consultant/my_projects.html', context)


@login_required
def file_list(request):
    """عرض قائمة المخرجات والملفات مع حالات الاعتماد"""

    # الحصول على الفلاتر من الطلب
    status_filter = request.GET.get('status', 'all')
    project_filter = request.GET.get('project')
    consultant_filter = request.GET.get('consultant')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    search_query = request.GET.get('search', '')

    # البدء بجميع المخرجات أو المخرجات الخاصة بالمستشار
    if request.user.user_type == 'consultant':
        # المستشار يرى فقط مخرجاته
        deliverables = Deliverable.objects.filter(
            Q(executing_consultant=request.user) |
            Q(main_responsible=request.user) |
            Q(assistants__assistant=request.user)
        ).distinct()
    else:
        # المدير والأدمن يرون جميع المخرجات
        deliverables = Deliverable.objects.all()

    # تطبيق الفلاتر على المخرجات
    if status_filter != 'all':
        deliverables = deliverables.filter(approval_status=status_filter)

    if project_filter:
        deliverables = deliverables.filter(
            activity__sub_axis__main_axis__project_id=project_filter
        )

    if consultant_filter and request.user.user_type != 'consultant':
        deliverables = deliverables.filter(executing_consultant_id=consultant_filter)

    if date_from:
        try:
            from datetime import datetime
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            deliverables = deliverables.filter(
                Q(submitted_for_approval__gte=date_from_obj) |
                Q(last_status_update__gte=date_from_obj)
            )
        except:
            pass

    if date_to:
        try:
            from datetime import datetime
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            deliverables = deliverables.filter(
                Q(submitted_for_approval__lte=date_to_obj) |
                Q(last_status_update__lte=date_to_obj)
            )
        except:
            pass

    if search_query:
        deliverables = deliverables.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(activity__title__icontains=search_query) |
            Q(activity__sub_axis__title__icontains=search_query) |
            Q(activity__sub_axis__main_axis__title__icontains=search_query)
        )

    # الترتيب والعلاقات للمخرجات
    deliverables = deliverables.select_related(
        'activity__sub_axis__main_axis__project',
        'executing_consultant',
        'main_responsible',
        'approved_by',
        'revision_requested_by'
    ).prefetch_related(
        'deliverable_files',
        'assistants__assistant',
        'status_history'
    ).order_by('-last_status_update', 'approval_status')

    # إحصائيات عامة للمخرجات
    if request.user.user_type == 'consultant':
        # إحصائيات المستشار
        base_query = Deliverable.objects.filter(
            Q(executing_consultant=request.user) |
            Q(main_responsible=request.user) |
            Q(assistants__assistant=request.user)
        ).distinct()
    else:
        base_query = Deliverable.objects.all()

    stats = {
        'total_files': base_query.count(),
        'draft': base_query.filter(approval_status='draft').count(),
        'pending_files': base_query.filter(approval_status='pending').count(),
        'approved_files': base_query.filter(approval_status='approved').count(),
        'revision_requested': base_query.filter(approval_status='revision_requested').count(),
        'under_revision': base_query.filter(approval_status='under_revision').count(),
        'rejected_files': base_query.filter(approval_status='rejected').count(),
    }

    # حساب نسب الإحصائيات
    if stats['total_files'] > 0:
        stats['approved_percentage'] = round((stats['approved_files'] / stats['total_files']) * 100, 1)
        stats['pending_percentage'] = round((stats['pending_files'] / stats['total_files']) * 100, 1)
        stats['revision_percentage'] = round(
            ((stats['revision_requested'] + stats['under_revision']) / stats['total_files']) * 100, 1
        )
    else:
        stats['approved_percentage'] = 0
        stats['pending_percentage'] = 0
        stats['revision_percentage'] = 0

    # إعداد البيانات لجدول المخرجات
    files_data = []
    for deliverable in deliverables:
        # الحصول على آخر ملف مرفوع للمخرج
        latest_file = deliverable.deliverable_files.order_by('-version', '-uploaded_at').first()

        # حساب الأيام منذ آخر تحديث
        days_since_update = (
                    timezone.now() - deliverable.last_status_update).days if deliverable.last_status_update else 0

        # حساب الأيام المتبقية أو المتأخرة
        today = timezone.now().date()
        days_remaining = (deliverable.end_date - today).days if deliverable.end_date else 0
        is_overdue = days_remaining < 0
        days_overdue = abs(days_remaining) if is_overdue else 0

        # تحديد مستوى الأولوية
        priority_level = 'normal'
        if deliverable.approval_status == 'pending' and days_since_update > 3:
            priority_level = 'high'
        elif deliverable.approval_status == 'revision_requested' and days_since_update > 5:
            priority_level = 'urgent'
        elif is_overdue and deliverable.approval_status != 'approved':
            priority_level = 'urgent'

        file_data = {
            'id': deliverable.id,
            'deliverable': deliverable,
            'title': deliverable.title,
            'project': deliverable.activity.sub_axis.main_axis.project,
            'main_axis': deliverable.activity.sub_axis.main_axis,
            'sub_axis': deliverable.activity.sub_axis,
            'activity': deliverable.activity,
            'executing_consultant': deliverable.executing_consultant,
            'main_responsible': deliverable.main_responsible,
            'assistants': deliverable.assistants.all(),
            'approval_status': deliverable.approval_status,
            'approval_status_display': deliverable.get_approval_status_display(),
            'submitted_for_approval': deliverable.submitted_for_approval,
            'approved_by': deliverable.approved_by,
            'approval_date': deliverable.approval_date,
            'revision_requested_by': deliverable.revision_requested_by,
            'revision_notes': deliverable.revision_notes,
            'rejection_reason': deliverable.rejection_reason,
            'last_status_update': deliverable.last_status_update,
            'completion_percentage': deliverable.completion_percentage,
            'weight': deliverable.weight,
            'latest_file': latest_file,
            'files_count': deliverable.deliverable_files.count(),
            'days_since_update': days_since_update,
            'days_remaining': days_remaining,
            'is_overdue': is_overdue,
            'days_overdue': days_overdue,
            'priority_level': priority_level,
            'can_edit': request.user in [deliverable.executing_consultant,
                                         deliverable.main_responsible] or request.user.user_type in ['admin',
                                                                                                     'manager'],
            'can_approve': request.user.user_type in ['admin', 'manager'] and deliverable.approval_status == 'pending',
            'can_submit': request.user == deliverable.executing_consultant and deliverable.approval_status in ['draft',
                                                                                                               'under_revision'],
            'can_start_revision': request.user == deliverable.executing_consultant and deliverable.approval_status == 'revision_requested',
        }

        files_data.append(file_data)

    # التصفح (Pagination) للمخرجات
    from django.core.paginator import Paginator
    paginator = Paginator(files_data, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # ============= جلب الملفات المرفوعة الفعلية من قاعدة البيانات =============

    # 1. جلب ملفات UploadedFile (ملفات المهام اليومية)
    if request.user.user_type == 'consultant':
        # المستشار يرى ملفاته فقط
        uploaded_files_query = UploadedFile.objects.filter(
            daily_task__weekly_plan__consultant=request.user
        ).select_related(
            'daily_task__weekly_plan__consultant',
            'daily_task__deliverable__activity__sub_axis__main_axis__project'
        )
    else:
        # المدير يرى جميع الملفات
        uploaded_files_query = UploadedFile.objects.all().select_related(
            'daily_task__weekly_plan__consultant',
            'daily_task__deliverable__activity__sub_axis__main_axis__project'
        )

    # 2. جلب ملفات DeliverableFile (ملفات المخرجات المباشرة)
    if request.user.user_type == 'consultant':
        deliverable_files_query = DeliverableFile.objects.filter(
            Q(deliverable__executing_consultant=request.user) |
            Q(deliverable__main_responsible=request.user) |
            Q(uploaded_by=request.user) |
            Q(deliverable__assistants__assistant=request.user)
        ).distinct().select_related(
            'deliverable__activity__sub_axis__main_axis__project',
            'uploaded_by',
            'reviewed_by'
        )
    else:
        deliverable_files_query = DeliverableFile.objects.all().select_related(
            'deliverable__activity__sub_axis__main_axis__project',
            'uploaded_by',
            'reviewed_by'
        )

    # تطبيق الفلاتر على الملفات المرفوعة
    if project_filter:
        uploaded_files_query = uploaded_files_query.filter(
            daily_task__deliverable__activity__sub_axis__main_axis__project_id=project_filter
        )
        deliverable_files_query = deliverable_files_query.filter(
            deliverable__activity__sub_axis__main_axis__project_id=project_filter
        )

    if consultant_filter and request.user.user_type != 'consultant':
        uploaded_files_query = uploaded_files_query.filter(
            daily_task__weekly_plan__consultant_id=consultant_filter
        )
        deliverable_files_query = deliverable_files_query.filter(
            Q(deliverable__executing_consultant_id=consultant_filter) |
            Q(uploaded_by_id=consultant_filter)
        )

    if date_from:
        try:
            from datetime import datetime
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            uploaded_files_query = uploaded_files_query.filter(uploaded_at__gte=date_from_obj)
            deliverable_files_query = deliverable_files_query.filter(uploaded_at__gte=date_from_obj)
        except:
            pass

    if date_to:
        try:
            from datetime import datetime
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            uploaded_files_query = uploaded_files_query.filter(uploaded_at__lte=date_to_obj)
            deliverable_files_query = deliverable_files_query.filter(uploaded_at__lte=date_to_obj)
        except:
            pass

    if search_query:
        uploaded_files_query = uploaded_files_query.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(daily_task__title__icontains=search_query)
        )
        deliverable_files_query = deliverable_files_query.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(deliverable__title__icontains=search_query)
        )

    # معالجة الملفات المرفوعة لإضافة معلومات إضافية
    processed_uploaded_files = []

    # معالجة ملفات UploadedFile
    for file in uploaded_files_query.order_by('-uploaded_at')[:50]:
        file_ext = ''
        file_size = 0
        file_icon = 'alt'

        if file.file:
            try:
                file_ext = file.file.name.split('.')[-1].lower()
                file_size = file.file.size
                file_icon = get_file_icon(file.file.name)
            except:
                pass

        # الحصول على المشروع من خلال المخرج
        project = None
        if file.daily_task and file.daily_task.deliverable:
            project = file.daily_task.deliverable.activity.sub_axis.main_axis.project

        file_data = {
            'id': file.id,
            'title': file.title,
            'description': file.description,
            'file': file.file,
            'file_ext': file_ext,
            'file_size': file_size,
            'file_icon': file_icon,
            'file_type': file_ext,
            'daily_task': file.daily_task,
            'deliverable': file.daily_task.deliverable if file.daily_task else None,
            'project': project,
            'uploaded_at': file.uploaded_at,
            'uploaded_by': file.daily_task.weekly_plan.consultant if file.daily_task else None,
            'approval_status': 'uploaded',
            'can_delete': request.user == file.daily_task.weekly_plan.consultant or request.user.user_type in ['admin',
                                                                                                               'manager'] if file.daily_task else False,
            'source': 'uploaded_file'
        }
        processed_uploaded_files.append(file_data)

    # معالجة ملفات DeliverableFile
    for file in deliverable_files_query.order_by('-uploaded_at')[:50]:
        file_ext = ''
        file_size = 0
        file_icon = 'alt'

        if file.file:
            try:
                file_ext = file.file.name.split('.')[-1].lower()
                file_size = file.file.size
                file_icon = get_file_icon(file.file.name)
            except:
                pass

        # الحصول على المشروع
        project = file.deliverable.activity.sub_axis.main_axis.project if file.deliverable else None

        # تحديد حالة الاعتماد
        approval_status = 'uploaded'
        if hasattr(file, 'file_status'):
            approval_status = file.file_status

        file_data = {
            'id': file.id,
            'title': file.title,
            'description': file.description,
            'file': file.file,
            'file_ext': file_ext,
            'file_size': file_size,
            'file_icon': file_icon,
            'file_type': file_ext,
            'daily_task': None,
            'deliverable': file.deliverable,
            'project': project,
            'uploaded_at': file.uploaded_at,
            'uploaded_by': file.uploaded_by,
            'approval_status': approval_status,
            'reviewed_by': file.reviewed_by if hasattr(file, 'reviewed_by') else None,
            'version': file.version,
            'can_delete': request.user == file.uploaded_by or request.user.user_type in ['admin', 'manager'],
            'source': 'deliverable_file'
        }
        processed_uploaded_files.append(file_data)

    # ترتيب الملفات حسب تاريخ الرفع
    processed_uploaded_files.sort(key=lambda x: x['uploaded_at'], reverse=True)

    # Pagination للملفات المرفوعة
    files_paginator = Paginator(processed_uploaded_files, 20)
    files_page_number = request.GET.get('files_page')
    uploaded_files_page = files_paginator.get_page(files_page_number)

    # الحصول على قوائم للفلاتر
    if request.user.user_type == 'consultant':
        # المستشار يرى فقط مشاريعه
        projects = Project.objects.filter(
            Q(consultant=request.user) |
            Q(main_axes__sub_axes__activities__deliverables__executing_consultant=request.user) |
            Q(main_axes__sub_axes__activities__deliverables__main_responsible=request.user) |
            Q(main_axes__sub_axes__activities__deliverables__assistants__assistant=request.user)
        ).distinct().order_by('title')

        consultants = [request.user]
    else:
        projects = Project.objects.all().order_by('title')
        consultants = User.objects.filter(user_type='consultant').order_by('first_name', 'last_name')

    # الحالات المتاحة
    approval_statuses = [
        ('draft', 'مسودة'),
        ('pending', 'بانتظار الاعتماد'),
        ('approved', 'معتمد'),
        ('revision_requested', 'طلب تعديل'),
        ('under_revision', 'جاري التعديل'),
        ('rejected', 'مرفوض')
    ]

    # حساب إحصائيات الملفات المرفوعة
    total_uploaded_files = uploaded_files_query.count() + deliverable_files_query.count()

    context = {
        'files': page_obj,
        'page_obj': page_obj,
        'stats': stats,
        'projects': projects,
        'consultants': consultants,
        'approval_statuses': approval_statuses,
        'current_status': status_filter,
        'current_project': project_filter,
        'current_consultant': consultant_filter,
        'date_from': date_from,
        'date_to': date_to,
        'search_query': search_query,
        'uploaded_files': uploaded_files_page,
        'uploaded_files_page': uploaded_files_page,
        'uploaded_files_paginator': files_paginator,
        'uploaded_files_count': total_uploaded_files,
    }

    return render(request, 'files/file_list.html', context)


def get_file_icon(filename):
    """تحديد أيقونة الملف حسب الامتداد"""
    if not filename:
        return 'alt'

    ext = filename.split('.')[-1].lower() if '.' in filename else ''

    icon_mapping = {
        'pdf': 'pdf',
        'doc': 'word',
        'docx': 'word',
        'xls': 'excel',
        'xlsx': 'excel',
        'ppt': 'powerpoint',
        'pptx': 'powerpoint',
        'jpg': 'image',
        'jpeg': 'image',
        'png': 'image',
        'gif': 'image',
        'zip': 'archive',
        'rar': 'archive',
        '7z': 'archive',
        'mp4': 'video',
        'avi': 'video',
        'mp3': 'audio',
        'wav': 'audio',
        'txt': 'alt',
        'csv': 'table'
    }

    return icon_mapping.get(ext, 'alt')


from django.contrib.auth.decorators import login_required


@login_required
def api_unread_notes_count(request):
    """API endpoint للحصول على عدد الملاحظات غير المقروءة"""
    count = Note.objects.filter(
        recipient=request.user,
        is_read=False
    ).count()

    return JsonResponse({'count': count})


@login_required
def api_recent_notes(request):
    """API endpoint للحصول على آخر الملاحظات"""
    notes = Note.objects.filter(
        recipient=request.user
    ).order_by('-created_at')[:5]

    notes_data = []
    for note in notes:
        # حساب الوقت المنقضي
        time_diff = timezone.now() - note.created_at
        if time_diff.days > 0:
            time_ago = f'منذ {time_diff.days} يوم'
        elif time_diff.seconds > 3600:
            hours = time_diff.seconds // 3600
            time_ago = f'منذ {hours} ساعة'
        elif time_diff.seconds > 60:
            minutes = time_diff.seconds // 60
            time_ago = f'منذ {minutes} دقيقة'
        else:
            time_ago = 'الآن'

        notes_data.append({
            'id': note.id,
            'sender': note.sender.get_full_name() or note.sender.username,
            'subject': note.subject[:50] + '...' if len(note.subject) > 50 else note.subject,
            'is_read': note.is_read,
            'time_ago': time_ago
        })

    return JsonResponse({'notes': notes_data})


@login_required
@csrf_exempt
def api_mark_all_notes_read(request):
    """API endpoint لتحديد جميع الملاحظات كمقروءة"""
    if request.method == 'POST':
        Note.objects.filter(
            recipient=request.user,
            is_read=False
        ).update(is_read=True)

        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# إضافة هذه الدالة إلى views.py

from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json
from datetime import datetime, timedelta
from django.utils import timezone


@login_required
@csrf_exempt
def api_update_task_date(request):
    """
    API endpoint لتحديث تاريخ المهمة عبر السحب والإفلات
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)

    try:
        # قراءة البيانات من الطلب
        data = json.loads(request.body)
        task_id = data.get('task_id')
        new_date_str = data.get('new_date')

        if not task_id or not new_date_str:
            return JsonResponse({
                'success': False,
                'error': 'معاملات مفقودة'
            }, status=400)

        # الحصول على المهمة
        task = DailyTask.objects.get(id=task_id)

        # التحقق من الصلاحيات
        if task.weekly_plan.consultant != request.user and request.user.user_type not in ['admin', 'manager']:
            return JsonResponse({
                'success': False,
                'error': 'ليس لديك صلاحية لتعديل هذه المهمة'
            }, status=403)

        # تحويل التاريخ الجديد
        new_date = datetime.strptime(new_date_str, '%Y-%m-%d').date()

        # التحقق من أن التاريخ الجديد ليس في الماضي البعيد (أكثر من 30 يوم)
        today = timezone.now().date()
        if new_date < today - timedelta(days=30):
            return JsonResponse({
                'success': False,
                'error': 'لا يمكن نقل المهمة إلى تاريخ قديم جداً'
            }, status=400)

        # التحقق من أن التاريخ الجديد ليس في المستقبل البعيد (أكثر من 365 يوم)
        if new_date > today + timedelta(days=365):
            return JsonResponse({
                'success': False,
                'error': 'لا يمكن نقل المهمة إلى تاريخ بعيد جداً'
            }, status=400)

        # حساب الأسبوع الجديد
        new_week_start = new_date - timedelta(days=new_date.weekday())
        new_week_end = new_week_start + timedelta(days=6)

        # الحصول على أو إنشاء الخطة الأسبوعية الجديدة
        new_weekly_plan, created = WeeklyPlan.objects.get_or_create(
            consultant=task.weekly_plan.consultant,
            week_start=new_week_start,
            defaults={'week_end': new_week_end}
        )

        # حفظ التاريخ القديم للسجل
        old_date = task.date
        old_weekly_plan = task.weekly_plan

        # تحديث المهمة
        task.date = new_date
        task.weekly_plan = new_weekly_plan
        task.save()

        # إنشاء سجل بالتغيير (اختياري)
        if hasattr(task, 'history'):  # إذا كان لديك نموذج للتاريخ
            task.history.create(
                action='date_changed',
                old_value=str(old_date),
                new_value=str(new_date),
                changed_by=request.user,
                changed_at=timezone.now()
            )

        # إرسال إشعار إذا تم نقل المهمة لأسبوع مختلف
        if old_weekly_plan != new_weekly_plan:
            Note.objects.create(
                sender=request.user,
                recipient=task.weekly_plan.consultant,
                subject=f'تم نقل المهمة: {task.title}',
                content=f'''تم نقل المهمة من تاريخ {old_date} إلى تاريخ {new_date}

المهمة: {task.title}
النوع: {task.get_task_type_display()}
التاريخ الجديد: {new_date}

{f"المخرج المرتبط: {task.deliverable.title}" if task.deliverable else ""}'''
            )

        # حساب إحصائيات محدثة
        tasks_on_new_date = DailyTask.objects.filter(
            weekly_plan__consultant=task.weekly_plan.consultant,
            date=new_date
        )
        completed_on_new_date = tasks_on_new_date.filter(is_completed=True).count()
        total_on_new_date = tasks_on_new_date.count()

        return JsonResponse({
            'success': True,
            'message': 'تم تحديث تاريخ المهمة بنجاح',
            'task': {
                'id': task.id,
                'title': task.title,
                'new_date': new_date.strftime('%Y-%m-%d'),
                'old_date': old_date.strftime('%Y-%m-%d'),
                'type': task.task_type,
                'is_completed': task.is_completed
            },
            'new_date_stats': {
                'total': total_on_new_date,
                'completed': completed_on_new_date
            }
        })

    except DailyTask.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'المهمة غير موجودة'
        }, status=404)

    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': f'خطأ في التاريخ: {str(e)}'
        }, status=400)

    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error updating task date: {str(e)}", exc_info=True)

        return JsonResponse({
            'success': False,
            'error': 'حدث خطأ غير متوقع'
        }, status=500)


# إضافة هذه الدالة أيضاً لنسخ المهمة بدلاً من نقلها (اختياري)
@login_required
@csrf_exempt
def api_copy_task_to_date(request):
    """
    API endpoint لنسخ المهمة إلى تاريخ آخر (مع الضغط على Ctrl أثناء السحب)
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'طريقة غير مسموحة'}, status=405)

    try:
        data = json.loads(request.body)
        task_id = data.get('task_id')
        new_date_str = data.get('new_date')

        # الحصول على المهمة الأصلية
        original_task = DailyTask.objects.get(id=task_id)

        # التحقق من الصلاحيات
        if original_task.weekly_plan.consultant != request.user and request.user.user_type not in ['admin', 'manager']:
            return JsonResponse({
                'success': False,
                'error': 'ليس لديك صلاحية لنسخ هذه المهمة'
            }, status=403)

        # تحويل التاريخ الجديد
        new_date = datetime.strptime(new_date_str, '%Y-%m-%d').date()

        # التحقق من عدم وجود نسخة في نفس التاريخ
        existing = DailyTask.objects.filter(
            weekly_plan__consultant=original_task.weekly_plan.consultant,
            date=new_date,
            title=original_task.title
        ).exists()

        if existing:
            return JsonResponse({
                'success': False,
                'error': 'توجد مهمة بنفس العنوان في هذا التاريخ'
            }, status=400)

        # حساب الأسبوع الجديد
        new_week_start = new_date - timedelta(days=new_date.weekday())
        new_week_end = new_week_start + timedelta(days=6)

        # الحصول على أو إنشاء الخطة الأسبوعية
        new_weekly_plan, created = WeeklyPlan.objects.get_or_create(
            consultant=original_task.weekly_plan.consultant,
            week_start=new_week_start,
            defaults={'week_end': new_week_end}
        )

        # نسخ المهمة
        new_task = DailyTask.objects.create(
            weekly_plan=new_weekly_plan,
            deliverable=original_task.deliverable,
            task_type=original_task.task_type,
            title=f"{original_task.title} (نسخة)",
            description=original_task.description,
            date=new_date,
            is_completed=False,  # النسخة الجديدة غير مكتملة
            completion_score=0,
            priority=original_task.priority,
            estimated_hours=original_task.estimated_hours,
            requires_approval=original_task.requires_approval
        )

        return JsonResponse({
            'success': True,
            'message': 'تم نسخ المهمة بنجاح',
            'new_task': {
                'id': new_task.id,
                'title': new_task.title,
                'date': new_task.date.strftime('%Y-%m-%d'),
                'type': new_task.task_type
            }
        })

    except DailyTask.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'المهمة غير موجودة'
        }, status=404)

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from .telegram_bot import TelegramNotifier


@login_required
def telegram_settings(request):
    """عرض وتحديث إعدادات تيليجرام"""
    if request.method == 'POST':
        chat_id = request.POST.get('telegram_chat_id')
        request.user.telegram_chat_id = chat_id
        request.user.save()

        # إرسال رسالة تأكيد
        if chat_id:
            notifier = TelegramNotifier()
            notifier.send_message(
                chat_id,
                f"✅ تم ربط حسابك ({request.user.username}) بنجاح!"
            )

        return JsonResponse({'success': True})

    return render(request, 'telegram_settings.html', {
        'telegram_chat_id': request.user.telegram_chat_id
    })


@login_required
def test_telegram_notification(request):
    """إرسال إشعار تجريبي"""
    if not request.user.telegram_chat_id:
        return JsonResponse({
            'success': False,
            'error': 'لم يتم تعيين Telegram Chat ID'
        })

    notifier = TelegramNotifier()
    success = notifier.send_message(
        request.user.telegram_chat_id,
        "🔔 هذا إشعار تجريبي من نظام إدارة المخرجات"
    )

    return JsonResponse({'success': success})


