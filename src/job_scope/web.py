"""本地看板后端：标准库 ThreadingHTTPServer + 单页静态界面。"""
from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from . import __version__
from .analysis import build_companies, build_official_payload, build_overview
from .config import APP_EN_NAME, APP_NAME, PROJECT_ROOT, ensure_dirs, get_paths
from .db import Store
from .importer import ImportValidationError, import_payload
from .official import refresh_official_for_project, registry_public, sync_registry_sources
from .report import generate_reports
from .keywords import expand_keyword
from .assistant import plan_search

STATIC_DIR = Path(__file__).resolve().parent / "web_static"
MAX_BODY_BYTES = 50 * 1024 * 1024


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


class Handler(BaseHTTPRequestHandler):
    server_version = "JobScope"

    def log_message(self, fmt, *args):  # noqa: A003
        return

    # ---------- basic ----------

    def _send_bytes(self, body: bytes, content_type: str, status: int = 200,
                    extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, data, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status)

    def _error(self, message: str, status: int = 400, extra: dict | None = None) -> None:
        self._json({"error": message, **(extra or {})}, status)

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            raise ApiError("请求长度无效")
        if length <= 0:
            raise ApiError("请求体为空")
        if length > MAX_BODY_BYTES:
            raise ApiError("文件过大（上限 50 MB）；请只导出当前项目需要的岗位。", 413)
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except Exception as e:
            raise ApiError("请求体不是有效 JSON") from e
        if not isinstance(data, dict):
            raise ApiError("请求体必须是 JSON 对象")
        return data

    def _store(self) -> Store:
        return Store()

    def _require_project(self, store: Store, project_id: str) -> dict:
        project = store.get_project(project_id)
        if not project:
            raise ApiError("项目不存在或已删除", 404)
        return project

    # ---------- routes ----------

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path, qs = parsed.path, parse_qs(parsed.query)
        try:
            if path in ("/", "/index.html"):
                self._send_static(STATIC_DIR / "index.html", "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                rel = path[len("/static/"):]
                if ".." in rel or rel.startswith("/"):
                    raise ApiError("Not Found", 404)
                target = (STATIC_DIR / rel).resolve()
                if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
                    raise ApiError("Not Found", 404)
                ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                if target.suffix == ".js":
                    ctype = "text/javascript; charset=utf-8"
                if target.suffix == ".css":
                    ctype = "text/css; charset=utf-8"
                self._send_static(target, ctype)
                return
            if path == "/api/meta":
                self._api_meta()
                return
            if path == "/api/import/sample":
                self._api_sample()
                return
            if path == "/api/keywords/expand":
                q = str((qs.get("q") or [""])[0]).strip()
                try:
                    self._json(expand_keyword(q))
                except ValueError as e:
                    self._error(str(e), 400)
                return
            if path == "/api/assistant/plan":
                q = str((qs.get("q") or [""])[0]).strip()
                try:
                    self._json(plan_search(q))
                except ValueError as e:
                    self._error(str(e), 400)
                return
            if path == "/api/download":
                self._api_download(qs)
                return
            if path.startswith("/api/projects/"):
                parts = [p for p in path.split("/") if p]
                # /api/projects/<id>/<action>
                if len(parts) == 4:
                    pid, action = parts[2], parts[3]
                    with self._store() as store:
                        if action == "overview":
                            self._require_project(store, pid)
                            self._json(build_overview(store, pid))
                            return
                        if action == "jobs":
                            self._api_jobs(store, pid, qs)
                            return
                        if action == "companies":
                            self._require_project(store, pid)
                            self._json(build_companies(store, pid, (qs.get("q") or [""])[0]))
                            return
                        if action == "official":
                            self._require_project(store, pid)
                            self._json(build_official_payload(store, pid))
                            return
            raise ApiError("Not Found", 404)
        except ApiError as e:
            self._error(e.message, e.status)
        except KeyError as e:
            self._error(str(e).strip("'"), 404)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._error(f"服务器内部错误：{type(e).__name__}", 500)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            if path == "/api/projects":
                with self._store() as store:
                    name = str(body.get("name") or "").strip()
                    keyword = str(body.get("keyword") or "").strip()
                    city = str(body.get("city") or "").strip()
                    if not keyword or not city:
                        raise ApiError("关键词与城市不能为空")
                    project = store.create_project(name or f"{keyword} · {city}", keyword, city,
                                                   is_demo=bool(body.get("is_demo")))
                    self._json({"project": project, "projects": store.list_projects()}, 201)
                return
            if path == "/api/import":
                self._api_import(body)
                return
            if path.startswith("/api/projects/"):
                parts = [p for p in path.split("/") if p]
                if len(parts) == 4 and parts[2]:
                    pid, action = parts[2], parts[3]
                    with self._store() as store:
                        self._require_project(store, pid)
                        if action == "activate":
                            store.set_active_project(pid)
                            self._json({"ok": True, "active_project_id": pid})
                            return
                        if action == "official" and len(parts) == 4:
                            pass
                        if action == "export":
                            result = generate_reports(store, pid)
                            self._json(result)
                            return
                if len(parts) == 5 and parts[2] and parts[3] == "official" and parts[4] == "refresh":
                    pid = parts[2]
                    with self._store() as store:
                        self._require_project(store, pid)
                        result = refresh_official_for_project(store, pid)
                        self._json(result)
                    return
            raise ApiError("Not Found", 404)
        except ApiError as e:
            self._error(e.message, e.status)
        except ImportValidationError as e:
            self._error(str(e), 400)
        except KeyError as e:
            self._error(str(e).strip("'"), 404)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._error(f"服务器内部错误：{type(e).__name__}", 500)

    # ---------- handlers ----------

    def _send_static(self, target: Path, content_type: str) -> None:
        if not target.exists() or not target.is_file():
            self._error("Not Found", 404)
            return
        self._send_bytes(target.read_bytes(), content_type)

    def _api_meta(self) -> None:
        with self._store() as store:
            projects = store.list_projects()
            active = store.get_active_project()
            self._json({
                "app": APP_NAME, "app_en": APP_EN_NAME, "version": __version__,
                "projects": projects,
                "active_project_id": (active or {}).get("id"),
                "registry": registry_public(),
                "paths": {"project_root": str(PROJECT_ROOT)},
            })

    def _api_sample(self) -> None:
        sample = PROJECT_ROOT / "data" / "samples" / "aijob_export_sample.json"
        if not sample.exists():
            raise ApiError("示例文件不存在", 404)
        self._json(json.loads(sample.read_text(encoding="utf-8")))

    def _api_import(self, body: dict) -> None:
        filename = str(body.get("filename") or "求职舱导出.json")
        payload = body.get("payload")
        if payload is None:
            raise ImportValidationError("缺少 payload（求职舱导出的岗位 JSON 内容）")
        is_demo = bool(body.get("is_demo"))
        with self._store() as store:
            pid = str(body.get("project_id") or "").strip()
            project = store.get_project(pid) if pid else None
            created = False
            if not project:
                keyword = str(body.get("keyword") or "").strip()
                city = str(body.get("city") or "").strip()
                name = str(body.get("project_name") or "").strip() or f"{keyword} · {city}"
                if not keyword or not city:
                    raise ApiError("请填写调研关键词与城市（例如：软件开发 / 成都）")
                project = store.create_project(name, keyword, city, is_demo=is_demo)
                created = True
            summary = import_payload(store, project["id"], payload, filename=filename, is_demo=is_demo)
            sync_registry_sources(store, project["id"])
            refreshed = store.get_project(project["id"])
            self._json({"project": refreshed or project, "created": created, "import": summary,
                        "projects": store.list_projects()})

    def _api_jobs(self, store: Store, pid: str, qs: dict) -> None:
        self._require_project(store, pid)

        def first(key: str, default: str = "") -> str:
            return (qs.get(key) or [default])[0]

        filters = {
            "q": first("q"), "company": first("company"), "role": first("role"),
            "hit": first("hit"), "experience": first("experience"), "degree": first("degree"),
            "salary_band": first("salary_band"),
        }
        try:
            limit = int(first("limit", "30"))
            offset = int(first("offset", "0"))
        except ValueError:
            raise ApiError("分页参数无效")
        self._json(store.list_jobs(pid, filters, limit=limit, offset=offset, sort=first("sort", "recent")))

    def _api_download(self, qs: dict) -> None:
        rel = (qs.get("path") or [""])[0]
        if not rel or ".." in rel or rel.startswith("/") or "\\" in rel:
            raise ApiError("无效的下载路径", 400)
        out_dir = ensure_dirs().output_dir.resolve()
        target = (out_dir / rel).resolve()
        if out_dir not in target.parents or not target.is_file():
            raise ApiError("文件不存在", 404)
        ctype = {
            ".md": "text/markdown; charset=utf-8", ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".csv": "text/csv; charset=utf-8", ".json": "application/json; charset=utf-8",
        }.get(target.suffix.lower(), "application/octet-stream")
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(target.name)}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass


def run_server(port: int = 8788, host: str = "127.0.0.1", open_browser: bool = True) -> None:
    ensure_dirs()
    # 启动时建库（空库也会初始化表）
    with Store():
        pass
    server = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}"
    print(f"{APP_NAME} {APP_EN_NAME} v{__version__}")
    print(f"本地看板：{url}")
    print("按 Ctrl+C 停止服务。数据仅保存在本机。")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止…")
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m job_scope.web", description="岗位调研台本地看板")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-open", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args(argv)
    run_server(port=args.port, host=args.host, open_browser=not args.no_open)


if __name__ == "__main__":
    main()
