"""项目路径与运行配置。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "岗位调研台"
APP_EN_NAME = "JobScope"
__version__ = "0.1.0"

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Paths:
    data_dir: Path
    output_dir: Path
    db_path: Path
    reports_dir: Path
    tables_dir: Path


def get_paths() -> Paths:
    data_dir = Path(os.environ.get("JOB_SCOPE_DATA_DIR", str(PROJECT_ROOT / "data"))).expanduser()
    output_dir = Path(os.environ.get("JOB_SCOPE_OUTPUT_DIR", str(PROJECT_ROOT / "output"))).expanduser()
    return Paths(
        data_dir=data_dir,
        output_dir=output_dir,
        db_path=data_dir / "job_scope.db",
        reports_dir=output_dir / "reports",
        tables_dir=output_dir / "data",
    )


def ensure_dirs(paths: Paths | None = None) -> Paths:
    p = paths or get_paths()
    for d in (p.data_dir, p.output_dir, p.reports_dir, p.tables_dir):
        d.mkdir(parents=True, exist_ok=True)
    return p

