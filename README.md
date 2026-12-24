# 岗位调研台 · JobScope

**本地优先的 AI 求职调研 Copilot（AI Job Research Agent）**：把一句岗位需求变成可执行的多平台搜索计划，再把公开招聘样本整理成岗位画像、公司画像和可回查的调研报告。

> 不是招聘网站，也不是自动投递机器人。你负责说清需求、授权数据；JobScope 负责拆词、检索规划、分析、可视化与报告。

![JobScope AI 调研助手（合成示例数据）](docs/assets/screenshot-assistant.png)

## 它解决什么

求职时真正难的不是“看到一个岗位”，而是回答：**在目标城市、目标方向里，有哪些岗位/公司？要求什么？薪资如何？哪些是外企或官网直招？**

JobScope 是一个 **AI 求职调研 Copilot**：

1. **AI 调研助手**：输入自然语言需求，例如  
   `帮我在成都找 20K 以上的 AI 全栈岗位，最好外企或官网直招`  
   它会识别城市/方向/薪资/偏好，**拆出关键词**，生成猎聘/脉脉/BOSS 中文搜索词与领英英文搜索词，并给出后续步骤。
2. **多平台岗位数据**：通过合法采集脚本或通用 JSON 导入，把岗位整理进本地项目（BOSS 由第三方求职舱等工具导出 JSON 接入，本产品不内置 BOSS 登录/直连）。
3. **岗位画像**：样本数、核心/相关命中、方向、薪资中位数与区间、经验、学历、高频技能、JD 覆盖。
4. **公司与去向**：招聘公司榜、企业性质与公开依据、官网招聘入口、公开网评摘要（可选本地数据）、来源链接。
5. **本地看板 + 报告**：看板按总览 / AI 调研助手 / 岗位样本 / 公司分析 / 官网核验；导出 Markdown、Excel、CSV、JSON。

> 截图由仓库自带的**合成示例数据**生成，展示当前全部是虚构的演示岗位；仓库不附带真实招聘数据。

## 平台支持

| 平台 | 接入方式 | 搜索词语言 | 说明 |
| --- | --- | --- | --- |
| BOSS 直聘 | 通用岗位 JSON 导入（如第三方求职舱导出） | 中文 | 本产品不内置 BOSS 登录/直连；可规划搜索词并分析导入后的样本 |
| 猎聘 | 仓库内公开列表采集脚本 | 中文 | 列表级为主；详情可能受平台策略限制，失败时保留已有样本 |
| 脉脉 | 仓库内公开列表采集 + 详情补全脚本 | 中文 | 匿名/猎头岗位较多，保留在岗位统计但不归到公司 |
| 领英 / LinkedIn | 通过你已登录的专用 Chrome CDP 采集列表/详情 | 英文为主，也支持中文原词 | 建议用英文岗位名；不投递、不抓候选人或招聘者私聊 |

采集脚本只读公开页面或**你本人授权登录**的浏览器会话，不绕过验证码、登录或安全校验。各平台条款与访问限制请自行核对并遵守；完整说明见 [docs/engineering/04-采集与补全实现.md](docs/engineering/04-采集与补全实现.md)。

## 快速开始

需要 **Python 3.11+**（Windows 推荐 PowerShell 7 或 Windows PowerShell 5.1）。可选：Node.js 18+（仅领英采集/补全脚本需要）、Chrome。

```powershell
git clone <your-repo-url> job-radar
cd job-radar

# 安装（创建 .venv、装依赖）
powershell -ExecutionPolicy Bypass -File scripts\install.ps1

# 启动本地看板（默认 http://127.0.0.1:8788）
powershell -ExecutionPolicy Bypass -File scripts\web.ps1
```

首次打开没有项目时，点击 **「先看示例数据」** 会载入仓库自带的 28 条合成示例；也可以在想用自己的数据时先试用 AI 调研助手（无需先建项目）。

命令行示例：

```powershell
# AI 调研助手：一句话 → 中英文检索计划（默认离线，不需要 API Key）
.\scripts\run.ps1 plan "帮我在成都找 20K 以上的 AI 全栈岗位，外企优先"

# 只做关键词拆词 / 各平台搜索词
.\scripts\run.ps1 keywords "AI全栈"
.\scripts\run.ps1 keywords "Backend Engineer" --json

# 导入合成示例并生成报告
.\scripts\run.ps1 import data\samples\aijob_export_sample.json --keyword 软件开发 --city 成都 --demo
.\scripts\run.ps1 export --project <项目ID>

# 运行测试
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

macOS / Linux：

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m job_scope plan "帮我在成都找 AI 全栈岗位，外企优先"
PYTHONPATH=src python -m job_scope serve --port 8788 --no-open
PYTHONPATH=src python -m unittest discover -s tests -v
```

## AI 调研助手是怎么工作的

- **类型**：本地优先的 **AI 搜索规划 + 岗位研究 Copilot**，人在回路（human-in-the-loop）。
- **默认本地规划器**：离线词典/规则完成中英文拆词、同义词扩展、城市/薪资/偏好识别与平台搜索词生成；无需 API Key、不联网。词典未覆盖的关键词只按原词兜底并明确提示，不编造翻译/搜索词。
- **可选 LLM 增强**：设置 OpenAI 兼容接口后，会把**你输入的岗位需求文本**交给模型补全关键词/搜索词/备注；不会发送简历、数据库、Cookie、采集数据。密钥只从环境变量读取，不写入日志/数据库；不配置就完全离线。

```powershell
# 可选：启用 LLM 增强（示例占位值，请换成你自己的可用配置）
$env:JOB_SCOPE_LLM_BASE_URL = "https://api.openai.com/v1"
$env:JOB_SCOPE_LLM_MODEL = "<model-name>"
$env:JOB_SCOPE_LLM_API_KEY = "<your-api-key>"
.\scripts\run.ps1 plan "成都 25K+ 的 AI Agent 开发岗位，外企优先"
```

接口：`GET /api/assistant/plan?q=...`、`GET /api/keywords/expand?q=...`。词库/规则在 [`src/job_scope/keywords.py`](src/job_scope/keywords.py)，自然语言规划在 [`src/job_scope/assistant.py`](src/job_scope/assistant.py)。

支持的方向（中英文/混合输入均可）：Java、后端/服务端、全栈、AI 全栈/应用开发、AI Agent/大模型应用、算法/机器学习/CV、数据、前端、测试/QA、DevOps/SRE、嵌入式/驱动、产品经理、通用软件开发。欢迎在 issue/PR 里补充新词与中英文说法。

## 文档地图

| 你想了解 | 入口 |
| --- | --- |
| 产品定位、功能、口径与路线 | [docs/product/README.md](docs/product/README.md) |
| 架构、数据模型、分析规则、采集、接口、测试与安全 | [docs/engineering/README.md](docs/engineering/README.md) |
| 本地执行记录怎么写（真实日志默认不公开） | [docs/execution/README.md](docs/execution/README.md) |
| 开源发布边界：哪些能/不能 push | [docs/open-source/README.md](docs/open-source/README.md) |
| 推送前 checklist | [docs/open-source/RELEASE_CHECKLIST.md](docs/open-source/RELEASE_CHECKLIST.md) |
| 安全漏洞报告 | [SECURITY.md](SECURITY.md) |
| 隐私与本地数据 | [PRIVACY.md](PRIVACY.md) |
| 贡献指南 / 行为准则 / 第三方声明 | [CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [THIRD_PARTY.md](THIRD_PARTY.md) |

English overview: [README.en.md](README.en.md)。

## 仓库结构

```text
job-radar/
├── README.md / README.en.md      入口说明
├── LICENSE                        MIT（发布前确认版权人）
├── src/job_scope/                 Python 源码（AI 规划、导入、分析、官网、看板、报告）
├── scripts/                       安装、启动、验证、公开文件检查、平台采集/补全
├── tests/                         自动化测试（72 项）
├── data/samples/                  合成演示岗位（唯一随仓库分发的岗位样本）
├── data/company_reviews.example.json   网评格式示例（空）
├── docs/product/                  产品规范
├── docs/engineering/              技术实现
├── docs/execution/                执行记录规范 + 本地日志目录（local/ 已忽略）
├── docs/open-source/              开源边界与发布清单
├── docs/assets/                   合成示例截图
├── .github/                       CI 与 issue/PR 模板
└── tech/, output/, data/(私有)    本机真实数据/证据/产物：已 .gitignore，绝不 push
```

## 数据、隐私与开源边界（重要）

- 本仓库**默认只分发合成示例数据**（`data/samples/aijob_export_sample.json`，mock ID + `example.invalid` 链接）。
- 你的真实数据库、采集原文、浏览器登录态、真实报告、网评摘要与执行日志都只保存在本机，已被 `.gitignore` 排除。**不要 `git add -f`**。
- 提交前请运行 `python scripts/check_public_files.py`（或 `scripts\verify_public.ps1`）；它会拒绝私有路径、凭据模式、个人绝对路径与非合成样例。
- 详见：[开源发布边界](docs/open-source/README.md) 与 [发布检查清单](docs/open-source/RELEASE_CHECKLIST.md)。

## 合规声明

- 本产品只用于公开或经授权的招聘信息调研；不绕过登录、验证码、付费墙、频率限制或其他访问控制。
- 不提供自动投递、自动联系招聘者/候选人、简历造假或人肉搜索功能。
- 平台名称与商标归各自权利人所有；第三方依赖与参考项目见 [THIRD_PARTY.md](THIRD_PARTY.md)。
- 岗位样本只是所采集样本，不是平台全量或市场全量；薪资/经验/学历等缺失字段不做猜测补齐，网评是主观线索、未独立核实。

## License

[MIT](LICENSE)（Code & docs；第三方平台内容/数据不在此许可范围内）。
