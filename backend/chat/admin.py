from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, ChatSession, ChatMessage, Report, Block, UserPreference

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'gender', 'age', 'is_online', 'is_verified', 'created_at')
    list_filter = ('gender', 'is_online', 'is_verified', 'created_at')
    search_fields = ('username', 'email')
    ordering = ('-created_at',)
    
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('gender', 'age', 'profile_picture', 'bio', 'is_verified')}),
    )

@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user1', 'user2', 'status', 'created_at', 'started_at', 'ended_at')
    list_filter = ('status', 'created_at')
    search_fields = ('user1__username', 'user2__username')
    readonly_fields = ('id', 'created_at', 'started_at', 'ended_at', 'duration')

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'session', 'sender', 'message', 'created_at', 'is_deleted')
    list_filter = ('created_at', 'is_deleted')
    search_fields = ('sender__username', 'message')
    readonly_fields = ('created_at',)

@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'reporter', 'reported_user', 'report_type', 'created_at', 'is_resolved')
    list_filter = ('report_type', 'is_resolved', 'created_at')
    search_fields = ('reporter__username', 'reported_user__username')
    readonly_fields = ('created_at',)

@admin.register(Block)
class BlockAdmin(admin.ModelAdmin):
    list_display = ('id', 'blocker', 'blocked_user', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('blocker__username', 'blocked_user__username')
    readonly_fields = ('created_at',)

@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'preferred_gender', 'min_age', 'max_age', 'allow_same_gender')
    list_filter = ('preferred_gender', 'allow_same_gender')
    search_fields = ('user__username',)
