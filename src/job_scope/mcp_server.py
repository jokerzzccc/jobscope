"""JobScope MCP Server（stdio）。

把 JobScope 的核心能力暴露给支持 Model Context Protocol 的 AI 客户端：
- 关键词拆词 / AI 调研规划（无需本地数据）
- 导入岗位 JSON、查看本地项目
- 项目总览、岗位筛选、公司分析
- 生成 Markdown / Excel / CSV / JSON 调研报告

v1 只做“规划 + 导入分析”，不访问招聘平台、不启动浏览器、不发起外部网络请求。
所有真实数据保存在本机 JOB_SCOPE_DATA_DIR / JOB_SCOPE_OUTPUT_DIR 中，不随仓库分发。

运行：python -m job_scope.mcp_server [--data-dir DIR] [--output-dir DIR]
依赖：仅 Python 标准库；协议消息为每行一个 JSON-RPC 2.0 对象（MCP stdio transport）。
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .analysis import build_companies, build_overview
from .assistant import plan_search
from .config import PROJECT_ROOT, ensure_dirs, get_paths
from .db import Store
from .importer import ImportValidationError, import_payload, load_json_file
from .keywords import expand_keyword
from .official.service import sync_registry_sources
from .report import generate_reports

SERVER_NAME = "jobscope"
SERVER_TITLE = "JobScope 岗位调研台"
DEFAULT_PROTOCOL = "2024-11-05"
MAX_INLINE_TEXT = 120_000

TOOL_NAMES = (
    "plan_job_search", "expand_job_keywords", "list_projects", "import_jobs",
    "get_project_overview", "list_jobs", "list_companies", "export_research_report", "start_web_dashboard",
)


class ToolError(Exception):
    """可安全返回给模型/用户看的工具错误。"""


def _text_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, indent=2)
    return {"content": [{"type": "text", "text": text}], "isError": bool(is_error)}


def _tools() -> list[dict[str, Any]]:
    return [
        {
            "name": "plan_job_search",
            "description": "把一句自然语言岗位需求（中文/英文/混合，如“帮我在成都找 20K 以上的 AI 全栈岗位，外企优先”）规划成检索与调研计划：识别城市/薪资下限/偏好，拆出关键词，给出 BOSS/猎聘/脉脉中文搜索词、领英英文搜索词、标题过滤建议与执行步骤。仅做规划，不联网、不查询实时岗位、不投递。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "minLength": 1, "maxLength": 300,
                              "description": "自然语言岗位需求，包含岗位方向；可选城市、薪资、外企/官网/远程/实习偏好"},
                },
                "required": ["query"],
            },
        },
        {
            "name": "expand_job_keywords",
            "description": "对单个岗位关键词做中英文拆词与同义扩展（如 Java、AI全栈、AI Agent、Backend Engineer、测试开发），返回拆出的关键词、命中的岗位方向、各平台中英文搜索词、标题包含/排除信号。词典未覆盖时只返回原词并说明，不编造翻译。",
            "inputSchema": {
                "type": "object",
                "properties": {"keyword": {"type": "string", "minLength": 1, "maxLength": 80}},
                "required": ["keyword"],
            },
        },
        {
            "name": "list_projects",
            "description": "列出本机已有的 JobScope 调研项目（id、名称、关键词、城市、岗位数、公司数、是否示例、是否当前活动项目）。用于查看有哪些数据可用；不返回具体岗位明细。",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "import_jobs",
            "description": "把用户提供的招聘岗位 JSON 导入本地 JobScope（去重/更新/规范化，只取公开招聘字段，不保存简历/投递/招聘者个人字段）。数据来自用户自己的文件或 inline jobs；v1 不直接联网采集。支持新建项目或向已有项目追加/更新。导入后可用 get_project_overview 等分析。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "本机岗位 JSON 文件路径（与 jobs 二选一）"},
                    "jobs": {"type": "array", "items": {"type": "object"},
                             "description": "岗位对象数组（与 file_path 二选一；适合客户端直接传入 JSON）"},
                    "project_id": {"type": "string", "description": "已有项目 id 或名称；提供时向其追加/更新"},
                    "project_name": {"type": "string", "description": "新建项目的显示名称；默认“关键词 · 城市”"},
                    "keyword": {"type": "string", "description": "新项目的核心关键词（如 AI、Java）；新建项目时必填"},
                    "city": {"type": "string", "description": "新项目城市（如 成都）；新建项目时必填"},
                    "is_demo": {"type": "boolean", "description": "是否标记为示例数据；仅用于合成示例/测试"},
                },
            },
        },
        {
            "name": "get_project_overview",
            "description": "读取指定项目的岗位市场画像：样本数/公司数/匿名岗位、JD 与技能覆盖、薪资中位数/P25–P75、方向/经验/学历分布、高频技能、Top 公司、官网核验汇总与告警。只返回本项目样本口径，不代表平台全量；默认使用当前活动项目。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "项目 id 或完整名称；省略时使用当前活动项目"},
                },
            },
        },
        {
            "name": "list_jobs",
            "description": "筛选并分页查看项目中的岗位样本（标题、公司、薪资中点、经验/学历、方向、来源、技能摘要、原文链接）。用于回答“有哪些岗位/薪资如何/某某公司招什么”；返回的岗位数仍是样本口径，不是平台全量。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "项目 id 或完整名称；省略时使用当前活动项目"},
                    "q": {"type": "string", "description": "在标题/公司/描述/技能/行业中搜索的关键词"},
                    "company": {"type": "string", "description": "公司归一化名称（company_norm），可从 list_companies 获取"},
                    "role": {"type": "string", "description": "细分方向，如 后端/服务端、AI/算法、全栈"},
                    "hit": {"type": "string", "enum": ["core", "related"]},
                    "experience": {"type": "string"},
                    "degree": {"type": "string"},
                    "salary_band": {"type": "string", "enum": ["15K以下", "15–25K", "25–35K", "35–50K", "50K以上", "未知"]},
                    "sort": {"type": "string", "enum": ["recent", "salary_desc", "company"], "default": "recent"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10},
                    "offset": {"type": "integer", "minimum": 0, "default": 0},
                },
            },
        },
        {
            "name": "list_companies",
            "description": "查看项目中的招聘公司画像（样本岗位数、Top 方向/技能、薪资中位数、性质与公开依据、官网入口、本地可选网评摘要）。可按关键词、性质（外企/合资/国内/待核实）、是否有官网入口筛选。匿名/猎头岗位不计入公司。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "项目 id 或完整名称；省略时使用当前活动项目"},
                    "query": {"type": "string", "description": "公司名/行业/方向关键词"},
                    "ownership": {"type": "string", "enum": ["all", "foreign_related", "domestic", "unknown"], "default": "all",
                                  "description": "foreign_related=外企或合资；domestic=国内企业；unknown=待核实"},
                    "official_only": {"type": "boolean", "description": "只看已确认官网招聘入口的公司"},
                    "reviewed_only": {"type": "boolean", "description": "只看本机收录了公开网评摘要的公司"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 15},
                },
            },
        },
        {
            "name": "export_research_report",
            "description": "为指定项目生成四种成果：Markdown 调研报告、Excel、CSV、JSON，写入本机输出目录并返回文件路径与大小。可把 Markdown 路径交给用户查看或由客户端继续处理；不把整份报告全部塞进上下文。",
            "inputSchema": {
                "type": "object",
                "properties": {"project": {"type": "string", "description": "项目 id 或完整名称；省略时使用当前活动项目"}},
            },
        },
        {
            "name": "start_web_dashboard",
            "description": "在用户本机启动（或复用已在运行的）JobScope 网页看板并返回 URL，可选指定要显示的项目、端口与是否自动打开浏览器。看板是独立于 MCP 服务的本地进程，可用于可视化查看当前项目/岗位/公司/官网核验；只监听 127.0.0.1，数据不离开本机。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "project": {"type": "string", "description": "可选：要设为当前活动项目的 id 或完整名称；省略则保持当前活动项目"},
                    "port": {"type": "integer", "minimum": 1, "maximum": 65535, "default": 8788,
                             "description": "本机端口，默认 8788；若该端口已有 JobScope 看板会直接复用"},
                    "open_browser": {"type": "boolean", "default": True, "description": "启动/复用后是否尝试在用户本机默认浏览器打开；无头/远程客户端可传 false"},
                },
            },
        },
    ]


def _resolve_project(store: Store, value: str | None) -> dict[str, Any]:
    key = str(value or "").strip()
    project = store.get_project(key) if key else None
    if key and not project:
        matches = [p for p in store.list_projects() if p["name"] == key]
        project = matches[0] if matches else None
    if not key:
        project = store.get_active_project()
    if not project:
        if key:
            raise ToolError(f"找不到项目：{key}。可先调用 list_projects 查看可用项目。")
        raise ToolError("当前没有调研项目。请先提供岗位 JSON 调用 import_jobs，或列出项目名。")
    return project


def _trim_text(value: Any, limit: int = 500) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _company_compact(c: dict[str, Any]) -> dict[str, Any]:
    return {
        "rank": c.get("rank"), "company": c.get("company"), "company_norm": c.get("company_norm"),
        "job_count": c.get("job_count"), "core_count": c.get("core_count"),
        "top_roles": c.get("top_roles"), "salary": c.get("salary"),
        "top_skills": c.get("top_skills"), "industries": c.get("industries"),
        "ownership_group": c.get("ownership_group"), "ownership_group_label": c.get("ownership_group_label"),
        "ownership_label": c.get("ownership_label"), "ownership_basis": c.get("ownership_basis"),
        "is_foreign_related": c.get("is_foreign_related"), "official_status": c.get("official_status"),
        "careers_url": c.get("careers_url"), "official_site": c.get("official_site"),
        "official_matched_count": c.get("official_matched_count"),
        "review_summary": c.get("review_summary"),
        "review_source_count": len(c.get("review_sources") or []),
    }


def _job_compact(j: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": j.get("id"), "title": j.get("title"), "company": j.get("company"),
        "salary_raw": j.get("salary_raw"), "salary_mid_k": j.get("salary_mid_k"),
        "location": j.get("location"), "experience": j.get("experience"), "degree": j.get("degree"),
        "role": j.get("role"), "hit_type": j.get("hit_type"), "source": j.get("source"),
        "source_url": j.get("source_url"), "skills": j.get("skills") or [],
        "is_demo": bool(j.get("is_demo")), "description_excerpt": _trim_text(j.get("description"), 500),
    }


def _tool_plan(args: dict[str, Any]) -> Any:
    query = str(args.get("query") or "").strip()
    if not query:
        raise ToolError("缺少 query：请提供一句岗位需求，例如“帮我在成都找 20K 以上的 AI 全栈岗位”。")
    try:
        result = plan_search(query)
    except ValueError as e:
        raise ToolError(str(e)) from e
    result["disclaimer"] = "这是检索与调研计划，不是实时岗位数据；v1 不直接访问招聘平台。实际分析需先由用户提供合规岗位 JSON 并调用 import_jobs。"
    return result


def _tool_expand(args: dict[str, Any]) -> Any:
    keyword = str(args.get("keyword") or "").strip()
    if not keyword:
        raise ToolError("缺少 keyword：请提供岗位关键词，例如 Java、AI全栈、Backend Engineer。")
    try:
        result = expand_keyword(keyword)
    except ValueError as e:
        raise ToolError(str(e)) from e
    result["disclaimer"] = "搜索词由离线词典/规则生成，仅覆盖常见岗位命名；结果以各平台公开页面为准。"
    return result


def _tool_list_projects(args: dict[str, Any], store: Store) -> Any:
    paths = get_paths()
    projects = store.list_projects()
    active = store.get_active_project()
    return {
        "active_project_id": (active or {}).get("id"),
        "projects": [
            {"id": p["id"], "name": p["name"], "keyword": p["keyword"], "city": p["city"],
             "job_count": p["job_count"], "company_count": p["company_count"],
             "is_demo": bool(p.get("is_demo")), "updated_at": p.get("updated_at"), "is_active": p.get("active")}
            for p in projects
        ],
        "data_dir": str(paths.data_dir), "output_dir": str(paths.output_dir),
        "note": "项目列表来自本机 JobScope 数据；真实项目不会上传。",
    }


def _tool_import(args: dict[str, Any], store: Store) -> Any:
    file_path = args.get("file_path")
    inline_jobs = args.get("jobs")
    if file_path and inline_jobs is not None:
        raise ToolError("file_path 与 jobs 只能二选一。")
    if not file_path and inline_jobs is None:
        raise ToolError("请提供 file_path（本机岗位 JSON）或 jobs（岗位对象数组）。")
    if file_path:
        path = Path(str(file_path)).expanduser()
        if not path.exists() or not path.is_file():
            raise ToolError(f"找不到岗位 JSON 文件：{path}")
        try:
            payload = load_json_file(str(path))
        except ImportValidationError as e:
            raise ToolError(str(e)) from e
        filename = path.name
    else:
        payload = inline_jobs
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as e:
                raise ToolError(f"jobs 字符串不是有效 JSON：{e}") from e
        if isinstance(payload, dict) and isinstance(payload.get("jobs"), list):
            payload = payload["jobs"]
        if not isinstance(payload, list):
            raise ToolError("jobs 必须是岗位对象数组（或包含 jobs 数组的对象）。")
        if not payload:
            raise ToolError("jobs 为空数组，没有可导入的岗位。")
        filename = str(args.get("filename") or "mcp-inline-jobs.json")

    pid = str(args.get("project_id") or "").strip()
    project = store.get_project(pid) if pid else None
    if pid and not project:
        matches = [p for p in store.list_projects() if p["name"] == pid]
        project = matches[0] if matches else None
    created = False
    if not project:
        keyword = str(args.get("keyword") or "").strip()
        city = str(args.get("city") or "").strip()
        if not keyword or not city:
            raise ToolError("新建项目需要 keyword 和 city；如果要向已有项目追加，请提供有效的 project_id。")
        name = str(args.get("project_name") or "").strip() or f"{keyword} · {city}"
        project = store.create_project(name, keyword, city, is_demo=bool(args.get("is_demo")))
        created = True
    try:
        summary = import_payload(store, project["id"], payload, filename=filename, is_demo=bool(args.get("is_demo")))
    except ImportValidationError as e:
        raise ToolError(str(e)) from e
    sync_registry_sources(store, project["id"])
    refreshed = store.get_project(project["id"]) or project
    return {
        "project": {k: refreshed.get(k) for k in ("id", "name", "keyword", "city", "job_count", "company_count", "is_demo", "updated_at")},
        "created": created,
        "accepted": summary.get("accepted"), "added": summary.get("added"), "updated": summary.get("updated"),
        "skipped": summary.get("skipped"), "total_rows": summary.get("total"),
        "skipped_issues": summary.get("skipped_issues", [])[:5],
        "note": "只导入了公开招聘白名单字段；样本数不等于平台全量。接下来可调用 get_project_overview、list_jobs、list_companies 或 export_research_report。",
    }


def _tool_overview(args: dict[str, Any], store: Store) -> Any:
    project = _resolve_project(store, args.get("project"))
    o = build_overview(store, project["id"])
    return {
        "project": {k: o["project"].get(k) for k in ("id", "name", "keyword", "city", "is_demo", "updated_at")},
        "sample": o["sample"], "salary": o["salary"],
        "roles": o["roles"][:10], "experiences": o["experiences"][:10], "degrees": o["degrees"][:10],
        "salary_distribution": o["salary_distribution"], "skills": o["skills"][:16],
        "official_summary": o["official_summary"], "warnings": o.get("warnings", []),
        "top_companies": [_company_compact(c) for c in o.get("top_companies", [])[:8]],
        "rules": o.get("rules", {}),
        "note": "以上均为该项目样本画像，不代表平台全量；匿名/猎头岗位计入岗位统计但不计入公司数。企业性质/官网/网评来自本地登记与可选数据，未核实不猜测。",
    }


def _tool_list_jobs(args: dict[str, Any], store: Store) -> Any:
    project = _resolve_project(store, args.get("project"))
    filters = {k: args.get(k) for k in ("q", "company", "role", "hit", "experience", "degree", "salary_band") if args.get(k)}
    try:
        limit = max(1, min(int(args.get("limit", 10) or 10), 30))
        offset = max(0, int(args.get("offset", 0) or 0))
    except (TypeError, ValueError) as e:
        raise ToolError("limit/offset 必须是整数。") from e
    sort = str(args.get("sort") or "recent")
    if sort not in ("recent", "salary_desc", "company"):
        sort = "recent"
    res = store.list_jobs(project["id"], filters, limit=limit, offset=offset, sort=sort)
    return {
        "project": {"id": project["id"], "name": project["name"]},
        "total": res["total"], "offset": res["offset"], "limit": res["limit"], "sort": res["sort"], "filters": filters,
        "items": [_job_compact(j) for j in res["items"]],
        "note": "total 是符合筛选条件的样本岗位数，不是平台全量。description_excerpt 为截断摘要，详细原文请用 source_url 或导出报告。",
    }


def _tool_companies(args: dict[str, Any], store: Store) -> Any:
    project = _resolve_project(store, args.get("project"))
    query = str(args.get("query") or "").strip()
    ownership = str(args.get("ownership") or "all")
    items = build_companies(store, project["id"], query=query)["items"]
    if ownership in ("foreign_related", "domestic", "unknown"):
        items = [c for c in items if c.get("is_foreign_related")] if ownership == "foreign_related" else items
        if ownership == "domestic":
            items = [c for c in items if c.get("ownership_group") == "domestic"]
        elif ownership == "unknown":
            items = [c for c in items if c.get("ownership_group") == "unknown"]
    if args.get("official_only"):
        items = [c for c in items if c.get("careers_url")]
    if args.get("reviewed_only"):
        items = [c for c in items if (c.get("review_summary") or "").strip()]
    try:
        limit = max(1, min(int(args.get("limit", 15) or 15), 50))
    except (TypeError, ValueError) as e:
        raise ToolError("limit 必须是整数。") from e
    companies = [_company_compact(c) for c in items[:limit]]
    return {
        "project": {"id": project["id"], "name": project["name"]},
        "total_matching": len(items), "returned": len(companies), "ownership_filter": ownership,
        "companies": companies,
        "note": "公司榜只含有明确雇主的样本岗位；匿名/猎头不计入。企业性质/网评按本地公开依据或本地可选网评文件展示，未独立核实、未找到不代表没有；官网入口不等于已读取官网岗位。",
    }


def _tool_export(args: dict[str, Any], store: Store) -> Any:
    project = _resolve_project(store, args.get("project"))
    result = generate_reports(store, project["id"])
    return {
        "project": {"id": project["id"], "name": project["name"]},
        "generated_at": result.get("generated_at"),
        "files": result.get("files"),
        "summary": result.get("summary"),
        "note": "报告已写入本地输出目录。可把 Markdown/Excel 路径交给用户；文件不上传到外部服务。",
    }


def _probe_dashboard(port: int) -> dict[str, Any] | None:
    """探测端口上是否已经有 JobScope 看板在运行。"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta", timeout=1.2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    if isinstance(data, dict) and data.get("app") and "projects" in data:
        return data
    return None


def _port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _tool_start_dashboard(args: dict[str, Any], store: Store) -> Any:
    try:
        port = int(args.get("port", 8788) or 8788)
    except (TypeError, ValueError) as e:
        raise ToolError("port 必须是 1–65535 的整数。") from e
    if not 1 <= port <= 65535:
        raise ToolError("port 必须是 1–65535 的整数。")
    open_browser = args.get("open_browser", True)
    if isinstance(open_browser, str):
        open_browser = open_browser.strip().lower() not in ("0", "false", "no", "off")
    open_browser = bool(open_browser)
    project = _resolve_project(store, args.get("project")) if str(args.get("project") or "").strip() else None
    if project:
        store.set_active_project(project["id"])

    url = f"http://127.0.0.1:{port}"
    existing = _probe_dashboard(port)
    if existing:
        opened = False
        if open_browser:
            try:
                opened = bool(webbrowser.open(url))
            except Exception:
                opened = False
        return {
            "status": "already_running", "url": url, "port": port, "pid": None,
            "active_project_id": existing.get("active_project_id"),
            "projects_count": len(existing.get("projects") or []), "opened_browser": opened,
            "note": "该端口已有 JobScope 看板在运行，已直接复用；数据仍是本机现有项目。",
        }
    if _port_is_open(port):
        raise ToolError(f"端口 {port} 已被其他程序占用，请换一个 port（例如 8789）。")

    paths = ensure_dirs()
    log_dir = paths.output_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"dashboard-{port}.log"
    src_dir = str(Path(__file__).resolve().parents[1])
    env = os.environ.copy()
    old_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = src_dir + (os.pathsep + old_pp if old_pp else "")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    cmd = [sys.executable, "-m", "job_scope", "serve", "--port", str(port), "--no-open"]
    kwargs: dict[str, Any] = {"cwd": str(PROJECT_ROOT), "env": env, "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = (getattr(subprocess, "DETACHED_PROCESS", 0) |
                                   getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) |
                                   getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        kwargs["start_new_session"] = True
    with open(log_path, "a", encoding="utf-8") as logf:
        proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, **kwargs)
    meta = None
    deadline = time.time() + 15
    while time.time() < deadline:
        meta = _probe_dashboard(port)
        if meta:
            break
        if proc.poll() is not None:
            break
        time.sleep(0.3)
    if not meta:
        try:
            proc.terminate()
        except Exception:
            pass
        raise ToolError(f"网页看板启动失败（端口 {port}）。可查看本机日志：{log_path}")
    opened = False
    if open_browser:
        try:
            opened = bool(webbrowser.open(url))
        except Exception:
            opened = False
    # 看板是故意脱离 MCP 进程的独立后台进程；不 wait()，同时避免 Popen.__del__ 报 ResourceWarning。
    proc.returncode = 0
    return {
        "status": "started", "url": url, "port": port, "pid": proc.pid,
        "active_project_id": meta.get("active_project_id"), "projects_count": len(meta.get("projects") or []),
        "opened_browser": opened, "log_path": str(log_path),
        "note": "网页看板已在本机后台启动（独立进程），关闭/结束该 PID 可停止。数据来自本机 JobScope；只监听 127.0.0.1。",
    }


def call_tool(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """执行一个 MCP tool；返回 MCP CallToolResult（不会抛异常）。"""
    args = args if isinstance(args, dict) else {}
    try:
        if name == "plan_job_search":
            return _text_result(_tool_plan(args))
        if name == "expand_job_keywords":
            return _text_result(_tool_expand(args))
        if name == "list_projects":
            with Store() as store:
                return _text_result(_tool_list_projects(args, store))
        handlers: dict[str, Callable[[dict[str, Any], Store], Any]] = {
            "import_jobs": _tool_import, "get_project_overview": _tool_overview, "list_jobs": _tool_list_jobs,
            "list_companies": _tool_companies, "export_research_report": _tool_export,
            "start_web_dashboard": _tool_start_dashboard,
        }
        handler = handlers.get(name)
        if not handler:
            raise ToolError(f"未知工具：{name}")
        with Store() as store:
            return _text_result(handler(args, store))
    except ToolError as e:
        return _text_result(str(e), is_error=True)
    except ImportValidationError as e:
        return _text_result(str(e), is_error=True)
    except KeyError as e:
        return _text_result(f"找不到记录：{str(e).strip(chr(39))}", is_error=True)
    except Exception as e:  # noqa: BLE001 - 工具异常返回给客户端，不中断 stdio 服务
        traceback.print_exc(file=sys.stderr)
        return _text_result(f"工具执行失败：{type(e).__name__}: {e}", is_error=True)


def handle_message(msg: Any) -> dict[str, Any] | None:
    """处理一条 JSON-RPC 消息；只有 request（带 id）返回响应。"""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                "error": {"code": -32600, "message": "Invalid Request"}}
    method = msg["method"]
    request_id = msg.get("id")
    is_notification = "id" not in msg
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if method == "initialize":
        result = {
            "protocolVersion": str(params.get("protocolVersion") or DEFAULT_PROTOCOL),
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "title": SERVER_TITLE, "version": __version__},
            "instructions": "本地岗位调研工具（v1：规划 + 导入分析 + 本地看板，不联网采集）。先调用 plan_job_search 或 expand_job_keywords 帮用户规划中英文搜索词；需要分析真实样本时，先请用户提供岗位 JSON，再用 import_jobs(file_path 或 jobs)，随后 get_project_overview/list_jobs/list_companies/export_research_report；用户想可视化查看时可调用 start_web_dashboard 返回本机看板 URL。不得编造实时岗位/公司数量，不声称已抓取平台数据。",
        }
        return None if is_notification else {"jsonrpc": "2.0", "id": request_id, "result": result}
    if method.startswith("notifications/"):
        return None
    if is_notification:
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": _tools()}}
    if method == "tools/call":
        name = str(params.get("name") or "")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        result = call_tool(name, args)
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve_stdio(stdin=None, stdout=None, *, data_dir: str | None = None, output_dir: str | None = None) -> int:
    """最小 MCP stdio 循环：每行一条 JSON-RPC，stdout 只输出协议消息。"""
    if data_dir:
        os.environ["JOB_SCOPE_DATA_DIR"] = str(data_dir)
    if output_dir:
        os.environ["JOB_SCOPE_OUTPUT_DIR"] = str(output_dir)
    ensure_dirs()
    instream = stdin or sys.stdin
    outstream = stdout or sys.stdout
    for raw in instream:
        line = str(raw).strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {e}"}}
        else:
            response = handle_message(msg)
        if response is not None:
            outstream.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            outstream.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="JobScope MCP Server (stdio)")
    parser.add_argument("--data-dir", default=None, help="覆盖本机数据目录（也可用 JOB_SCOPE_DATA_DIR）")
    parser.add_argument("--output-dir", default=None, help="覆盖本机输出目录（也可用 JOB_SCOPE_OUTPUT_DIR）")
    args = parser.parse_args(argv)
    if hasattr(sys.stdin, "reconfigure"):
        try:
            sys.stdin.reconfigure(encoding="utf-8")
            sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        except Exception:
            pass
    return serve_stdio(data_dir=args.data_dir, output_dir=args.output_dir)


if __name__ == "__main__":
    raise SystemExit(main())
