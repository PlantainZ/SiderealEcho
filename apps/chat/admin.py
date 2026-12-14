from django.contrib import admin

from .models import Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("character", "novel", "title", "created_at")
    list_filter = ("novel",)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "role", "rating", "created_at")
    list_filter = ("role", "rating")
