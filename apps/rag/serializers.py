from rest_framework import serializers

from .models import ChapterSummary


class ChapterSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = ChapterSummary
        fields = ["chapter_no", "title", "summary", "key_events"]
