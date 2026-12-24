# AI 客户端接入模板

JobScope v0.2 的产品形态是 **MCP Server + Agent Skill**，不是独立看板优先。本目录提供各客户端配置模板；模板使用 `<...>` 占位符，**用脚本生成带本机绝对路径的配置**更方便：

```powershell
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format codex   # Codex CLI/IDE config.toml 片段
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format json    # Claude Code / Cursor 等 mcpServers JSON
.\.venv\Scripts\python.exe scripts\build_dsh_bundle.py                   # DSH MCP bundle（生成到 scripts/local，已 gitignore）
```

通用 Skill 在 [`skills/jobscope/SKILL.md`](../skills/jobscope/SKILL.md)；可复制到客户端支持的 skills 目录（Codex：`~/.codex/skills/jobscope/` 或项目 `.codex/skills/jobscope/`）。MCP 工具本身不依赖 Skill，也会在 `instructions` 中说明工作流。

## 工具列表

`plan_job_search`、`expand_job_keywords`、`list_projects`、`import_jobs`、`get_project_overview`、`list_jobs`、`list_companies`、`export_research_report`、`start_web_dashboard`。

## v1 边界

仅规划 + 导入分析 + 可选本地看板；**不联网采集、不启动采集浏览器、不自动投递**。真实数据只留本机；不要把私有数据或含本机绝对路径的生成配置提交到公开仓库。

详细接入与验收：[docs/engineering/07-MCP服务与AI客户端接入.md](../docs/engineering/07-MCP服务与AI客户端接入.md)

