# consulting_app/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # المصادقة
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # لوحات التحكم
    path('dashboard/', views.dashboard, name='dashboard'),
    path('consultant-dashboard/', views.consultant_dashboard, name='consultant_dashboard'),

    path('my-projects/', views.consultant_projects, name='consultant_projects'),

    # المشاريع
    path('project/<int:project_id>/', views.project_detail, name='project_detail'),
    path('gantt-data/<int:project_id>/', views.gantt_chart_data, name='gantt_chart_data'),

    # التقويم الأسبوعي والشهري
    path('calendar/', views.weekly_calendar, name='weekly_calendar'),
    path('monthly-plan/', views.monthly_plan, name='monthly_plan'),
    path('update-monthly-plan/', views.update_monthly_plan, name='update_monthly_plan'),

    # المهام اليومية
    path('add-task/', views.add_daily_task, name='add_daily_task'),
    path('update-task/<int:task_id>/', views.update_task_completion, name='update_task_completion'),
    path('task-details/<int:task_id>/', views.task_details, name='task_details'),
    path('upload-file/<int:task_id>/', views.upload_file, name='upload_file'),
    path('meeting-minutes/<int:task_id>/', views.add_meeting_minutes, name='add_meeting_minutes'),

    # جانت تشارت سنوي
    path('annual-gantt/', views.annual_gantt, name='annual_gantt'),

    # المهام الطارئة
    path('emergency-tasks/', views.emergency_tasks, name='emergency_tasks'),
    path('add-emergency-task/', views.add_emergency_task, name='add_emergency_task'),
    path('update-emergency-task/<int:task_id>/', views.update_emergency_task_status,
         name='update_emergency_task_status'),

    # الملاحظات
    path('notes/', views.notes, name='notes'),
    path('note/<int:note_id>/', views.note_detail, name='note_detail'),
    path('send-note/', views.send_note, name='send_note'),
    path('mark-note-read/<int:note_id>/', views.mark_note_read, name='mark_note_read'),
    path('delete-note/<int:note_id>/', views.delete_note, name='delete_note'),
    # في urls.py
    path('notes/send/', views.send_note, name='send_note'),
    path('assistance/assign/<int:request_id>/', views.assign_assistance, name='assign_assistance'),
    path('api/transfer-assistance/', views.transfer_assistance_ajax, name='transfer_assistance_ajax'),
    path('api/quick-assign/', views.quick_assign_consultant, name='quick_assign_consultant'),

    # المساعدة والاعتماد
    path('request-assistance/', views.request_assistance, name='request_assistance'),
    path('assistance-requests/', views.assistance_requests_list, name='assistance_requests'),
    path('assign-assistance/<int:request_id>/', views.assign_assistance, name='assign_assistance'),
    path('submit-for-approval/<int:task_id>/', views.submit_task_for_approval, name='submit_for_approval'),
    path('approve-task/<int:approval_id>/', views.approve_task, name='approve_task'),
    path('pending-approvals/', views.pending_approvals_list, name='pending_approvals'),

    # التقارير
    path('reports/', views.reports, name='reports'),
    path('export-report/', views.export_report, name='export_report'),
    path('consultant-performance/<int:consultant_id>/', views.consultant_performance, name='consultant_performance'),

    # إدارة البيانات (للمدير)
    path('manage-projects/', views.manage_projects, name='manage_projects'),
    path('add-project/', views.add_project, name='add_project'),
    path('edit-project/<int:project_id>/', views.edit_project, name='edit_project'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('add-user/', views.add_user, name='add_user'),
    path('manage-organizations/', views.manage_organizations, name='manage_organizations'),
    path('add-organization/', views.add_organization, name='add_organization'),

    # إدارة المحاور والأنشطة
    path('project/<int:project_id>/add-main-axis/', views.add_main_axis, name='add_main_axis'),
    path('main-axis/<int:axis_id>/add-sub-axis/', views.add_sub_axis, name='add_sub_axis'),
    path('sub-axis/<int:sub_axis_id>/add-activity/', views.add_activity, name='add_activity'),
    path('activity/<int:activity_id>/add-deliverable/', views.add_deliverable, name='add_deliverable'),

    # إعدادات النظام
    path('settings/', views.system_settings, name='system_settings'),
    path('color-ranges/', views.manage_color_ranges, name='manage_color_ranges'),

    # الملفات
    path('files/', views.file_list, name='file_list'),

    # صفحات المخرجات
    path('deliverable/<int:deliverable_id>/details/', views.deliverable_details, name='deliverable_details'),
    path('deliverable/<int:deliverable_id>/history/', views.deliverable_status_history, name='deliverable_history'),
    path('deliverable/<int:deliverable_id>/submit/', views.submit_deliverable_for_approval, name='submit_deliverable'),
    path('deliverable/<int:deliverable_id>/approve/', views.approve_deliverable, name='approve_deliverable'),
    path('deliverable/<int:deliverable_id>/start-revision/', views.start_deliverable_revision, name='start_revision'),
    path('deliverable/<int:deliverable_id>/upload-file/', views.upload_deliverable_file,
         name='upload_deliverable_file'),

    # تحميل الملفات
    path('deliverable/file/<int:file_id>/download/', views.download_deliverable_file, name='download_deliverable_file'),

    # APIs للتحديث عبر AJAX
    path('api/update-deliverable-status/', views.update_deliverable_status, name='api_update_deliverable_status'),
    path('api/request-revision/', views.request_revision, name='api_request_revision'),
    path('api/update-file-status/', views.update_deliverable_file_status, name='api_update_file_status'),

    # صفحات إدارية
    path('deliverables/approval-list/', views.deliverable_approval_list, name='deliverable_approval_list'),
    path('consultant/my-deliverables/', views.consultant_deliverables, name='consultant_deliverables'),

    # تصدير التقارير
    path('export/deliverables/', views.export_deliverables, name='export_deliverables'),



    path('download-file/<int:file_id>/', views.download_file, name='download_file'),

    # مسارات التقدم الجديدة
    path('project/<int:project_id>/update-progress/', views.update_project_progress, name='update_project_progress'),
    path('api/project/<int:project_id>/progress-details/', views.api_project_progress_details,
         name='api_project_progress_details'),

    # صفحة تقرير التقدم التفصيلي
    #path('project/<int:project_id>/progress-report/', views.project_progress_report, name='project_progress_report'),

    # API لتحديث نسبة إنجاز مخرج واحد وإعادة حساب التقدم
    #path('api/deliverable/<int:deliverable_id>/update-completion/', views.api_update_deliverable_completion, name='api_update_deliverable_completion'),

    # APIs للتحديثات الفورية
    path('api/quick-task-add/', views.api_quick_task_add, name='api_quick_task_add'),
    path('api/task-status-update/', views.api_task_status_update, name='api_task_status_update'),
    path('api/upload-task-file/', views.api_upload_task_file, name='api_upload_task_file'),
    path('api/dashboard-stats/', views.api_dashboard_stats, name='api_dashboard_stats'),
    path('api/update-task-date/', views.api_update_task_date, name='api_update_task_date'),
    path('api/copy-task-to-date/', views.api_copy_task_to_date, name='api_copy_task_to_date'),

    # API endpoints للإشعارات
    path('api/unread-notes-count/', views.api_unread_notes_count, name='api_unread_notes_count'),
    path('api/recent-notes/', views.api_recent_notes, name='api_recent_notes'),
    path('api/mark-all-notes-read/', views.api_mark_all_notes_read, name='api_mark_all_notes_read'),

    path('telegram-settings/', views.telegram_settings, name='telegram_settings'),
    path('api/test-telegram/', views.test_telegram_notification, name='test_telegram_notification'),
]



