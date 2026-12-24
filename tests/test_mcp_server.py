from __future__ import annotations

import io
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from helpers import SRC, sample_payload  # noqa: F401 — 确保 src 在 sys.path
from job_scope.mcp_server import call_tool, handle_message, serve_stdio


def _payload(result: dict) -> dict:
    return json.loads(result["content"][0]["text"])


class McpProtocolTests(unittest.TestCase):
    def test_initialize_and_tool_list(self):
        init = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                               "params": {"protocolVersion": "2025-06-18"}})
        self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertEqual(init["result"]["serverInfo"]["name"], "jobscope")
        listed = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {t["name"] for t in listed["result"]["tools"]}
        self.assertEqual(names, {"plan_job_search", "expand_job_keywords", "list_projects", "import_jobs",
                                 "get_project_overview", "list_jobs", "list_companies", "export_research_report",
                                 "start_web_dashboard"})
        for t in listed["result"]["tools"]:
            self.assertIn("description", t)
            self.assertEqual(t["inputSchema"]["type"], "object")

    def test_notifications_are_silent_and_unknown_method_errors(self):
        self.assertIsNone(handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(handle_message({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"], {})
        err = handle_message({"jsonrpc": "2.0", "id": 4, "method": "does/not/exist"})
        self.assertEqual(err["error"]["code"], -32601)

    def test_stdio_line_protocol(self):
        inp = io.StringIO("\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        ]) + "\n")
        out = io.StringIO()
        rc = serve_stdio(inp, out)
        self.assertEqual(rc, 0)
        lines = [json.loads(l) for l in out.getvalue().splitlines() if l.strip()]
        self.assertEqual([m.get("id") for m in lines], [1, 2])  # 通知没有响应
        self.assertEqual(len(lines[1]["result"]["tools"]), 9)


class McpToolTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self._env = patch.dict(os.environ, {
            "JOB_SCOPE_DATA_DIR": str(root / "data"), "JOB_SCOPE_OUTPUT_DIR": str(root / "output"),
            "JOB_SCOPE_LLM_BASE_URL": "", "JOB_SCOPE_LLM_API_KEY": "", "JOB_SCOPE_LLM_MODEL": "",
        })
        self._env.start()
        self.addCleanup(self._env.stop)

    def test_plan_and_expand_without_database(self):
        r = call_tool("plan_job_search", {"query": "帮我在成都找 20K 以上的 AI 全栈岗位，外企优先"})
        self.assertFalse(r["isError"])
        data = _payload(r)
        self.assertEqual(data["intent"]["city"], "成都")
        self.assertEqual(data["intent"]["salary_floor_k"], 20)
        self.assertIn("AI Application Developer", data["queries"]["en"])
        self.assertIn("disclaimer", data)
        r2 = call_tool("expand_job_keywords", {"keyword": "Backend Engineer"})
        self.assertFalse(r2["isError"])
        self.assertIn("后端开发", _payload(r2)["queries"]["cn"])

    def test_tool_input_errors_are_returned_not_raised(self):
        r = call_tool("plan_job_search", {"query": ""})
        self.assertTrue(r["isError"])
        self.assertIn("query", r["content"][0]["text"])
        r2 = call_tool("no_such_tool", {})
        self.assertTrue(r2["isError"])
        r3 = call_tool("import_jobs", {})
        self.assertTrue(r3["isError"])

    def test_import_overview_jobs_companies_export_roundtrip(self):
        sample = sample_payload()[:5]
        r = call_tool("import_jobs", {"jobs": sample, "keyword": "软件开发", "city": "成都",
                                      "project_name": "MCP 示例 · 成都", "is_demo": True})
        self.assertFalse(r["isError"], r["content"][0]["text"])
        imported = _payload(r)
        self.assertEqual(imported["accepted"], 5)
        self.assertEqual(imported["project"]["job_count"], 5)
        pid = imported["project"]["id"]

        projects = _payload(call_tool("list_projects", {}))
        self.assertEqual(len(projects["projects"]), 1)
        self.assertEqual(projects["projects"][0]["id"], pid)

        ov = _payload(call_tool("get_project_overview", {"project": pid}))
        self.assertEqual(ov["sample"]["jobs"], 5)
        self.assertEqual(ov["sample"]["companies"], imported["project"]["company_count"])
        self.assertIn("salary", ov)
        self.assertTrue(ov["warnings"] is not None)

        jobs = _payload(call_tool("list_jobs", {"project": pid, "limit": 2}))
        self.assertEqual(jobs["total"], 5)
        self.assertEqual(len(jobs["items"]), 2)
        self.assertIn("title", jobs["items"][0])

        companies = _payload(call_tool("list_companies", {"project": pid, "limit": 10}))
        self.assertGreaterEqual(companies["total_matching"], 1)
        self.assertIn("ownership_label", companies["companies"][0])
        foreign = _payload(call_tool("list_companies", {"project": pid, "ownership": "foreign_related"}))
        self.assertTrue(all(c["is_foreign_related"] for c in foreign["companies"]))

        exp = call_tool("export_research_report", {"project": pid})
        self.assertFalse(exp["isError"], exp["content"][0]["text"])
        files = _payload(exp)["files"]
        for key in ("markdown", "excel", "csv", "json"):
            self.assertIn(key, files)
        self.assertTrue((Path(self._tmp.name) / "output" / "reports").exists())
        self.assertTrue((Path(self._tmp.name) / "output" / "data").exists())

    def test_import_from_file_path_and_update_project(self):
        from helpers import SAMPLE_PATH
        r = call_tool("import_jobs", {"file_path": str(SAMPLE_PATH), "keyword": "软件开发", "city": "成都", "is_demo": True})
        self.assertFalse(r["isError"], r["content"][0]["text"])
        p = _payload(r)["project"]
        self.assertEqual(p["job_count"], 28)
        r2 = call_tool("import_jobs", {"file_path": str(SAMPLE_PATH), "project_id": p["id"]})
        self.assertFalse(r2["isError"])
        self.assertFalse(_payload(r2)["created"])
        self.assertEqual(_payload(r2)["project"]["job_count"], 28)

    def test_start_web_dashboard_and_reuse(self):
        sample = sample_payload()[:3]
        r = call_tool("import_jobs", {"jobs": sample, "keyword": "软件开发", "city": "成都",
                                      "project_name": "看板测试 · 成都", "is_demo": True})
        self.assertFalse(r["isError"], r["content"][0]["text"])
        pid = _payload(r)["project"]["id"]
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        r = call_tool("start_web_dashboard", {"project": pid, "port": port, "open_browser": False})
        self.assertFalse(r["isError"], r["content"][0]["text"])
        info = _payload(r)
        self.assertEqual(info["status"], "started")
        self.assertEqual(info["active_project_id"], pid)
        try:
            with urllib.request.urlopen(info["url"] + "/api/meta", timeout=5) as resp:
                meta = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(meta["active_project_id"], pid)
            again = _payload(call_tool("start_web_dashboard", {"port": port, "open_browser": False}))
            self.assertEqual(again["status"], "already_running")
        finally:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(info["pid"]), "/T", "/F"],
                                   capture_output=True, timeout=10)
                else:
                    os.kill(info["pid"], signal.SIGTERM)
            except Exception:
                pass
            time.sleep(0.3)


if __name__ == "__main__":
    unittest.main()
