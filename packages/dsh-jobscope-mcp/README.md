# JobScope MCP bundle for DeepSeek Harness

这是一个 **DSH MCP bundle 模板**：把 JobScope 的本地 MCP Server 接进 DeepSeek Harness，工具会以 `mcp__jobscope__<tool>` 出现在新会话/新工具列表中。

## 模板不要直接安装

模板里的 `cordis.patch.yml` 含 `{{PYTHON_EXE}}` / `{{REPO_ROOT}}` 占位符。请在仓库根目录先生成带本机路径的本地 bundle：

```powershell
.\.venv\Scripts\python.exe scripts\build_dsh_bundle.py
```

输出（默认）：`scripts/local/dsh-jobscope-mcp/`（已 `.gitignore`，**不要把含绝对路径的本地 bundle 提交到公开仓库**）。

然后在 DSH 的 **Plugins → Add plugin** 选择该目录，或让代理用 `plugin_manager install_bundle` 安装。安装后工具为：

- `mcp__jobscope__plan_job_search`
- `mcp__jobscope__expand_job_keywords`
- `mcp__jobscope__list_projects`
- `mcp__jobscope__import_jobs`
- `mcp__jobscope__get_project_overview`
- `mcp__jobscope__list_jobs`
- `mcp__jobscope__list_companies`
- `mcp__jobscope__export_research_report`
- `mcp__jobscope__start_web_dashboard`

## 行为与边界

- v1 只做规划 + 导入分析；不访问招聘平台、不启动采集浏览器、不联网采集、不自动投递；仅本地看板的 `start_web_dashboard` 可选打开本机浏览器；
- 用户想可视化时，可调用 `start_web_dashboard` 启动/复用本机网页看板（默认 `http://127.0.0.1:8788`；返回 URL 与 PID）。看板是独立的本地进程，不随 MCP 连接关闭而自动停止。
- 真实数据只在本机 `JOB_SCOPE_DATA_DIR`（默认仓库 `data/`）与输出目录（默认 `output/`）；不随仓库分发；
- 用自然语言说需求，然后提供岗位 JSON（求职舱/其他合规工具导出，或本机文件）；没有数据时只能用合成示例演示，并会标记示例。

完整说明：[README](../../README.md) · [Skill](../../skills/jobscope/SKILL.md) · [MCP 文档](../../docs/engineering/07-MCP服务与AI客户端接入.md)
