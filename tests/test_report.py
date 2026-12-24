from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import import_sample, make_store
from job_scope.official.base import AdapterResult
from job_scope.official.service import refresh_official_for_project
from job_scope.report import _safe_cell, generate_reports


def _fake_fetchers():
    def fake_tencent(entry, keyword, city, session=None, timeout=25):
        return AdapterResult(
            status="readable", reported_total=12, query_note="测试腾讯检索",
            jobs=[{"job_uid": "t1", "title": "后台开发工程师（成都）", "location": "成都",
                   "department": "CSIG", "job_category": "技术", "employment_type": "全职",
                   "published_at": "2026-12-01", "source_url": "https://careers.tencent.com/jobdesc.html?postId=t1",
                   "description": "负责后端开发。"}],
            meta={"query_mode": "keyword"},
        )
    def fake_moka(entry, keyword, city, session=None, timeout=25):
        return AdapterResult(
            status="readable", reported_total=74, query_note="测试 Moka 官方招聘系统",
            jobs=[{"job_uid": "m1", "title": "高级软件开发工程师", "location": "成都", "department": "研发",
                   "job_category": "软件研发", "employment_type": "全职", "published_at": "2026-11-12",
                   "source_url": "https://app.mokahr.com/social-recruitment/xgimi/166563#/job/m1",
                   "description": "负责系统开发。"}],
            meta={"query_mode": "full_board"},
        )
    return {"tencent": fake_tencent, "moka": fake_moka}


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.old_data = os.environ.get("JOB_SCOPE_DATA_DIR")
        self.old_out = os.environ.get("JOB_SCOPE_OUTPUT_DIR")
        self.data_dir = Path(self.td.name) / "data"
        self.out_dir = Path(self.td.name) / "output"
        os.environ["JOB_SCOPE_DATA_DIR"] = str(self.data_dir)
        os.environ["JOB_SCOPE_OUTPUT_DIR"] = str(self.out_dir)
        self.store = make_store(str(self.data_dir))
        self.store.close()
        self.store = make_store(str(self.data_dir))
        self.project, _ = import_sample(self.store)
        self.pid = self.project["id"]
        refresh_official_for_project(self.store, self.pid, fetchers=_fake_fetchers())

    def tearDown(self):
        self.store.close()
        if self.old_data is None:
            os.environ.pop("JOB_SCOPE_DATA_DIR", None)
        else:
            os.environ["JOB_SCOPE_DATA_DIR"] = self.old_data
        if self.old_out is None:
            os.environ.pop("JOB_SCOPE_OUTPUT_DIR", None)
        else:
            os.environ["JOB_SCOPE_OUTPUT_DIR"] = self.old_out
        self.td.cleanup()

    def test_generate_four_outputs_consistent(self):
        res = generate_reports(self.store, self.pid)
        self.assertEqual(res["summary"], {"jobs": 28, "companies": 8, "official_matched_jobs": 2})
        files = res["files"]
        self.assertEqual(set(files), {"markdown", "excel", "csv", "json"})
        for f in files.values():
            self.assertTrue(Path(f["relative_path"]).as_posix().startswith(("data/", "reports/")))
            target = self.out_dir / f["relative_path"]
            self.assertTrue(target.exists(), target)
            self.assertGreater(f["bytes"], 100)
            self.assertEqual(f["download_url"], f"/api/download?path={f['relative_path']}")

        md = next((self.out_dir / "reports").glob("*.md")).read_text(encoding="utf-8-sig")
        self.assertIn("# 软件开发 · 成都（测试） · 岗位调研报告", md)
        self.assertIn("示例数据提示", md)
        self.assertIn("本次共纳入 **28** 条去重岗位样本", md)
        self.assertIn("极米科技股份有限公司", md)
        self.assertIn("高级软件开发工程师", md)
        self.assertIn("不代表任何单一平台或全市场岗位总量", md)
        self.assertIn("口径", md)

        csv_path = next((self.out_dir / "data").glob("*.csv"))
        with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
            rows = list(csv.reader(csv_file))
        self.assertEqual(len(rows), 29)
        self.assertEqual(len(rows[0]), 23)
        self.assertEqual(rows[0][0], "序号")
        self.assertEqual(rows[1][1], "软件开发工程师（英语学习产品）")
        self.assertIn("示例数据", rows[1])

        json_path = next((self.out_dir / "data").glob("*.json"))
        data = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(data["overview"]["sample"]["jobs"], 28)
        self.assertEqual(len(data["jobs"]), 28)
        self.assertEqual(len(data["companies"]), 8)
        self.assertEqual(data["official"]["summary"]["matched_jobs_total"], 2)
        self.assertEqual(len(data["official"]["sources"]), 8)
        # 不泄露任何演示用招聘者/AI 字段
        self.assertNotIn("示例招聘者", json_path.read_text(encoding="utf-8"))
        self.assertNotIn("演示招呼语", json_path.read_text(encoding="utf-8"))

    def test_excel_workbook_sheets_and_counts(self):
        from openpyxl import load_workbook
        res = generate_reports(self.store, self.pid)
        wb = load_workbook(self.out_dir / res["files"]["excel"]["relative_path"], data_only=True)
        self.assertEqual(wb.sheetnames, ["总览", "公司分析", "岗位样本", "官网核验", "官网岗位", "口径说明"])
        ws = wb["岗位样本"]
        self.assertEqual(ws.max_row, 29)
        self.assertEqual(ws.max_column, 25)
        self.assertEqual(ws["B1"].value, "岗位标题")
        self.assertEqual(ws["B2"].value, "软件开发工程师（英语学习产品）")
        self.assertEqual(ws["W1"].value, "原文链接")
        self.assertTrue(ws["W2"].hyperlink.target.startswith("https://example.invalid/demo-job/"))
        comp = wb["公司分析"]
        self.assertEqual(comp.max_row, 9)
        self.assertEqual(comp["B1"].value, "公司")
        names = {comp.cell(row=r, column=2).value for r in range(2, comp.max_row + 1)}
        self.assertIn("极米科技股份有限公司", names)
        off = wb["官网核验"]
        self.assertEqual(off.max_row, 9)
        self.assertEqual(off["B1"].value, "状态")
        # 生成两次 filenames 不同，不覆盖前一份
        res2 = generate_reports(self.store, self.pid)
        self.assertNotEqual(res["files"]["markdown"]["name"], res2["files"]["markdown"]["name"])

    def test_refuses_missing_project(self):
        with self.assertRaises(KeyError):
            generate_reports(self.store, "p-does-not-exist")

    def test_formula_injection_safe_cell(self):
        self.assertEqual(_safe_cell("=HYPERLINK('http://evil')"), "'=HYPERLINK('http://evil')")
        self.assertEqual(_safe_cell("+cmd"), "'+cmd")
        self.assertEqual(_safe_cell("正常文本"), "正常文本")
        self.assertEqual(_safe_cell(123), 123)


if __name__ == "__main__":
    unittest.main()
