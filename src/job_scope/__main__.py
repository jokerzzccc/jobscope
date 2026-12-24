"""岗位调研台命令行：导入、刷新官网、导出、启动本地看板。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .config import APP_NAME, ensure_dirs
from .db import Store
from .importer import ImportValidationError, import_payload, load_json_file
from .official import refresh_official_for_project, sync_registry_sources
from .report import generate_reports
from .company_list import generate_company_list
from .keywords import expand_keyword
from .assistant import plan_search


def _resolve_project(store: Store, project: str | None) -> dict[str, Any]:
    if project:
        p = store.get_project(project)
        if not p:
            matches = [x for x in store.list_projects() if x["name"] == project]
            p = matches[0] if matches else None
        if not p:
            raise SystemExit(f"找不到项目：{project}")
        return p
    p = store.get_active_project()
    if not p:
        raise SystemExit("当前没有调研项目。请先运行 import 创建项目，或使用 --project 指定项目。")
    return p


def cmd_projects(args: argparse.Namespace) -> int:
    with Store() as store:
        projects = store.list_projects()
        active = store.get_active_project()
        if not projects:
            print("暂无项目。")
            return 0
        for p in projects:
            mark = "●" if active and p["id"] == active["id"] else " "
            print(f"{mark} {p['id']}  {p['name']}  [{p['keyword']} · {p['city']}]  {p['job_count']} 条 / {p['company_count']} 家"
                  + ("  [示例]" if p.get("is_demo") else ""))
        return 0


def cmd_import(args: argparse.Namespace) -> int:
    try:
        payload = load_json_file(args.file)
    except ImportValidationError as e:
        raise SystemExit(str(e))
    with Store() as store:
        project = None
        if args.project:
            project = store.get_project(args.project)
            if not project:
                project = next((p for p in store.list_projects() if p["name"] == args.project), None)
        if not project:
            if not args.keyword or not args.city:
                raise SystemExit("新建项目需要 --keyword 和 --city（如：--keyword 软件开发 --city 成都）")
            name = args.name or f"{args.keyword} · {args.city}"
            project = store.create_project(name, args.keyword, args.city, is_demo=args.demo)
        try:
            summary = import_payload(store, project["id"], payload, filename=Path(args.file).name, is_demo=args.demo)
        except ImportValidationError as e:
            raise SystemExit(str(e))
        sync_registry_sources(store, project["id"])
        print(json.dumps({
            "project": {"id": project["id"], "name": project["name"], "keyword": project["keyword"],
                        "city": project["city"], "is_demo": bool(project.get("is_demo") or args.demo)},
            "added": summary["added"], "updated": summary["updated"], "skipped": summary["skipped"],
            "accepted": summary["accepted"], "total_rows": summary["total"],
            "skipped_issues": summary.get("skipped_issues", [])[:5],
        }, ensure_ascii=False, indent=2))
        return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    with Store() as store:
        project = _resolve_project(store, args.project)
        result = refresh_official_for_project(store, project["id"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0


def cmd_export(args: argparse.Namespace) -> int:
    with Store() as store:
        project = _resolve_project(store, args.project)
        result = generate_reports(store, project["id"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0


def cmd_company_list(args: argparse.Namespace) -> int:
    with Store() as store:
        project = _resolve_project(store, args.project)
        result = generate_company_list(store, project["id"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .web import run_server
    run_server(port=args.port, host=args.host, open_browser=not args.no_open)
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp_server import serve_stdio
    return serve_stdio(data_dir=args.data_dir, output_dir=args.output_dir)


def cmd_keywords(args: argparse.Namespace) -> int:
    raw = " ".join(args.keyword).strip()
    try:
        result = expand_keyword(raw)
    except ValueError as e:
        raise SystemExit(str(e))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"输入关键词：{result['input']}")
    print(f"拆词：{' / '.join(result['tokens'])}")
    print(f"命中的岗位方向：{'、'.join(result['matched_labels']) or '未命中词库（仅按原词兜底）'}")
    print(f"建议项目关键词：{result['suggested_keyword']}")
    for p in result["platforms"]:
        print(f"\n[{p['label']} · {'中文' if p['language'] == 'zh' else '英文'}]")
        print("  " + "；".join(p["queries"]))
    if result["exclude_signals"]:
        print(f"\n标题建议排除：{'、'.join(result['exclude_signals'])}")
    print("\n备注：")
    for n in result["notes"]:
        print(f"  - {n}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    raw = " ".join(args.query).strip()
    try:
        result = plan_search(raw)
    except ValueError as e:
        raise SystemExit(str(e))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(result["summary"])
    print(f"\n助手规划来源：{result['provider_label']}")
    intent = result["intent"]
    print("拆词：" + " / ".join(result["tokens"]))
    print(f"城市：{intent.get('city') or '未指定'}；薪资下限：{str(intent['salary_floor_k']) + 'K' if intent.get('salary_floor_k') is not None else '未指定'}；偏好：{'、'.join(intent.get('preferences') or []) or '无'}")
    print(f"建议项目关键词：{result['suggested_keyword']}")
    for p in result["platforms"]:
        print(f"\n[{p['label']} · {'中文' if p['language'] == 'zh' else '英文'}]")
        print("  " + "；".join(p["queries"]))
    if result["exclude_signals"]:
        print(f"\n标题建议排除：{'、'.join(result['exclude_signals'])}")
    print("\n执行步骤：")
    for s in result["steps"]:
        print(f"  {s['step']}. {s['title']}：{s['detail']}")
    print("\n备注：")
    for n in result["notes"]:
        print(f"  - {n}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="job-scope", description=f"{APP_NAME} JobScope v{__version__}")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("projects", help="列出调研项目")
    p.set_defaults(func=cmd_projects)

    p = sub.add_parser("import", help="导入求职舱导出的岗位 JSON")
    p.add_argument("file", help="求职舱「导出当前结果」保存的 JSON 文件")
    p.add_argument("--project", help="已有项目 id 或名称；不填且未指定 --name 时创建新项目")
    p.add_argument("--name", help="新项目名称（默认：关键词 · 城市）")
    p.add_argument("--keyword", help="调研关键词（新项目必填）")
    p.add_argument("--city", help="目标城市（新项目必填）")
    p.add_argument("--demo", action="store_true", help="将本次导入标记为示例/演示数据")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("refresh-official", help="刷新当前项目中已适配公司的官网公开招聘信息")
    p.add_argument("--project", help="项目 id 或名称；默认当前活动项目")
    p.set_defaults(func=cmd_refresh)

    p = sub.add_parser("export", help="生成 Markdown / Excel / CSV / JSON 报告")
    p.add_argument("--project", help="项目 id 或名称；默认当前活动项目")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("company-list", help="生成按企业规模排序、区分企业性质的招聘企业名单（Excel/CSV/Markdown）")
    p.add_argument("--project", help="项目 id 或名称；默认当前活动项目")
    p.set_defaults(func=cmd_company_list)

    p = sub.add_parser("serve", help="启动本地看板")
    p.add_argument("--port", type=int, default=8788)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--no-open", action="store_true")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("keywords", help="岗位关键词拆词与中英文搜索词规划")
    p.add_argument("keyword", nargs="+", help="岗位关键词，可中英文或混合，例如：Java / AI全栈 / AI Agent / Backend")
    p.add_argument("--json", action="store_true", help="输出 JSON，便于脚本接入采集器")
    p.set_defaults(func=cmd_keywords)

    p = sub.add_parser("plan", help="AI 调研助手：自然语言岗位需求 → 中英文检索与调研计划")
    p.add_argument("query", nargs="+", help="自然语言需求，例如：帮我在成都找20K以上的AI全栈岗位，外企优先")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("mcp", help="作为 MCP stdio Server 运行，供 Codex / DSH / Claude Code 等 AI 客户端调用")
    p.add_argument("--data-dir", default=None, help="覆盖本机数据目录（也可用 JOB_SCOPE_DATA_DIR）")
    p.add_argument("--output-dir", default=None, help="覆盖本机输出目录（也可用 JOB_SCOPE_OUTPUT_DIR）")
    p.set_defaults(func=cmd_mcp)
    return parser


def main(argv: list[str] | None = None) -> int:
    ensure_dirs()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
