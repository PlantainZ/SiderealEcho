"""rag 引擎的纯函数测试：切分、章节检测、JSON 提取、向量库与检索。"""
from django.test import TestCase

from apps.llm import HashingEmbedding, extract_json
from apps.rag.chunking import build_chunks, chunk_text
from apps.rag.parsers import detect_chapters
from apps.rag.vectorstore import NumpyVectorStore

SAMPLE = """第一章 相遇
林晚风站在城门口，望着远方。他是一个沉默的剑客。
"你叫什么名字？"少女问道。
"林晚风。"他低声说。

第二章 离别
多年后，林晚风再次回到这里，却已物是人非。
"""


class ChunkingTests(TestCase):
    def test_chunk_text_returns_nonempty(self):
        chunks = chunk_text("第一段\n第二段\n第三段", 10, 2)
        self.assertTrue(len(chunks) >= 1)
        self.assertTrue(all(c for c in chunks))

    def test_build_chunks_has_metadata(self):
        chapters = [{"no": 1, "title": "第一章", "text": "a\nb\nc"}]
        records = build_chunks(chapters, "novel-x", 5, 1)
        self.assertTrue(len(records) >= 1)
        self.assertEqual(records[0]["chapter_no"], 1)
        self.assertEqual(records[0]["novel_id"], "novel-x")


class ParserTests(TestCase):
    def test_detect_chapters(self):
        chapters = detect_chapters(SAMPLE)
        self.assertEqual(len(chapters), 2)
        self.assertTrue(chapters[0]["title"].startswith("第一章"))
        self.assertIn("林晚风", chapters[0]["text"])

    def test_detect_chapters_fallback(self):
        chapters = detect_chapters("没有章节标题的纯文本内容")
        self.assertEqual(len(chapters), 1)
        self.assertEqual(chapters[0]["no"], 1)


class JsonTests(TestCase):
    def test_extract_json_fence(self):
        self.assertEqual(extract_json('```json\n{"a": 1}\n```'), {"a": 1})

    def test_extract_json_with_noise(self):
        self.assertEqual(extract_json('结果如下：[1, 2, 3]，完毕'), [1, 2, 3])

    def test_extract_json_invalid(self):
        self.assertIsNone(extract_json("完全不是 JSON"))


class VectorStoreTests(TestCase):
    def test_save_load_roundtrip(self):
        from tempfile import TemporaryDirectory

        records = [{"id": "1", "chapter_no": 1, "text": "你好"}]
        vectors = [[0.1, 0.2, 0.3]]
        with TemporaryDirectory() as tmp:
            store = NumpyVectorStore(tmp)
            store.save(records, vectors)
            self.assertTrue(store.exists())
            loaded_records, loaded_vectors = store.load()
            self.assertEqual(loaded_records, records)
            self.assertEqual(loaded_vectors.shape, (1, 3))
