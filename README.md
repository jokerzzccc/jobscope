# JobScope · AI 求职调研 Copilot for MCP clients

**在 Codex、DSH、Claude Code、Cursor 等 AI 客户端里直接使用的岗位调研工具**：一个本地 **MCP Server（stdio）** + 一份可移植 **Agent Skill**。

你只要在 AI 客户端里说人话：

> 帮我在成都找 20K 以上的 AI 全栈岗位，最好外企或官网直招

JobScope 会拆词、识别城市/薪资/偏好，给出 **BOSS / 猎聘 / 脉脉中文搜索词** 与 **领英英文搜索词**；你提供岗位 JSON 后，它会在本机生成岗位画像、公司画像和报告；需要看网页时，还能由 AI 直接调用 `start_web_dashboard` 启动本机看板。

> **v1 范围**：规划 + 导入分析 + 可选本地看板。**不联网采集、不访问招聘平台、不读取浏览器登录态、不自动投递。**  
> 网页看板是 AI 工具的一个可视化工具，不再是独立软件主入口。

## 它是什么 / 不是什么

- 是：给 AI 客户端调用的 **MCP Server + Skill**；在聊天里完成“关键词规划 → 导入岗位数据 → 岗位/公司画像 → 报告/看板”。
- 不是：招聘网站、爬虫客户端、自动投递工具、必须单独运行的桌面看板。
- 真实数据留在本机；公开仓库只包含代码、合成示例与公开文档。

## 接入方式

### 1) DSH（已在本机真实安装验收）

```powershell
git clone https://github.com/jokerzzccc/jobscope.git
cd jobscope
powershell -ExecutionPolicy Bypass -File scripts\install.ps1

# 生成本机 DSH MCP bundle（scripts/local 已 gitignore）
.\.venv\Scripts\python.exe scripts\build_dsh_bundle.py

# 在 DSH 的 Plugins → Add plugin 选择 scripts\local\dsh-jobscope-mcp
# 或由代理调用 plugin_manager install_bundle(target="<repo>\scripts\local\dsh-jobscope-mcp")
```

安装后当前会话/新会话会出现 9 个工具：

```text
mcp__jobscope__plan_job_search         自然语言 → 中英文检索与调研计划
mcp__jobscope__expand_job_keywords     单关键词拆词/同义词扩展
mcp__jobscope__list_projects           查看本机项目
mcp__jobscope__import_jobs             导入岗位 JSON（文件或 inline）
mcp__jobscope__get_project_overview    岗位市场画像
mcp__jobscope__list_jobs               筛选岗位
mcp__jobscope__list_companies          公司画像/性质/官网入口/可选网评
mcp__jobscope__export_research_report  Markdown / Excel / CSV / JSON
mcp__jobscope__start_web_dashboard     启动/复用本机网页看板并返回 URL
```

### 2) Codex CLI / IDE（配置 + Skill）

Codex CLI 与 IDE 扩展共用 MCP 配置（`~/.codex/config.toml`，或项目级 `.codex/config.toml`）。

```powershell
# 生成带本机路径的 config.toml 片段，粘贴到 Codex 配置
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format codex

# 安装 Skill（目录含 SKILL.md；用户级或项目级均可）
New-Item -ItemType Directory -Force "$HOME\.codex\skills\jobscope" | Out-Null
Copy-Item -Recurse -Force skills\jobscope\* "$HOME\.codex\skills\jobscope\"
# 项目级：.codex\skills\jobscope\SKILL.md
```

模板见 [`integrations/codex.toml.example`](integrations/codex.toml.example)；MCP/技能官方说明：[Codex MCP](https://developers.openai.com/codex/mcp)、[Codex Skills](https://developers.openai.com/codex/skills)。

### 3) Claude Code / Cursor / 其他 MCP 客户端

```powershell
.\.venv\Scripts\python.exe scripts\mcp_client_config.py --format json
```

把输出的 `mcpServers.jobscope` 写入对应客户端的 MCP 配置；同一份 [`skills/jobscope/SKILL.md`](skills/jobscope/SKILL.md) 可放入客户端的 skills 目录。没有 Skill 支持的客户端也能用——MCP 工具说明已包含工作流。

## 在 AI 客户端里怎么用

### 只有想法，没有数据

```text
你：帮我在成都找 20K 以上的 AI 全栈岗位，外企优先，各平台该搜什么？
AI：（调用 mcp__jobscope__plan_job_search）
    城市成都 / 薪资下限 20K / 外企优先
    拆词：AI、全栈·应用开发
    猎聘/脉脉/BOSS：AI全栈、AI应用开发、AI工程师、AI开发工程师、AI全栈工程师
    领英：AI Application Developer、AI Agent Developer、Generative AI Engineer、AI Full Stack Engineer
    标题建议保留 AI/大模型/Agent + 开发/应用/全栈；排除产品/销售/运营/纯算法/芯片设计
```

### 有岗位 JSON（本机文件或粘贴数据）

```text
你：这是我导出的岗位 JSON（路径 .../jobs.json），帮我按 AI · 成都 建个项目，分析下薪资、方向和公司。
AI：（list_projects → import_jobs(file_path=..., keyword="AI", city="成都")
     → get_project_overview → list_jobs / list_companies → export_research_report）
```

- 兼容求职舱导出及通用岗位 JSON；只保留公开招聘字段，丢弃简历/投递/招聘者个人字段；
- 支持新建项目或向已有 `project_id` 追加/更新；
- 需要样例时可用仓库自带合成示例 `data/samples/aijob_export_sample.json`（`is_demo: true`，28 条虚构演示数据）。

### 想看网页看板

```text
你：把看板打开我看看
AI：（调用 mcp__jobscope__start_web_dashboard）
    已启动/复用 http://127.0.0.1:8788 ，活动项目：AI 全栈 · 成都（多平台真实样本）
```

`start_web_dashboard` 可传 `project`、`port`、`open_browser`；若端口上已有 JobScope 看板会直接复用，否则启动本机独立进程并返回 PID/日志路径。看板只监听 `127.0.0.1`，包含总览、岗位样本、公司分析、官网核验；停止可结束返回的 PID（Windows：`taskkill /PID <pid> /T /F`）。

> 手工启动同样可用（AI 工具底层同一服务）：`powershell -ExecutionPolicy Bypass -File scripts\web.ps1`。  
> 截图（合成示例数据）：`docs/assets/screenshot-overview.png`、`docs/assets/screenshot-assistant.png`。

## 关键词/岗位方向覆盖

离线中英文词典 + 规则，支持中文、英文与混合输入（如 `Java后端`、`AI全栈`、`AI Agent开发`、`Backend Engineer`、`测试开发`）。覆盖方向：Java、后端/服务端、全栈、AI 全栈/应用开发、AI Agent/大模型应用、算法/机器学习/CV、数据、前端、测试/QA、DevOps/SRE、嵌入式/驱动、产品经理、通用软件开发。

- 词典未覆盖时只返回原词并明确提示，不编造翻译/扩展；
- `Java` 按独立词边界匹配，不会把 `JavaScript` 算作 Java；更具体方向命中后不追加过宽泛化词（如 `AI全栈` 不追加 `Web全栈`）；
- 想扩词：改 [`src/job_scope/keywords.py`](src/job_scope/keywords.py) 并补 [`tests/test_keywords.py`](tests/test_keywords.py)。

## 架构

```text
AI 客户端（DSH / Codex / Claude Code / Cursor）── MCP stdio ──► job_scope.mcp_server
                                                                  │
                        ┌─────────────────────────────────────────┼──────────────────────────────┐
                        ▼                                         ▼                              ▼
                keywords.py / assistant.py               importer.py / analysis.py         report.py / web.py
                中英文规划/拆词（离线）                    本地 SQLite 导入、画像、公司分析    四件套导出 / 本机看板
                                                                  │
                                                          data/、output/（本机私有，已 gitignore）
```

完整协议、工具输入输出与客户端安装见 [docs/engineering/07-MCP服务与AI客户端接入.md](docs/engineering/07-MCP服务与AI客户端接入.md)。

## v1 边界（重要）

- **不联网采集**：MCP Server 不访问招聘平台、不启动采集 Chrome、不抓取数据；它只处理你提供的岗位 JSON。
- **不自动投递**：只做调研规划与分析，不联系招聘者/候选人、不改简历。
- **样本不是全量**：岗位数/公司数只代表当前导入样本；匿名/猎头岗位计入岗位/薪资/技能统计但不计入公司数和公司榜。
- **企业性质/网评**：来自公开依据或可选本地网评文件，未独立核实；官网“入口已确认”不等于已读取官网岗位。真实网评数据不随仓库分发。
- **重复导入是累计样本**：默认 upsert 保留旧记录，不严格等于“当前仍在招”；跨平台岗位未去重。
- **主仓库不再以采集脚本/看板为主入口**：旧的猎聘/脉脉/领英公开采集脚本保留在 `scripts/platforms/` 作为独立实验/合规参考，MCP v1 不调用它们；v1 不提供 BOSS 直连。

## 仓库结构

```text
job-radar/
├── src/job_scope/mcp_server.py       MCP stdio Server（9 个工具）
├── src/job_scope/{keywords,assistant,analysis,importer,report,...}.py
├── skills/jobscope/SKILL.md          可移植 Agent Skill
├── packages/dsh-jobscope-mcp/        DSH MCP bundle 模板（icons/locales/README）
├── integrations/                     Codex / 通用 mcpServers 配置模板
├── scripts/                          install / verify / mcp_client_config / build_dsh_bundle / 可选采集脚本
├── tests/                            自动化测试（80 项）
├── data/samples/                     合成演示岗位；data/README.md 说明私有数据边界
├── docs/product/ · docs/engineering/ · docs/execution/ · docs/open-source/
└── tech/, output/, data/（私有）      真实数据/产物/证据：.gitignore，不提交
```

## 验证

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1   # 80 tests
python scripts\check_public_files.py                          # 公开文件/敏感信息检查
```

当前自动化测试覆盖：MCP 协议握手/工具列表/通知/stdio 行协议、9 个工具（规划、拆词、导入、画像、岗位/公司、报告、看板启动与复用）、关键词、AI 助手、导入、分析、官网核验、报告等。  
DSH 本机已安装 bundle 并通过真实工具调用验证；本机 Codex CLI 0.137.0 已写入 `jobscope` MCP 条目并安装 Skill（`codex mcp list` 显示 enabled），但未在本会话内运行真实 Codex 对话确认模型调用；Claude Code/Cursor 等只验证了配置生成与同一 MCP 服务。

## 文档与治理

- [文档中心](docs/README.md) · [产品](docs/product/README.md) · [技术实现](docs/engineering/README.md) · [MCP 接入](docs/engineering/07-MCP服务与AI客户端接入.md)
- [开源发布边界（什么不能 push）](docs/open-source/README.md) · [发布检查清单](docs/open-source/RELEASE_CHECKLIST.md)
- [贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md) · [隐私](PRIVACY.md) · [第三方声明](THIRD_PARTY.md) · [行为准则](CODE_OF_CONDUCT.md)
- English overview: [README.en.md](README.en.md)

## License

[MIT](LICENSE)（代码与文档；第三方平台内容/数据不在此许可范围内）。
