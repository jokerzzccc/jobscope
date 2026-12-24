# data/ · 本地数据目录

这个目录里**只有合成演示数据与示例配置会进入公开仓库**，其余内容都是本机运行数据，已被根目录 `.gitignore` 忽略。

## 会进入公开仓库的文件

| 文件 | 说明 |
| --- | --- |
| `samples/aijob_export_sample.json` | 28 条**合成**岗位（`mock-*` ID、`example.invalid` 链接），用于演示导入、报告和官网适配器测试；不代表真实招聘市场 |
| `company_reviews.example.json` | 网评数据格式示例（空列表）；复制为 `company_reviews.json` 并填入你自己整理的公开摘要 |
| `README.md` | 本说明 |

## 只保留在本机、不要 push 的内容

- `job_scope.db`：真实项目数据库（来自你授权的采集/导入）；
- `browser-profiles/`：专用 Chrome 登录态（可能含 Cookie、历史记录，**最敏感**）；
- `imports/`：求职舱导出、猎聘/脉脉/领英 raw、payload、历史快照与补全数据；
- `company_reviews.json`：你人工整理的真实公司网评摘要（含真实公司/来源）；
- 任何 `.env`、`*.cookies`、令牌或私钥。

## 可选：启用公开网评摘要

代码在 `src/job_scope/reviews.py` 读取 `data/company_reviews.json`；文件不存在时会安全返回空摘要（不影响主流程）。需要时：

```powershell
Copy-Item data\company_reviews.example.json data\company_reviews.json
# 按 example 的结构填入你有权使用的公开摘要与来源链接
```

字段：`updated_at`、`caveat`、`companies[]`；每项含 `key`、`aliases`、`summary`、`sources[]`（`platform`、`title`、`url`、`date`、`sample`、`pros`、`cons`）。网评必须是主观、自选择样本，并保留原始链接和“未独立核实”的口径。

## 可选：启用真实企业性质/官网入口

`ownership.py` 与 `official/registry.py` 中的企业性质、官网入口是我们基于公开信息整理的代码内词典，属于产品逻辑；你可以按自己的调研范围增删，并保留依据链接。

提交前请在仓库根运行 `python scripts\check_public_files.py`（或 `scripts\verify_public.ps1`），确认没有私有数据被暂存。

