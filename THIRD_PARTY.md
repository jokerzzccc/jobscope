# 第三方组件与声明

本仓库**不包含**真实采集数据、第三方网站源码、第三方仓库副本或登录态。以下仅列依赖/可选工具与参考项目，它们各自保留其许可证与商标权利。

## 运行时依赖（通过包管理器安装，不随仓库再分发）

| 组件 | 用途 | 许可证（以官方发布为准） |
| --- | --- | --- |
| requests | HTTP 客户端 | Apache-2.0 |
| Beautiful Soup 4 | HTML 解析 | MIT |
| openpyxl | Excel 读写 | MIT |
| cryptography | 加密依赖（官方适配器/环境） | Apache-2.0 / BSD-3-Clause |

## 可选 Node 工具（不随仓库再分发）

| 组件 | 用途 | 许可证（以官方发布为准） |
| --- | --- | --- |
| playwright-core | 连接用户授权的 Chrome CDP 会话 | Apache-2.0 |

安装方式：仓库根执行 `npm install`；或设置 `PLAYWRIGHT_CORE` 指向你本机已安装的 `playwright-core` 目录。需要 Node.js 18+ 与可用的 Chrome（用于 `--remote-debugging-port=9333`）。

## 参考/可选协作项目

- **求职舱 / ai-job-app**（https://github.com/kyle-kw/ai-job-app ，MIT）：一个独立的开源 BOSS 直聘岗位采集/导出工具。JobScope **不内嵌其代码**，只支持导入结构兼容的岗位 JSON；也可完全不使用它，导入任意符合白名单的 JSON。
- JobScope 与上述项目无隶属关系，也不代表其对 JobScope 的认可。

## 平台名称与数据

- BOSS 直聘、猎聘、脉脉、领英/LinkedIn、Indeed、Glassdoor、看准网、智联招聘等名称与商标归各自权利人所有；本项目仅作平台/来源标识，不表示背书或合作关系。
- 采集/导入的真实岗位、公司、薪酬、网评等内容由使用者自行取得与使用；公开仓库不附带真实数据。请遵守各平台服务条款、robots 规则与适用法律，不绕过登录、验证码、频率限制或其他访问控制。
- `data/samples/aijob_export_sample.json` 是合成演示数据（`mock-*`、`example.invalid`），其中的公司/岗位/薪资为演示用虚构内容；展示类截图由合成示例数据生成。

## 外部链接

企业官网、官方招聘入口、网评原文等外部链接仅作为来源引用；其内容、可用性与条款由原网站负责。

