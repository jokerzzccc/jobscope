"""官网核验服务：登记官方入口、刷新公开在招岗位、保存核对结果。"""
from __future__ import annotations

import json
from typing import Any

import requests

from ..db import Store
from ..normalize import classify_role, normalize_company, now_iso
from .base import AdapterResult, OfficialAdapterError
from .moka import fetch_moka
from .registry import OFFICIAL_REGISTRY, match_registry
from .tencent import fetch_tencent

_ADAPTER_FETCHERS = {
    "tencent": fetch_tencent,
    "moka": fetch_moka,
}


def sync_registry_sources(store: Store, project_id: str) -> dict[str, Any]:
    """确保项目内每家公司都有官网来源记录；已读取的状态不覆盖。"""
    from ..normalize import is_anonymous_company
    names = store.company_names(project_id)
    counts: dict[str, int] = {}
    for company_norm, company_name in names.items():
        if is_anonymous_company(company_name):
            continue  # 匿名/猎头岗位的占位公司不做官网核验，也不计入公司数
        entry = match_registry(company_name) or match_registry(company_norm)
        existing = store.get_official_source(project_id, company_norm)
        if existing and existing.get("status") == "unregistered" and entry and not existing.get("registry_key"):
            # 登记表后续新增了该公司：把旧的“未登记”升级为已确认入口；不覆盖已读取/读取失败的状态。
            adapter = entry.get("adapter")
            store.update_official_source(project_id, company_norm, {
                "registry_key": entry.get("key"), "official_site": entry.get("official_site", ""),
                "careers_url": entry.get("careers_url", ""), "adapter": adapter or "",
                "verification": entry.get("verification", ""), "query_note": entry.get("query_note", ""),
                "status": "pending" if adapter else "entry_found",
                "status_detail": "已登记公开适配器，尚未读取" if adapter else "已确认官方招聘入口，自动读取待适配",
            })
            src = store.get_official_source(project_id, company_norm) or existing
        else:
            src = store.ensure_official_source(project_id, company_norm, company_name, entry)
        st = src.get("status", "unregistered")
        counts[st] = counts.get(st, 0) + 1
    return {"companies": len(names), "status_counts": counts}


def _official_relevance(job: dict[str, Any], keyword: str) -> tuple[bool, str]:
    """官网岗位是否与软件研发关键词相关：方向归类不是“非研发/其他”即计入；标题含关键词也计入。"""
    title = str(job.get("title") or "")
    role = classify_role(title, job.get("description") or "")
    if keyword and keyword.lower() in title.lower():
        return True, f"标题含关键词；方向：{role}"
    if role != "非研发/其他":
        return True, f"软件研发相关方向：{role}"
    return False, f"非软件研发方向：{role}"


def _result_to_source(project: dict[str, Any], result: AdapterResult) -> dict[str, Any]:
    keyword = str(project.get("keyword") or "")
    target_city = str(project.get("city") or "").strip().removesuffix("市")
    in_city: list[dict[str, Any]] = []
    for job in result.jobs:
        loc = str(job.get("location") or "")
        if target_city and target_city in loc:
            matched, reason = _official_relevance(job, keyword)
            j = dict(job)
            j["matched"] = matched
            j["match_reason"] = reason
            in_city.append(j)
    matched_count = sum(1 for j in in_city if j["matched"])
    if result.status == "readable" and matched_count > 0:
        status = "readable"
        detail = (
            f"官方公开渠道已读取：官网检索/在招 {result.reported_total if result.reported_total is not None else '未知'} 条；"
            f"{target_city}岗位 {len(in_city)} 条，其中与「{keyword}」相关的软件研发岗位 {matched_count} 条。"
        )
    elif result.status in ("readable", "no_match"):
        status = "no_match"
        detail = f"官方渠道可读，但本次未检索到位于{target_city}、与「{keyword}」相关的在招岗位（不代表不招）。"
    else:
        status = "error"
        detail = "官方渠道返回了未识别状态。"
    return {
        "status": status,
        "status_detail": detail,
        "query_note": result.query_note,
        "reported_total": result.reported_total,
        "city_count": len(in_city),
        "matched_count": matched_count,
        "fetched_count": len(result.jobs),
        "last_checked_at": now_iso(),
        "error": "",
        "meta_json": json.dumps(result.meta or {}, ensure_ascii=False),
        "_jobs": in_city,
    }


def refresh_official_for_project(store: Store, project_id: str, *, timeout: int = 25,
                                 fetchers: dict[str, Any] | None = None) -> dict[str, Any]:
    """刷新当前项目中所有已适配公司的官网公开招聘信息。"""
    project = store.get_project(project_id)
    if not project:
        raise KeyError("项目不存在")
    sync_registry_sources(store, project_id)
    by_key = {e["key"]: e for e in OFFICIAL_REGISTRY}
    fetchers = fetchers or _ADAPTER_FETCHERS
    sources = {s["company_norm"]: s for s in store.list_official_sources(project_id)}
    names = store.company_names(project_id)
    results: list[dict[str, Any]] = []
    attempts = 0
    for company_norm, company_name in names.items():
        src = sources.get(company_norm) or store.ensure_official_source(project_id, company_norm, company_name, match_registry(company_name))
        adapter = (src.get("adapter") or "").strip()
        entry = by_key.get(src.get("registry_key") or "") or match_registry(company_name)
        if not adapter or not entry:
            continue
        fetcher = fetchers.get(adapter)
        attempts += 1
        if not fetcher:
            fields = {
                "status": "error", "status_detail": f"适配器 {adapter} 未注册。", "error": "未知适配器",
                "matched_count": None, "city_count": None, "reported_total": None, "fetched_count": 0,
                "last_checked_at": now_iso(), "meta_json": "{}",
            }
            store.update_official_source(project_id, company_norm, fields)
            store.replace_official_jobs(project_id, company_norm, [])
            results.append({"company_name": company_name, "company_norm": company_norm, "status": "error",
                            "detail": fields["status_detail"]})
            continue
        session = requests.Session()
        session.headers.update({"User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ), "Accept-Language": "zh-CN,zh;q=0.9"})
        try:
            result = fetcher(entry, str(project.get("keyword") or ""), str(project.get("city") or ""),
                             session=session, timeout=timeout)
            fields = _result_to_source(project, result)
            jobs = fields.pop("_jobs", [])
            store.replace_official_jobs(project_id, company_norm, jobs)
            store.update_official_source(project_id, company_norm, fields)
            results.append({
                "company_name": company_name, "company_norm": company_norm, "status": fields["status"],
                "matched_count": fields["matched_count"], "city_count": fields["city_count"],
                "reported_total": fields["reported_total"], "detail": fields["status_detail"],
            })
        except Exception as e:  # noqa: BLE001 — 单个来源失败不能拖垮整个刷新
            msg = str(e)[:500] or type(e).__name__
            fields = {
                "status": "error", "status_detail": "官网自动读取失败；保留入口，不生成岗位数量。",
                "error": msg, "matched_count": 0, "city_count": 0, "fetched_count": 0,
                "last_checked_at": now_iso(), "meta_json": json.dumps({"error_type": type(e).__name__}, ensure_ascii=False),
            }
            store.update_official_source(project_id, company_norm, fields)
            store.replace_official_jobs(project_id, company_norm, [])
            results.append({"company_name": company_name, "company_norm": company_norm, "status": "error",
                            "matched_count": 0, "city_count": 0, "reported_total": None, "detail": msg})
        finally:
            try:
                session.close()
            except Exception:
                pass
    summary: dict[str, int] = {}
    for r in results:
        summary[r["status"]] = summary.get(r["status"], 0) + 1
    return {"project_id": project_id, "refreshed_at": now_iso(), "attempts": attempts, "results": results,
            "summary": summary}
