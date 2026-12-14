from django.contrib import admin

from .models import Character


@admin.register(Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ("name", "novel", "role", "is_approved", "source")
    list_filter = ("novel", "role", "is_approved", "source")
    search_fields = ("name",)
