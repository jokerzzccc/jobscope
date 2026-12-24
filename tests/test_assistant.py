from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from helpers import SRC  # noqa: F401 — 确保 src 在 sys.path
from job_scope.assistant import plan_search


class AssistantPlanTests(unittest.TestCase):
    def setUp(self):
        self._env = patch.dict(os.environ, {
            "JOB_SCOPE_LLM_BASE_URL": "", "JOB_SCOPE_LLM_API_KEY": "", "JOB_SCOPE_LLM_MODEL": "",
        })
        self._env.start()
        self.addCleanup(self._env.stop)

    def test_natural_language_ai_fullstack_preferences(self):
        r = plan_search("帮我在成都找 20K 以上的 AI 全栈岗位，最好外企或官网直招")
        self.assertEqual(r["provider"], "local-rules")
        self.assertFalse(r["ai_enhanced"])
        self.assertEqual(r["intent"]["city"], "成都")
        self.assertEqual(r["intent"]["salary_floor_k"], 20)
        self.assertIn("外企优先", r["intent"]["preferences"])
        self.assertIn("官网直招优先", r["intent"]["preferences"])
        self.assertIn("AI", r["tokens"])
        self.assertIn("AI 全栈 / 应用开发", r["matched_labels"])
        self.assertIn("AI Application Developer", r["queries"]["en"])
        # 自然语言整句不能直接变成平台搜索词
        self.assertNotIn(r["query"], r["queries"]["cn"])
        self.assertTrue(all(r["query"] != q for q in r["queries"]["en"]))
        self.assertEqual(len(r["steps"]), 4)
        self.assertIn("成都", r["summary"])

    def test_java_backend_with_city_and_experience(self):
        r = plan_search("Java 后端，3-5 年，成都，本科")
        self.assertEqual(r["intent"]["city"], "成都")
        self.assertIsNone(r["intent"]["salary_floor_k"])
        self.assertIn("Java", r["tokens"])
        self.assertIn("Java Backend Engineer", r["queries"]["en"])
        self.assertIn("Java后端", r["queries"]["cn"])

    def test_english_remote_salary_and_city(self):
        r = plan_search("Backend Engineer, remote, 25k+ in Chengdu")
        self.assertEqual(r["intent"]["city"], "成都")
        self.assertEqual(r["intent"]["salary_floor_k"], 25)
        self.assertIn("远程可选", r["intent"]["preferences"])
        self.assertTrue(any(c["key"] == "backend" for c in r["matched"]))
        self.assertTrue(all(q.isascii() for q in r["queries"]["en"]))

    def test_ai_agent_bilingual(self):
        r = plan_search("AI Agent 开发，中英文岗位都想看")
        self.assertEqual(r["suggested_keyword"], "AI")
        self.assertIn("智能体开发", r["queries"]["cn"])
        self.assertIn("AI Agent Developer", r["queries"]["en"])
        self.assertIsNone(r["intent"]["salary_floor_k"])

    def test_unknown_keyword_is_transparent(self):
        r = plan_search("帮我在成都找区块链工程师，20K以上")
        self.assertEqual(r["coverage"], "fallback")
        self.assertEqual(r["intent"]["city"], "成都")
        self.assertEqual(r["intent"]["salary_floor_k"], 20)
        self.assertTrue(any("词典尚未覆盖" in n for n in r["notes"]))

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            plan_search("   ")


if __name__ == "__main__":
    unittest.main()
