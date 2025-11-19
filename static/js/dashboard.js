// إعداد الرسوم البيانية للوحة التحكم
class DashboardCharts {
    constructor() {
        this.charts = {};
        this.initializeCharts();
    }

    initializeCharts() {
        this.createProjectProgressChart();
        this.createConsultantPerformanceChart();
        this.createMonthlyProgressChart();
    }

    // رسم بياني لتقدم المشاريع
    createProjectProgressChart() {
        const ctx = document.getElementById('projectProgressChart');
        if (!ctx) return;

        this.charts.projectProgress = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['مكتمل', 'جاري التنفيذ', 'متأخر'],
                datasets: [{
                    data: [30, 50, 20],
                    backgroundColor: ['#28a745', '#ffc107', '#dc3545'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            font: {
                                family: 'Tajawal'
                            },
                            usePointStyle: true,
                            padding: 20
                        }
                    }
                }
            }
        });
    }

    // رسم بياني لأداء المستشارين
    createConsultantPerformanceChart() {
        const ctx = document.getElementById('consultantPerformanceChart');
        if (!ctx) return;

        this.charts.consultantPerformance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['سمر', 'محمود', 'عبد الكريم', 'فادي', 'معتز'],
                datasets: [{
                    label: 'نسبة الإنجاز %',
                    data: [85, 92, 78, 88, 95],
                    backgroundColor: [
                        'rgba(16, 52, 87, 0.8)',
                        'rgba(31, 78, 120, 0.8)',
                        'rgba(155, 194, 230, 0.8)',
                        'rgba(210, 166, 76, 0.8)',
                        'rgba(139, 107, 41, 0.8)'
                    ],
                    borderColor: [
                        '#103457',
                        '#1f4e78',
                        '#9bc2e6',
                        '#d2a64c',
                        '#8b6b29'
                    ],
                    borderWidth: 2,
                    borderRadius: 8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            font: {
                                family: 'Tajawal'
                            }
                        }
                    },
                    x: {
                        ticks: {
                            font: {
                                family: 'Tajawal'
                            }
                        }
                    }
                },
                plugins: {
                    legend: {
                        labels: {
                            font: {
                                family: 'Tajawal'
                            }
                        }
                    }
                }
            }
        });
    }

    // رسم بياني للتقدم الشهري
    createMonthlyProgressChart() {
        const ctx = document.getElementById('monthlyProgressChart');
        if (!ctx) return;

        this.charts.monthlyProgress = new Chart(ctx, {
            type: 'line',
            data: {
                labels: ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو'],
                datasets: [{
                    label: 'متوسط التقدم %',
                    data: [45, 52, 61, 68, 75, 82],
                    borderColor: '#103457',
                    backgroundColor: 'rgba(16, 52, 87, 0.1)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: '#d2a64c',
                    pointBorderColor: '#103457',
                    pointBorderWidth: 2,
                    pointRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            font: {
                                family: 'Tajawal'
                            }
                        }
                    },
                    x: {
                        ticks: {
                            font: {
                                family: 'Tajawal'
                            }
                        }
                    }
                },
                plugins: {
                    legend: {
                        labels: {
                            font: {
                                family: 'Tajawal'
                            }
                        }
                    }
                }
            }
        });
    }

    // تحديث بيانات الرسم البياني
    updateChart(chartName, data) {
        if (this.charts[chartName]) {
            this.charts[chartName].data = data;
            this.charts[chartName].update();
        }
    }

    // تدمير جميع الرسوم البيانية
    destroyCharts() {
        Object.values(this.charts).forEach(chart => {
            if (chart) chart.destroy();
        });
        this.charts = {};
    }
}

// تحديث المؤشرات في الوقت الفعلي
class RealTimeUpdater {
    constructor() {
        this.updateInterval = 30000; // 30 ثانية
        this.startUpdating();
    }

    startUpdating() {
        setInterval(() => {
            this.updateDashboardData();
        }, this.updateInterval);
    }

    async updateDashboardData() {
        try {
            const response = await fetch('/api/dashboard/update/');
            const data = await response.json();

            // تحديث المؤشرات
            this.updateIndicators(data.indicators);

            // تحديث الإحصائيات
            this.updateStats(data.stats);

        } catch (error) {
            console.log('خطأ في تحديث البيانات:', error);
        }
    }

    updateIndicators(indicators) {
        indicators.forEach(indicator => {
            const element = document.querySelector(`[data-indicator-id="${indicator.id}"]`);
            if (element) {
                updateIndicator(element, indicator.percentage);
            }
        });
    }

    updateStats(stats) {
        Object.entries(stats).forEach(([key, value]) => {
            const element = document.querySelector(`[data-stat="${key}"]`);
            if (element) {
                element.textContent = value;
                element.classList.add('updated');
                setTimeout(() => {
                    element.classList.remove('updated');
                }, 1000);
            }
        });
    }
}