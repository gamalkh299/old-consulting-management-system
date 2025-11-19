# consulting_app/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import *

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'user_type', 'is_staff']
    list_filter = ['user_type', 'is_staff', 'is_active']
    fieldsets = UserAdmin.fieldsets + (
        ('معلومات إضافية', {'fields': ('user_type', 'phone', 'profile_image')}),
    )

@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']
    ordering = ['name']

@admin.register(ColorRange)
class ColorRangeAdmin(admin.ModelAdmin):
    list_display = ['name', 'min_value', 'max_value', 'color']
    ordering = ['min_value']

class MainAxisInline(admin.TabularInline):
    model = MainAxis
    extra = 0
    fields = ['title', 'weight', 'order']

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['title', 'organization', 'consultant', 'start_date', 'end_date']
    list_filter = ['organization', 'consultant', 'start_date']
    search_fields = ['title', 'organization__name', 'consultant__username']
    inlines = [MainAxisInline]
    date_hierarchy = 'start_date'

class SubAxisInline(admin.TabularInline):
    model = SubAxis
    extra = 0
    fields = ['title', 'weight', 'order']

@admin.register(MainAxis)
class MainAxisAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'weight', 'order']
    list_filter = ['project']
    search_fields = ['title', 'project__title']
    inlines = [SubAxisInline]
    ordering = ['project', 'order']

class ActivityInline(admin.TabularInline):
    model = Activity
    extra = 0
    fields = ['title', 'start_date', 'end_date', 'order']

@admin.register(SubAxis)
class SubAxisAdmin(admin.ModelAdmin):
    list_display = ['title', 'main_axis', 'weight', 'order']
    list_filter = ['main_axis__project']
    search_fields = ['title', 'main_axis__title']
    inlines = [ActivityInline]
    ordering = ['main_axis', 'order']

class DeliverableInline(admin.TabularInline):
    model = Deliverable
    extra = 0
    fields = ['title', 'weight', 'main_responsible', 'executing_consultant', 'start_date', 'end_date', 'completion_percentage']

@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ['title', 'sub_axis', 'start_date', 'end_date']
    list_filter = ['sub_axis__main_axis__project', 'start_date']
    search_fields = ['title', 'sub_axis__title']
    inlines = [DeliverableInline]
    date_hierarchy = 'start_date'
    ordering = ['sub_axis', 'order']

class DeliverableAssistantInline(admin.TabularInline):
    model = DeliverableAssistant
    extra = 0

@admin.register(Deliverable)
class DeliverableAdmin(admin.ModelAdmin):
    list_display = ['title', 'activity', 'weight', 'main_responsible', 'executing_consultant', 'completion_percentage']
    list_filter = ['activity__sub_axis__main_axis__project', 'main_responsible', 'executing_consultant']
    search_fields = ['title', 'activity__title']
    inlines = [DeliverableAssistantInline]
    date_hierarchy = 'start_date'

@admin.register(EmergencyTask)
class EmergencyTaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'consultant', 'assigned_by', 'status', 'priority', 'due_date', 'created_at']
    list_filter = ['status', 'priority', 'consultant', 'assigned_by']
    search_fields = ['title', 'consultant__username']
    date_hierarchy = 'created_at'
    ordering = ['-created_at']

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ['subject', 'sender', 'recipient', 'is_read', 'created_at']
    list_filter = ['is_read', 'sender', 'recipient']
    search_fields = ['subject', 'content']
    date_hierarchy = 'created_at'
    ordering = ['-created_at']

@admin.register(WeeklyPlan)
class WeeklyPlanAdmin(admin.ModelAdmin):
    list_display = ['consultant', 'week_start', 'week_end']
    list_filter = ['consultant', 'week_start']
    date_hierarchy = 'week_start'
    ordering = ['-week_start']

@admin.register(DailyTask)
class DailyTaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'weekly_plan', 'task_type', 'date', 'is_completed', 'completion_score']
    list_filter = ['task_type', 'is_completed', 'weekly_plan__consultant']
    search_fields = ['title', 'weekly_plan__consultant__username']
    date_hierarchy = 'date'
    ordering = ['-date']

@admin.register(UploadedFile)
class UploadedFileAdmin(admin.ModelAdmin):
    list_display = ['title', 'daily_task', 'uploaded_at']
    list_filter = ['daily_task__weekly_plan__consultant']
    search_fields = ['title', 'daily_task__title']
    date_hierarchy = 'uploaded_at'
    ordering = ['-uploaded_at']

@admin.register(MeetingMinutes)
class MeetingMinutesAdmin(admin.ModelAdmin):
    list_display = ['daily_task', 'created_at']
    list_filter = ['daily_task__weekly_plan__consultant']
    search_fields = ['daily_task__title', 'attendees']
    date_hierarchy = 'created_at'
    ordering = ['-created_at']