"""SQLite 存储：项目、批次、岗位、官网来源与官网岗位。"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

from .config import ensure_dirs, get_paths
from .normalize import now_iso, safe_json_list

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  keyword TEXT NOT NULL,
  city TEXT NOT NULL,
  is_demo INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS app_settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS import_batches (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  filename TEXT,
  imported_at TEXT NOT NULL,
  total INTEGER NOT NULL DEFAULT 0,
  added INTEGER NOT NULL DEFAULT 0,
  updated INTEGER NOT NULL DEFAULT 0,
  skipped INTEGER NOT NULL DEFAULT 0,
  is_demo INTEGER NOT NULL DEFAULT 0,
  notes_json TEXT
);
CREATE TABLE IF NOT EXISTS jobs (
  project_id TEXT NOT NULL,
  id TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'boss',
  external_id TEXT,
  title TEXT NOT NULL,
  company TEXT NOT NULL,
  company_norm TEXT NOT NULL,
  salary_raw TEXT,
  salary_min_k REAL,
  salary_max_k REAL,
  salary_mid_k REAL,
  salary_months INTEGER,
  salary_annual_k REAL,
  salary_status TEXT,
  location TEXT,
  city TEXT,
  district TEXT,
  experience TEXT,
  degree TEXT,
  company_scale TEXT,
  company_stage TEXT,
  industry TEXT,
  skills_json TEXT,
  welfare_json TEXT,
  description TEXT,
  source_url TEXT,
  source_first_seen TEXT,
  source_last_seen TEXT,
  source_is_new INTEGER NOT NULL DEFAULT 0,
  hit_type TEXT,
  role TEXT,
  imported_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  batch_id TEXT,
  is_demo INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (project_id, id),
  FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_jobs_project_company ON jobs(project_id, company_norm);
CREATE INDEX IF NOT EXISTS idx_jobs_project_role ON jobs(project_id, role);
CREATE INDEX IF NOT EXISTS idx_jobs_project_hit ON jobs(project_id, hit_type);
CREATE INDEX IF NOT EXISTS idx_jobs_project_imported ON jobs(project_id, imported_at DESC);
CREATE TABLE IF NOT EXISTS official_sources (
  project_id TEXT NOT NULL,
  company_norm TEXT NOT NULL,
  company_name TEXT NOT NULL,
  registry_key TEXT,
  official_site TEXT,
  careers_url TEXT,
  adapter TEXT,
  verification TEXT,
  status TEXT NOT NULL DEFAULT 'unregistered',
  status_detail TEXT,
  query_note TEXT,
  reported_total INTEGER,
  city_count INTEGER,
  matched_count INTEGER,
  fetched_count INTEGER,
  last_checked_at TEXT,
  error TEXT,
  meta_json TEXT,
  PRIMARY KEY (project_id, company_norm),
  FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS official_jobs (
  project_id TEXT NOT NULL,
  company_norm TEXT NOT NULL,
  job_uid TEXT NOT NULL,
  title TEXT,
  location TEXT,
  department TEXT,
  job_category TEXT,
  experience TEXT,
  education TEXT,
  employment_type TEXT,
  published_at TEXT,
  source_url TEXT,
  description TEXT,
  matched INTEGER NOT NULL DEFAULT 0,
  match_reason TEXT,
  fetched_at TEXT NOT NULL,
  PRIMARY KEY (project_id, company_norm, job_uid),
  FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
"""


def _decode_json(raw: Any, default: Any) -> Any:
    if raw in (None, ""):
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def row_to_job(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    d["skills"] = safe_json_list(d.pop("skills_json", "[]"))
    d["welfare"] = safe_json_list(d.pop("welfare_json", "[]"))
    d["source_is_new"] = bool(d.get("source_is_new"))
    d["is_demo"] = bool(d.get("is_demo"))
    return d


def row_to_official_source(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    d["meta"] = _decode_json(d.pop("meta_json", None), {})
    return d


class Store:
    def __init__(self, db_path: str | Path | None = None, *, create_dirs: bool = True):
        paths = ensure_dirs() if create_dirs else get_paths()
        self.path = Path(db_path) if db_path else paths.db_path
        if create_dirs:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def _setting(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def _set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    # ---------------- projects ----------------

    def list_projects(self) -> list[dict[str, Any]]:
        active = self._setting("active_project_id")
        rows = self.conn.execute(
            """
            SELECT p.*,
              (SELECT COUNT(*) FROM jobs j WHERE j.project_id=p.id) AS job_count,
              (SELECT COUNT(DISTINCT company_norm) FROM jobs j
                 WHERE j.project_id=p.id AND j.company_norm NOT LIKE '匿名/猎头岗位%') AS company_count,
              (SELECT MAX(imported_at) FROM import_batches b WHERE b.project_id=p.id) AS last_import_at,
              (SELECT COUNT(*) FROM jobs j WHERE j.project_id=p.id AND j.is_demo=1) AS demo_job_count
            FROM projects p
            ORDER BY p.updated_at DESC, p.created_at DESC
            """
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_demo"] = bool(d.get("is_demo")) or bool(d.get("demo_job_count"))
            d["active"] = d["id"] == active
            out.append(d)
        return out

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        for p in self.list_projects():
            if p["id"] == project_id:
                return p
        return None

    def get_active_project(self) -> dict[str, Any] | None:
        active_id = self._setting("active_project_id")
        if active_id:
            p = self.get_project(active_id)
            if p:
                return p
        projects = self.list_projects()
        return projects[0] if projects else None

    def create_project(self, name: str, keyword: str, city: str, *, is_demo: bool = False,
                       make_active: bool = True) -> dict[str, Any]:
        name = (name or "").strip() or f"{keyword} · {city}"
        now = now_iso()
        pid = "p-" + uuid.uuid4().hex[:10]
        self.conn.execute(
            "INSERT INTO projects(id,name,keyword,city,is_demo,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (pid, name, keyword.strip(), city.strip(), 1 if is_demo else 0, now, now),
        )
        if make_active or not self._setting("active_project_id"):
            self._set_setting("active_project_id", pid)
        self.conn.commit()
        return self.get_project(pid) or {"id": pid, "name": name, "keyword": keyword, "city": city}

    def set_active_project(self, project_id: str) -> None:
        if not self.get_project(project_id):
            raise KeyError("项目不存在")
        self._set_setting("active_project_id", project_id)
        self.conn.commit()

    def touch_project(self, project_id: str, *, is_demo: bool | None = None) -> None:
        if is_demo is None:
            self.conn.execute("UPDATE projects SET updated_at=? WHERE id=?", (now_iso(), project_id))
        else:
            self.conn.execute(
                "UPDATE projects SET updated_at=?, is_demo=CASE WHEN ?=1 THEN 1 ELSE is_demo END WHERE id=?",
                (now_iso(), 1 if is_demo else 0, project_id),
            )
        self.conn.commit()

    # ---------------- imports & jobs ----------------

    def save_import(self, project_id: str, filename: str, records: list[dict[str, Any]],
                    *, is_demo: bool = False, notes: dict[str, Any] | None = None,
                    skipped: int = 0) -> dict[str, Any]:
        now = now_iso()
        batch_id = "b-" + uuid.uuid4().hex[:10]
        existing = {
            r["id"] for r in self.conn.execute("SELECT id FROM jobs WHERE project_id=?", (project_id,)).fetchall()
        }
        added = updated = 0
        cols = [
            "project_id", "id", "source", "external_id", "title", "company", "company_norm",
            "salary_raw", "salary_min_k", "salary_max_k", "salary_mid_k", "salary_months",
            "salary_annual_k", "salary_status", "location", "city", "district", "experience",
            "degree", "company_scale", "company_stage", "industry", "skills_json", "welfare_json",
            "description", "source_url", "source_first_seen", "source_last_seen", "source_is_new",
            "hit_type", "role", "imported_at", "updated_at", "batch_id", "is_demo",
        ]
        placeholders = ",".join("?" for _ in cols)
        update_cols = [c for c in cols if c not in ("project_id", "id")]
        sql = (
            f"INSERT INTO jobs({','.join(cols)}) VALUES({placeholders}) "
            f"ON CONFLICT(project_id,id) DO UPDATE SET "
            + ",".join(f"{c}=excluded.{c}" for c in update_cols)
        )
        with self.conn:
            for rec in records:
                row = [
                    project_id, rec["id"], rec.get("source", "boss"), rec.get("external_id", ""),
                    rec["title"], rec["company"], rec["company_norm"], rec.get("salary_raw", ""),
                    rec.get("salary_min_k"), rec.get("salary_max_k"), rec.get("salary_mid_k"),
                    rec.get("salary_months"), rec.get("salary_annual_k"), rec.get("salary_status", ""),
                    rec.get("location", ""), rec.get("city", ""), rec.get("district", ""),
                    rec.get("experience", ""), rec.get("degree", ""), rec.get("company_scale", ""),
                    rec.get("company_stage", ""), rec.get("industry", ""),
                    json.dumps(rec.get("skills", []), ensure_ascii=False),
                    json.dumps(rec.get("welfare", []), ensure_ascii=False),
                    rec.get("description", ""), rec.get("source_url", ""),
                    rec.get("source_first_seen", ""), rec.get("source_last_seen", ""),
                    1 if rec.get("source_is_new") else 0, rec.get("hit_type", ""), rec.get("role", ""),
                    now, now, batch_id, 1 if is_demo else 0,
                ]
                self.conn.execute(sql, row)
                if rec["id"] in existing:
                    updated += 1
                else:
                    added += 1
                    existing.add(rec["id"])
            self.conn.execute(
                "INSERT INTO import_batches(id,project_id,filename,imported_at,total,added,updated,skipped,is_demo,notes_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (batch_id, project_id, filename, now, len(records) + skipped, added, updated, skipped,
                 1 if is_demo else 0, json.dumps(notes or {}, ensure_ascii=False)),
            )
            self.conn.execute(
                "UPDATE projects SET updated_at=?, is_demo=CASE WHEN ?=1 THEN 1 ELSE is_demo END WHERE id=?",
                (now, 1 if is_demo else 0, project_id),
            )
        return {
            "batch_id": batch_id, "project_id": project_id, "filename": filename, "imported_at": now,
            "total": len(records) + skipped, "accepted": len(records), "added": added,
            "updated": updated, "skipped": skipped,
        }

    def list_batches(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM import_batches WHERE project_id=? ORDER BY imported_at DESC", (project_id,)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["notes"] = _decode_json(d.pop("notes_json", None), {})
            d["is_demo"] = bool(d.get("is_demo"))
            out.append(d)
        return out

    def iter_jobs(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM jobs WHERE project_id=? ORDER BY source_last_seen DESC, company, title",
            (project_id,),
        ).fetchall()
        return [row_to_job(r) for r in rows]

    def get_job(self, project_id: str, job_id: str) -> dict[str, Any] | None:
        r = self.conn.execute("SELECT * FROM jobs WHERE project_id=? AND id=?", (project_id, job_id)).fetchone()
        return row_to_job(r) if r else None

    @staticmethod
    def _where_jobs(project_id: str, filters: dict[str, Any] | None) -> tuple[str, list[Any]]:
        f = filters or {}
        where = ["project_id=?"]
        params: list[Any] = [project_id]
        q = (f.get("q") or "").strip()
        if q:
            like = f"%{q}%"
            where.append("(title LIKE ? OR company LIKE ? OR description LIKE ? OR skills_json LIKE ? OR industry LIKE ?)")
            params.extend([like, like, like, like, like])
        if f.get("company"):
            where.append("company_norm=?")
            params.append(f["company"])
        if f.get("role"):
            where.append("role=?")
            params.append(f["role"])
        if f.get("hit"):
            where.append("hit_type=?")
            params.append(f["hit"])
        if f.get("experience"):
            where.append("experience=?")
            params.append(f["experience"])
        if f.get("degree"):
            where.append("degree=?")
            params.append(f["degree"])
        band = f.get("salary_band")
        if band:
            if band == "未知":
                where.append("salary_mid_k IS NULL")
            elif band == "15K以下":
                where.append("salary_mid_k IS NOT NULL AND salary_mid_k < 15")
            elif band == "15–25K":
                where.append("salary_mid_k >= 15 AND salary_mid_k < 25")
            elif band == "25–35K":
                where.append("salary_mid_k >= 25 AND salary_mid_k < 35")
            elif band == "35–50K":
                where.append("salary_mid_k >= 35 AND salary_mid_k < 50")
            elif band == "50K以上":
                where.append("salary_mid_k >= 50")
        return " AND ".join(where), params

    def list_jobs(self, project_id: str, filters: dict[str, Any] | None = None,
                  *, limit: int = 50, offset: int = 0, sort: str = "recent") -> dict[str, Any]:
        where, params = self._where_jobs(project_id, filters)
        total = self.conn.execute(f"SELECT COUNT(*) AS n FROM jobs WHERE {where}", params).fetchone()["n"]
        order = {
            "recent": "source_last_seen DESC, imported_at DESC, company ASC, title ASC",
            "salary_desc": "(salary_mid_k IS NULL) ASC, salary_mid_k DESC, source_last_seen DESC, title ASC",
            "company": "company ASC, title ASC",
        }.get(sort, "source_last_seen DESC, imported_at DESC, company ASC, title ASC")
        limit = max(1, min(int(limit or 50), 200))
        offset = max(0, int(offset or 0))
        rows = self.conn.execute(
            f"SELECT * FROM jobs WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return {
            "items": [row_to_job(r) for r in rows], "total": total, "limit": limit,
            "offset": offset, "sort": sort, "filters": filters or {},
        }

    def company_names(self, project_id: str) -> dict[str, str]:
        rows = self.conn.execute(
            "SELECT company_norm, company, COUNT(*) AS n FROM jobs WHERE project_id=? GROUP BY company_norm, company ORDER BY n DESC",
            (project_id,),
        ).fetchall()
        out: dict[str, str] = {}
        for r in rows:
            out.setdefault(r["company_norm"], r["company"])
        return out

    # ---------------- official sources / jobs ----------------

    def get_official_source(self, project_id: str, company_norm: str) -> dict[str, Any] | None:
        r = self.conn.execute(
            "SELECT * FROM official_sources WHERE project_id=? AND company_norm=?",
            (project_id, company_norm),
        ).fetchone()
        return row_to_official_source(r) if r else None

    def list_official_sources(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM official_sources WHERE project_id=? ORDER BY matched_count DESC, company_name ASC",
            (project_id,),
        ).fetchall()
        return [row_to_official_source(r) for r in rows]

    def ensure_official_source(self, project_id: str, company_norm: str, company_name: str,
                               registry_entry: dict[str, Any] | None = None) -> dict[str, Any]:
        existing = self.get_official_source(project_id, company_norm)
        if existing:
            # 保留已读取的状态和数量；仅刷新显示名
            if existing["company_name"] != company_name:
                self.conn.execute(
                    "UPDATE official_sources SET company_name=? WHERE project_id=? AND company_norm=?",
                    (company_name, project_id, company_norm),
                )
                self.conn.commit()
            return self.get_official_source(project_id, company_norm) or existing
        if registry_entry:
            adapter = registry_entry.get("adapter")
            status = "pending" if adapter else "entry_found"
            detail = (
                "已登记公开适配器，尚未读取" if adapter
                else "已确认官方招聘入口，自动读取待适配"
            )
            self.conn.execute(
                """INSERT INTO official_sources(project_id,company_norm,company_name,registry_key,official_site,careers_url,adapter,verification,status,status_detail,query_note)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    project_id, company_norm, company_name, registry_entry.get("key"),
                    registry_entry.get("official_site", ""), registry_entry.get("careers_url", ""),
                    adapter or "", registry_entry.get("verification", ""), status, detail,
                    registry_entry.get("query_note", ""),
                ),
            )
        else:
            self.conn.execute(
                """INSERT INTO official_sources(project_id,company_norm,company_name,status,status_detail)
                   VALUES(?,?,?,?,?)""",
                (project_id, company_norm, company_name, "unregistered", "未登记官方招聘入口，可人工访问公司官网核对"),
            )
        self.conn.commit()
        return self.get_official_source(project_id, company_norm) or {}

    def update_official_source(self, project_id: str, company_norm: str, fields: dict[str, Any]) -> None:
        allowed = {
            "status", "status_detail", "query_note", "reported_total", "city_count", "matched_count",
            "fetched_count", "last_checked_at", "error", "meta_json", "adapter", "careers_url",
            "official_site", "registry_key", "verification",
        }
        items = [(k, v) for k, v in fields.items() if k in allowed]
        if not items:
            return
        sets = ",".join(f"{k}=?" for k, _ in items)
        self.conn.execute(
            f"UPDATE official_sources SET {sets} WHERE project_id=? AND company_norm=?",
            [v for _, v in items] + [project_id, company_norm],
        )
        self.conn.commit()

    def replace_official_jobs(self, project_id: str, company_norm: str, jobs: list[dict[str, Any]],
                              *, fetched_at: str | None = None) -> None:
        ts = fetched_at or now_iso()
        with self.conn:
            self.conn.execute(
                "DELETE FROM official_jobs WHERE project_id=? AND company_norm=?",
                (project_id, company_norm),
            )
            for job in jobs:
                self.conn.execute(
                    """INSERT OR REPLACE INTO official_jobs(project_id,company_norm,job_uid,title,location,department,job_category,experience,education,employment_type,published_at,source_url,description,matched,match_reason,fetched_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        project_id, company_norm, str(job.get("job_uid", "")), job.get("title", ""),
                        job.get("location", ""), job.get("department", ""), job.get("job_category", ""),
                        job.get("experience", ""), job.get("education", ""), job.get("employment_type", ""),
                        job.get("published_at", ""), job.get("source_url", ""), job.get("description", ""),
                        1 if job.get("matched") else 0, job.get("match_reason", ""), ts,
                    ),
                )

    def list_official_jobs(self, project_id: str, company_norm: str | None = None,
                           *, matched_only: bool = True) -> list[dict[str, Any]]:
        where = ["project_id=?"]
        params: list[Any] = [project_id]
        if company_norm:
            where.append("company_norm=?")
            params.append(company_norm)
        if matched_only:
            where.append("matched=1")
        rows = self.conn.execute(
            f"SELECT * FROM official_jobs WHERE {' AND '.join(where)} ORDER BY company_norm ASC, matched DESC, title ASC",
            params,
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["matched"] = bool(d.get("matched"))
            out.append(d)
        return out

    def stats(self) -> dict[str, Any]:
        return {
            "projects": self.conn.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"],
            "jobs": self.conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()["n"],
            "companies": self.conn.execute("SELECT COUNT(DISTINCT project_id || '|' || company_norm) AS n FROM jobs").fetchone()["n"],
        }
