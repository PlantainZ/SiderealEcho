"""finetune 导出格式的纯函数测试。"""
from django.test import TestCase

from apps.finetune.exporters import filter_records, to_alpaca, to_chatml, to_sharegpt

RECORD = {
    "novel_id": "x", "character_id": "c", "character_name": "林晚风",
    "system": "系统提示词",
    "messages": [
        {"role": "user", "content": "你好", "rating": None, "sources": []},
        {"role": "assistant", "content": "你好，旅人。", "rating": "up", "sources": []},
    ],
}


class ExporterTests(TestCase):
    def test_sharegpt(self):
        out = to_sharegpt([RECORD])
        self.assertEqual(out[0]["conversations"][0]["from"], "system")
        self.assertEqual(out[0]["conversations"][1], {"from": "human", "value": "你好"})
        self.assertEqual(out[0]["conversations"][2], {"from": "gpt", "value": "你好，旅人。"})

    def test_alpaca(self):
        out = to_alpaca([RECORD])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["input"], "你好")
        self.assertEqual(out[0]["output"], "你好，旅人。")

    def test_chatml(self):
        text = to_chatml([RECORD])
        self.assertIn("<|im_start|>system", text)
        self.assertIn("<|im_start|>user", text)
        self.assertIn("<|im_start|>assistant", text)

    def test_filter_records_up(self):
        good = [RECORD]
        bad = [{
            **RECORD,
            "messages": [
                {"role": "user", "content": "x", "rating": None, "sources": []},
                {"role": "assistant", "content": "y", "rating": "down", "sources": []},
            ],
        }]
        self.assertEqual(filter_records(good + bad, "up"), good)
        self.assertEqual(len(filter_records(good + bad, "all")), 2)
