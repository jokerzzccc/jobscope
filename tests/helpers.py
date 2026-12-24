"""测试公共工具。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from job_scope.db import Store  # noqa: E402
from job_scope.importer import import_payload  # noqa: E402
from job_scope.official.service import sync_registry_sources  # noqa: E402

SAMPLE_PATH = ROOT / "data" / "samples" / "aijob_export_sample.json"
FIXTURES = ROOT / "tests" / "fixtures"


def sample_payload():
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def make_store(tmp: str) -> Store:
    p = Path(tmp)
    p.mkdir(parents=True, exist_ok=True)
    return Store(p / "test_job_scope.db", create_dirs=False)


def import_sample(store: Store, *, demo: bool = True):
    project = store.create_project("软件开发 · 成都（测试）", "软件开发", "成都", is_demo=demo)
    summary = import_payload(store, project["id"], sample_payload(), filename="aijob_export_sample.json", is_demo=demo)
    sync_registry_sources(store, project["id"])
    return project, summary
