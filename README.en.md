# JobScope · AI Job Research Copilot

**Local-first AI assistant for job-market research.** Describe the role you want in natural language (Chinese, English or mixed) — for example, *"Find AI full-stack roles in Chengdu paying 20K+, prefer foreign companies or official career sites"* — and JobScope turns it into keywords, platform-specific search queries, and a structured research workflow.

JobScope is **not** a job board, mass-apply bot, or recruiter CRM. It plans searches, then analyzes job samples you are authorized to collect/import into job profiles, company profiles, local dashboards and exportable reports.

> The screenshot above is generated from the repository's **synthetic sample data**. No real collected jobs, browser sessions, databases or reports are shipped in this repository.

## Highlights

- **AI Research Assistant** — natural-language intent → keyword segmentation → Chinese queries for BOSS/Liepin/Maimai and English queries for LinkedIn, plus salary/city/preference parsing and next-step plan.
- **Bilingual keyword planner** — Java, backend, full stack, AI full stack/application, AI Agent/LLM applications, algorithms/ML/CV, data, frontend, QA/testing, DevOps/SRE, embedded, product, general software; Chinese ↔ English aliases and query suggestions; unknown terms fall back to the original keyword transparently.
- **Optional LLM enhancement** — works fully offline by default. Configure an OpenAI-compatible endpoint via environment variables (`JOB_SCOPE_LLM_BASE_URL`, `JOB_SCOPE_LLM_MODEL`, `JOB_SCOPE_LLM_API_KEY`) to enrich planning; only your prompt is sent, never local data/cookies/resumes.
- **Local dashboard** — overview, AI assistant, jobs explorer, company analysis (ownership/official careers/reviews when data is available), official career verification.
- **Exports** — Markdown, Excel, CSV and JSON reports plus company lists.
- **Platforms** — BOSS data via generic JSON import (e.g. exported by the optional open-source `ai-job-app`); Liepin/Maimai public list collectors; LinkedIn list/JD enrichment through your own logged-in Chrome CDP session. No captcha/login bypass.

## Quick start (Windows)

Requirements: Python 3.11+. Optional: Node.js 18+ and Chrome for LinkedIn helper scripts.

```powershell
git clone <your-repo-url> job-radar
cd job-radar
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
powershell -ExecutionPolicy Bypass -File scripts\web.ps1   # http://127.0.0.1:8788
```

On first launch, click **"先看示例数据" / "Load sample data"** to load 28 synthetic jobs. Try the **AI 调研助手 / AI Research Assistant** page even before importing any project.

CLI:

```powershell
.\scripts\run.ps1 plan "帮我在成都找 20K 以上的 AI 全栈岗位，外企优先"
.\scripts\run.ps1 keywords "AI全栈"
.\scripts\run.ps1 import data\samples\aijob_export_sample.json --keyword 软件开发 --city 成都 --demo
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

macOS/Linux:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m job_scope plan "AI full stack roles in Chengdu, 20K+, prefer foreign companies"
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Documentation

- [Documentation hub (Chinese)](docs/README.md)
- [Product docs](docs/product/README.md) · [Engineering docs](docs/engineering/README.md)
- [Open-source release boundary: what must NOT be pushed](docs/open-source/README.md)
- [Pre-push checklist](docs/open-source/RELEASE_CHECKLIST.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Privacy](PRIVACY.md) · [Third-party notices](THIRD_PARTY.md)

## Public vs. private data

- **Committed**: source code, tests, public docs, synthetic sample (`data/samples/aijob_export_sample.json`, `mock-*` IDs, `example.invalid` URLs), examples, governance files.
- **Never committed** (ignored by `.gitignore`): `data/browser-profiles/` (login state/cookies), `data/job_scope.db`, `data/imports/`, `data/company_reviews.json`, `output/`, `tech/` (raw research, third-party repo copies, real screenshots), private execution logs and historical docs.
- Before pushing, run `python scripts/check_public_files.py`. It rejects private paths, common credential patterns, personal absolute paths and non-synthetic sample files. Never bypass it with `git add -f`.

## Compliance

Use only public pages or sessions you are explicitly authorized to access. Do not bypass login, captcha, paywalls, rate limits or other access controls. Platform names and trademarks belong to their respective owners. Third-party dependencies/notices: [THIRD_PARTY.md](THIRD_PARTY.md).

## License

[MIT](LICENSE) for code and documentation; third-party platform content/data is not covered by this license.

