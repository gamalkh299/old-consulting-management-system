// static/js/main.js

// إعداد CSRF Token لطلبات AJAX
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

const csrftoken = getCookie('csrftoken');

// إعداد AJAX للـ CSRF
$.ajaxSetup({
    beforeSend: function(xhr, settings) {
        if (!(/^http:.*/.test(settings.url) || /^https:.*/.test(settings.url))) {
            xhr.setRequestHeader("X-CSRFToken", csrftoken);
        }
    }
});

// دالة تحديث المؤشرات الدائرية
function updateIndicator(element, percentage) {
    element.style.setProperty('--percentage', percentage);
    const color = getIndicatorColor(percentage);
    element.style.setProperty('--current-color', color);

    // إضافة تأثير الحركة
    element.style.transform = 'scale(0.8)';
    setTimeout(() => {
        element.style.transform = 'scale(1)';
    }, 100);
}

// تحديد لون المؤشر بناءً على النسبة
function getIndicatorColor(percentage) {
    if (percentage >= 80) return '#28a745';
    if (percentage >= 60) return '#ffc107';
    return '#dc3545';
}

// تفعيل جميع المؤشرات عند تحميل الصفحة
document.addEventListener('DOMContentLoaded', function() {
    const indicators = document.querySelectorAll('.indicator');
    indicators.forEach((indicator, index) => {
        setTimeout(() => {
            const percentage = indicator.dataset.percentage || 0;
            updateIndicator(indicator, percentage);
            indicator.classList.add('fade-in');
        }, index * 100);
    });

    // تفعيل tooltips
    initializeTooltips();

    // تفعيل تأثيرات الحركة
    initializeAnimations();

    // إعداد التحديث التلقائي للإشعارات
    setupNotificationUpdates();
});

// تفعيل tooltips
function initializeTooltips() {
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

// تفعيل تأثيرات الحركة
function initializeAnimations() {
    const cards = document.querySelectorAll('.card:not(.fade-in)');
    cards.forEach((card, index) => {
        setTimeout(() => {
            card.classList.add('fade-in');
        }, index * 50);
    });

    // تأثير hover للبطاقات
    cards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-5px)';
        });

        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
        });
    });
}

// إعداد التحديث التلقائي للإشعارات
function setupNotificationUpdates() {
    // تحديث الإشعارات كل دقيقة
    setInterval(updateNotifications, 60000);
}

// تحديث عدد الإشعارات
function updateNotifications() {
    fetch('/api/notifications/count/')
        .then(response => response.json())
        .then(data => {
            const badge = document.querySelector('.notification-badge');
            if (badge) {
                if (data.count > 0) {
                    badge.textContent = data.count;
                    badge.style.display = 'flex';
                } else {
                    badge.style.display = 'none';
                }
            }
        })
        .catch(error => console.log('خطأ في تحديث الإشعارات:', error));
}

// دالة عرض رسائل التأكيد
function showConfirmDialog(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// دالة عرض رسائل النجاح
function showSuccessMessage(message) {
    const alertDiv = document.createElement('div');
    alertDiv.className = 'alert alert-success alert-dismissible fade show position-fixed top-0 start-50 translate-middle-x mt-3';
    alertDiv.style.zIndex = '9999';
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;

    document.body.appendChild(alertDiv);

    // إزالة الرسالة تلقائياً بعد 5 ثوان
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 5000);
}

// دالة عرض رسائل الخطأ
function showErrorMessage(message) {
    const alertDiv = document.createElement('div');
    alertDiv.className = 'alert alert-danger alert-dismissible fade show position-fixed top-0 start-50 translate-middle-x mt-3';
    alertDiv.style.zIndex = '9999';
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;

    document.body.appendChild(alertDiv);

    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 5000);
}

// دالة التحميل
function showLoading(element) {
    const originalText = element.innerHTML;
    element.innerHTML = '<span class="loading"></span> جاري التحميل...';
    element.disabled = true;

    return function hideLoading() {
        element.innerHTML = originalText;
        element.disabled = false;
    };
}

// تنسيق التواريخ العربية
function formatArabicDate(date) {
    const arabicMonths = [
        'يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
        'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'
    ];

    const arabicDays = [
        'الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'
    ];

    const d = new Date(date);
    return `${arabicDays[d.getDay()]} ${d.getDate()} ${arabicMonths[d.getMonth()]} ${d.getFullYear()}`;
}

// تحويل الأرقام إلى العربية
function toArabicNumerals(num) {
    const arabicNumerals = '٠١٢٣٤٥٦٧٨٩';
    const englishNumerals = '0123456789';

    return num.toString().replace(/[0-9]/g, function(match) {
        return arabicNumerals[englishNumerals.indexOf(match)];
    });
}
});