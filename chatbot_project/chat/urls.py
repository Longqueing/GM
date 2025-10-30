from django.urls import path
from . import views

app_name = 'chat'

urlpatterns = [
    path('', views.chat_home, name='chat_home'),
    path('send/', views.send_message, name='send_message'),
    path('conversation/<int:conversation_id>/', views.get_conversation, name='get_conversation'),
]