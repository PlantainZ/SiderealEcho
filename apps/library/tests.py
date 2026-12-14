"""library 的集成测试：上传 API、解析->切分->嵌入->检索、全管线、任务分发、SSE 对话、导出。

全部用确定性假 LLM（FakeLLM）与哈希伪向量（HashingEmbedding），无需真实模型/网络。
"""
import json
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APITestCase

import apps.llm.client as llm_client
from apps.chat.models import Conversation, Message
from apps.characters.models import Character
from apps.llm import HashingEmbedding
from apps.library.models import Novel, NovelStatus, Task, TaskKind, TaskStatus
from apps.library.tasks import execute_task
from apps.rag import io, pipeline
from apps.rag.models import ChapterSummary
from apps.rag.retrieval import retrieve
from apps.rag.vectorstore import NumpyVectorStore

SAMPLE = """第一章 相遇
林晚风站在城门口，望着远方。他是一个沉默的剑客。
"你叫什么名字？"少女问道。
"林晚风。"他低声说。

第二章 离别
多年后，林晚风再次回到这里，却已物是人非。
"""


class FakeLLM:
    """确定性假 LLM：根据提示词内容返回固定结果。"""

    def chat(self, messages, model=None, temperature=None):
        text = "\n".join(m.get("content", "") for m in messages)
        if "总结以下小说章节" in text:
            return '{"summary": "本章摘要", "key_events": ["关键事件"]}'
        if "抽取角色信息" in text:
            return json.dumps(
                [
                    {
                        "name": "林晚风", "aliases": ["林"], "role": "protagonist",
                        "personality": "沉默", "speech_style": "简短",
                        "relationships": [{"name": "少女", "relation": "朋友"}],
                        "key_facts": ["剑客"],
                    },
                    {"name": "少女", "role": "supporting", "personality": "活泼"},
                ],
                ensure_ascii=False,
            )
        return "（默认回复）"

    def chat_stream(self, messages, model=None, temperature=None):
        for token in ["（", "林", "晚", "风", "低", "声", "说", "）", "你", "好", "。"]:
            yield token


def make_novel(title="测试"):
    novel = Novel.objects.create(title=title, file_format="txt", status=NovelStatus.UPLOADED)
    novel.ensure_dirs()
    (novel.source_dir / "book.txt").write_text(SAMPLE, encoding="utf-8")
    novel.source_file = "source/book.txt"
    novel.save()
    return novel


class NovelAPITests(APITestCase):
    def test_upload_creates_novel_and_task(self):
        resp = self.client.post(
            "/api/novels/",
            {"file": SimpleUploadedFile("book.txt", SAMPLE.encode("utf-8"))},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Novel.objects.count(), 1)
        self.assertEqual(Task.objects.count(), 1)

    def test_upload_rejects_bad_format(self):
        resp = self.client.post(
            "/api/novels/",
            {"file": SimpleUploadedFile("book.exe", b"x")},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 400)


class PipelineTests(TestCase):
    def setUp(self):
        self.novel = make_novel()

    def test_pipeline_parse_chunk_embed_retrieve(self):
        pipeline.run_parse(self.novel)
        chapters = io.load_jsonl(self.novel.text_dir / "chapters.jsonl")
        self.assertEqual(len(chapters), 2)
        self.assertEqual(self.novel.meta["chapter_count"], 2)

        pipeline.run_chunk(self.novel)
        chunks = io.load_jsonl(self.novel.chunks_dir / "chunks.jsonl")
        self.assertTrue(len(chunks) > 0)

        with patch.object(pipeline, "get_embedding", return_value=HashingEmbedding(dimension=64)):
            pipeline.run_embed(self.novel)
        store = NumpyVectorStore(self.novel.index_dir)
        self.assertTrue(store.exists())
        self.assertEqual(self.novel.meta["vector_count"], len(chunks))

        with patch("apps.rag.retrieval.get_embedding", return_value=HashingEmbedding(dimension=64)):
            results = retrieve(self.novel, "林晚风是谁")
            self.assertTrue(len(results) > 0)
            self.assertIn("chapter_no", results[0])


class FullPipelineTests(TestCase):
    def setUp(self):
        self.novel = make_novel()

    def test_full_pipeline_end_to_end(self):
        with patch.object(llm_client, "_llm", FakeLLM()), patch.object(llm_client, "_embedding", HashingEmbedding(dimension=64)):
            pipeline.run_full_pipeline(self.novel)

        self.assertEqual(self.novel.meta["chapter_count"], 2)
        self.assertTrue(self.novel.meta["chunk_count"] > 0)
        self.assertTrue(NumpyVectorStore(self.novel.index_dir).exists())
        self.assertEqual(ChapterSummary.objects.filter(novel=self.novel).count(), 2)

        names = set(Character.objects.filter(novel=self.novel).values_list("name", flat=True))
        self.assertIn("林晚风", names)
        self.assertIn("少女", names)

        char = Character.objects.get(novel=self.novel, name="林晚风")
        self.assertIn("林晚风", char.persona_text)


class WorkerTests(TestCase):
    def setUp(self):
        self.novel = make_novel()

    def test_execute_task_full_pipeline(self):
        task = Task.objects.create(novel=self.novel, kind=TaskKind.FULL_PIPELINE, status=TaskStatus.PENDING)
        with patch.object(llm_client, "_llm", FakeLLM()), patch.object(llm_client, "_embedding", HashingEmbedding(dimension=64)):
            execute_task(task)

        task.refresh_from_db()
        self.novel.refresh_from_db()
        self.assertEqual(task.status, TaskStatus.DONE)
        self.assertEqual(task.progress, 100)
        self.assertEqual(self.novel.status, NovelStatus.READY)


class ChatStreamTests(TestCase):
    def setUp(self):
        self.novel = make_novel()
        with patch.object(llm_client, "_llm", FakeLLM()), patch.object(llm_client, "_embedding", HashingEmbedding(dimension=64)):
            pipeline.run_full_pipeline(self.novel)
        self.char = Character.objects.get(novel=self.novel, name="林晚风")
        self.conv = Conversation.objects.create(
            novel=self.novel, character=self.char, system_prompt_snapshot="系统提示词快照"
        )

    def test_chat_stream_and_message_saved(self):
        with patch.object(llm_client, "_llm", FakeLLM()), patch.object(llm_client, "_embedding", HashingEmbedding(dimension=64)):
            resp = self.client.post(
                f"/api/conversations/{self.conv.id}/chat/",
                data=json.dumps({"message": "你好"}),
                content_type="application/json",
            )
        self.assertEqual(resp.status_code, 200)
        body = b"".join(c.encode() if isinstance(c, str) else c for c in resp.streaming_content).decode("utf-8")
        self.assertIn("event: sources", body)
        self.assertIn("event: delta", body)
        self.assertIn("event: done", body)

        assistant = Message.objects.filter(conversation=self.conv, role="assistant").first()
        self.assertIsNotNone(assistant)
        self.assertEqual(assistant.content, "（林晚风低声说）你好。")
        self.assertTrue(len(assistant.sources) > 0)

        # 对话日志已落盘
        log_path = self.novel.conversations_dir / f"{self.conv.id}.jsonl"
        self.assertTrue(log_path.exists())

    def test_chat_stream_without_index_returns_400(self):
        # 用一本未建立索引的新小说，检索应失败并返回可读 400
        fresh = make_novel("未索引")
        char = Character.objects.create(novel=fresh, name="张三", is_approved=True)
        char.refresh_persona()
        conv = Conversation.objects.create(novel=fresh, character=char)
        with patch.object(llm_client, "_embedding", HashingEmbedding(dimension=64)):
            resp = self.client.post(
                f"/api/conversations/{conv.id}/chat/",
                data=json.dumps({"message": "你好"}),
                content_type="application/json",
            )
        self.assertEqual(resp.status_code, 400)
        data = json.loads(resp.content.decode("utf-8"))
        self.assertIn("检索失败", data["detail"])


class ExportTests(TestCase):
    def setUp(self):
        self.novel = make_novel()
        with patch.object(llm_client, "_llm", FakeLLM()), patch.object(llm_client, "_embedding", HashingEmbedding(dimension=64)):
            pipeline.run_full_pipeline(self.novel)
        self.char = Character.objects.get(novel=self.novel, name="林晚风")
        self.char.is_approved = True
        self.char.save()
        self.conv = Conversation.objects.create(novel=self.novel, character=self.char, system_prompt_snapshot="sys")
        Message.objects.create(conversation=self.conv, role="user", content="你好")
        Message.objects.create(conversation=self.conv, role="assistant", content="你好，旅人。", rating="up")

    def test_export_sharegpt(self):
        resp = self.client.get(f"/api/novels/{self.novel.id}/export/?fmt=sharegpt")
        self.assertEqual(resp.status_code, 200)
        rows = [json.loads(line) for line in resp.content.decode("utf-8").splitlines() if line.strip()]
        self.assertTrue(len(rows) >= 1)
        self.assertIn("conversations", rows[0])

    def test_export_characters(self):
        resp = self.client.get(f"/api/novels/{self.novel.id}/export/?fmt=characters")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("林晚风", resp.content.decode("utf-8"))

    def test_export_bad_format(self):
        resp = self.client.get(f"/api/novels/{self.novel.id}/export/?fmt=nope")
        self.assertEqual(resp.status_code, 400)
