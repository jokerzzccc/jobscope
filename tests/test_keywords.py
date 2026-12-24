from __future__ import annotations

import unittest

from helpers import SRC  # noqa: F401 — 确保 src 在 sys.path
from job_scope.keywords import expand_keyword


class KeywordExpansionTests(unittest.TestCase):
    def test_java_bilingual_plan(self):
        r = expand_keyword("Java")
        self.assertEqual(r["coverage"], "dictionary")
        self.assertIn("Java", r["tokens"])
        self.assertIn("Java开发", r["queries"]["cn"])
        self.assertIn("Java Developer", r["queries"]["en"])
        self.assertEqual(r["suggested_keyword"], "Java")
        self.assertIn("JavaScript", r["exclude_signals"])
        linkedin = next(p for p in r["platforms"] if p["key"] == "linkedin")
        self.assertEqual(linkedin["language"], "en")
        self.assertTrue(all(q.isascii() for q in linkedin["queries"]))

    def test_ai_fullstack_chinese_expands_to_english(self):
        r = expand_keyword("AI全栈")
        self.assertEqual(r["coverage"], "dictionary")
        self.assertEqual(r["suggested_keyword"], "AI")
        self.assertTrue({"AI", "全栈/应用开发"}.issubset(set(r["tokens"])))
        self.assertIn("AI全栈", r["queries"]["cn"])
        self.assertIn("AI Application Developer", r["queries"]["en"])
        self.assertTrue(any(c["key"] == "ai-fullstack" for c in r["matched"]))

    def test_english_backend_returns_chinese_queries(self):
        r = expand_keyword("Backend Engineer")
        self.assertEqual(r["coverage"], "dictionary")
        self.assertEqual(r["suggested_keyword"], "后端")
        self.assertTrue(any(c["key"] == "backend" for c in r["matched"]))
        self.assertIn("后端开发", r["queries"]["cn"])
        self.assertIn("Backend Developer", r["queries"]["en"])

    def test_mixed_java_backend(self):
        r = expand_keyword("Java后端")
        keys = {c["key"] for c in r["matched"]}
        self.assertEqual(keys, {"java"})
        self.assertEqual(r["suggested_keyword"], "Java")
        self.assertIn("Java", r["tokens"])
        self.assertIn("Java Backend Engineer", r["queries"]["en"])
        self.assertIn("Java后端", r["queries"]["cn"])
        self.assertNotIn("Go后端", r["queries"]["cn"])

    def test_ai_agent_mixed_language(self):
        r = expand_keyword("AI Agent开发")
        self.assertEqual(r["suggested_keyword"], "AI")
        self.assertTrue(any(c["key"] == "ai-agent" for c in r["matched"]))
        self.assertIn("智能体开发", r["queries"]["cn"])
        self.assertIn("AI Agent Developer", r["queries"]["en"])

    def test_unknown_keyword_falls_back_honestly(self):
        r = expand_keyword("区块链工程师")
        self.assertEqual(r["coverage"], "fallback")
        self.assertEqual(r["matched"], [])
        self.assertEqual(r["suggested_keyword"], "区块链工程师")
        self.assertEqual(r["queries"], {"cn": ["区块链工程师"], "en": ["区块链工程师"]})
        self.assertIn("区块链", r["tokens"])
        self.assertTrue(any("词典尚未覆盖" in n for n in r["notes"]))

    def test_empty_or_too_long_raises(self):
        with self.assertRaises(ValueError):
            expand_keyword("   ")
        with self.assertRaises(ValueError):
            expand_keyword("Java" * 30)


if __name__ == "__main__":
    unittest.main()
