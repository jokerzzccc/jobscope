"""给 Java / AI 目标样本中的猎聘、脉脉岗位补 JD（列表级 → 详情级）。

读取两个 payload 的 source+externalId 作为目标集合，只抓这些岗位的详情页；
解析页内 JSON-LD JobPosting.description / skills。脉脉/猎聘详情页的
hiringOrganization 对匿名岗位仍是“某公司”，所以绝不改 company 字段。
"""
from __future__ import annotations

import json
import sys
import time
import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
PLAT = ROOT / "data" / "imports" / "platforms"
sys.path.insert(0, str(ROOT / "src"))
from job_scope.normalize import now_iso  # noqa: E402

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def target_keys() -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for name in ("java_payload.json", "ai_payload.json"):
        for j in json.loads((PLAT / name).read_text(encoding="utf-8")):
            if j.get("source") in ("liepin", "maimai"):
                keys.add((j["source"], str(j.get("externalId") or "")))
    return keys


def parse_jobposting(html: str) -> dict[str, Any] | None:
    s = BeautifulSoup(html, "html.parser")
    for sc in s.find_all("script", {"type": "application/ld+json"}):
        raw = sc.string or sc.get_text()
        try:
            data = json.loads(raw)
        except Exception:
            continue
        candidates = data if isinstance(data, list) else data.get("@graph", []) if isinstance(data, dict) else []
        if isinstance(data, dict):
            candidates = [data] + (data.get("@graph") or [])
        for jd in candidates:
            if isinstance(jd, dict) and jd.get("@type") == "JobPosting":
                return jd
    return None


def clean_html_description(raw: Any) -> str:
    if not raw:
        return ""
    s = BeautifulSoup(str(raw), "html.parser")
    text = s.get_text("\n", strip=True)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="liepin,maimai", help="comma separated: liepin,maimai")
    args = ap.parse_args()
    wanted = {x.strip().lower() for x in args.sources.split(",") if x.strip()}
    keys = target_keys()
    session = requests.Session()
    session.headers.update(UA)
    meta: dict[str, Any] = {"fetched_at": now_iso(), "sources": {}}
    for source in ("liepin", "maimai"):
        if source not in wanted:
            continue
        raw_path = PLAT / f"{source}_raw.json"
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        targets = [j for j in raw if (source, str(j.get("externalId") or "")) in keys]
        ok = empty = mismatch = failed = skipped = 0
        for idx, j in enumerate(targets):
            if len(str(j.get("description") or "").strip()) >= 80:
                skipped += 1
                continue
            url = j.get("sourceUrl")
            if not url:
                empty += 1
                continue
            jd = None
            for attempt in range(2):
                try:
                    r = session.get(url, timeout=25)
                    if r.status_code == 200:
                        jd = parse_jobposting(r.text)
                    break
                except Exception:
                    time.sleep(1.5)
            if not jd:
                failed += 1
                if idx % 20 == 0:
                    print(f"{source} {idx + 1}/{len(targets)} failed {j.get('title', '')[:30]}", flush=True)
                time.sleep(0.7)
                continue
            desc = clean_html_description(jd.get("description"))
            if len(desc) < 40:
                empty += 1
                time.sleep(0.7)
                continue
            j["description"] = desc
            j["detailLevel"] = "detail"
            j["detailsFetchedAt"] = now_iso()
            org = (jd.get("hiringOrganization") or {}).get("name") if isinstance(jd.get("hiringOrganization"), dict) else None
            if org and j.get("company") and not j.get("companyAnonymous") and org not in str(j["company"]) and str(j["company"]) not in org:
                mismatch += 1
            skills = jd.get("skills")
            if isinstance(skills, list) and skills and not j.get("skills"):
                j["skills"] = [str(x).strip() for x in skills if str(x).strip()][:20]
            ok += 1
            if (idx + 1) % 20 == 0:
                print(f"{source} {idx + 1}/{len(targets)} ok={ok} failed={failed}", flush=True)
            time.sleep(0.7)
        raw_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        meta["sources"][source] = {"targets": len(targets), "ok": ok, "skipped": skipped, "empty": empty,
                                   "failed": failed, "company_mismatch": mismatch}
    (PLAT / "details_meta_cn.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
