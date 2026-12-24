# 07 · MCP 服务与 AI 客户端接入

> JobScope 的产品主体是 **AI 客户端里的岗位调研工具**：一个本地 stdio MCP Server + 一份可移植 Skill。
> 网页看板不是独立软件入口，而是 AI 可以通过 `start_web_dashboard` 启动的可视化辅助。

## 1. 形态

```text
Codex CLI/IDE / DSH / Claude Code / Cursor 等 MCP 客户端
                       │  MCP over stdio（JSON-RPC 2.0，逐行 JSON）
                       ▼
        python -m job_scope.mcp_server
                       │
        ┌──────────────┼─────────────────────────┐
        ▼              ▼                         ▼
  keywords.py     importer / analysis      report.py / web.py
  中英文规划       本地 SQLite 导入分析       四件套报告 / 可选网页看板
                       │
                data/、output/（本机）
```

- **核心入口**：`src/job_scope/mcp_server.py`（纯 Python 标准库实现，不依赖 MCP SDK）。
- **Skill**：`skills/jobscope/SKILL.md`，告诉客户端模型什么时候调用、如何串联工具与口径边界。
- **DSH 封装**：`packages/dsh-jobscope-mcp/`（MCP bundle 模板；`scripts/build_dsh_bundle.py` 生成本机可安装目录）。
- **Codex / Claude / Cursor**：用 `scripts/mcp_client_config.py` 输出配置片段；Skill 按 open agent skills 约定放入对应 skills 目录。
- **v1 范围**：规划 + 导入分析 + 本地看板；不联网采集、不启动采集浏览器、不投递。

## 2. 工具契约（9 个）

工具可能在客户端中带前缀，如 DSH 的 `mcp__jobscope__plan_job_search`、Codex 的 `mcp__jobscope__plan_job_search`；按后缀匹配。

| 工具 | 输入 | 返回/行为 |
| --- | --- | --- |
| `plan_job_search` | `query`（自然语言，≤300 字） | 城市/薪资下限/偏好、拆词、命中方向、中英文平台搜索词、包含/排除信号、步骤；不联网 |
| `expand_job_keywords` | `keyword`（单个词，≤80 字） | 中英文拆词/同义词、平台搜索词、未知词兜底 |
| `list_projects` | 无 | 本机项目列表、当前活动项目、数据/输出目录 |
| `import_jobs` | `file_path` 或 `jobs[]`；`keyword`/`city`/`project_id`/`project_name`/`is_demo` | 白名单导入/更新本地 SQLite，返回新增/更新/跳过摘要；不访问平台 |
| `get_project_overview` | `project?` | 项目岗位画像（样本、薪资、方向、技能、Top 公司、官网汇总、告警） |
| `list_jobs` | `project?`、`q`/`company`/`role`/`hit`/`experience`/`degree`/`salary_band`/`sort`/`limit`/`offset` | 分页岗位摘要与总数；`total` 是样本口径 |
| `list_companies` | `project?`、`query`、`ownership`、`official_only`、`reviewed_only`、`limit` | 公司画像列表（性质/依据/官网入口/可选网评摘要） |
| `export_research_report` | `project?` | 生成 Markdown/Excel/CSV/JSON 并返回本机路径与大小 |
| `start_web_dashboard` | `project?`、`port?`（默认 8788）、`open_browser?`（默认 true） | 启动或复用本机 JobScope 看板，返回 URL、PID、活动项目；本机独立进程 |

错误处理：缺少参数、找不到项目/文件、导入校验失败等返回 MCP `isError: true` 的文本结果，不会让 stdio 服务崩溃；任何工具调用都不会发起外部 HTTP 请求（`start_web_dashboard` 只启动本机 `127.0.0.1` 服务）。

## 3. 启动与自测

```powershell
# 直接以 MCP stdio 服务运行（一般由客户端拉起，不需要手工执行）
.\.venv\Scripts\python.exe -m job_scope.mcp_server --data-dir <数据目录> --output-dir <输出目录>

# 自动化测试：包含协议握手、工具列表、导入→画像→列表→报告 roundtrip、看板启动/复用
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

可用 `JOB_SCOPE_DATA_DIR` / `JOB_SCOPE_OUTPUT_DIR` 或 `--data-dir` / `--output-dir` 隔离数据；默认使用仓库下 `data/`、`output/`（真实数据不入库）。

## 4. DSH 接入（已实测）

```powershell
# 1) 生成带本机绝对路径的本地 bundle（scripts/local 已 gitignore，不要提交）
.\.venv\Scripts\python.exe scripts\build_dsh_bundle.py

# 2) 在仓库目录安装 bundle（或 DSH → Plugins → Add plugin 选择该目录）
#    plugin_manager install_bundle(target="<repo>/scripts/local/dsh-jobscope-mcp")
```

安装后新会话/新工具列表出现：

- `mcp__jobscope__plan_job_search`
- `mcp__jobscope__expand_job_keywords`
- `mcp__jobscope__list_projects`
- `mcp__jobscope__import_jobs`
- `mcp__jobscope__get_project_overview`
- `mcp__jobscope__list_jobs`
- `mcp__jobscope__list_companies`
- `mcp__jobscope__export_research_report`
- `mcp__jobscope__start_web_dashboard`

本机验收已完成：bundle 安装后 `application: applied`，`cordis_inspect Tool.listTools` 能看到以上 9 个工具；通过真实工具调用 `plan_job_search`、`list_projects`、`start_web_dashboard`（复用 8788、在 8789 实际启动并返回 PID）验证成功。

安装/更新 bundle 时如遇旧进程未刷新：重新生成 bundle 后对 bundle 行调用 `plugin_manager set_plugin(enabled=true)` 触发重组，或重启 DSH；不要手工改 profile 的 `package.json`/`cordis.patch.yml`。

## 5. Codex CLI / IDE 接入

Codex 的 CLI 与 IDE 扩展共用 MCP 配置（`~/.codex/config.toml`；也可项目级 `.codex/config.toml`）。用脚本生成带本机路径的配置，粘贴到配置文件：

```powershell
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format codex
```

生成的结构：

```toml
[mcp_servers.jobscope]
command = "<repo>/.venv/Scripts/python.exe"
args = ["-m", "job_scope.mcp_server"]
startup_timeout_sec = 30

[mcp_servers.jobscope.env]
PYTHONPATH = "<repo>/src"
PYTHONIOENCODING = "utf-8"
PYTHONUTF8 = "1"
```

Skill 安装（Codex 支持 open agent skills：目录含 `SKILL.md`）：

```powershell
# 用户级（对自己生效）
New-Item -ItemType Directory -Force "$HOME\.codex\skills\jobscope" | Out-Null
Copy-Item -Recurse -Force skills\jobscope\* "$HOME\.codex\skills\jobscope\"
# 或项目级：.codex\skills\jobscope\SKILL.md（随项目提交）
```

重启/重载 Codex 后，在可信项目里可说“用 JobScope 帮我规划 AI 全栈岗位搜索词”或直接描述需求；MCP 工具会以 `mcp__jobscope__*` 提供。本机已用 `codex mcp add jobscope ...` 写入用户级 MCP 条目，并把 Skill 复制到用户级 `~/.codex/skills/jobscope/SKILL.md`；`codex mcp list` 显示 `jobscope` 为 enabled。注意：本会话未运行真实 Codex 对话来确认模型实际发起工具调用；若你的 Codex 版本配置字段有差异，以其 `/mcp` 或官方文档为准：[Codex MCP](https://developers.openai.com/codex/mcp)、[Codex Skills](https://developers.openai.com/codex/skills)。

## 6. Claude Code / Cursor 等其他 MCP 客户端

```powershell
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format json
```

输出 `mcpServers.jobscope` 配置（command + args + env），按客户端要求写入：

- Claude Code：项目 `.mcp.json` 或用户级 MCP 配置；Skill 放到其 skills 目录（按客户端版本约定）；
- Cursor：`.cursor/mcp.json`（或设置中的 MCP 配置）；Skill 可直接使用同一份 `SKILL.md`。

不同客户端的工具名前缀/授权提示可能不同；只要能看到 `jobscope` 的 9 个工具即可使用。没有 Skill 支持的客户端也能用——MCP 工具说明和 `instructions` 已包含同样的工作流与边界。

## 7. 安全、权限与边界

- MCP 服务默认只在本机 stdio 通讯；不监听网络端口（可选看板只监听 `127.0.0.1`）；
- `import_jobs` 可读取你提供的任意本机 JSON 路径；MCP 客户端本身已有同等文件访问能力时风险不增加，但仍不要让它读取无关敏感文件；
- 真实数据默认写入本机 `data/`、报告写入 `output/`；不要把这两个目录或生成的本地 bundle 提交到公开仓库；
- 不调用 LLM、不访问招聘平台、不启动采集浏览器、不投递（v1）；未来若加采集工具应独立授权、显式确认、保留平台限制说明；
- 域名/报告路径等返回内容是本地路径，请仅在自己的客户端/本机使用，不要粘贴真实项目结果到公开 issue。
