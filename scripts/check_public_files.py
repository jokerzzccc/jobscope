"""开源公开候选文件检查：防止私有数据、凭据与个人路径进入公开 commit。

检查对象 = git 已跟踪文件 + 未被 .gitignore 忽略的新文件（即下一次 `git add .` 会包含的文件）。
用法（仓库根目录）：python scripts/check_public_files.py
退出码 0 = 通过；1 = 有发现（需处理后再提交）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PREFIXES = (
    "data/browser-profiles/", "data/imports/", "output/", "tech/", "logs/",
    "docs/private/", "docs/execution/local/", "docs/product/history/",
    "docs/engineering/history/", "docs/archive/",
    ".venv/", "node_modules/", ".tmp-", "scripts/local/",
)
FORBIDDEN_FILES = {
    "data/job_scope.db", "data/company_reviews.json",
}
FORBIDDEN_SUFFIXES = (
    ".db", ".sqlite", ".sqlite3", ".cookies", ".token", ".key", ".pem",
    ".xlsx", ".xls", ".env",
)
FORBIDDEN_NAMES = {".DS_Store", "Thumbs.db"}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|github_pat_[A-Za-z0-9_]{20,}")),
    ("openai-style-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("personal-windows-path", re.compile(
        r"[A-Za-z]:\\(?:dev-joker|Users)\b|" + r"D:/" + r"dev-joker|" + r"C:/" + r"Users/", re.IGNORECASE)),
    ("personal-mac-path", re.compile(r"/Users/[A-Za-z0-9._-]+/")),
    ("legacy-private-tool-path", re.compile(r"ClaudeCode[/\\]node_modules")),
    ("password-assignment", re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key)\s*[:=]\s*['\"]?[A-Za-z0-9_./+-]{8,}")),
)

REQUIRED_PUBLIC = (
    "README.md", "LICENSE", "SECURITY.md", "PRIVACY.md", "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md", "THIRD_PARTY.md", ".gitignore",
    "docs/README.md", "docs/open-source/README.md",
    "skills/jobscope/SKILL.md", "packages/dsh-jobscope-mcp/package.json",
    "data/samples/aijob_export_sample.json",
)


def git_candidates() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            check=True, capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit("需要先在本仓库根目录 git init（检查依赖 git 的公开候选文件列表）。") from exc
    return sorted({p for p in out.decode("utf-8", "replace").split("\0") if p})


def path_is_forbidden(rel: str) -> str | None:
    if rel in FORBIDDEN_FILES or rel in FORBIDDEN_NAMES:
        return "禁止公开的本地文件"
    if any(rel.startswith(p) for p in FORBIDDEN_PREFIXES):
        return "禁止公开的私有/本机/第三方目录"
    if rel.endswith(FORBIDDEN_SUFFIXES):
        return "禁止公开的文件类型（数据库/表格/环境/凭据）"
    if rel.endswith(".env") or Path(rel).name.startswith(".env.") and Path(rel).name != ".env.example":
        return "环境文件"
    return None


def scan_text(rel: str, text: str) -> list[tuple[str, int]]:
    findings = []
    for label, pattern in SECRET_PATTERNS:
        for m in pattern.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            findings.append((label, line))
    return findings


def main() -> int:
    findings: list[str] = []
    candidates = git_candidates()
    for rel in REQUIRED_PUBLIC:
        if not (ROOT / rel).exists():
            findings.append(f"缺少必需公开文件：{rel}")
    candidate_set = set(candidates)
    if "data/samples/aijob_export_sample.json" not in candidate_set:
        findings.append("合成示例 data/samples/aijob_export_sample.json 没有被纳入公开候选（检查 .gitignore 白名单）")
    scanned = 0
    for rel in candidates:
        why = path_is_forbidden(rel)
        if why:
            findings.append(f"禁止文件：{rel}（{why}）")
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if len(raw) > 2_000_000:
            findings.append(f"公开候选文件过大（>2MB）：{rel}；请确认不是私有数据/大二进制")
            continue
        if b"\x00" in raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        for label, line in scan_text(rel, text):
            findings.append(f"疑似敏感内容：{rel}:{line}（{label}）")
    sample_path = ROOT / "data" / "samples" / "aijob_export_sample.json"
    if sample_path.exists():
        try:
            sample = json.loads(sample_path.read_text(encoding="utf-8"))
            if not isinstance(sample, list) or not sample:
                findings.append("合成示例不是非空 JSON 数组")
            else:
                for i, item in enumerate(sample):
                    if not isinstance(item, dict):
                        findings.append(f"合成示例第 {i} 条不是对象")
                        continue
                    if not str(item.get("id") or "").startswith("mock-"):
                        findings.append(f"合成示例第 {i} 条 id 不是 mock-*（请确认不含真实数据）")
                    url = str(item.get("sourceUrl") or "")
                    if "example.invalid" not in url:
                        findings.append(f"合成示例第 {i} 条 sourceUrl 不是 example.invalid（请确认）")
        except Exception as exc:  # noqa: BLE001
            findings.append(f"合成示例无法解析：{type(exc).__name__}")
    if findings:
        print(f"FAIL：发现 {len(findings)} 项需要在 push 前处理：")
        for item in findings[:80]:
            print("  - " + item)
        if len(findings) > 80:
            print(f"  ... 还有 {len(findings) - 80} 项")
        print("\n提示：绝不使用 git add -f 绕过；检查 .gitignore 与暂存区。")
        return 1
    print(f"OK：公开候选 {len(candidates)} 个文件、{scanned} 个文本文件；未发现私有路径/凭据/禁止文件/非合成样例。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
