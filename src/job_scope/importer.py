"""岗位 JSON 导入器：支持求职舱（BOSS）以及猎聘/脉脉/领英的列表级岗位导出。

只消费公开岗位字段的白名单；忽略简历、AI 匹配、投递、招聘者姓名等字段。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from .db import Store
from .normalize import (
    classify_role, clean_text, extract_skills, hit_type, normalize_company, normalize_list,
    normalize_degree, now_iso, one_line, parse_salary, split_location, to_iso_dateish,
)

WHITELIST_FIELDS = [
    "externalId", "title", "company", "salary", "location", "experience", "degree",
    "companyScale", "companyStage", "industry", "skills", "welfare", "description",
    "sourceUrl", "firstSeen", "lastSeen", "isNew",
]

IGNORED_PERSONAL_OR_AI_FIELDS = [
    "bossName", "bossTitle", "fit", "greeting", "patches", "application", "structuredDetails",
]

ALLOWED_SOURCES = {"boss", "liepin", "maimai", "linkedin", "other"}


class ImportValidationError(ValueError):
    """导入文件或参数不符合约定。"""


def _extract_jobs_array(payload: Any) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("jobs", "data", "items"):
            if isinstance(payload.get(key), list):
                return payload[key]
    raise ImportValidationError(
        "文件内容不是可导入的岗位 JSON：需要一个岗位数组，或包含 jobs 数组的对象。"
    )


def _job_identity(item: dict[str, Any], source: str) -> tuple[str, str]:
    external_id = one_line(item.get("externalId"))
    source_url = one_line(item.get("sourceUrl"))
    if external_id:
        key = f"{source}:{external_id}"
    elif source_url:
        key = f"{source}:url:{source_url}"
    else:
        key = "|".join([
            source, one_line(item.get("title")), one_line(item.get("company")),
            one_line(item.get("location")), one_line(item.get("salary")),
        ])
    return key, hashlib.sha1(key.encode("utf-8")).hexdigest()[:20]


def normalize_job(item: Any, *, import_time: str | None = None, core_keyword: str = "软件开发") -> dict[str, Any]:
    """把一条岗位记录转成内部记录；不做 IO。默认目标关键词保持“软件开发”以兼容旧调用。"""
    if not isinstance(item, dict):
        raise ImportValidationError("不是对象")
    title = one_line(item.get("title"))
    company = one_line(item.get("company"))
    if not title or not company:
        raise ImportValidationError("缺少岗位标题(title)或公司(company)")

    source = one_line(item.get("source") or "boss").lower()
    if source not in ALLOWED_SOURCES:
        source = "other"
    external_id = one_line(item.get("externalId"))
    _, internal_id = _job_identity(item, source)
    desc = clean_text(item.get("description"))
    loc_raw = one_line(item.get("location"))
    city, district = split_location(loc_raw)
    sal_raw = one_line(item.get("salary"))
    sal = parse_salary(sal_raw)
    exp = one_line(item.get("experience")) or "未注明"
    degree = normalize_degree(item.get("degree"))
    last_seen = to_iso_dateish(item.get("lastSeen")) or import_time or now_iso()
    first_seen = to_iso_dateish(item.get("firstSeen")) or last_seen
    record: dict[str, Any] = {
        "id": internal_id,
        "source": source,
        "external_id": external_id,
        "title": title,
        "company": company,
        "company_norm": normalize_company(company),
        "salary_raw": sal_raw,
        "salary_min_k": sal["min_k"],
        "salary_max_k": sal["max_k"],
        "salary_mid_k": sal["mid_k"],
        "salary_months": sal["months"],
        "salary_annual_k": sal["annual_k"],
        "salary_status": sal["status"],
        "location": loc_raw or "未注明",
        "city": city or "未注明",
        "district": district,
        "experience": exp,
        "degree": degree,
        "company_scale": one_line(item.get("companyScale")) or "未注明",
        "company_stage": one_line(item.get("companyStage")) or "未注明",
        "industry": one_line(item.get("industry")) or "未注明",
        "skills": extract_skills(item.get("skills"), title, desc),
        "welfare": normalize_list(item.get("welfare")),
        "description": desc,
        "source_url": one_line(item.get("sourceUrl")),
        "source_first_seen": first_seen,
        "source_last_seen": last_seen,
        "source_is_new": bool(item.get("isNew")),
        "hit_type": hit_type(title, core_keyword),
        "role": classify_role(title, desc),
    }
    return record


def parse_aijob_payload(payload: Any, *, import_time: str | None = None,
                        keyword: str = "软件开发") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    items = _extract_jobs_array(payload)
    if not items:
        raise ImportValidationError("岗位数组为空：请确认求职舱里已经完成抓取并选中了要导出的岗位。")
    records: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(items):
        try:
            rec = normalize_job(item, import_time=import_time, core_keyword=keyword)
        except ImportValidationError as e:
            issues.append({"index": idx, "reason": str(e)})
            continue
        if rec["id"] in seen_ids:
            # 同一份导出文件内的重复条目：保留第一条
            issues.append({"index": idx, "reason": "文件内重复岗位"})
            continue
        seen_ids.add(rec["id"])
        records.append(rec)
    if not records:
        raise ImportValidationError("没有可导入的有效岗位；请检查是否导出的是求职舱岗位 JSON。")
    return records, issues


def import_payload(store: Store, project_id: str, payload: Any, *, filename: str = "export.json",
                   is_demo: bool = False) -> dict[str, Any]:
    """解析并写入数据库。返回导入摘要与跳过原因。"""
    now = now_iso()
    project = store.get_project(project_id)
    if not project:
        raise ImportValidationError("项目不存在")
    core_keyword = (project.get("keyword") or "软件开发").strip() or "软件开发"
    records, issues = parse_aijob_payload(payload, import_time=now, keyword=core_keyword)
    summary = store.save_import(
        project_id, filename, records, is_demo=is_demo,
        notes={"issues": issues[:10], "whitelist_fields": WHITELIST_FIELDS}, skipped=len(issues),
    )
    summary["skipped_issues"] = issues[:10]
    summary["source"] = "岗位 JSON（求职舱 / 猎聘 / 脉脉 / 领英 列表或导出）"
    return summary


def load_json_file(path: str) -> Any:
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError as e:
        raise ImportValidationError(f"找不到文件：{path}") from e
    except json.JSONDecodeError as e:
        raise ImportValidationError(f"不是有效的 JSON 文件：{e}") from e
