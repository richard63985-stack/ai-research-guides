# 研究员 AI 工作流：技能、工作包与上手教程

这里是面向证券与行业研究员的公开 AI 工具合集，统一收录此前分散在多个仓库中的可安装技能（Skills）、独立工作包（Workpacks）与上手教程（Tutorials）。

选一个任务，把对应目录或教程连同自己的材料交给 AI，按步骤完成首轮再做核对。所有示例均为虚构，不含任何客户信息、订阅内容或私人资料库。

---

## 仓库结构

```text
ai-research-guides/
├── skills/                          # 可安装的 Agent Skills（支持 Codex / Antigravity / Claude Code）
│   ├── write-research-commentary/   # 点评段子写作（原 C04）
│   ├── earnings-report-workpaper/   # 财报点评报告与证据底稿（原 C05）
│   ├── roadshow-prep/               # 路演多方观点模拟（原 C07）
│   └── wechat-history-research/     # 公众号历史研究与观点库
├── workpacks/                       # 带脚本、模板与规则的完整工作包
│   ├── research-audit-workpack/     # 研报底稿审核工作包（原 C06）
│   └── investment-research-wiki/    # 投研 Wiki 定制引导、整理规则与万得 API 接入指南
└── tutorials/                       # 纯文档上手教程与提示词（原 C03 / C08 / C09 / C10）
```

---

## 一、可安装技能（`skills/`）

| 技能目录 | 对应案例 | 用途与说明 |
| :--- | :--- | :--- |
| [write-research-commentary](skills/write-research-commentary/README.md) | C04 点评段子写作 | 初始化研究方向与文风，先讨论观点再成稿，支持归档与写作经验持续积累 |
| [earnings-report-workpaper](skills/earnings-report-workpaper/README.md) | C05 财报点评与底稿 | 撰写中文上市公司财报点评，保护既有 Word 模板，生成逐句对应的四表 Excel 截图底稿 |
| [roadshow-prep](skills/roadshow-prep/README.md) | C07 路演多方观点准备 | 先联网研究背景，再围绕核心投资分歧模拟买方交流、追问与复盘 |
| [wechat-history-research](skills/wechat-history-research/README.md) | 扩展工具 | 公众号历史文章归档、Excel 总览、逐篇 Markdown、观点数据库与研究报告生成 |

每个技能目录下均包含 `SKILL.md` 与 `README.md`，可以直接把对应目录复制到你的 Agent 技能目录，或让 AI 读取其 `README.md` 按所用工具完成安装。

---

## 二、独立工作包（`workpacks/`）

| 工作包目录 | 对应案例 | 用途与说明 |
| :--- | :--- | :--- |
| [research-audit-workpack](workpacks/research-audit-workpack/README.md) | C06 底稿审核 | 核对研报正文与底稿证据，输出结构化发现项与定位网页 |
| [investment-research-wiki](workpacks/investment-research-wiki/README.md) | C09 进阶完整版 | 面向 Windows + Codex 的投研 Wiki 定制引导、整理规则模板与万得 API 接入指南（详见 [START-HERE.md](workpacks/investment-research-wiki/START-HERE.md)） |

---

## 三、上手教程与提示词（`tutorials/`）

| 案例 | 入口 | 用途与说明 |
| :--- | :--- | :--- |
| C02 AI 使用技巧 | [grilling 上游技能](https://github.com/mattpocock/skills/tree/main/skills/productivity/grilling) · 本页下方三段提示词 | 追问需求、双向钢人、固定工作规则；提示词无需安装即可使用 |
| C03 知识星球研究助手 | [完整教程](tutorials/C03-zsxq.md) · [官方接入工具](https://github.com/unnoo/zsxq-skill) | 用本人账号读取指定范围，整理重点、署名观点与研究线索 |
| C08 服务记录管理与导出 | [完整教程](tutorials/C08-service-ledger.md) | 对话录入、持久保存、跟进清单，按既有 Excel 模板导出 |
| C09 个人知识库 Wiki（基础版） | [完整教程](tutorials/C09-personal-wiki.md) | 将材料整理成可追溯、可检索、可持续更新的知识库（完整工作包见 [investment-research-wiki](workpacks/investment-research-wiki/README.md)） |
| C10 报告蒸馏与方法复用 | [完整教程](tutorials/C10-report-distillation.md) | 从既有报告提取研究方法、固化规则，用新材料验证并复用于写作 |

> 说明：原 C01 微信聊天记录总结已撤出，编号保留。

---

## 怎样开始

1. **选一个任务**：新手建议先从服务记录（C08）或点评段子（C04）开始；已有资料库的同事可以直接从投研 Wiki（`workpacks/investment-research-wiki`）或报告蒸馏（C10）入手。
2. **把对应教程或技能说明交给 AI**：能读网页的 AI 可直接读本仓库链接；读不到时点文件页的 Raw 复制全文，或直接下载仓库到本地。
3. **用少量材料跑完首轮并核对结果**：确认格式、口径和落盘路径符合预期后，再扩大使用范围。

### 通用启动提示词

```text
请读取这个案例教程或技能说明的全文：[粘贴具体链接，或附上文件]。
我要用自己的材料做起来。目标是：[填写目标]；材料位置是：[填写目录或附件]；结果保存到：[填写位置]。
先核对说明和我的实际环境，复用现有文件与工具。能够直接查明的信息请自行查明，只向我询问真正缺少的关键输入。
按步骤完成一轮小规模实际任务，保存结果并按检查项核对。中间遇到无法读取、无法保存或权限不足，请说明已完成范围和具体缺口。
最后告诉我打开哪个文件、怎样检查，以及明天继续使用时说什么。
```

---

## C02：三个可直接使用的提示词

### 1. 用追问把任务说清楚

```text
我想做：[描述任务]。请先通过追问帮我把目标、使用者、输入、交付物和完成标准说清楚。
先查现有材料中能查明的事实。每轮只问前提已经明确的问题，给出你的建议和理由；依赖我上一轮回答的问题留到下一轮。
发现我的想法有冲突或遗漏时直接指出。我们达成一致后，给我一份可执行的任务说明，等我要求执行时再开始。
```

需要安装版可使用 [grilling](https://github.com/mattpocock/skills/tree/main/skills/productivity/grilling)。

### 2. 用双向钢人检查自己的判断

```text
我的想法是：[描述自己的判断和背景]。
先重述我真正需要判断的问题，再分别提出支持和反对这个想法的最强论证。用证据区分事实、推断和价值取舍；双方证据不对等时如实说明。
找出最可能改变结论的关键变量，只问我一个最关键的问题，等待回答。之后给出你的判断、成立条件和下一步行动。
```

### 3. 把反复强调的要求写成规则

```text
请总结我们已经确认、以后还会重复使用的工作要求，并与当前项目已有规则核对。
只保留会影响工作方式和验收的规则，包括输出风格、证据要求、文件位置、如何检查结果和哪些情况需要问我。
如果当前工具支持项目规则文件，就在其实际支持的位置更新；否则生成一份我每次可以附上的规则文档。
保留已有有效规则，冲突处单独列出。不要把本次任务的临时数据、样例答案或账号信息写成长期规则。
```

---

## 仓库整合说明

原独立公开仓库（`write-research-commentary`、`earnings-report-skill`、`research-audit-workpack`、`roadshow-prep`、`wechat-history-research`、`investment-research-wiki-guide`）已于 2026-12-08 统一合并至本仓库维护，原独立仓库仅保留归档只读状态。
