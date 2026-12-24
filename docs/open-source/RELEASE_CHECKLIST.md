# 公开发布前检查清单（Pre-push Checklist）

> 本清单只针对**公开** GitHub/Git 仓库。私有仓库不需要照此执行，但请同样不要把凭据放进提交。

## A. 仓库决定（发布前）

- [ ] 确认开源许可证：当前暂用 **MIT**（`LICENSE` 版权人写的是 `JobScope contributors`）；如要署你的姓名/GitHub ID 或改用 Apache-2.0，在 init/push 前修改 `LICENSE` 及 README 徽章；
- [ ] 确认产品名称不再与现有项目/商标冲突（公开前可快速搜索 `JobScope`、`岗位调研台` 与 GitHub 同名项目）；
- [ ] 设置 GitHub 仓库主页：描述、topics、许可证、README；开启 **Private vulnerability reporting**；
- [ ] 在 `SECURITY.md` / `CODE_OF_CONDUCT.md` 填可信的公开维护者联系方式（建议只用 GitHub 私密渠道/仓库主页，不要写私人邮箱）；
- [ ] 确认贡献者/作者名单与 `THIRD_PARTY.md` 中的第三方说明准确。

## B. 本地清理与扫描

- [ ] `git status --short --ignored`：确认私有目录都是 `!!` ignored，没有被 `??` 或 `A`；
- [ ] `git ls-files -s` / `git ls-files --others --exclude-standard`：人工看一遍文件名，确认没有 `browser-profiles`、`job_scope.db`、`imports`、`output`、`tech`、`private`、`history`、`archive`、`local`；
- [ ] `python scripts/check_public_files.py` 输出 `OK`（0 findings）；
- [ ] 搜索是否还有个人绝对路径/用户名/公司内部信息/真实邮箱：检查 `git grep -n -E "D:\\\\dev-joker|C:\\\\Users|/Users/|dev-joker|ClaudeCode"`；
- [ ] 检查文件体积与大二进制：`git ls-files -s | ...` 或 `git count-objects -vH`，确认没有 350MB 的 profile、数据库、.venv、下载产物；
- [ ] 检查截图：`docs/assets/` 中每张图都由**合成示例数据**生成，不含浏览器标签页/账号/真实岗位列表；
- [ ] 检查测试/文档链接：`python scripts/check_public_files.py` 不检查链接；可运行文档链接检查（如有）或人工打开 `README.md` 里所有链接。
- [ ] 确认 `scripts/local/`（含本机 DSH bundle 与真实导出脚本）未被提交；只提交 `packages/dsh-jobscope-mcp/` 的模板。

## C. 功能验证

- [ ] `powershell -ExecutionPolicy Bypass -File scripts\verify.ps1`（或 `PYTHONPATH=src python -m unittest discover -s tests -v`）全绿；
- [ ] 在一个**干净副本**中验证：

```powershell
git clone <clean-local-repo> $env:TEMP\jobscope-clean
cd $env:TEMP\jobscope-clean
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

- [ ] 启动 `scripts\web.ps1`，首次打开无项目时点击「先看示例数据」能加载 28 条合成示例并显示总览；能进入「AI 调研助手」，输入例如 `帮我在成都找 20K 以上的 AI 全栈岗位，外企优先` 得到中英文搜索词；
- [ ] 确认干净副本不会自动创建/读取你的真实 `data/` 与 `output/`（本机默认路径由 `JOB_SCOPE_DATA_DIR`/`JOB_SCOPE_OUTPUT_DIR` 覆盖；干净克隆使用自己的目录）；
- [ ] `requirements.txt` 安装通过，Node 可选依赖在 `package.json` 中声明，且 `PLAYWRIGHT_CORE` 默认不再有个人路径。

## D. 创建远程并推送

> 只在确认上面都完成后执行；首次推送建议先建 **空仓库**，不要用 "Add a README/.gitignore/License" 初始化，避免额外合并提交。

```powershell
# 在仓库根目录
git remote add origin https://github.com/<you>/<repo>.git
git remote -v   # 确认 URL 正确、不含 token
git push -u origin main
```

- [ ] 如果使用 HTTPS + PAT，**不要把 token 写进 remote URL / 脚本 / 命令历史**；使用 Credential Manager、SSH key 或 GitHub CLI 登录；
- [ ] 推送后打开 GitHub 页面，确认提交的文件树与本地 `git ls-files` 一致；检查 Actions 是否通过；
- [ ] 打开 GitHub Secret scanning / Dependabot（如可用），设置 branch protection（如适合）；
- [ ] 给仓库添加 topics（如 `job-search`, `job-market-research`, `ai-agent`, `python`, `playwright` 等），填写 About 链接。

## E. 如果曾误提交敏感内容

1. 立刻**撤销/轮换**对应凭据（Cookie 失效可在平台退出登录/清浏览器数据；Token/API Key 立即 revoke）；
2. 不要只做一次删除后继续 push——历史仍会保留。用 `git filter-repo`（推荐）或 BFG 清理所有分支/标签/缓存后，协调 force-push；
3. 删除 GitHub 上的 fork/缓存/Release 附件/PR 引用；
4. 在安全/隐私允许范围内通知受影响的平台或合作方，复盘原因并在 `.gitignore`/检查脚本中补规则。

## F. 给使用者的公开仓库默认值

- 仓库不要附带真实 `data/` 数据库、真实报告或浏览器 profile；
- 真实数据只留本地；公开仓库只含合成示例与示例配置；
- 首次运行可用 UI「先看示例数据」或导入 `data/samples/aijob_export_sample.json`；
- 平台采集需要你本人登录并遵守各平台规则；不要把这套脚本用于批量转售数据、绕过风控或骚扰。
