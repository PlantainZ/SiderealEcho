from rest_framework import serializers

from apps.characters.models import Character
from .models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "role", "content", "sources", "rating", "created_at"]
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    character_name = serializers.CharField(source="character.name", read_only=True)
    character = serializers.PrimaryKeyRelatedField(queryset=Character.objects.all())

    class Meta:
        model = Conversation
        fields = ["id", "novel", "character", "character_name", "title", "created_at", "updated_at"]
        read_only_fields = ["id", "novel", "character_name", "created_at", "updated_at"]
