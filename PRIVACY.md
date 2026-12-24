# 隐私与数据处理说明

JobScope 是**本地优先**的岗位调研工具，不是 SaaS 服务，也不包含遥测/埋点/广告 SDK。

## 默认不联网存储什么

- **本机 SQLite**：`data/job_scope.db`，保存你导入/采集的岗位样本、项目、官网来源状态与批次记录；
- **本机文件**：`data/imports/`、`data/company_reviews.json`、`output/` 下的报告与导出；
- **浏览器登录态**：只存在你自己的专用 Chrome profile（例如 `data/browser-profiles/`），本产品不读取或导出 Cookie 内容；
- **代码与公开数据**：只有 `data/samples/aijob_export_sample.json` 是随仓库分发的**合成演示数据**（mock ID、`example.invalid` 链接）；真实岗位数据不随仓库公开。

## 不保存什么

- 不询问/不保存平台账号密码、验证码；
- 不导入简历、投递记录、AI 匹配/招呼语、招聘者姓名/联系方式等个人字段（导入白名单会丢弃它们）；
- 不保存完整 Cookie/令牌；登录态由用户自己的浏览器管理；
- 不把数据库、采集原始数据、历史报告、真实网评摘要上传到任何服务器。

## 可选的外部 AI 模型

默认使用本地词典/规则规划器，**不调用外部模型、不需要 API Key**。

只有管理员显式设置 `JOB_SCOPE_LLM_BASE_URL`、`JOB_SCOPE_LLM_API_KEY`、`JOB_SCOPE_LLM_MODEL` 时，「AI 调研助手」才会把**你输入的岗位需求文本**发送给该 OpenAI 兼容接口，用于补全搜索词和备注。不会发送数据库、Cookie、简历或采集数据。使用第三方模型时，该服务方的隐私政策由你自行评估；不配置即完全离线。

## 数据主体与删除

- 你的本地数据完全由你控制：删除 `data/job_scope.db`、`data/imports/`、`data/browser-profiles/`、`data/company_reviews.json`、`output/` 即可清除本机数据；
- 平台公开的岗位/公司/薪酬信息可能涉及第三方，不要重新发布超出平台条款或个人权益范围的原始数据；
- 公开网评/面经摘要仅作为主观线索，保留来源链接并标注未独立核实；不要上传他人个人信息。

更完整的开源发布边界见 [docs/open-source/README.md](docs/open-source/README.md)。

