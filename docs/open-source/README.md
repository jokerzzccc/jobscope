# 开源发布边界与仓库内容

> 结论先说：**代码、公开规范、合成示例和模板可以开源；真实采集数据、登录态、真实报告、网评人工摘要、第三方仓库副本与个人执行记录不能进入公开 commit。**

本仓库已经通过 `.gitignore` + 白名单示例 + `scripts/check_public_files.py` 做三层保护；但这些是工程辅助，不能替代你在发布前亲自 `git status` / `git ls-files` 复核。

## 1. 可以直接公开（会进入 Git）

| 路径/内容 | 说明 |
| --- | --- |
| `src/job_scope/` | 产品源代码（含本地规划器、可选 LLM 增强接口、分析、看板、官方适配器） |
| `skills/jobscope/SKILL.md` | 可移植 Agent Skill（AI 客户端调用说明与口径边界） |
| `packages/dsh-jobscope-mcp/` | DSH MCP bundle 模板（安装前须用脚本渲染本机路径；模板不含个人路径） |
| `integrations/` | Codex / 通用 `mcpServers` 配置模板（占位路径） |
| `scripts/`（除 `scripts/local/`） | 安装、启动、验证、公开文件检查、配置生成、bundle 渲染、旧版采集/补全参考脚本（已移除个人绝对路径） |
| `tests/` | 80 项自动化测试与公开 fixture（不含真实登录态） |
| `docs/product/`、`docs/engineering/`、`docs/open-source/`、`docs/execution/README.md`/`TEMPLATE.md` | 公开产品/技术规范、模板与发布边界 |
| `docs/assets/` | 用合成示例数据生成的公开截图（不显示真实账号、真实公司样本） |
| `data/samples/aijob_export_sample.json` | 28 条合成演示岗位（`mock-*`、`example.invalid`），用于上手与测试 |
| `data/company_reviews.example.json` | 网评格式示例（空 companies） |
| `data/README.md`、`.gitignore` | 本地数据约定与忽略规则 |
| `README.md`、`README.en.md`、`LICENSE`、`CHANGELOG.md`、`CONTRIBUTING.md`、`SECURITY.md`、`PRIVACY.md`、`CODE_OF_CONDUCT.md`、`THIRD_PARTY.md` | 项目说明与社区治理文档 |
| `.github/` | CI 与 issue/PR 模板 |
| `requirements.txt`、`package.json`、`.editorconfig`、`.gitattributes` | 环境与格式配置 |

## 2. 绝对不要 push（已 `.gitignore` 排除，但不要用 `git add -f` / 上传 ZIP 绕过）

| 路径/内容 | 风险 |
| --- | --- |
| `data/browser-profiles/`（约 350MB） | 专用 Chrome 登录态、Cookie、Local Storage、历史、可能含姓名/邮箱等个人信息 |
| `data/job_scope.db` | 真实项目、去重后的岗位/公司、采集时间与筛选历史 |
| `data/imports/`（含 `platforms/`、`history/`） | 猎聘/脉脉/领英/BOSS 的真实岗位原文、JD、招聘者/公司字段、抓取快照与传统页 |
| `data/company_reviews.json` | 人工整理的真实公司网评/面经摘要与来源（可能涉及第三方内容与真实公司） |
| `output/`（含 `archive/`） | 真实报告、企业名单、薪资/岗位明细、Web 截图/下载产物 |
| `docs/private/`、`docs/execution/local/` | 真实执行日志、登录/失败细节、个人调研轨迹 |
| `docs/product/history/`、`docs/engineering/history/`、`docs/archive/` | 旧版文档与带真实样本数字的历史验收稿 |
| `tech/`（`research/`、`screenshots/`、`plans/`） | 平台探测原始页面、OSS 第三方仓库副本、真实数据截图、外部项目源码/文档 |
| `scripts/local/` | 本机真实多平台汇总导出脚本（含真实项目 ID、企业观察与运行数据） |
| `scripts/local/dsh-jobscope-mcp/` | 由模板渲染出的本机 DSH bundle（含本机绝对路径；不要提交） |
| `.venv/`、`node_modules/`、`.tmp-*/`、`logs/`、`__pycache__/` | 本机环境、缓存、临时页面/截图，体积大且可能含环境信息 |
| `.env`、`*.cookies`、`*.token`、`*.key`、`*.pem` | 任何密钥/令牌/私钥；真实凭据泄露需立即轮换 |

> `tech/research/oss/ai-job-app/` 是为了评估而克隆的**第三方仓库**（MIT 等许可各有要求），不属于本产品代码，不随本仓库分发。求职舱只作为可选的外部导入来源被提及。

## 3. 需要人工复核后才可公开的内容

| 内容 | 复核点 |
| --- | --- |
| `src/job_scope/ownership.py`、`official/registry.py` | 企业性质/官网入口是依据公开信息整理的词典，含真实公司名与依据 URL；发布前确认表述准确、来源可访问、不泄露个人/非公开信息 |
| `data/samples/aijob_export_sample.json` | 合成数据（mock ID、example.invalid），但包含真实公司名（如示例演示）；如你希望完全虚构，可替换公司名后再发布（测试/示例统计需同步验证） |
| `docs/assets/*.png` | 必须确认由**合成示例数据**生成，不包含你的姓名、头像、浏览器标签页、真实岗位/公司/薪资 |
| 新增的文档/截图/测试 fixture | 是否引用真实报告、公司清单、个人本机路径；截图先用示例项目重新生成 |
| 团队/个人联系方式 | `CODE_OF_CONDUCT.md`/`SECURITY.md` 当前未填个人邮箱；发布前在 GitHub 设置私密漏洞报告渠道与仓库主页联系方式，或用 GitHub 私信机制，不要把私人邮箱写进代码 |

## 4. 为什么这样分

- **法律/条款**：真实岗位数据来自招聘平台或第三方工具，受平台条款、数据库/著作权与个人权益约束；代码开源不等于可以再分发数据；
- **隐私**：浏览器登录态、个人调研方向/公司名单、执行截图属于个人数据；
- **安全**：Cookie/令牌/本机路径一旦进入公开历史很难彻底删除；
- **许可**：第三方仓库副本、素材、数据库不明确许可时不能随代码一起分发。

## 5. 三层保护

1. `.gitignore` 排除第 2 类路径（见根目录）；
2. `scripts/check_public_files.py` 检查 **Git 候选公开文件**（已跟踪 + 未忽略的新文件）：禁止路径/扩展名、密钥模式、个人绝对路径、非合成样例；
3. 人工发布前核对 `git status --ignored`、`git ls-files -s`、`git log --stat`，只把干净 commit 推到公开 remote。

**注意**：`.gitignore` 对已经 `git add` 或 `git add -f` 的文件无效；若曾误提交，单纯删除文件不够，需要清理历史与轮换凭据。详细步骤见 [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)。
