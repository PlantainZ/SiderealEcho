from django.contrib import admin

from .models import Novel, Task


@admin.register(Novel)
class NovelAdmin(admin.ModelAdmin):
    list_display = ("title", "file_format", "status", "created_at")
    list_filter = ("file_format", "status")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("novel", "kind", "status", "progress", "created_at")
    list_filter = ("kind", "status")
