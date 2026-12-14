from django.contrib import admin

from .models import ChapterSummary


@admin.register(ChapterSummary)
class ChapterSummaryAdmin(admin.ModelAdmin):
    list_display = ("novel", "chapter_no", "title", "created_at")
    list_filter = ("novel",)
