from __future__ import annotations

import csv
import os
import tempfile
import unittest
from pathlib import Path

from helpers import make_store
from job_scope.company_list import (
    MAIN_HEADERS, build_company_list_rows, generate_company_list,
)
from job_scope.importer import import_payload
from job_scope.ownership import is_foreign_related, ownership_for


def _job(i: int, title: str, company: str, scale: str, *, industry: str = "计算机软件",
         skills: list[str] | None = None, description: str = "") -> dict:
    return {
        "externalId": f"t-{i}", "title": title, "company": company,
        "salary": "15-25K", "location": "成都·高新区", "experience": "3-5年", "degree": "本科",
        "companyScale": scale, "companyStage": "不需要融资", "industry": industry,
        "skills": skills or [], "welfare": ["五险一金"], "description": description or "负责软件开发与维护。",
        "sourceUrl": f"https://example.invalid/job/{i}", "firstSeen": "2026-12-20T10:00:00+08:00",
        "lastSeen": "2026-12-21T10:00:00+08:00", "isNew": True,
    }


class OwnershipTests(unittest.TestCase):
    def test_known_foreign_jv_and_domestic(self):
        self.assertEqual(ownership_for("Newegg新蛋集团")["group"], "foreign")
        self.assertEqual(ownership_for("万宝盛华")["group"], "foreign")
        self.assertEqual(ownership_for("万宝盛华企业管理...")["group"], "foreign")
        self.assertEqual(ownership_for("外企德科数字")["group"], "jv")
        self.assertTrue(is_foreign_related(ownership_for("外企德科数字")))
        self.assertEqual(ownership_for("华为")["group"], "domestic")
        self.assertEqual(ownership_for("南京抖团信息咨询服务")["group"], "domestic")
        self.assertEqual(ownership_for("四川星辰佳")["group"], "domestic")
        self.assertEqual(ownership_for("中科飞测")["group"], "domestic")
        self.assertEqual(ownership_for("信必优Symbio")["group"], "domestic")

    def test_unknown_is_not_guessed(self):
        ow = ownership_for("零界汽车")
        self.assertEqual(ow["group"], "unknown")
        self.assertEqual(ow["label"], "待核实")
        self.assertIn("不强行", ow["basis"])
        ow2 = ownership_for("某不知名科技有限公司")
        self.assertEqual(ow2["group"], "unknown")
        self.assertEqual(ow2["sources"], [])

    def test_foreign_entries_carry_sources(self):
        for name in ("Newegg新蛋集团", "万宝盛华", "外企德科数字"):
            ow = ownership_for(name)
            self.assertTrue(ow["basis"])
            self.assertTrue(ow["sources"])
            self.assertTrue(all(s["url"].startswith("https://") for s in ow["sources"]))


class CompanyListTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.old_output = os.environ.get("JOB_SCOPE_OUTPUT_DIR")
        os.environ["JOB_SCOPE_OUTPUT_DIR"] = str(Path(self.td.name) / "output")
        self.store = make_store(self.td.name)
        self.project = self.store.create_project("企业名单测试", "软件开发", "成都")
        jobs = [
            _job(1, "通信软件开发工程师", "华为", "10000人以上", skills=["C++", "C"], description="负责通信底层开发。"),
            _job(2, "软件开发&软件测试", "华为", "10000人以上", skills=["Java", "Spring", "MySQL"], description="负责业务系统 Java 开发。"),
            _job(3, "软件开发/测试工程师", "外企德科数字", "10000人以上", skills=["Java", "Python"], description="负责企业软件开发。"),
            _job(4, "软件开发工程师", "万宝盛华", "1000-9999人", skills=["Java"], description="Java 后端开发。"),
            _job(5, "AI软件开发实习生", "Newegg新蛋集团", "500-999人", skills=["Java", "Python"], description="参与 AI 应用与大模型相关开发，了解 LLM/RAG。"),
            _job(6, "软件开发（成都）", "零界汽车", "100-499人", skills=["C++", "Python"], description="负责汽车软件开发。"),
            _job(7, "软件开发工程师", "某不知名科技有限公司", "20-99人", skills=[], description="负责软件开发。"),
        ]
        payload = [dict(x, sourceUrl=f"https://example.invalid/job/{i}") for i, x in enumerate(jobs, 1)]
        import_payload(self.store, self.project["id"], payload, filename="test.json")

    def tearDown(self):
        self.store.close()
        if self.old_output is None:
            os.environ.pop("JOB_SCOPE_OUTPUT_DIR", None)
        else:
            os.environ["JOB_SCOPE_OUTPUT_DIR"] = self.old_output
        self.td.cleanup()

    def test_rows_sorted_by_size_with_foreign_first_in_tie(self):
        rows = build_company_list_rows(self.store, self.project["id"])
        self.assertEqual([r["company"] for r in rows], [
            "外企德科数字", "华为", "万宝盛华", "Newegg新蛋集团",
            "零界汽车", "某不知名科技有限公司",
        ])
        self.assertEqual(rows[0]["ownership_group_label"], "外企/合资")
        self.assertEqual(rows[1]["ownership_group_label"], "国内企业")
        self.assertEqual(rows[2]["ownership_label"], "外企（美资背景，港股上市）")
        self.assertEqual(rows[-1]["ownership_label"], "待核实")
        huawei = next(r for r in rows if r["company"] == "华为")
        self.assertEqual(huawei["job_count"], 2)
        self.assertEqual(huawei["java_jobs"], 1)
        self.assertEqual(huawei["ai_jobs"], 0)
        newegg = next(r for r in rows if r["company"] == "Newegg新蛋集团")
        self.assertEqual(newegg["java_jobs"], 1)
        self.assertEqual(newegg["ai_jobs"], 1)
        self.assertEqual(newegg["size_rank"], 500)
        self.assertEqual(rows[0]["seq"], 1)

    def test_generate_xlsx_csv_markdown(self):
        res = generate_company_list(self.store, self.project["id"])
        self.assertEqual(set(res["files"]), {"excel", "csv", "markdown"})
        self.assertEqual(res["summary"]["companies"], 6)
        self.assertEqual(res["summary"]["jobs"], 7)
        self.assertEqual(res["summary"]["foreign"], 2)
        self.assertEqual(res["summary"]["jv"], 1)
        self.assertEqual(res["summary"]["foreign_related"], 3)
        self.assertEqual(res["summary"]["domestic"], 1)
        self.assertEqual(res["summary"]["unknown"], 2)
        self.assertEqual(res["summary"]["external_leads"], 1)
        out = Path(self.td.name) / "output"
        for key, f in res["files"].items():
            self.assertTrue((out / f["relative_path"]).exists(), key)
            self.assertGreater(f["bytes"], 100)
        from openpyxl import load_workbook
        wb = load_workbook(out / res["files"]["excel"]["relative_path"], data_only=True)
        self.assertEqual(wb.sheetnames, ["全部企业", "外企与合资", "国内企业", "待核实", "补充线索", "口径与来源"])
        ws = wb["全部企业"]
        self.assertEqual(ws.max_row, 10)  # 标题/副标题/空行/表头 + 6 家企业
        self.assertEqual(ws["B4"].value, "企业名称")
        self.assertEqual(ws["B5"].value, "外企德科数字")
        self.assertEqual(ws["B6"].value, "华为")
        self.assertEqual(ws["C5"].value, "外企/合资")
        self.assertEqual(wb["外企与合资"].max_row, 7)
        self.assertEqual(wb["国内企业"].max_row, 5)
        self.assertEqual(wb["待核实"].max_row, 6)
        lead_text = " ".join(str(c.value or "") for row in wb["补充线索"].iter_rows() for c in row)
        self.assertIn("友邦人寿保险有限公司", lead_text)
        with open(out / res["files"]["csv"]["relative_path"], encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], MAIN_HEADERS)
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[1][1], "外企德科数字")
        md = (out / res["files"]["markdown"]["relative_path"]).read_text(encoding="utf-8-sig")
        self.assertIn("按企业规模排序", md)
        self.assertIn("外企 / 中外合资背景企业", md)
        self.assertIn("友邦人寿保险有限公司", md)
        self.assertIn("不是成都全量企业榜", md)
        self.assertIn("万宝盛华", md)

    def test_missing_project_raises(self):
        with self.assertRaises(KeyError):
            generate_company_list(self.store, "p-missing")


if __name__ == "__main__":
    unittest.main()
