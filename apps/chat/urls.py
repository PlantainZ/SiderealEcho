from django.urls import path

from .views import (
    ConversationDetailView,
    ConversationListCreateView,
    MessageListView,
    MessageRateView,
    chat_stream,
)

urlpatterns = [
    path("novels/<uuid:novel_id>/conversations/", ConversationListCreateView.as_view(), name="conversation-list"),
    path("conversations/<uuid:pk>/", ConversationDetailView.as_view(), name="conversation-detail"),
    path("conversations/<uuid:conversation_id>/messages/", MessageListView.as_view(), name="message-list"),
    path("conversations/<uuid:pk>/chat/", chat_stream, name="conversation-chat"),
    path("messages/<int:pk>/rate/", MessageRateView.as_view(), name="message-rate"),
]
