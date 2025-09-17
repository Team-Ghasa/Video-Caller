from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'chat'

urlpatterns = [
    # Authentication
    path('auth/register/', views.UserRegistrationView.as_view(), name='register'),
    path('auth/login/', views.login_view, name='login'),
    path('auth/logout/', views.logout_view, name='logout'),
    
    # User Profile
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('preferences/', views.UserPreferenceView.as_view(), name='preferences'),
    
    # Chat Sessions
    path('sessions/', views.ChatSessionListView.as_view(), name='session-list'),
    path('sessions/<uuid:pk>/', views.ChatSessionDetailView.as_view(), name='session-detail'),
    
    # Matchmaking
    path('matchmaking/start/', views.start_matchmaking, name='start-matchmaking'),
    path('sessions/<uuid:session_id>/end/', views.end_session, name='end-session'),
    
    # Moderation
    path('reports/', views.report_user, name='report-user'),
    path('blocks/', views.block_user, name='block-user'),
    
    # WebRTC
    path('webrtc/config/', views.webrtc_config, name='webrtc-config'),
]
