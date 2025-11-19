from django.urls import path, include

from .views import TelegramWebhookView

#from telegram_bot.views import TelegramWebhookView

urlpatterns = [
    # ... other urls ...

    # Telegram webhook
    path('telegram-webhook/', TelegramWebhookView.as_view(), name='telegram_webhook'),

    # Bot management API
    path('api/bot/', include('telegram_bot.urls')),
]

# telegram_bot/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('status/', views.bot_status, name='bot_status'),
    path('start/', views.start_bot, name='start_bot'),
    path('stop/', views.stop_bot, name='stop_bot'),
    path('restart/', views.restart_bot, name='restart_bot'),
    path('send-test/', views.send_test_message, name='send_test_message'),
]