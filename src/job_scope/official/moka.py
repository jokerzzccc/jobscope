"""Moka（mokahr.com）官方招聘门户适配器。

只读取企业公开、匿名可见的招聘门户：
1. 门户 HTML 中 `<input id="init-data">` 的公开初始数据；
2. 页面自身使用的公开匿名列表接口（响应为 AES-128-CBC 加密，密钥随响应下发）。

不登录、不投递、不绕过验证码；若接口变化或拒绝访问则返回错误，由服务层如实标记。
"""
from __future__ import annotations

import base64
import html as html_lib
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

from .base import AdapterResult, OfficialAdapterError, html_to_text

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
API_URL = "https://app.mokahr.com/api/outer/ats-apply/website/jobs/v2"
_CITY_MAP_PATH = Path(__file__).resolve().parent / "data" / "moka_city_codes.json"
_CITY_CODES: dict[str, str] | None = None


def _city_codes() -> dict[str, str]:
    global _CITY_CODES
    if _CITY_CODES is None:
        try:
            _CITY_CODES = json.loads(_CITY_MAP_PATH.read_text(encoding="utf-8"))
        except Exception:
            _CITY_CODES = {}
    return _CITY_CODES


def parse_init_data(html: str) -> dict[str, Any] | None:
    if not html:
        return None
    m = re.search(r'<input[^>]*id="init-data"[^>]*value="([^"]+)"', html, re.S)
    if not m:
        m = re.search(r'<input[^>]*value="([^"]+)"[^>]*id="init-data"', html, re.S)
    if not m:
        return None
    try:
        value = html_lib.unescape(m.group(1))
        data = json.loads(value)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def decrypt_envelope(envelope: dict[str, Any], aes_iv: str) -> dict[str, Any]:
    """解密 Moka 公开列表接口的 {data, necromancer} 包。"""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except Exception as e:  # pragma: no cover - 依赖缺失由服务层展示
        raise OfficialAdapterError("读取 Moka 需要依赖 cryptography，请先安装 requirements.txt") from e
    data_b64 = envelope.get("data")
    key_text = envelope.get("necromancer")
    if not data_b64 or not key_text:
        raise OfficialAdapterError("Moka 接口响应缺少加密数据或密钥")
    try:
        key = str(key_text).encode("utf-8")
        iv = str(aes_iv).encode("utf-8")
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
        dec = cipher.decryptor()
        raw = dec.update(base64.b64decode(data_b64)) + dec.finalize()
        pad = raw[-1]
        if pad < 1 or pad > 16:
            raise ValueError("bad padding")
        raw = raw[:-pad]
        obj = json.loads(raw.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("not an object")
        return obj
    except OfficialAdapterError:
        raise
    except Exception as e:
        raise OfficialAdapterError("Moka 接口响应解密失败（接口结构可能已变化）") from e


def _short_city(name: str) -> str:
    for suffix in ("特别行政区", "市"):
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)]
    return name


def _city_name(city_id: Any, raw_location: dict[str, Any] | None = None) -> str:
    if raw_location:
        cn = str(raw_location.get("cityName") or "").strip()
        if cn:
            return _short_city(cn)
    if city_id is None or str(city_id).strip() == "":
        return ""
    code = str(city_id).strip()
    cmap = _city_codes()
    if code in cmap:
        return cmap[code]
    # 兼容 4 位城市码 / 6 位区县码
    if len(code) == 4 and code + "00" in cmap:
        return cmap[code + "00"]
    if len(code) == 6 and code[:4] + "00" in cmap:
        return cmap[code[:4] + "00"]
    return ""


def _job_locations(raw_job: dict[str, Any], grouped_locations: list[dict[str, Any]] | None = None) -> str:
    grouped = {}
    for g in grouped_locations or []:
        if isinstance(g, dict) and g.get("cityId") is not None and g.get("label"):
            grouped[str(g["cityId"])] = str(g["label"])
    locs = raw_job.get("locations") or []
    names: list[str] = []
    if not locs and isinstance(raw_job.get("location"), dict):
        locs = [raw_job["location"]]
    for loc in locs:
        if not isinstance(loc, dict):
            continue
        cid = loc.get("cityId")
        name = grouped.get(str(cid)) or _city_name(cid, loc) or str(loc.get("country") or "")
        name = _short_city(name.strip())
        if name and name not in names:
            names.append(name)
    return " / ".join(names)


def _iso_time(value: Any) -> str:
    s = str(value or "").strip()
    return s


def parse_moka_jobs(raw_jobs: list[dict[str, Any]], init: dict[str, Any], portal_url: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    grouped = init.get("jobsGroupedByLocation") or []
    for raw in raw_jobs:
        if not isinstance(raw, dict):
            continue
        uid = str(raw.get("id") or raw.get("mjCode") or "").strip()
        title = str(raw.get("title") or "").strip()
        if not uid or not title or uid in seen:
            continue
        seen.add(uid)
        loc = _job_locations(raw, grouped)
        dept = raw.get("department") if isinstance(raw.get("department"), dict) else {}
        zhineng = raw.get("zhineng") if isinstance(raw.get("zhineng"), dict) else {}
        hire_mode = raw.get("hireMode")
        employment = str(raw.get("commitment") or "").strip()
        if not employment:
            employment = "全职" if hire_mode == 1 else "实习" if hire_mode == 2 else ""
        out.append({
            "job_uid": uid,
            "title": title,
            "location": loc,
            "department": str(dept.get("name") or "").strip(),
            "job_category": str(zhineng.get("name") or "").strip(),
            "experience": str(raw.get("workYears") or raw.get("experience") or "").strip(),
            "education": str(raw.get("degree") or raw.get("education") or "").strip(),
            "employment_type": employment,
            "published_at": _iso_time(raw.get("publishedAt") or raw.get("updatedAt") or raw.get("createdAt")),
            "source_url": f"{portal_url}#/job/{quote(uid, safe='')}",
            "description": html_to_text(raw.get("jobDescription") or ""),
        })
    return out


def _fetch_portal(session: requests.Session, portal_url: str, timeout: int) -> tuple[dict[str, Any], str]:
    try:
        r = session.get(portal_url, timeout=timeout)
    except requests.RequestException as e:
        raise OfficialAdapterError(f"Moka 官方门户网络错误：{type(e).__name__}") from e
    if r.status_code != 200:
        raise OfficialAdapterError(f"Moka 官方门户返回 HTTP {r.status_code}")
    init = parse_init_data(r.text)
    if not init:
        raise OfficialAdapterError("Moka 官方门户未找到 init-data（页面结构可能已变化或被拦截）")
    return init, r.text


def _fetch_all_encrypted(session: requests.Session, cfg: dict[str, Any], init: dict[str, Any],
                         *, timeout: int, max_items: int = 500) -> tuple[list[dict[str, Any]], int | None, int]:
    org_id = str(cfg.get("org_id") or init.get("org", {}).get("id") or "")
    site_id = str(cfg.get("site_id") or init.get("siteId") or "")
    portal_url = str(cfg.get("portal_url") or "")
    aes_iv = str(init.get("aesIv") or "")
    if not org_id or not site_id or not aes_iv:
        raise OfficialAdapterError("Moka 门户参数不完整（org/site/aesIv）")
    total: int | None = None
    stats = init.get("jobStats") or {}
    try:
        total = int(stats.get("total")) if stats.get("total") is not None else None
    except (TypeError, ValueError):
        total = None
    jobs: list[dict[str, Any]] = []
    seen: set[str] = set()
    limit = 50
    offset = 0
    pages = 0
    while offset < max_items and pages < 10:
        payload = {
            "orgId": org_id, "siteId": site_id, "limit": limit, "offset": offset,
            "needStat": True, "locale": "zh-CN",
        }
        try:
            r = session.post(
                API_URL, params={"orgId": org_id}, json=payload, timeout=timeout,
                headers={"Accept": "application/json,*/*", "Content-Type": "application/json",
                         "Origin": "https://app.mokahr.com", "Referer": portal_url},
            )
        except requests.RequestException as e:
            raise OfficialAdapterError(f"Moka 公开列表接口网络错误：{type(e).__name__}") from e
        if r.status_code != 200:
            raise OfficialAdapterError(f"Moka 公开列表接口返回 HTTP {r.status_code}")
        try:
            env = r.json()
        except ValueError as e:
            raise OfficialAdapterError("Moka 公开列表接口返回非 JSON") from e
        decoded = decrypt_envelope(env, aes_iv)
        if decoded.get("code") not in (0, "0", None):
            raise OfficialAdapterError(f"Moka 公开列表接口错误：{decoded.get('msg') or decoded.get('code')}")
        data = decoded.get("data") or {}
        raw_jobs = data.get("jobs") if isinstance(data, dict) else []
        if not isinstance(raw_jobs, list):
            raise OfficialAdapterError("Moka 公开列表接口缺少 jobs")
        js = data.get("jobStats") if isinstance(data, dict) else None
        if isinstance(js, dict) and js.get("total") is not None:
            try:
                total = int(js.get("total"))
            except (TypeError, ValueError):
                pass
        added = 0
        for raw in raw_jobs:
            if not isinstance(raw, dict):
                continue
            uid = str(raw.get("id") or "").strip()
            if not uid or uid in seen:
                continue
            seen.add(uid)
            jobs.append(raw)
            added += 1
        pages += 1
        offset += limit
        if added == 0 or len(raw_jobs) < limit:
            break
        if total is not None and len(jobs) >= total:
            break
        time.sleep(0.25)
    return jobs, total, pages


def fetch_moka(entry: dict[str, Any], keyword: str, city: str,
               *, session: requests.Session | None = None, timeout: int = 25) -> AdapterResult:
    cfg = entry.get("adapter_config") or {}
    portal_url = str(cfg.get("portal_url") or entry.get("careers_url") or "")
    if not portal_url:
        raise OfficialAdapterError("Moka 适配器缺少 portal_url")
    s = session or requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"})
    init, _ = _fetch_portal(s, portal_url, timeout)
    ssr_jobs = init.get("jobs") if isinstance(init.get("jobs"), list) else []
    board_total: int | None = None
    try:
        board_total = int((init.get("jobStats") or {}).get("total"))
    except (TypeError, ValueError):
        board_total = None
    used_fallback = False
    error_note = ""
    pages = 0
    raw_jobs: list[dict[str, Any]] = []
    try:
        raw_jobs, api_total, pages = _fetch_all_encrypted(s, cfg, init, timeout=timeout)
        if api_total is not None:
            board_total = api_total
    except OfficialAdapterError as e:
        error_note = str(e)
        if not ssr_jobs:
            raise
        raw_jobs = [j for j in ssr_jobs if isinstance(j, dict)]
        used_fallback = True
    jobs = parse_moka_jobs(raw_jobs, init, portal_url)
    meta = {
        "query_mode": "full_board", "board_total": board_total, "ssr_prefix_count": len(ssr_jobs),
        "ssr_fallback": used_fallback, "pages_read": pages, "org_id": cfg.get("org_id"),
        "site_id": cfg.get("site_id"), "board_label": cfg.get("board_label", "Moka 官方招聘门户"),
        "portal_url": portal_url, "fallback_reason": error_note if used_fallback else "",
    }
    note = f"{cfg.get('board_label') or 'Moka 官方招聘门户'}全部公开在招岗位（本地按关键词和城市筛选）"
    if used_fallback:
        note += f"；公开接口暂不可用，仅使用门户首屏 SSR 的 {len(ssr_jobs)} 条样本"
    return AdapterResult(
        status="readable" if jobs else "no_match",
        jobs=jobs,
        reported_total=board_total if board_total is not None else len(jobs),
        query_note=note,
        meta=meta,
    )

