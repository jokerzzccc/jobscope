"""岗位与公司分析、官网核验汇总。所有结论只基于本地保存的有限样本。"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from statistics import median
from typing import Any, Iterable

from .db import Store
from .normalize import ROLE_ORDER, SALARY_BANDS, is_anonymous_company, now_iso, salary_band

SOURCE_LABELS = {
    "boss": "BOSS 直聘",
    "liepin": "猎聘",
    "maimai": "脉脉",
    "linkedin": "领英",
    "other": "其他渠道",
}


def source_label(source: str | None) -> str:
    return SOURCE_LABELS.get((source or "").lower(), source or "其他渠道")


def source_summary(jobs: list[dict[str, Any]]) -> str:
    """用于报告/看板的数据源说明；不把多平台样本写成 BOSS 单源。"""
    sources = {str(j.get("source") or "boss").lower() for j in jobs}
    labels = [SOURCE_LABELS.get(s, "其他渠道") for s in ("boss", "liepin", "maimai", "linkedin", "other") if s in sources]
    if not labels:
        labels = ["其他渠道"]
    if labels == ["BOSS 直聘"]:
        return "BOSS 直聘（经求职舱导出）"
    return "、".join(labels) + "（多平台列表/导出）"


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    vs = sorted(float(v) for v in values)
    if len(vs) == 1:
        return round(vs[0], 2)
    pos = (len(vs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(vs) - 1)
    frac = pos - lo
    return round(vs[lo] + (vs[hi] - vs[lo]) * frac, 2)


def salary_stats(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    vals = [
        float(j["salary_mid_k"]) for j in jobs
        if j.get("salary_status") == "ok" and j.get("salary_mid_k") is not None
    ]
    total = len(jobs)
    return {
        "n": len(vals),
        "coverage": round(len(vals) / total * 100, 1) if total else 0.0,
        "median_k": round(float(median(vals)), 2) if vals else None,
        "p25_k": percentile(vals, 0.25),
        "p75_k": percentile(vals, 0.75),
        "min_k": round(min(vals), 2) if vals else None,
        "max_k": round(max(vals), 2) if vals else None,
    }


def _buckets(counter: Counter[str], total: int, *, limit: int | None = None) -> list[dict[str, Any]]:
    items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    if limit:
        items = items[:limit]
    return [
        {"label": label, "count": count, "percentage": round(count / total * 100, 1) if total else 0.0}
        for label, count in items
    ]


def role_distribution(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    c = Counter(str(j.get("role") or "非研发/其他") for j in jobs)
    ordered = [(role, c.get(role, 0)) for role in ROLE_ORDER if c.get(role, 0) > 0]
    extra = [(k, v) for k, v in c.items() if k not in ROLE_ORDER and v > 0]
    return _buckets(Counter(dict(ordered + extra)), len(jobs))


def experience_distribution(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _buckets(Counter(str(j.get("experience") or "未注明") for j in jobs), len(jobs))


def degree_distribution(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _buckets(Counter(str(j.get("degree") or "未注明") for j in jobs), len(jobs))


def salary_distribution(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    c: Counter[str] = Counter()
    unknown = 0
    for j in jobs:
        if j.get("salary_status") == "ok" and j.get("salary_mid_k") is not None:
            c[salary_band(float(j["salary_mid_k"]))] += 1
        else:
            unknown += 1
    known = sum(c.values())
    bands = [
        {"label": b, "count": c.get(b, 0), "percentage": round(c.get(b, 0) / known * 100, 1) if known else 0.0}
        for b in SALARY_BANDS
    ]
    return {"bands": bands, "known": known, "unknown": unknown}


def skill_stats(jobs: list[dict[str, Any]], limit: int = 15) -> list[dict[str, Any]]:
    c: Counter[str] = Counter()
    for j in jobs:
        for s in set(j.get("skills") or []):
            if s:
                c[s] += 1
    total = len(jobs)
    items = sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [
        {"label": k, "count": v, "percentage": round(v / total * 100, 1) if total else 0.0}
        for k, v in items
    ]


def _mode(values: Iterable[str]) -> str:
    c = Counter(v for v in values if v and v != "未注明")
    if not c:
        return "未注明"
    return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def company_aggregates(jobs: list[dict[str, Any]], official_sources: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    from .ownership import is_foreign_related, ownership_for
    from .reviews import review_for, review_links
    jobs = [j for j in jobs if not is_anonymous_company(j.get("company"))]
    by_company: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for j in jobs:
        by_company[j["company_norm"]].append(j)
    sources = {s["company_norm"]: s for s in (official_sources or [])}
    out: list[dict[str, Any]] = []
    for norm, group in by_company.items():
        names = Counter(str(j.get("company") or norm) for j in group)
        name = sorted(names.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        roles = Counter(str(j.get("role") or "非研发/其他") for j in group)
        top_roles = [
            {"label": k, "count": v}
            for k, v in sorted(roles.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        ]
        sal = salary_stats(group)
        src = sources.get(norm) or {}
        owner = ownership_for(name)
        rev = review_for(name)
        out.append({
            "company_norm": norm,
            "company": name,
            "job_count": len(group),
            "core_count": sum(1 for j in group if j.get("hit_type") == "core"),
            "related_count": sum(1 for j in group if j.get("hit_type") == "related"),
            "demo_count": sum(1 for j in group if j.get("is_demo")),
            "top_roles": top_roles,
            "salary": sal,
            "experience_top": _mode(str(j.get("experience") or "") for j in group),
            "degree_top": _mode(str(j.get("degree") or "") for j in group),
            "top_skills": skill_stats(group, limit=6),
            "industries": [k for k, _ in Counter(str(j.get("industry") or "") for j in group if j.get("industry") and j.get("industry") != "未注明").most_common(3)],
            "company_scales": [k for k, _ in Counter(str(j.get("company_scale") or "") for j in group if j.get("company_scale") and j.get("company_scale") != "未注明").most_common(2)],
            "official_status": src.get("status") or "unregistered",
            "official_status_detail": src.get("status_detail") or "",
            "official_site": src.get("official_site") or "",
            "careers_url": src.get("careers_url") or "",
            "official_registry_key": src.get("registry_key") or "",
            "official_adapter": src.get("adapter") or "",
            "official_matched_count": src.get("matched_count"),
            "official_city_count": src.get("city_count"),
            "official_reported_total": src.get("reported_total"),
            "official_last_checked_at": src.get("last_checked_at") or "",
            "official_query_note": src.get("query_note") or "",
            "official_error": src.get("error") or "",
            "ownership_group": owner.get("group") or "unknown",
            "ownership_group_label": owner.get("group_label") or "待核实",
            "ownership_label": owner.get("label") or "待核实",
            "ownership_basis": owner.get("basis") or "",
            "ownership_confidence": owner.get("confidence") or "",
            "ownership_sources": owner.get("sources") or [],
            "is_foreign_related": is_foreign_related(owner),
            "review_summary": (rev or {}).get("summary") or "",
            "review_sources": review_links(rev),
        })
    out.sort(key=lambda x: (-x["job_count"], -x["core_count"], x["company"]))
    for i, c in enumerate(out, 1):
        c["rank"] = i
    return out


def build_facets(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    companies = Counter()
    names: dict[str, str] = {}
    for j in jobs:
        if not is_anonymous_company(j.get("company")):
            companies[j["company_norm"]] += 1
            names.setdefault(j["company_norm"], j["company"])
    roles = Counter(str(j.get("role") or "非研发/其他") for j in jobs)
    exps = Counter(str(j.get("experience") or "未注明") for j in jobs)
    degrees = Counter(str(j.get("degree") or "未注明") for j in jobs)
    hits = Counter(str(j.get("hit_type") or "") for j in jobs)
    return {
        "companies": [
            {"value": k, "label": names[k], "count": v}
            for k, v in sorted(companies.items(), key=lambda kv: (-kv[1], names[kv[0]]))
        ],
        "roles": [
            {"value": k, "label": k, "count": v}
            for k, v in sorted(roles.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "experiences": [
            {"value": k, "label": k, "count": v}
            for k, v in sorted(exps.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "degrees": [
            {"value": k, "label": k, "count": v}
            for k, v in sorted(degrees.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "hits": {"core": hits.get("core", 0), "related": hits.get("related", 0)},
        "salary_bands": SALARY_BANDS + ["未知"],
    }


def _official_summary(sources: list[dict[str, Any]]) -> dict[str, Any]:
    c = Counter(s.get("status") or "unregistered" for s in sources)
    checked = [s.get("last_checked_at") for s in sources if s.get("last_checked_at")]
    return {
        "total_companies": len(sources),
        "readable": c.get("readable", 0),
        "no_match": c.get("no_match", 0),
        "entry_found": c.get("entry_found", 0),
        "pending": c.get("pending", 0),
        "error": c.get("error", 0),
        "unregistered": c.get("unregistered", 0),
        "verified": c.get("readable", 0) + c.get("no_match", 0),
        "adapted_companies": sum(1 for s in sources if s.get("adapter")),
        "matched_jobs_total": sum(int(s.get("matched_count") or 0) for s in sources),
        "last_checked_at": max(checked) if checked else "",
    }


def _warnings(project: dict[str, Any], jobs: list[dict[str, Any]], salary: dict[str, Any],
              official_summary: dict[str, Any], core_count: int) -> list[dict[str, str]]:
    w: list[dict[str, str]] = []
    if any(j.get("is_demo") for j in jobs) or project.get("is_demo"):
        w.append({"level": "warn", "text": "当前项目包含示例/演示数据，不代表真实招聘市场；请勿据此做投递决策。"})
    if not jobs:
        w.append({"level": "info", "text": "尚未导入岗位。请先导入岗位 JSON（求职舱、猎聘、脉脉、领英等列表导出）。"})
        return w
    if official_summary["total_companies"] == 0:
        w.append({"level": "info", "text": "尚未同步公司官网来源。"})
    elif official_summary["last_checked_at"] == "":
        w.append({"level": "info", "text": "官网数据尚未刷新；点击「刷新官网」可读取已适配渠道的公开在招岗位。"})
    if official_summary["entry_found"] > 0:
        w.append({"level": "info", "text": f"{official_summary['entry_found']} 家公司已确认官方招聘入口，但首版未适配自动读取，因此不计官网岗位数。"})
    if official_summary["unregistered"] > 0:
        w.append({"level": "info", "text": f"{official_summary['unregistered']} 家公司暂未登记官方招聘入口，建议人工访问公司官网核对。"})
    if salary["n"] < 5:
        w.append({"level": "warn", "text": f"可解析月薪样本仅 {salary['n']} 条，薪资中位数仅作方向参考，不能代表整体水平。"})
    elif salary["coverage"] < 50:
        w.append({"level": "warn", "text": f"可解析月薪覆盖率仅 {salary['coverage']}%，薪资统计可能偏离样本整体。"})
    # 真实求职舱导出常见两种情况：小公司名被来源页面截断、个别岗位详情未抓到。
    # 不猜测合并截断名（避免把不同主体合成一家），也不把缺详情当成“没有技能要求”，只提示其影响。
    truncated = sorted({str(j.get("company") or "").strip() for j in jobs
                        if str(j.get("company") or "").strip().rstrip().endswith(("...", "…", ".."))})
    if truncated:
        names = "、".join(truncated[:3]) + (" 等" if len(truncated) > 3 else "")
        w.append({"level": "warn", "text": f"发现 {len(truncated)} 家公司名在来源页面被截断（{names}）；当前按原文分别统计、未猜测合并，请人工核对是否为同一主体。"})
    detail_jobs = sum(1 for j in jobs if len(str(j.get("description") or "").strip()) >= 40)
    if detail_jobs < len(jobs):
        w.append({"level": "warn", "text": f"岗位详情覆盖 {detail_jobs}/{len(jobs)}；{len(jobs) - detail_jobs} 条缺少足够 JD 文本，其技能与方向判断更多依赖标题和标签。"})
    if core_count == 0:
        core_keyword = str(project.get("keyword") or "软件开发")
        w.append({"level": "warn", "text": f"导入岗位中没有标题包含目标关键词「{core_keyword}」的核心命中，请核对项目关键词与样本范围是否一致。"})
    anonymous_count = sum(1 for j in jobs if is_anonymous_company(j.get("company")))
    if anonymous_count:
        w.append({"level": "info", "text": f"样本含 {anonymous_count} 条匿名/猎头岗位（平台或猎头未披露最终雇主）；已计入岗位数、薪资与技能统计，但不计入招聘公司数、公司榜和官网核验。"})
    return w


def build_overview(store: Store, project_id: str) -> dict[str, Any]:
    project = store.get_project(project_id)
    if not project:
        raise KeyError("项目不存在")
    # 保证官网来源与公司清单同步（幂等）
    from .official.service import sync_registry_sources
    sync_registry_sources(store, project_id)
    jobs = store.iter_jobs(project_id)
    sources = store.list_official_sources(project_id)
    batches = store.list_batches(project_id)
    salaries = salary_stats(jobs)
    roles = role_distribution(jobs)
    exp = experience_distribution(jobs)
    deg = degree_distribution(jobs)
    sal_dist = salary_distribution(jobs)
    skills = skill_stats(jobs, limit=16)
    companies_all = company_aggregates(jobs, sources)
    official_summary = _official_summary(sources)
    core_count = sum(1 for j in jobs if j.get("hit_type") == "core")
    related_count = len(jobs) - core_count
    detail_jobs = sum(1 for j in jobs if len(str(j.get("description") or "").strip()) >= 40)
    skills_jobs = sum(1 for j in jobs if j.get("skills"))
    demo_jobs = sum(1 for j in jobs if j.get("is_demo"))
    anonymous_jobs = sum(1 for j in jobs if is_anonymous_company(j.get("company")))
    last_import = batches[0] if batches else None
    source_counts = Counter(str(j.get("source") or "boss").lower() for j in jobs)
    core_keyword = str(project.get("keyword") or "软件开发")
    return {
        "generated_at": now_iso(),
        "project": project,
        "sample": {
            "jobs": len(jobs), "companies": len(companies_all), "core": core_count,
            "related": related_count, "demo_jobs": demo_jobs,
            "anonymous_jobs": anonymous_jobs, "named_jobs": len(jobs) - anonymous_jobs,
            "detail_jobs": detail_jobs, "detail_coverage": round(detail_jobs / len(jobs) * 100, 1) if jobs else 0.0,
            "skills_jobs": skills_jobs,
            "skills_coverage": round(skills_jobs / len(jobs) * 100, 1) if jobs else 0.0,
            "last_import_at": (last_import or {}).get("imported_at") or "",
            "last_import_filename": (last_import or {}).get("filename") or "",
            "source": source_summary(jobs),
            "source_counts": [
                {"source": s, "label": SOURCE_LABELS.get(s, "其他渠道"), "count": source_counts[s]}
                for s in ("boss", "liepin", "maimai", "linkedin", "other") if source_counts.get(s)
            ],
        },
        "salary": salaries,
        "roles": roles,
        "experiences": exp,
        "degrees": deg,
        "salary_distribution": sal_dist,
        "skills": skills,
        "top_companies": companies_all[:8],
        "companies": companies_all,
        "official_summary": official_summary,
        "facets": build_facets(jobs),
        "warnings": _warnings(project, jobs, salaries, official_summary, core_count),
        "batches": batches[:5],
        "rules": {
            "count": "本次导入并去重后的岗位样本数；不代表平台或全市场岗位总量。",
            "core": f"岗位标题包含目标关键词「{core_keyword}」记为核心命中（英文/数字按词边界、不区分大小写）；其余导入岗位为相关命中。",
            "salary": "仅统计能可靠换算为月薪的岗位；展示月薪区间中点中位数，n 为有效样本数。",
            "official": "官网岗位来自官方公开招聘页面/接口；只计目标城市且属于软件研发相关方向的岗位，不混入岗位样本数。",
        },
    }


def build_companies(store: Store, project_id: str, query: str = "") -> dict[str, Any]:
    project = store.get_project(project_id)
    if not project:
        raise KeyError("项目不存在")
    from .official.service import sync_registry_sources
    sync_registry_sources(store, project_id)
    jobs = store.iter_jobs(project_id)
    sources = store.list_official_sources(project_id)
    items = company_aggregates(jobs, sources)
    q = (query or "").strip().lower()
    if q:
        items = [c for c in items if q in c["company"].lower() or q in c["company_norm"] or any(q in s.lower() for s in c["industries"])]
    return {"items": items, "total": len(items), "query": query}


_STATUS_PRIORITY = {"readable": 0, "no_match": 1, "pending": 2, "entry_found": 3, "error": 4, "unregistered": 5}


def build_official_payload(store: Store, project_id: str) -> dict[str, Any]:
    project = store.get_project(project_id)
    if not project:
        raise KeyError("项目不存在")
    from .official.service import sync_registry_sources
    sync_registry_sources(store, project_id)
    sources = store.list_official_sources(project_id)
    jobs = store.list_official_jobs(project_id, matched_only=False)
    by_company: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for j in jobs:
        by_company[j["company_norm"]].append(j)
    for s in sources:
        all_jobs = by_company.get(s["company_norm"], [])
        s["official_jobs_matched"] = [j for j in all_jobs if j.get("matched")]
        s["official_jobs_city_other"] = len(all_jobs) - len(s["official_jobs_matched"])
        s["official_jobs_total_city"] = len(all_jobs)
    sources.sort(key=lambda s: (_STATUS_PRIORITY.get(s.get("status") or "unregistered", 9),
                                -(s.get("matched_count") or 0), s.get("company_name") or ""))
    return {
        "generated_at": now_iso(),
        "project": project,
        "summary": _official_summary(sources),
        "sources": sources,
        "notes": [
            "官网核验只读取公开、匿名可访问的招聘页面/接口，不登录、不投递、不绕过验证。",
            "“已确认入口、待适配”只说明官方招聘入口已登记，不表示官网当前在招或不在招。",
            "官网检索口径因渠道而异：腾讯招聘按项目关键词检索全国岗位后筛城市；极米 Moka 读取公开社会招聘全量后本地筛选。",
        "官网匹配岗位与岗位样本属于不同渠道，可能重复也可能一方缺失，报告分开列示，不做直接加总。",
        ],
    }
