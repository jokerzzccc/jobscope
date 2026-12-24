from __future__ import annotations

import tempfile
import unittest

from helpers import import_sample, make_store, sample_payload
from job_scope.analysis import (
    build_companies, build_facets, build_official_payload, build_overview, company_aggregates,
    percentile, salary_stats,
)
from job_scope.importer import import_payload
from job_scope.official.base import AdapterResult
from job_scope.official.service import refresh_official_for_project, sync_registry_sources


def _fake_fetchers():
    def fake_tencent(entry, keyword, city, session=None, timeout=25):
        return AdapterResult(
            status="readable", reported_total=12, query_note="测试腾讯接口",
            jobs=[
                {"job_uid": "t1", "title": "后台开发工程师（成都）", "location": "成都", "department": "CSIG",
                 "job_category": "技术", "employment_type": "全职", "published_at": "2026-12-01",
                 "source_url": "https://careers.tencent.com/jobdesc.html?postId=t1", "description": "负责后端开发。"},
                {"job_uid": "t2", "title": "销售经理", "location": "成都", "department": "CSIG",
                 "job_category": "销售", "employment_type": "全职", "published_at": "2026-12-01",
                 "source_url": "https://careers.tencent.com/jobdesc.html?postId=t2", "description": "负责销售。"},
                {"job_uid": "t3", "title": "后台开发工程师（深圳）", "location": "深圳", "department": "CSIG",
                 "job_category": "技术", "employment_type": "全职", "published_at": "2026-12-01",
                 "source_url": "https://careers.tencent.com/jobdesc.html?postId=t3", "description": "负责后端开发。"},
            ],
            meta={"query_mode": "keyword"},
        )
    def fake_moka(entry, keyword, city, session=None, timeout=25):
        return AdapterResult(
            status="readable", reported_total=4, query_note="测试 Moka 全量", meta={"query_mode": "full_board"},
            jobs=[
                {"job_uid": "m1", "title": "高级软件开发工程师", "location": "成都", "department": "研发",
                 "job_category": "软件研发", "employment_type": "全职", "published_at": "2026-11-12",
                 "source_url": "https://app.mokahr.com/social-recruitment/xgimi/166563#/job/m1", "description": "负责系统开发。"},
                {"job_uid": "m2", "title": "成像光学工程师", "location": "成都", "department": "研发",
                 "job_category": "研发", "employment_type": "全职", "published_at": "2026-11-12",
                 "source_url": "https://app.mokahr.com/social-recruitment/xgimi/166563#/job/m2", "description": "负责光学设计。"},
                {"job_uid": "m3", "title": "软件开发工程师", "location": "深圳", "department": "研发",
                 "job_category": "软件研发", "employment_type": "全职", "published_at": "2026-11-12",
                 "source_url": "https://app.mokahr.com/social-recruitment/xgimi/166563#/job/m3", "description": "负责系统开发。"},
            ],
        )
    return {"tencent": fake_tencent, "moka": fake_moka}


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.store = make_store(self.td.name)
        self.project, self.summary = import_sample(self.store, demo=True)
        self.pid = self.project["id"]

    def tearDown(self):
        self.store.close()
        self.td.cleanup()

    def test_percentile_and_empty_salary(self):
        self.assertIsNone(percentile([], 0.25))
        self.assertEqual(percentile([10, 20, 30, 40], 0.5), 25.0)
        self.assertEqual(salary_stats([]), {"n": 0, "coverage": 0.0, "median_k": None, "p25_k": None, "p75_k": None, "min_k": None, "max_k": None})

    def test_overview_core_metrics(self):
        o = build_overview(self.store, self.pid)
        self.assertEqual(o["sample"]["jobs"], 28)
        self.assertEqual(o["sample"]["companies"], 8)
        self.assertEqual(o["sample"]["core"], 8)
        self.assertEqual(o["sample"]["related"], 20)
        self.assertEqual(o["sample"]["demo_jobs"], 28)
        self.assertEqual(o["salary"]["n"], 27)
        self.assertEqual(o["salary"]["median_k"], 24.0)
        self.assertEqual(o["salary"]["p25_k"], 20.0)
        self.assertEqual(o["salary"]["p75_k"], 28.0)
        self.assertEqual(o["salary"]["coverage"], 96.4)
        roles = {r["label"]: r["count"] for r in o["roles"]}
        self.assertEqual(sum(roles.values()), 28)
        self.assertEqual(roles["前端/客户端"], 6)
        self.assertEqual(roles["软件开发（通用）"], 4)
        self.assertEqual(roles["测试/质量"], 4)
        self.assertEqual(roles["后端/服务端"], 4)
        self.assertEqual(o["salary_distribution"]["known"], 27)
        self.assertEqual(o["salary_distribution"]["unknown"], 1)
        self.assertEqual(sum(b["count"] for b in o["salary_distribution"]["bands"]), 27)
        self.assertEqual(o["skills"][0]["label"], "MySQL")
        self.assertEqual(o["skills"][0]["count"], 8)
        self.assertTrue(any("示例" in w["text"] for w in o["warnings"]))

    def test_anonymous_placeholder_is_not_counted_as_company(self):
        jobs = [{
            "company": "匿名/猎头岗位（猎聘）", "company_norm": "匿名猎头岗位猎聘",
            "role": "后端/服务端", "hit_type": "core", "experience": "未注明", "degree": "未注明",
        }]
        self.assertEqual(company_aggregates(jobs), [])
        self.assertEqual(build_facets(jobs)["companies"], [])
        self.assertEqual(build_facets(jobs)["roles"][0]["count"], 1)

    def test_overview_official_statuses_before_refresh(self):
        o = build_overview(self.store, self.pid)
        os = o["official_summary"]
        self.assertEqual(os["total_companies"], 8)
        self.assertEqual(os["pending"], 2)
        self.assertEqual(os["entry_found"], 2)
        self.assertEqual(os["unregistered"], 4)
        self.assertEqual(os["readable"], 0)
        companies = {c["company"]: c for c in o["companies"]}
        self.assertEqual(companies["极米科技股份有限公司"]["official_status"], "pending")
        self.assertEqual(companies["腾讯科技（成都）有限公司"]["official_registry_key"], "tencent")
        self.assertEqual(companies["成都字节跳动科技有限公司"]["official_status"], "entry_found")
        self.assertEqual(companies["成都三快科技有限公司"]["official_registry_key"], "meituan")

    def test_company_aggregates(self):
        cs = build_companies(self.store, self.pid)["items"]
        self.assertEqual(len(cs), 8)
        self.assertEqual([c["rank"] for c in cs], list(range(1, 9)))
        counts = [c["job_count"] for c in cs]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual(sum(counts), 28)
        xg = next(c for c in cs if c["company"] == "极米科技股份有限公司")
        self.assertEqual(xg["job_count"], 4)
        self.assertEqual(xg["top_roles"][0]["count"], 1)
        self.assertEqual(xg["salary"]["median_k"], 23.75)
        filtered = build_companies(self.store, self.pid, "极米")["items"]
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["company"], "极米科技股份有限公司")

    def test_refresh_official_with_fake_fetchers(self):
        res = refresh_official_for_project(self.store, self.pid, fetchers=_fake_fetchers())
        self.assertEqual(res["attempts"], 2)
        self.assertEqual(res["summary"], {"readable": 2})
        off = build_official_payload(self.store, self.pid)
        self.assertEqual(off["summary"]["readable"], 2)
        self.assertEqual(off["summary"]["matched_jobs_total"], 2)
        sources = {s["company_name"]: s for s in off["sources"]}
        tencent = sources["腾讯科技（成都）有限公司"]
        self.assertEqual(tencent["status"], "readable")
        self.assertEqual(tencent["reported_total"], 12)
        self.assertEqual(tencent["city_count"], 2)
        self.assertEqual(tencent["matched_count"], 1)
        self.assertEqual(len(tencent["official_jobs_matched"]), 1)
        self.assertEqual(tencent["official_jobs_matched"][0]["title"], "后台开发工程师（成都）")
        # 非研发岗位虽在成都，但不计入 matched；非成都岗位不存储
        jobs = self.store.list_official_jobs(self.pid, matched_only=False)
        self.assertEqual(len(jobs), 4)  # 腾讯 2 条成都 + Moka 2 条成都
        self.assertEqual(len([j for j in jobs if j["matched"]]), 2)
        self.assertFalse(any("非研发" in j["match_reason"] and j["matched"] for j in jobs))
        xg = sources["极米科技股份有限公司"]
        self.assertEqual(xg["city_count"], 2)
        self.assertEqual(xg["matched_count"], 1)
        # 待适配 / 未登记公司不被误报为 0 个在招
        self.assertEqual(sources["成都字节跳动科技有限公司"]["status"], "entry_found")
        self.assertIsNone(sources["成都字节跳动科技有限公司"]["matched_count"])
        self.assertEqual(sources["成都芯软科技有限公司"]["status"], "unregistered")
        self.assertIsNone(sources["成都芯软科技有限公司"]["matched_count"])

    def test_refresh_failure_is_marked_not_faked(self):
        def broken(*args, **kwargs):
            raise RuntimeError("模拟接口失败")
        res = refresh_official_for_project(self.store, self.pid, fetchers={"tencent": broken, "moka": broken})
        self.assertEqual(res["summary"], {"error": 2})
        off = build_official_payload(self.store, self.pid)
        readable = [s for s in off["sources"] if s["status"] == "readable"]
        self.assertEqual(readable, [])
        bad = next(s for s in off["sources"] if s["company_name"] == "极米科技股份有限公司")
        self.assertEqual(bad["status"], "error")
        self.assertIn("模拟接口失败", bad["error"])
        self.assertEqual(bad["matched_count"], 0)

    def test_real_world_quality_warnings(self):
        payload = sample_payload()[:1]
        payload[0]["company"] = "万宝盛华企业管理..."
        payload[0]["description"] = ""
        project = self.store.create_project("真实质量样本", "软件开发", "成都")
        import_payload(self.store, project["id"], payload, filename="real-shaped.json")
        sync_registry_sources(self.store, project["id"])
        o = build_overview(self.store, project["id"])
        texts = [w["text"] for w in o["warnings"]]
        self.assertTrue(any("公司名在来源页面被截断" in t and "万宝盛华企业管理..." in t for t in texts))
        self.assertTrue(any("岗位详情覆盖 0/1" in t for t in texts))
        self.assertEqual(o["sample"]["companies"], 1)
        self.assertEqual(o["sample"]["detail_jobs"], 0)


if __name__ == "__main__":
    unittest.main()
