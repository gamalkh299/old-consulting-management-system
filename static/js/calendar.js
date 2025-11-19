// إدارة التقويم الأسبوعي
class WeeklyCalendar {
    constructor() {
        this.currentWeek = new Date();
        this.tasks = [];
        this.initializeCalendar();
        this.setupEventListeners();
    }

    initializeCalendar() {
        this.renderCalendar();
        this.loadTasks();
    }

    setupEventListeners() {
        // إضافة مهمة جديدة
        document.addEventListener('click', (e) => {
            if (e.target.matches('.add-task-btn')) {
                const date = e.target.dataset.date;
                this.showAddTaskModal(date);
            }
        });

        // تحرير مهمة
        document.addEventListener('click', (e) => {
            if (e.target.matches('.edit-task-btn')) {
                const taskId = e.target.dataset.taskId;
                this.showEditTaskModal(taskId);
            }
        });

        // تحديث نسبة الإنجاز
        document.addEventListener('change', (e) => {
            if (e.target.matches('.completion-slider')) {
                const taskId = e.target.dataset.taskId;
                const completion = e.target.value;
                this.updateTaskCompletion(taskId, completion);
            }
        });
    }

    renderCalendar() {
        const calendarContainer = document.getElementById('weekly-calendar');
        if (!calendarContainer) return;

        const weekStart = this.getWeekStart(this.currentWeek);
        let calendarHTML = '<div class="row">';

        for (let i = 0; i < 7; i++) {
            const day = new Date(weekStart);
            day.setDate(day.getDate() + i);

            const dayTasks = this.tasks.filter(task =>
                new Date(task.date).toDateString() === day.toDateString()
            );

            calendarHTML += this.renderDay(day, dayTasks);
        }

        calendarHTML += '</div>';
        calendarContainer.innerHTML = calendarHTML;
    }

    renderDay(date, tasks) {
        const isToday = date.toDateString() === new Date().toDateString();
        const dayClass = isToday ? 'today' : '';

        let tasksHTML = '';
        tasks.forEach(task => {
            tasksHTML += this.renderTask(task);
        });

        return `
            <div class="col-md-1-7 mb-3">
                <div class="calendar-day ${dayClass}">
                    <h6 class="text-center mb-3">
                        ${this.getArabicDayName(date)}<br>
                        <small>${date.getDate()}/${date.getMonth() + 1}</small>
                    </h6>
                    ${date <= new Date() ? `
                        <button class="btn btn-sm btn-success w-100 mb-2 add-task-btn"
                                data-date="${date.toISOString().split('T')[0]}">
                            <i class="fas fa-plus"></i> إضافة
                        </button>
                    ` : ''}
                    ${tasksHTML || '<div class="text-center text-muted"><small>لا توجد مهام</small></div>'}
                </div>
            </div>
        `;
    }

    renderTask(task) {
        const completedClass = task.is_completed ? 'task-completed' : '';
        const iconClass = this.getTaskIcon(task.task_type);

        return `
            <div class="task-item ${completedClass} mb-2" data-task-id="${task.id}">
                <div class="d-flex justify-content-between align-items-start">
                    <div>
                        <small class="fw-bold">
                            <i class="fas fa-${iconClass} me-1"></i>
                            ${task.title}
                        </small>
                        ${task.deliverable ? `<br><small class="text-muted">${task.deliverable}</small>` : ''}
                    </div>
                    <div class="dropdown">
                        <button class="btn btn-sm" data-bs-toggle="dropdown">
                            <i class="fas fa-ellipsis-v"></i>
                        </button>
                        <ul class="dropdown-menu">
                            <li><a class="dropdown-item edit-task-btn" data-task-id="${task.id}">تحديث الإنجاز</a></li>
                            ${task.task_type === 'meeting' ? `
                                <li><a class="dropdown-item" href="/meeting-minutes/${task.id}/">إضافة محضر</a></li>
                            ` : ''}
                            <li><a class="dropdown-item" href="/upload-file/${task.id}/">رفع ملف</a></li>
                        </ul>
                    </div>
                </div>
                ${task.completion_score > 0 ? `
                    <div class="progress mt-2" style="height: 5px;">
                        <div class="progress-bar" style="width: ${task.completion_score}%"></div>
                    </div>
                ` : ''}
            </div>
        `;
    }

    getTaskIcon(taskType) {
        const icons = {
            'task': 'tasks',
            'meeting': 'users',
            'deliverable': 'file-alt'
        };
        return icons[taskType] || 'tasks';
    }

    getArabicDayName(date) {
        const days = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'];
        return days[date.getDay()];
    }

    getWeekStart(date) {
        const start = new Date(date);
        const day = start.getDay();
        const diff = start.getDate() - day;
        start.setDate(diff);
        return start;
    }

    async loadTasks() {
        try {
            const weekStart = this.getWeekStart(this.currentWeek);
            const response = await fetch(`/api/tasks/weekly/?week=${weekStart.toISOString().split('T')[0]}`);
            this.tasks = await response.json();
            this.renderCalendar();
        } catch (error) {
            console.error('خطأ في تحميل المهام:', error);
        }
    }

    showAddTaskModal(date) {
        window.location.href = `/add-task/?date=${date}`;
    }

    showEditTaskModal(taskId) {
        // عرض modal لتحديث نسبة الإنجاز
        const modal = new bootstrap.Modal(document.getElementById('completionModal'));
        document.getElementById('completionForm').dataset.taskId = taskId;
        modal.show();
    }

    async updateTaskCompletion(taskId, completion) {
        try {
            const hideLoading = showLoading(document.querySelector(`[data-task-id="${taskId}"]`));

            const response = await fetch(`/update-task/${taskId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': csrftoken
                },
                body: `completion_score=${completion}`
            });

            hideLoading();

            if (response.ok) {
                showSuccessMessage('تم تحديث نسبة الإنجاز بنجاح');
                this.loadTasks();
            } else {
                showErrorMessage('حدث خطأ في التحديث');
            }
        } catch (error) {
            showErrorMessage('حدث خطأ في الاتصال');
        }
    }

    navigateWeek(direction) {
        const days = direction === 'next' ? 7 : -7;
        this.currentWeek.setDate(this.currentWeek.getDate() + days);
        this.loadTasks();
    }
}

// إعداد التقويم عند تحميل الصفحة
document.addEventListener('DOMContentLoaded', function() {
    if (document.getElementById('weekly-calendar')) {
        window.weeklyCalendar = new WeeklyCalendar();
    }

    if (document.querySelector('.chart-container')) {
        window.dashboardCharts = new DashboardCharts();
    }

    if (document.querySelector('[data-realtime="true"]')) {
        window.realTimeUpdater = new RealTimeUpdater();
    }
});