# JobScope 文档中心

> 文档只做一件事：让「产品要什么」「技术怎么做」「实际做了什么」互不混淆。  
> 根目录 [README.md](../README.md) 是启动与导航入口；本目录是结构化文档正文。

## 三条阅读路线

| 目录 | 回答的问题 | 不放什么 |
| --- | --- | --- |
| [product/](product/README.md) | 为谁做、解决什么问题、功能范围、数据口径、路线 | 代码实现细节、某次运行日志 |
| [engineering/](engineering/README.md) | 系统架构、数据模型、算法规则、采集实现、接口、测试与安全 | 产品诉求讨论、逐日操作记录 |
| [execution/](execution/README.md) | 本地执行记录的写法、模板与保留约定 | 真实日志（默认本地保存、不提交）、规范性需求（放 product） |

## 目录结构

```text
docs/
├── product/                 产品（规范与范围）
│   ├── 01-定位与范围.md
│   ├── 02-功能与使用流程.md
│   ├── 03-数据口径与边界.md
│   ├── 04-路线与待办.md
├── engineering/             技术实现
│   ├── 01-架构与模块.md
│   ├── 02-数据模型与导入.md
│   ├── 03-分析与规则实现.md
│   ├── 04-采集与补全实现.md
│   ├── 05-看板接口与运行.md
│   ├── 06-测试质量与安全合规.md
│   └── 07-MCP服务与AI客户端接入.md
├── execution/               执行记录的公开规范与模板
│   ├── README.md
│   ├── TEMPLATE.md
│   └── local/               你的本地真实日志（已 .gitignore，不提交）
├── open-source/             开源发布边界、不能 push 的内容、发布检查清单
└── assets/                  可公开的合成演示截图
```

带真实样本数字的历史稿、旧版方案与真实执行日志仅保存在本地 `docs/private/` 或 `history/`，已被 `.gitignore` 排除，不作为公开规格。

## 配套资料在哪里

- 使用命令、启动、安装与常见问题：[根 README](../README.md)
- 合成演示数据：`data/samples/aijob_export_sample.json`
- 产品入口（AI 客户端侧）：`src/job_scope/mcp_server.py`、`skills/jobscope/SKILL.md`、`packages/dsh-jobscope-mcp/`、`integrations/`
- 本地真实数据与运行产物：在你自己的 `data/` 与 `output/` 下（通常不提交；边界见 [open-source](open-source/README.md)）
- 入门截图：`docs/assets/`（由合成示例数据生成）

## 维护约定

1. 新产品需求/口径变更写进 `product/`；实现方式变更写进 `engineering/`；每次可复现的操作与结论追加到本地的 `execution/local/`。
2. 公开文档只保留规范与实现说明；真实运行数字、公司名单、报告、执行日志和截图数据默认只在本地保存。
3. 文档中的数据数字若与运行结果不一致，以数据库快照和生成文件为准，并回写更新（这些快照默认不入库）。
4. 所有外部平台登录由用户本人在专用浏览器完成；文档、代码与提交中不得记录密码、验证码、Cookie 内容或招聘者个人隐私。
5. 提交前阅读 [开源发布边界](open-source/README.md) 与 [发布检查清单](open-source/RELEASE_CHECKLIST.md)。
