"""腾讯招聘官方公开检索接口适配器。"""
from __future__ import annotations

import math
import time
from typing import Any

import requests

from .base import AdapterResult, OfficialAdapterError, clean_url, html_to_text

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def parse_tencent_posts(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in posts:
        uid = str(p.get("PostId") or p.get("Id") or "").strip()
        if not uid or uid in seen:
            continue
        seen.add(uid)
        title = str(p.get("RecruitPostName") or "").strip()
        if not title:
            continue
        resp = html_to_text(p.get("Responsibility"))
        req = html_to_text(p.get("Requirement"))
        desc = "\n\n".join(x for x in (resp, req) if x)
        out.append({
            "job_uid": uid,
            "title": title,
            "location": str(p.get("LocationName") or "").strip(),
            "department": str(p.get("BGName") or p.get("ProductName") or p.get("ComName") or "").strip(),
            "job_category": str(p.get("CategoryName") or "").strip(),
            "experience": str(p.get("RequireWorkYearsName") or "").strip(),
            "education": str(p.get("RequireEducationName") or "").strip(),
            "employment_type": "全职",
            "published_at": str(p.get("LastUpdateTime") or "").strip(),
            "source_url": clean_url(p.get("PostURL")),
            "description": desc,
        })
    return out


def fetch_tencent(entry: dict[str, Any], keyword: str, city: str,
                  *, session: requests.Session | None = None, timeout: int = 25) -> AdapterResult:
    cfg = entry.get("adapter_config") or {}
    api_url = cfg.get("api_url") or "https://careers.tencent.com/tencentcareer/api/post/Query"
    max_pages = max(1, int(cfg.get("max_pages") or 3))
    page_size = 50
    s = session or requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9",
                      "Referer": "https://careers.tencent.com/"})
    collected: list[dict[str, Any]] = []
    seen: set[str] = set()
    total: int | None = None
    page = 1
    while page <= max_pages:
        params = {
            "timestamp": int(time.time() * 1000), "countryId": "", "cityId": "", "bgIds": "",
            "productId": "", "categoryId": "", "parentCategoryId": "", "attrId": "",
            "keyword": keyword, "pageIndex": page, "pageSize": page_size,
            "language": "zh-cn", "area": "cn",
        }
        try:
            r = s.get(api_url, params=params, timeout=timeout)
        except requests.RequestException as e:
            raise OfficialAdapterError(f"腾讯招聘接口网络错误：{type(e).__name__}") from e
        if r.status_code != 200:
            raise OfficialAdapterError(f"腾讯招聘接口返回 HTTP {r.status_code}")
        try:
            data = r.json()
        except ValueError as e:
            raise OfficialAdapterError("腾讯招聘接口返回了非 JSON 内容") from e
        if str(data.get("Code")) != "200":
            raise OfficialAdapterError(f"腾讯招聘接口错误：{data.get('Message') or data.get('Code')}")
        body = data.get("Data") or {}
        if total is None:
            try:
                total = int(body.get("Count") or 0)
            except (TypeError, ValueError):
                total = None
        posts = body.get("Posts") or []
        for job in parse_tencent_posts(posts):
            if job["job_uid"] not in seen:
                seen.add(job["job_uid"])
                collected.append(job)
        if len(posts) < page_size:
            break
        if total is not None and page * page_size >= total:
            break
        page += 1
        time.sleep(0.4)
    reported = total if total is not None else len(collected)
    truncated = total is not None and len(collected) < total
    return AdapterResult(
        status="readable" if collected else "no_match",
        jobs=collected,
        reported_total=reported,
        query_note=f"腾讯招聘官方公开接口按关键词「{keyword}」检索" + ("（按产品上限只读部分页）" if truncated else ""),
        meta={"query": keyword, "pages_read": min(page, max_pages), "truncated": truncated,
              "source_api": api_url, "board_label": cfg.get("board_label", "腾讯招聘")},
    )

