from __future__ import annotations

import base64
import html
import json
import unittest

from helpers import FIXTURES
from job_scope.official.moka import (
    decrypt_envelope, fetch_moka, parse_init_data, parse_moka_jobs,
)
from job_scope.official.registry import OFFICIAL_REGISTRY, match_registry, registry_public
from job_scope.official.tencent import fetch_tencent, parse_tencent_posts


class RegistryTests(unittest.TestCase):
    def test_registry_match_common_companies(self):
        cases = {
            "腾讯科技（成都）有限公司": "tencent",
            "极米科技股份有限公司": "xgimi",
            "成都字节跳动科技有限公司": "bytedance",
            "成都三快科技有限公司": "meituan",
            "北京三快在线科技有限公司": "meituan",
            "百度在线网络技术（北京）有限公司": "baidu",
            "某不知名成都科技有限公司": None,
        }
        for company, expected in cases.items():
            with self.subTest(company=company):
                hit = match_registry(company)
                self.assertEqual(hit["key"] if hit else None, expected)

    def test_registry_metadata(self):
        by_key = {e["key"]: e for e in OFFICIAL_REGISTRY}
        self.assertEqual(by_key["tencent"]["adapter"], "tencent")
        self.assertEqual(by_key["xgimi"]["adapter"], "moka")
        self.assertTrue(by_key["xgimi"]["adapter_config"]["site_id"])
        self.assertTrue(by_key["tencent"]["careers_url"].startswith("https://"))
        self.assertIsNone(by_key["bytedance"]["adapter"])
        public = registry_public()
        self.assertEqual(len(public), len(OFFICIAL_REGISTRY))
        self.assertTrue(all("adapter_config" not in e for e in public))
        self.assertTrue(any(e["key"] == "xgimi" and e["adapter_supported"] for e in public))


class TencentAdapterTests(unittest.TestCase):
    def test_parse_fixture_posts(self):
        raw = json.loads((FIXTURES / "tencent_response_sample.json").read_text(encoding="utf-8"))
        posts = raw["Data"]["Posts"]
        self.assertGreaterEqual(len(posts), 10)
        parsed = parse_tencent_posts(posts)
        self.assertEqual(len(parsed), len(posts))
        first = parsed[0]
        self.assertEqual(first["title"], posts[0]["RecruitPostName"])
        self.assertEqual(first["location"], posts[0]["LocationName"])
        self.assertEqual(first["job_uid"], str(posts[0]["PostId"]))
        self.assertTrue(first["source_url"].startswith("https://"))
        self.assertIn("DataBuddy", first["title"])
        self.assertEqual(first["department"], posts[0]["BGName"])
        self.assertGreater(len(first["description"]), 20)
        self.assertFalse(any("<" in j["description"] and ">" in j["description"] for j in parsed))

    def test_fetch_tencent_with_fake_session(self):
        raw = json.loads((FIXTURES / "tencent_response_sample.json").read_text(encoding="utf-8"))
        class Resp:
            status_code = 200
            def json(self): return raw
        class Session:
            def __init__(self): self.headers = {}; self.calls = []
            def get(self, url, params=None, timeout=None):
                self.calls.append((url, params)); return Resp()
        s = Session()
        entry = next(e for e in OFFICIAL_REGISTRY if e["key"] == "tencent")
        result = fetch_tencent(entry, "软件开发", "成都", session=s, timeout=5)
        self.assertEqual(result.status, "readable")
        self.assertEqual(result.reported_total, 12)
        self.assertEqual(len(result.jobs), 12)
        self.assertEqual(len(s.calls), 1)
        self.assertEqual(s.calls[0][1]["keyword"], "软件开发")
        self.assertIn("腾讯招聘", result.query_note)

    def test_fetch_tencent_error_raises(self):
        class Resp:
            status_code = 503
            def json(self): return {}
        class Session:
            def __init__(self): self.headers = {}
            def get(self, *a, **k): return Resp()
        entry = next(e for e in OFFICIAL_REGISTRY if e["key"] == "tencent")
        with self.assertRaises(Exception) as ctx:
            fetch_tencent(entry, "软件开发", "成都", session=Session(), timeout=5)
        self.assertIn("503", str(ctx.exception))


class MokaAdapterTests(unittest.TestCase):
    def setUp(self):
        self.init = json.loads((FIXTURES / "moka_init_sample.json").read_text(encoding="utf-8"))
        self.entry = next(e for e in OFFICIAL_REGISTRY if e["key"] == "xgimi")

    def _portal_html(self):
        value = html.escape(json.dumps(self.init, ensure_ascii=False), quote=True)
        return f'<html><body><input id="init-data" type="hidden" value="{value}"></body></html>'

    def _raw_jobs(self):
        return [
            {"id": "job-a", "title": "高级软件开发工程师", "hireMode": 1, "publishedAt": "2026-11-12T03:50:05.000Z",
             "zhineng": {"name": "软件研发"}, "locations": [{"cityId": 510100}],
             "jobDescription": "<p>负责智能投影系统软件开发。</p>"},
            {"id": "job-b", "title": "成像光学工程师-投影仪", "hireMode": 1, "publishedAt": "2026-12-11T01:13:53.000Z",
             "zhineng": {"name": "研发类"}, "locations": [{"cityId": 510100}], "jobDescription": ""},
            {"id": "job-c", "title": "销售工程师", "hireMode": 1, "publishedAt": "2026-12-21T07:23:50.000Z",
             "zhineng": {"name": "营销与销售类"}, "locations": [{"cityId": 310000}, {"cityId": 110000}], "jobDescription": ""},
        ]

    def test_parse_real_init_data(self):
        parsed = parse_init_data(self._portal_html())
        self.assertEqual(parsed["org"]["id"], "xgimi")
        self.assertEqual(parsed["aesIv"], "de7c21ed8d6f50fe")
        self.assertEqual(parsed["jobStats"]["total"], 74)
        self.assertEqual(len(parsed["jobs"]), 3)

    def test_parse_init_missing(self):
        self.assertIsNone(parse_init_data("<html><body>nothing</body></html>"))

    def test_decrypt_roundtrip(self):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        key = b"0123456789abcdef"
        iv = self.init["aesIv"].encode()
        payload = {"code": 0, "data": {"jobs": self._raw_jobs(), "jobStats": {"total": 4}}}
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        pad = 16 - len(raw) % 16
        padded = raw + bytes([pad]) * pad
        enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        cipher = enc.update(padded) + enc.finalize()
        envelope = {"data": base64.b64encode(cipher).decode(), "necromancer": key.decode()}
        dec = decrypt_envelope(envelope, self.init["aesIv"])
        self.assertEqual(dec["data"]["jobStats"]["total"], 4)
        self.assertEqual(len(dec["data"]["jobs"]), 3)

    def test_parse_jobs_maps_locations_and_fields(self):
        jobs = parse_moka_jobs(self._raw_jobs(), self.init, self.entry["careers_url"])
        self.assertEqual(len(jobs), 3)
        first, optics, sales = jobs
        self.assertEqual(first["title"], "高级软件开发工程师")
        self.assertEqual(first["location"], "成都")
        self.assertEqual(first["job_category"], "软件研发")
        self.assertEqual(first["employment_type"], "全职")
        self.assertIn("智能投影系统", first["description"])
        self.assertNotIn("<p>", first["description"])
        self.assertEqual(first["source_url"], f"{self.entry['careers_url']}#/job/job-a")
        self.assertEqual(optics["title"], "成像光学工程师-投影仪")
        self.assertEqual(optics["location"], "成都")
        self.assertEqual(sales["location"], "上海 / 北京")

    def test_fetch_moka_decrypts_api(self):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        key = b"fedcba9876543210"
        iv = self.init["aesIv"].encode()
        raw_jobs = self._raw_jobs()
        api_payload = {"code": 0, "data": {"jobs": raw_jobs, "jobStats": {"total": 3}}}
        raw = json.dumps(api_payload, ensure_ascii=False).encode("utf-8")
        pad = 16 - len(raw) % 16
        enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        cipher = enc.update(raw + bytes([pad]) * pad) + enc.finalize()
        envelope = {"data": base64.b64encode(cipher).decode(), "necromancer": key.decode()}
        class Resp:
            status_code = 200
            def __init__(self, text=None, data=None): self.text = text; self._data = data
            def json(self): return self._data
        class Session:
            def __init__(self): self.headers = {}; self.posts = []
            def get(self, url, timeout=None): return Resp(text=self_portal)
            def post(self, url, params=None, json=None, timeout=None, headers=None):
                self.posts.append((url, params, json)); return Resp(data=envelope)
        self_portal = self._portal_html()
        s = Session()
        result = fetch_moka(self.entry, "软件开发", "成都", session=s, timeout=5)
        self.assertEqual(result.status, "readable")
        self.assertEqual(len(result.jobs), 3)
        self.assertEqual(result.reported_total, 3)
        self.assertEqual(result.meta["query_mode"], "full_board")
        self.assertFalse(result.meta["ssr_fallback"])
        self.assertEqual(len(s.posts), 1)
        self.assertEqual(s.posts[0][1]["orgId"], "xgimi")

    def test_fetch_moka_falls_back_to_ssr_prefix(self):
        class Resp:
            status_code = 500
            text = ""
            def json(self): return {}
        class Session:
            def __init__(self): self.headers = {}
            def get(self, url, timeout=None):
                r = Resp(); r.status_code = 200; r.text = self.portal; return r
            def post(self, *a, **k): return Resp()
        s = Session(); s.portal = self._portal_html()
        result = fetch_moka(self.entry, "软件开发", "成都", session=s, timeout=5)
        self.assertEqual(result.status, "readable")
        self.assertEqual(len(result.jobs), 3)
        self.assertEqual(result.reported_total, 74)
        self.assertTrue(result.meta["ssr_fallback"])
        self.assertIn("SSR", result.query_note)
        self.assertIn("HTTP 500", result.meta["fallback_reason"])

    def test_fetch_moka_without_any_data_raises(self):
        class Resp:
            status_code = 500; text = ""; json = lambda self: {}
        class Session:
            def __init__(self): self.headers = {}
            def get(self, *a, **k): return Resp()
            def post(self, *a, **k): return Resp()
        with self.assertRaises(Exception):
            fetch_moka(self.entry, "软件开发", "成都", session=Session(), timeout=5)


if __name__ == "__main__":
    unittest.main()

