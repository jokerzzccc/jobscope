# JobScope · AI job research tools for MCP clients

**JobScope is a local MCP Server (stdio) plus a portable Agent Skill** for AI clients such as Codex (CLI/IDE), DeepSeek Harness (DSH), Claude Code and Cursor. It is designed to be called from inside an AI client — not as a standalone dashboard-first app.

Describe what you want in natural language, in Chinese, English or mixed:

> Find AI full-stack roles in Chengdu paying 20K+, prefer foreign companies or official career sites

JobScope identifies the city, salary floor and preferences; segments keywords; proposes **Chinese queries for BOSS / Liepin / Maimai** and **English queries for LinkedIn**; imports job JSON you provide; then builds job/company profiles and exports reports. When you want to see it visually, the AI can call `start_web_dashboard` to launch or reuse a local dashboard.

> **v1 scope**: planning + import/analysis + optional local dashboard. **No live scraping, no job-board network calls, no browser-login access, no auto-apply.**

## Shape

- **MCP Server**: `python -m job_scope.mcp_server` exposes 9 tools:
  - `plan_job_search`, `expand_job_keywords`
  - `list_projects`, `import_jobs`
  - `get_project_overview`, `list_jobs`, `list_companies`, `export_research_report`
  - `start_web_dashboard` (spawns/reuses a local dashboard, default `http://127.0.0.1:8788`)
- **Agent Skill**: `skills/jobscope/SKILL.md` — when/how to chain the tools and how to stay honest about sample vs live data.
- **DSH bundle template**: `packages/dsh-jobscope-mcp/` — rendered as a local MCP bundle by `scripts/build_dsh_bundle.py`.
- **Optional local dashboard**: a visualization/backend helper, no longer the primary product entry.

## Install from source

Requires Python 3.11+.

```powershell
git clone https://github.com/jokerzzccc/jobscope.git
cd jobscope
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1   # 80 tests
```

### DSH

```powershell
.\.venv\Scripts\python.exe scripts\build_dsh_bundle.py
# DSH → Plugins → Add plugin → choose scripts\local\dsh-jobscope-mcp
# or plugin_manager install_bundle(target="<repo>\scripts\local\dsh-jobscope-mcp")
```

The generated bundle is gitignored because it embeds machine-specific absolute paths. After installation, tools appear as `mcp__jobscope__<tool>`.

### Codex CLI / IDE

Codex CLI and the IDE extension share MCP configuration (`~/.codex/config.toml`, or project `.codex/config.toml`).

```powershell
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format codex
# merge output into Codex config.toml, then install the skill:
New-Item -ItemType Directory -Force "$HOME\.codex\skills\jobscope" | Out-Null
Copy-Item -Recurse -Force skills\jobscope\* "$HOME\.codex\skills\jobscope\"
```

See [OpenAI Codex MCP](https://developers.openai.com/codex/mcp) and [Codex Skills](https://developers.openai.com/codex/skills) for current client details. The template lives in `integrations/codex.toml.example`.

### Claude Code / Cursor / other MCP clients

```powershell
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format json
```

Add the `mcpServers.jobscope` entry to the client's MCP config; reuse the same `skills/jobscope/SKILL.md` where the client supports skills. MCP tool descriptions contain the workflow even without skill support.

## Example conversations

**Planning only**

- User: *"AI full-stack roles in Chengdu, 20K+, prefer foreign companies or official career sites — what should I search on each platform?"*
- Assistant calls `plan_job_search` → tokens (AI / full-stack·application), matched direction, Chinese and English platform queries, include/exclude signals, and next steps. No live job data is claimed.

**Analyze your own JSON**

- User: *"Here is my exported jobs JSON (path ...). Build an AI · Chengdu project and analyze salary, roles and companies."*
- Assistant: `list_projects` → `import_jobs(file_path=..., keyword="AI", city="成都")` → `get_project_overview` → `list_jobs` / `list_companies` → `export_research_report`.

**Show the dashboard**

- User: *"Open the dashboard."*
- Assistant calls `start_web_dashboard`; returns `url`, `pid`, active project (or says it reused a running dashboard). Only listens on `127.0.0.1`; data stays local.

The repository includes 28 synthetic demo jobs at `data/samples/aijob_export_sample.json` (`mock-*` IDs, `example.invalid` URLs). Use `is_demo: true` when importing them; they are not real market data.

## Supported keyword directions

Offline bilingual lexicon (Chinese, English and mixed input): Java, backend/server, full-stack, AI full-stack/application, AI Agent/LLM applications, algorithms/ML/CV, data, frontend, QA/testing, DevOps/SRE, embedded/firmware, product manager, general software development. Unknown keywords fall back to the original keyword only.

## v1 boundaries and privacy

- No live collection; MCP server only processes JSON you provide and stores it locally (`data/`, `output/` by default; override with `JOB_SCOPE_DATA_DIR` / `JOB_SCOPE_OUTPUT_DIR`).
- Sample counts are not a market census; anonymous/headhunter jobs count in job stats but not in company counts/rankings.
- Ownership/review info is based on public or optional local evidence and is not independently verified; not finding a review means no data, not no opinions.
- Repeated imports are cumulative upserts; cross-platform jobs are not deduplicated; this is not strictly "currently open" data.
- Real data never ships in the public repo. Run `python scripts/check_public_files.py` before pushing. See [docs/open-source/README.md](docs/open-source/README.md).

## Documentation

- [Docs hub (Chinese)](docs/README.md)
- [Product docs](docs/product/README.md) · [Engineering docs](docs/engineering/README.md)
- [MCP server & AI client integration](docs/engineering/07-MCP服务与AI客户端接入.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Privacy](PRIVACY.md) · [Third-party notices](THIRD_PARTY.md)

## License

[MIT](LICENSE) for code and documentation; third-party platform content/data are not covered by this license.
