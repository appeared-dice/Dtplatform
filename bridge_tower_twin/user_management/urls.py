from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='user_login'),
    path('logout/', views.logout_view, name='user_logout'),
    path('register/', views.register_view, name='user_register'),
    path('profile/', views.profile_view, name='user_profile'),
    path('management/', views.user_management_view, name='user_management'),
    path('action/', views.user_action, name='user_action'),
    path('logs/', views.access_logs_view, name='access_logs'),
]