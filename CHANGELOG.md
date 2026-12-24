# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格，版本号在 `0.x` 预发布阶段可能调整。

## [0.2.0] - 2026-12-25

### Changed

- **产品形态转为 AI 客户端工具**：本地 MCP Server（stdio）+ 可移植 Agent Skill；网页看板降级为 AI 可调用的本地可视化辅助（不再以独立软件为主入口）。
- README / 产品 / 技术文档改为 MCP-first；v1 明确只做「规划 + 导入分析 + 可选看板」，不联网采集。

### Added

- `src/job_scope/mcp_server.py`：纯标准库 MCP stdio Server，支持 initialize/ping/notifications/tools/list/tools/call；9 个工具：`plan_job_search`、`expand_job_keywords`、`list_projects`、`import_jobs`、`get_project_overview`、`list_jobs`、`list_companies`、`export_research_report`、`start_web_dashboard`。
- `start_web_dashboard`：启动/复用本机独立看板进程，返回 URL/PID；仅监听 `127.0.0.1`，可指定项目/端口/是否打开浏览器。
- `skills/jobscope/SKILL.md`：可移植 Skill（触发条件、工作流、口径/隐私边界）。
- `packages/dsh-jobscope-mcp/`：DSH 配置型 MCP bundle 模板（manifest/cordis patch/locale/icon/README）与 `scripts/build_dsh_bundle.py` 本机渲染脚本；已在当前 DSH profile 安装并通过真实工具调用验收。
- `integrations/` 与 `scripts/mcp_client_config.py`：Codex CLI/IDE 与通用 `mcpServers` 配置生成/模板。
- 新 CLI 子命令：`mcp`。
- 8 项 MCP 自动化测试（总数 80）。
- 保留 AI 调研助手/关键词规划：13 个方向、中英文/混合输入、未知词兜底。

## [0.1.0] - 2026-12-21

### Added

- 初始版本：SQLite 本地项目/岗位/官网数据，JSON 岗位导入与规范化；
- 岗位画像分析（核心/相关命中、薪资、方向、经验、学历、技能）；
- 官网招聘核验（腾讯、Moka 适配器 + 入口登记）；
- 本地单页看板与多格式报告/企业名单导出；
- AI 调研助手与中英文关键词规划（依赖词典/规则，默认离线；可选 OpenAI 兼容 LLM 增强）；
- 公开开源仓库基线：许可证、贡献指南、安全/隐私说明、发布边界、合成示例数据、CI 与公开文件检查。
