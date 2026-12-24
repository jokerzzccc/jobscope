"""打印可直接粘贴到 Codex / Claude Code / Cursor 等客户端的 JobScope MCP 配置。

用法：
    python scripts/mcp_client_config.py --format codex     # Codex CLI/IDE config.toml 片段
    python scripts/mcp_client_config.py --format json      # mcpServers JSON（Claude Code / Cursor 等）

只输出文本，不修改任何客户端配置。路径是本机路径，请按你的客户端要求写入对应配置文件。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _python() -> Path:
    for c in (ROOT / ".venv" / "Scripts" / "python.exe", ROOT / ".venv" / "bin" / "python"):
        if c.exists():
            return c.resolve()
    return Path(sys.executable).resolve()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--format", choices=["codex", "json"], default="codex")
    args = ap.parse_args()
    py = _python().as_posix()
    repo = ROOT.as_posix()
    env = {"PYTHONPATH": f"{repo}/src", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    if args.format == "json":
        print(json.dumps({"mcpServers": {"jobscope": {
            "command": py, "args": ["-m", "job_scope.mcp_server"], "env": env,
        }}}, ensure_ascii=False, indent=2))
        return 0
    print("# Codex CLI / IDE: 粘贴/合并到 ~/.codex/config.toml（或项目配置）")
    print("[mcp_servers.jobscope]")
    print(f'command = "{py}"')
    print('args = ["-m", "job_scope.mcp_server"]')
    print("startup_timeout_sec = 30")
    print("")
    print("[mcp_servers.jobscope.env]")
    for k, v in env.items():
        print(f'{k} = "{v}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

