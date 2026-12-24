# 贡献指南

感谢你考虑为 JobScope 做贡献！这是一个面向求职者的本地优先岗位调研工具，我们特别欢迎：岗位关键词词库扩充、分析口径修正、官网公开适配器、文档/测试改进与可访问性改进。

## 先读这些

- [README.md](README.md)：产品与快速开始
- [docs/product/](docs/product/README.md)：产品范围与数据口径
- [docs/engineering/](docs/engineering/README.md)：架构与实现
- [docs/open-source/README.md](docs/open-source/README.md)：哪些内容**不能**进入公开提交
- [SECURITY.md](SECURITY.md) 与 [PRIVACY.md](PRIVACY.md)

## 开发环境

需要 Python 3.11+；Node.js 18+ 仅用于可选的领英采集/补全脚本。

```powershell
git clone <your-fork-url> job-radar
cd job-radar
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

Windows 脚本会自动创建 `.venv`。macOS/Linux 可使用：

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m unittest discover -s tests -v
```

可选 Node 依赖：`npm install`（安装 `playwright-core`）。

## 提交前必须通过的检查

```powershell
# 1) 自动化测试（当前 72 项；新增功能请补测试）
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1

# 2) 公开文件/敏感信息检查（必须 0 findings）
python scripts\check_public_files.py

# 3) 看自己将提交什么（不要把私有文件 git add -f！）
git status --short
git diff --cached --stat
```

## 绝对不要提交

- `data/job_scope.db`、`data/imports/`、`data/browser-profiles/`、`data/company_reviews.json`；
- `output/` 下的真实报告/名单/表格，`tech/` 下的真实截图、调研原始页面、第三方仓库副本；
- `docs/private/`、`docs/execution/local/`、`docs/product/history/`、`docs/engineering/history/`、`docs/archive/`；
- 任何 Cookie、令牌、API Key、账号密码、验证码、简历、招聘者/候选人个人信息；
- 未脱敏的截图/日志；请使用 `data/samples/` 的合成数据生成可公开演示；
- 大段从其他仓库复制的代码，除非确认许可证兼容并在 `THIRD_PARTY.md` 标注。

检查脚本 `scripts/check_public_files.py` 会拒绝上述路径、常见密钥模式、个人绝对路径与非合成样例；但它是辅助，不是许可证/隐私审查的替代品。

## 功能/口径改动

- 先写清问题与期望口径：在 issue 或 PR 描述里说明是否改变样本范围、命中规则、薪资口径、企业性质/网评口径；
- **产品规范**放 `docs/product/`，**技术实现**放 `docs/engineering/`；真实运行记录只写本地 `docs/execution/local/`（不提交）；
- 不编造数据、公司归属、评分或官网岗位数；不确定就标注“待核实/未独立核实”；
- 新平台适配器只使用公开页面或用户授权会话，不绕过登录、验证码、频率限制或安全校验；遇到拦截应优雅停止/保留旧数据并记录；
- 词库/规则改动请给出正反例（避免把 JavaScript 命中为 Java 之类的回归）。

## 代码风格

- Python 3.11+，4 空格缩进，优先标准库；函数保持小而可测试；公共 API 用类型标注与简短 docstring；
- 前端为原生 JS/CSS，无构建步骤；保持 `esc()` 输出转义，不把外部文本当 HTML；新增交互要做浏览器手动验收；
- 不在代码/日志里打印密钥、Cookie 或完整个人资料；
- 提交信息可用 `feat:`, `fix:`, `docs:`, `test:`, `chore:` 前缀；一个 PR 聚焦一个主题。

## 新增岗位关键词/方向

- 在 `src/job_scope/keywords.py` 的 `CONCEPTS` 增加中英文别名、拆词 token、中文/英文查询词、包含/排除信号与 note；必要时在 `tests/test_keywords.py` 与 `tests/test_assistant.py` 增加中英文/混合用例；
- 如果新增/修改正式产品行为，请同步更新 `docs/product/` 或 `docs/engineering/` 对应正文。

## 行为准则

参与本项目即表示同意遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。对安全问题请走私密渠道，见 [SECURITY.md](SECURITY.md)。

