"""猎聘、脉脉的成都岗位列表采集（列表级，不逐条打开详情）。

用法：
    .\.venv\Scripts\python.exe scripts\platforms\collect_cn_platforms.py
输出：
    data\imports\platforms\liepin_raw.json
    data\imports\platforms\maimai_raw.json
    data\imports\platforms\collection_meta_cn.json

只读取公开/本机浏览器可见的列表页面；不绕过验证码、不登录请求接口。
猎聘与脉脉的列表页在本次运行中不要求登录即可读到；登录态由用户的专用 Chrome 提供。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from job_scope.normalize import now_iso  # noqa: E402

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
OUT_DIR = ROOT / "data" / "imports" / "platforms"

LIE_PAGES = {"Java": 3, "AI全栈": 2, "AI应用开发": 2}
MAIMAI_DIRECTIONS = {"development": 5, "ai": 6}
MAIMAI_CITY = "成都"


def _is_anonymous_company(name: str) -> bool:
    n = (name or "").strip()
    return (not n) or n in {"某公司", "某", "匿名", "某企业"} or n.startswith("某") or "匿名" in n


def _as_number(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def normalize_liepin_salary(raw: str) -> str:
    """修正猎聘部分列表把 14000-28000 元写成 14000-28000k 的展示问题。"""
    s = (raw or "").strip()
    def repl(m: re.Match) -> str:
        lo, hi = float(m.group(1)) / 1000, float(m.group(2)) / 1000
        return f"{_as_number(lo)}-{_as_number(hi)}K"
    s = re.sub(r"(\d{4,}(?:\.\d+)?)\s*-\s*(\d{4,}(?:\.\d+)?)\s*k", repl, s, flags=re.I)
    return s


def normalize_liepin_company_tags(tags: list[str]) -> tuple[str, str, str]:
    """从猎聘公司标签里分离 行业 / 融资阶段 / 规模。"""
    industry = stage = scale = ""
    for t in tags:
        s = t.strip()
        if not s:
            continue
        if re.search(r"(\d+\s*[-–~]\s*\d+\s*人|\d+\s*人以上|\d+\s*人以内|\d+\s*人以下|少于\s*\d+\s*人|\d+\s*人)", s):
            scale = scale or s
        elif re.search(r"(轮|融资|上市|未上市|不需要融资|战略投资|天使|Pre-IPO|IPO)", s, re.I):
            stage = stage or s
        else:
            industry = industry or s
    return industry, stage, scale


def parse_liepin_cards(html: str, keyword: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    now = now_iso()
    for card in soup.select(".job-card-pc-container"):
        link = card.select_one('a[data-nick="job-detail-job-info"]') or card.select_one('a[href*="/job/"], a[href*="/a/"]')
        if not link or not link.get("href"):
            continue
        href = str(link.get("href")).split("?")[0]
        m = re.search(r"/(?:job|a)/(\d+)\.shtml", href)
        if not m:
            continue
        jid = m.group(1)
        if jid in seen:
            continue
        seen.add(jid)
        title_el = card.select_one(".job-title-box [title]")
        title = (title_el.get("title") if title_el else "") or ""
        if not title:
            tbox = card.select_one(".job-title-box")
            title = tbox.get_text(" ", strip=True).split("【")[0].strip() if tbox else ""
        if not title:
            continue
        loc_el = card.select_one(".job-dq-box .ellipsis-1")
        location = loc_el.get_text(" ", strip=True) if loc_el else ""
        salary = card.select_one(".job-salary")
        salary_raw = json.dumps(salary.get_text(" ", strip=True) if salary else "", ensure_ascii=False)
        salary_text = normalize_liepin_salary(json.loads(salary_raw))
        labels = [x.get_text(" ", strip=True) for x in card.select(".job-labels-box .labels-tag")]
        experience = next((x for x in labels if re.search(r"年|经验|应届|在校|不限|实习", x)), "未注明")
        degree = next((x for x in labels if re.search(r"本科|大专|硕士|博士|中专|高中|学历不限|统招", x)), "未注明")
        company_el = card.select_one(".company-name")
        company = company_el.get_text(" ", strip=True) if company_el else ""
        tags = [x.get_text(" ", strip=True) for x in card.select(".company-tags-box span")]
        industry, stage, scale = normalize_liepin_company_tags(tags)
        if not company:
            continue
        out.append({
            "source": "liepin",
            "externalId": jid,
            "title": title.strip(),
            "company": company.strip(),
            "salary": salary_text,
            "location": location.strip(),
            "experience": experience,
            "degree": degree,
            "companyScale": scale or "未注明",
            "companyStage": stage or "未注明",
            "industry": industry or "未注明",
            "skills": [],
            "welfare": [],
            "description": "",
            "sourceUrl": href,
            "firstSeen": now,
            "lastSeen": now,
            "isNew": True,
            "companyAnonymous": _is_anonymous_company(company),
            "searchKeyword": keyword,
            "detailLevel": "list",
        })
    return out


def collect_liepin(session: requests.Session, *, sleep_s: float = 1.2,
                   queries: dict[str, int] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    all_jobs: list[dict[str, Any]] = []
    seen: set[str] = set()
    meta: dict[str, Any] = {"queries": []}
    for key, max_pages in (queries or LIE_PAGES).items():
        qinfo = {"keyword": key, "pages": [], "jobs_added": 0}
        for page in range(0, max_pages):
            url = "https://www.liepin.com/city-cd/zhaopin/" + (f"pn{page}/" if page else "") + "?key=" + urllib.parse.quote(key)
            r = session.get(url, timeout=30)
            r.raise_for_status()
            cards = parse_liepin_cards(r.text, key)
            added = 0
            for j in cards:
                if j["externalId"] in seen:
                    continue
                seen.add(j["externalId"])
                all_jobs.append(j)
                added += 1
            qinfo["pages"].append({"page": page + 1, "status": r.status_code, "cards": len(cards), "added": added, "url": url})
            qinfo["jobs_added"] += added
            print(f"liepin {key} page {page + 1}: cards={len(cards)} added={added}", flush=True)
            if not cards:
                break
            time.sleep(sleep_s)
        meta["queries"].append(qinfo)
    return all_jobs, meta


def _next_data(html: str) -> dict[str, Any]:
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("脉脉列表页没有找到 __NEXT_DATA__")
    return json.loads(m.group(1))


def collect_maimai(session: requests.Session, *, sleep_s: float = 1.2) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    all_jobs: list[dict[str, Any]] = []
    seen: set[str] = set()
    meta: dict[str, Any] = {"city": MAIMAI_CITY, "directions": []}
    now = now_iso()
    for direction, max_pages in MAIMAI_DIRECTIONS.items():
        dinfo = {"direction": direction, "pages": [], "jobs_added": 0, "total": None}
        for page in range(1, max_pages + 1):
            url = (
                "https://maimai.cn/n/platform/job-list?"
                + urllib.parse.urlencode({"direction": direction, "city": MAIMAI_CITY, "page": page})
            )
            r = session.get(url, timeout=30)
            r.raise_for_status()
            data = _next_data(r.text)
            listing = (data.get("props", {}).get("pageProps", {}) or {}).get("listing") or {}
            items = listing.get("items") or []
            dinfo["total"] = listing.get("total")
            added = 0
            for it in items:
                iid = str(it.get("id") or "")
                if not iid or iid in seen:
                    continue
                seen.add(iid)
                company = str(it.get("companyName") or "").strip()
                all_jobs.append({
                    "source": "maimai",
                    "externalId": iid,
                    "title": str(it.get("title") or "").strip(),
                    "company": company,
                    "salary": str(it.get("salaryText") or "").strip(),
                    "location": str(it.get("locationText") or it.get("city") or "").strip(),
                    "experience": str(it.get("experienceText") or "未注明").strip(),
                    "degree": str(it.get("educationText") or "未注明").strip(),
                    "companyScale": str(it.get("companySize") or "未注明").strip(),
                    "companyStage": str(it.get("companyStage") or "未注明").strip(),
                    "industry": str(it.get("companyIndustry") or "未注明").strip(),
                    "skills": [],
                    "welfare": [],
                    "description": "",
                    "sourceUrl": str(it.get("detailUrl") or ""),
                    "firstSeen": now,
                    "lastSeen": now,
                    "isNew": True,
                    "companyAnonymous": _is_anonymous_company(company),
                    "searchDirection": direction,
                    "aiRelated": bool(it.get("aiRelated")),
                    "detailLevel": "list",
                })
                added += 1
            dinfo["pages"].append({"page": page, "status": r.status_code, "items": len(items), "added": added, "url": url})
            dinfo["jobs_added"] += added
            print(f"maimai {direction} page {page}: items={len(items)} total={listing.get('total')} added={added}", flush=True)
            total_pages = int(listing.get("totalPages") or 0)
            if not items or (total_pages and page >= total_pages):
                break
            time.sleep(sleep_s)
        meta["directions"].append(dinfo)
    return all_jobs, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--platforms", default="liepin,maimai", help="comma separated: liepin,maimai")
    ap.add_argument("--sleep", type=float, default=1.2)
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--queries", default="", help="猎聘搜索词，逗号分隔；例如 \"AI全栈,AI Agent,测试开发\"。默认使用内置 Java/AI 示例查询")
    ap.add_argument("--max-pages", type=int, default=2, help="自定义 --queries 时每个词的页数（默认 2）")
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update(UA)
    wanted = {x.strip().lower() for x in args.platforms.split(",") if x.strip()}
    meta: dict[str, Any] = {"fetched_at": now_iso(), "mode": "list-level", "platforms": {}}
    liepin_queries: dict[str, int] | None = None
    if args.queries.strip():
        custom = [q.strip() for q in args.queries.split(",") if q.strip()][:12]
        liepin_queries = {q: LIE_PAGES.get(q, max(1, min(args.max_pages, 10))) for q in custom}

    if "liepin" in wanted:
        jobs, info = collect_liepin(session, sleep_s=args.sleep, queries=liepin_queries)
        raw_path = out_dir / "liepin_raw.json"
        kept_previous = 0
        if not jobs and raw_path.exists():
            try:
                kept_previous = len(json.loads(raw_path.read_text(encoding="utf-8")))
            except Exception:
                kept_previous = 0
        if kept_previous:
            meta["platforms"]["liepin"] = {**info, "total_jobs": 0, "status": "empty_or_blocked",
                                           "kept_previous_raw_jobs": kept_previous}
            print(f"liepin returned 0 cards (possible security/blocked page); kept previous raw with {kept_previous} jobs", flush=True)
        else:
            raw_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
            meta["platforms"]["liepin"] = {**info, "total_jobs": len(jobs),
                                           "named_company_jobs": sum(1 for j in jobs if not j["companyAnonymous"]),
                                           "anonymous_jobs": sum(1 for j in jobs if j["companyAnonymous"])}
    if "maimai" in wanted:
        jobs, info = collect_maimai(session, sleep_s=args.sleep)
        raw_path = out_dir / "maimai_raw.json"
        kept_previous = 0
        if not jobs and raw_path.exists():
            try:
                kept_previous = len(json.loads(raw_path.read_text(encoding="utf-8")))
            except Exception:
                kept_previous = 0
        if kept_previous:
            meta["platforms"]["maimai"] = {**info, "total_jobs": 0, "status": "empty_or_blocked",
                                           "kept_previous_raw_jobs": kept_previous}
            print(f"maimai returned 0 cards; kept previous raw with {kept_previous} jobs", flush=True)
        else:
            raw_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
            meta["platforms"]["maimai"] = {**info, "total_jobs": len(jobs),
                                           "named_company_jobs": sum(1 for j in jobs if not j["companyAnonymous"]),
                                           "anonymous_jobs": sum(1 for j in jobs if j["companyAnonymous"])}

    (out_dir / "collection_meta_cn.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
