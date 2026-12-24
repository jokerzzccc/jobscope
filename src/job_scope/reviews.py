"""公开员工/面试网评摘要的加载与匹配。

数据来自 data/company_reviews.json，由人工检索公开网页后整理；均为主观、自选择样本，
不是独立调查，也不等同于客观公司事实。导出时须保留 original_url 与口径说明。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .normalize import normalize_company

ROOT = Path(__file__).resolve().parents[2]
REVIEWS_PATH = ROOT / "data" / "company_reviews.json"


@lru_cache(maxsize=1)
def load_reviews_data() -> dict[str, Any]:
    if not REVIEWS_PATH.exists():
        return {"updated_at": "", "caveat": "", "companies": []}
    return json.loads(REVIEWS_PATH.read_text(encoding="utf-8"))


def review_for(company: str, data: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """按别名做最长匹配；匹配不到返回 None。"""
    data = data or load_reviews_data()
    norm = normalize_company(company or "")
    if not norm:
        return None
    best: tuple[int, dict[str, Any]] | None = None
    for entry in data.get("companies", []):
        for alias in entry.get("aliases", []):
            needle = normalize_company(alias)
            if needle and needle in norm and (best is None or len(needle) > best[0]):
                best = (len(needle), entry)
    return best[1] if best else None


def review_links(entry: dict[str, Any] | None) -> list[dict[str, str]]:
    if not entry:
        return []
    return [{"platform": s.get("platform", ""), "url": s.get("url", ""), "title": s.get("title", "")}
            for s in entry.get("sources", []) if s.get("url")]
