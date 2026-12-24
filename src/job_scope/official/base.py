"""官网适配器的公共返回结构与工具。"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any


class OfficialAdapterError(RuntimeError):
    """适配器读取失败（网络、接口结构变化、拒绝访问等）。"""


@dataclass
class AdapterResult:
    status: str  # readable | no_match
    jobs: list[dict[str, Any]] = field(default_factory=list)
    reported_total: int | None = None
    query_note: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


def html_to_text(value: Any) -> str:
    s = str(value or "")
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|h[1-6]|tr|td|th|section|ul|ol)>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ").replace("\u3000", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in s.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def clean_url(url: Any) -> str:
    u = str(url or "").strip()
    if u.startswith("http://careers.tencent.com"):
        u = "https://" + u[len("http://"):]
    if u.startswith("http://www.tencent.com"):
        u = "https://" + u[len("http://"):]
    return u

