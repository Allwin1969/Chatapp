from django.urls import path
from .views import chat_page

urlpatterns = [
    path('<str:username>/', chat_page, name='chat'),
]