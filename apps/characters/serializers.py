from rest_framework import serializers

from .models import Character


class CharacterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Character
        fields = [
            "id", "novel", "name", "aliases", "role", "personality", "speech_style",
            "background", "relationships", "key_facts", "first_chapter", "last_chapter",
            "is_approved", "source", "persona_text", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "novel", "source", "persona_text", "created_at", "updated_at"]
