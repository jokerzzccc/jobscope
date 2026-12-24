from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from helpers import FIXTURES, SAMPLE_PATH, make_store, sample_payload
from job_scope.importer import (
    ImportValidationError, WHITELIST_FIELDS, import_payload, load_json_file,
    normalize_job, parse_aijob_payload,
)


class NormalizeJobTests(unittest.TestCase):
    def test_whitelist_and_ignored_personal_ai_fields(self):
        payload = sample_payload()
        raw = payload[0]
        self.assertIn("fit", raw)
        rec = normalize_job(raw)
        self.assertEqual(rec["title"], "软件开发工程师（腾讯云后台方向）")
        self.assertEqual(rec["hit_type"], "core")
        self.assertEqual(rec["salary_mid_k"], 27.5)
        self.assertEqual(rec["salary_months"], 16)
        self.assertEqual(rec["company"], "腾讯科技（成都）有限公司")
        self.assertEqual(rec["city"], "成都")
        self.assertEqual(rec["district"], "高新区")
        # 不应包含招聘者、AI 匹配、招呼语、投递等任何字段或内容
        dump = json.dumps(rec, ensure_ascii=False)
        for forbidden in ("bossName", "bossTitle", "示例招聘者", "演示招呼语", "overallScore", "application", "greeting", "fit"):
            self.assertNotIn(forbidden, dump)
        self.assertNotIn("fit", rec)
        self.assertNotIn("bossName", rec)
        self.assertIn("externalId", WHITELIST_FIELDS)

    def test_punctuation_preserved(self):
        rec = normalize_job(sample_payload()[0])
        self.assertIn("，", rec["description"])
        self.assertIn("。", rec["description"])

    def test_salary_negotiable_is_not_used(self):
        payload = sample_payload()
        raw = next(x for x in payload if x["salary"] == "面议")
        rec = normalize_job(raw)
        self.assertEqual(rec["salary_status"], "negotiable")
        self.assertIsNone(rec["salary_mid_k"])
        self.assertEqual(rec["salary_raw"], "面议")

    def test_missing_title_or_company_raises(self):
        with self.assertRaises(ImportValidationError):
            normalize_job({"title": "", "company": "某公司"})
        with self.assertRaises(ImportValidationError):
            normalize_job({"title": "开发", "company": "  "})

    def test_identity_stable_across_imports(self):
        raw = sample_payload()[0]
        self.assertEqual(normalize_job(raw)["id"], normalize_job(raw)["id"])
        self.assertEqual(normalize_job(raw)["id"], normalize_job(dict(raw, salary="999K"))["id"])


class ParsePayloadTests(unittest.TestCase):
    def test_sample_file_parses_28_records(self):
        payload = load_json_file(str(SAMPLE_PATH))
        records, issues = parse_aijob_payload(payload)
        self.assertEqual(len(records), 28)
        self.assertEqual(issues, [])
        self.assertEqual(sum(1 for r in records if r["hit_type"] == "core"), 8)
        self.assertEqual(len({r["company_norm"] for r in records}), 8)
        self.assertEqual(sum(1 for r in records if r["salary_status"] == "ok"), 27)

    def test_accepts_object_with_jobs_key(self):
        records, issues = parse_aijob_payload({"jobs": sample_payload()[:2]})
        self.assertEqual(len(records), 2)
        self.assertEqual(issues, [])

    def test_empty_or_wrong_shape_raises(self):
        for payload in ([], {}, {"jobs": []}, "not a list", 12):
            with self.subTest(payload=type(payload).__name__):
                with self.assertRaises(ImportValidationError):
                    parse_aijob_payload(payload)

    def test_invalid_rows_skipped_and_reported(self):
        good = sample_payload()[0]
        with self.assertRaises(ImportValidationError):
            parse_aijob_payload([{"title": "", "company": ""}])
        records, issues = parse_aijob_payload([good, {"title": "", "company": ""}, good])
        self.assertEqual(len(records), 1)
        self.assertEqual(len(issues), 2)
        self.assertTrue(all("reason" in x for x in issues))

    def test_invalid_json_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ImportValidationError):
                load_json_file(str(p))
            with self.assertRaises(ImportValidationError):
                load_json_file(str(Path(td) / "missing.json"))

    def test_bom_json_supported(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bom.json"
            p.write_text(json.dumps(sample_payload()[:1], ensure_ascii=False), encoding="utf-8-sig")
            payload = load_json_file(str(p))
            records, _ = parse_aijob_payload(payload)
            self.assertEqual(len(records), 1)


class PersistenceTests(unittest.TestCase):
    def test_import_deduplicates_by_project(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            try:
                project = store.create_project("t", "软件开发", "成都")
                payload = sample_payload()
                first = import_payload(store, project["id"], payload, filename="export.json")
                self.assertEqual((first["added"], first["updated"], first["skipped"]), (28, 0, 0))
                second = import_payload(store, project["id"], payload, filename="export.json")
                self.assertEqual((second["added"], second["updated"], second["skipped"]), (0, 28, 0))
                self.assertEqual(len(store.iter_jobs(project["id"])), 28)
                self.assertEqual(len(store.list_batches(project["id"])), 2)
                # 确认个人信息没有写入数据库任一字段
                dump = json.dumps(store.iter_jobs(project["id"]), ensure_ascii=False)
                self.assertNotIn("示例招聘者", dump)
                self.assertNotIn("演示招呼语", dump)
                self.assertNotIn("overallScore", dump)
            finally:
                store.close()

    def test_import_records_demo_flag(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            try:
                project = store.create_project("demo", "软件开发", "成都", is_demo=True)
                import_payload(store, project["id"], sample_payload(), is_demo=True)
                jobs = store.iter_jobs(project["id"])
                self.assertTrue(all(j["is_demo"] for j in jobs))
                self.assertTrue(store.get_project(project["id"])["is_demo"])
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()

