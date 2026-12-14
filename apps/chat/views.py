"""chat 视图：会话列表/创建/详情、消息历史、SSE 流式对话、消息评分。"""
from __future__ import annotations

import json

from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.characters.models import Character
from apps.finetune.exporters import write_conversation_log
from apps.library.models import Novel
from apps.llm import get_config, get_llm
from apps.rag.retrieval import retrieve
from .models import Conversation, Message, MessageRating
from .prompts import build_messages, build_system_prompt
from .serializers import ConversationSerializer, MessageSerializer


class ConversationListCreateView(generics.ListCreateAPIView):
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return Conversation.objects.filter(novel_id=self.kwargs["novel_id"]).order_by("-updated_at")

    def perform_create(self, serializer):
        novel = get_object_or_404(Novel, pk=self.kwargs["novel_id"])
        character = serializer.validated_data["character"]
        if character.novel_id != novel.id:
            raise ValidationError("所选角色不属于该小说")
        title = serializer.validated_data.get("title") or f"与 {character.name} 的对话"
        serializer.save(novel=novel, title=title, system_prompt_snapshot=build_system_prompt(character))


class ConversationDetailView(generics.RetrieveDestroyAPIView):
    queryset = Conversation.objects.all()
    serializer_class = ConversationSerializer


class MessageListView(generics.ListAPIView):
    serializer_class = MessageSerializer

    def get_queryset(self):
        return Message.objects.filter(conversation_id=self.kwargs["conversation_id"]).order_by("created_at")


class MessageRateView(APIView):
    def post(self, request, pk):
        message = get_object_or_404(Message, pk=pk)
        rating = request.data.get("rating")
        if rating not in (None, "", MessageRating.UP, MessageRating.DOWN):
            return Response({"detail": "rating 只能是 up / down"}, status=400)
        message.rating = rating or None
        message.save(update_fields=["rating"])
        return Response(MessageSerializer(message).data)


def _sse(event: str, obj) -> str:
    return f"event: {event}\ndata: {json.dumps(obj, ensure_ascii=False)}\n\n"


@csrf_exempt
@require_POST
def chat_stream(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk)
    novel = conversation.novel
    character = conversation.character

    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        body = {}
    user_content = (body.get("message") or "").strip()
    if not user_content:
        return HttpResponseBadRequest("缺少 message 字段")

    # 1) 检索相关剧情（按角色相关性前置）；失败则返回可读错误，不落用户消息
    try:
        sources = retrieve(novel, user_content, character=character)
    except Exception as exc:  # noqa: BLE001
        return JsonResponse({"detail": f"检索失败：{exc}"}, status=400)

    # 2) 保存用户消息
    Message.objects.create(conversation=conversation, role="user", content=user_content)

    # 3) 组装消息（历史已含刚保存的用户消息）
    history = list(conversation.messages.order_by("created_at"))[-20:]
    cfg = get_config()
    context_budget = int(cfg["rag"]["context_budget_tokens"])
    messages = build_messages(character, history, sources, context_budget)

    model = cfg["llm"]["models"]["chat"]
    temperature = float(cfg["llm"].get("temperature", 0.7))
    llm = get_llm()

    def generate():
        yield _sse("sources", sources)
        collected: list[str] = []
        try:
            for token in llm.chat_stream(messages, model=model, temperature=temperature):
                collected.append(token)
                yield _sse("delta", token)
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", str(exc))
            return
        Message.objects.create(
            conversation=conversation, role="assistant", content="".join(collected), sources=sources
        )
        write_conversation_log(conversation)
        yield _sse("done", {})

    response = StreamingHttpResponse(generate(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response
