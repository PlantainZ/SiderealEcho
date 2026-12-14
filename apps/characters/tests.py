"""characters 的纯函数测试：角色聚合与 persona 渲染。"""
from django.test import TestCase

from apps.characters.extraction import merge_entries
from apps.characters.models import Character
from apps.characters.persona import render_persona
from apps.library.models import Novel


class MergeTests(TestCase):
    def test_merge_entries(self):
        entries = [
            {
                "name": "林晚风", "aliases": ["林"], "role": "protagonist",
                "personality": "沉默", "speech_style": "简短",
                "relationships": [{"name": "少女", "relation": "朋友"}],
                "key_facts": ["是剑客"], "chapter_no": 1,
            },
            {
                "name": "林晚风", "aliases": [], "role": "protagonist",
                "personality": "执着", "speech_style": "",
                "relationships": [{"name": "少女", "relation": "故人"}],
                "key_facts": ["回到旧地"], "chapter_no": 2,
            },
        ]
        merged = merge_entries(entries)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["name"], "林晚风")
        self.assertEqual(merged[0]["role"], "protagonist")
        self.assertIn("沉默", merged[0]["personality"])
        self.assertIn("执着", merged[0]["personality"])
        self.assertEqual(merged[0]["first_chapter"], 1)
        self.assertEqual(merged[0]["last_chapter"], 2)


class PersonaTests(TestCase):
    def test_render_persona(self):
        novel = Novel.objects.create(title="测试", file_format="txt")
        character = Character.objects.create(novel=novel, name="林晚风", role="protagonist", personality="沉默")
        text = render_persona(character)
        self.assertIn("林晚风", text)
        self.assertIn("主角", text)
        self.assertIn("沉默", text)
