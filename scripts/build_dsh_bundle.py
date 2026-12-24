"""把 packages/dsh-jobscope-mcp 模板渲染成本机可安装的 DSH MCP bundle。

默认输出到 scripts/local/dsh-jobscope-mcp（已 .gitignore）；生成的 bundle 会带本机绝对路径，
请不要提交到公开仓库。用法：
    python scripts/build_dsh_bundle.py [--out DIR] [--python EXE]
然后在 DSH：Plugins → Add plugin / plugin_manager install_bundle 选择输出目录。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "packages" / "dsh-jobscope-mcp"


def build(out_dir: Path | None = None, python_exe: Path | None = None) -> Path:
    if not TEMPLATE.is_dir():
        raise SystemExit(f"找不到 bundle 模板：{TEMPLATE}")
    out_dir = (out_dir or (ROOT / "scripts" / "local" / "dsh-jobscope-mcp")).resolve()
    if not python_exe:
        candidate = ROOT / ".venv" / "Scripts" / "python.exe"
        if not candidate.exists():
            candidate = ROOT / ".venv" / "bin" / "python"
        python_exe = candidate if candidate.exists() else Path(sys.executable)
    python_exe = python_exe.resolve()
    repo_posix = ROOT.as_posix()
    py_posix = python_exe.as_posix()
    if "{{" in repo_posix or "{{" in py_posix:
        raise SystemExit("路径中不能包含 '{{'")
    shutil.copytree(TEMPLATE, out_dir, dirs_exist_ok=True)
    patch = out_dir / "cordis.patch.yml"
    text = patch.read_text(encoding="utf-8")
    text = text.replace("{{PYTHON_EXE}}", py_posix).replace("{{REPO_ROOT}}", repo_posix)
    if "{{" in text or "}}" in text:
        raise SystemExit("cordis.patch.yml 仍有未替换的占位符")
    patch.write_text(text, encoding="utf-8")
    # 基本校验：manifest/locale 能解析、入口文件存在
    manifest = json.loads((out_dir / "package.json").read_text(encoding="utf-8"))
    if "dsh" not in manifest or "bundle" not in manifest.get("dsh", {}):
        raise SystemExit("package.json 缺少 dsh.bundle")
    for loc in ("en.json", "zh.json"):
        json.loads((out_dir / "locale" / loc).read_text(encoding="utf-8"))
    for required in ("cordis.patch.yml", "icon.svg", "README.md", "locale/en.json", "locale/zh.json"):
        if not (out_dir / required).exists():
            raise SystemExit(f"渲染后的 bundle 缺少文件：{required}")
    return out_dir


def main() -> int:
    ap = argparse.ArgumentParser(description="Build local DSH MCP bundle for JobScope")
    ap.add_argument("--out", default=None, help="输出目录（默认 scripts/local/dsh-jobscope-mcp，已 gitignore）")
    ap.add_argument("--python", default=None, help="运行 MCP server 的 Python 可执行文件（默认 .venv）")
    args = ap.parse_args()
    out = build(Path(args.out) if args.out else None, Path(args.python) if args.python else None)
    print(f"DSH bundle 已生成：{out}")
    print("安装：DSH → Plugins → Add plugin 选择该目录；或 plugin_manager install_bundle(target=该目录)")
    print("提醒：该目录包含本机绝对路径，已 gitignore；不要把生成的目录提交到公开仓库。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

