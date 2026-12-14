from rest_framework import serializers

from .models import Novel, Task


class NovelSerializer(serializers.ModelSerializer):
    chapter_count = serializers.SerializerMethodField()
    chunk_count = serializers.SerializerMethodField()
    character_count = serializers.SerializerMethodField()

    class Meta:
        model = Novel
        fields = [
            "id", "title", "file_format", "source_file", "status", "status_message",
            "meta", "chapter_count", "chunk_count", "character_count",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_chapter_count(self, obj):
        return obj.meta.get("chapter_count")

    def get_chunk_count(self, obj):
        return obj.meta.get("chunk_count")

    def get_character_count(self, obj):
        return obj.meta.get("character_count")


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ["id", "novel", "kind", "status", "progress", "message", "error", "created_at", "started_at", "finished_at"]
