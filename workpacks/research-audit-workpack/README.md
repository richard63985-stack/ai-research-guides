# 研报底稿审核工作包

给 Codex / AI agent 使用的轻量文件夹：按业务规则核对报告正文与上传底稿，生成保留原版报告、可定位原文和证据的审核结果网页。

**当前版本：业务规则 R5 · 固定网页模板 v2.1。** 用于研究员自查、合规与质控辅助审核，最终判断由人工确认。

## 怎么开始

1. 在 GitHub 点击 **Code → Download ZIP**，下载并解压；也可以克隆仓库。
2. 在 Codex 中把这个文件夹添加为项目，新建任务，提供报告 Word、同版 PDF、Excel 底稿或它们的本地路径。
3. 说明要审核的内容即可。涉及底稿审核目的的任务，会按 [AGENTS.md](AGENTS.md) 执行完整流程；无需专用提示词或额外配置模型 API。
4. 盈利预测的文件、工作表或正文版本有歧义时，Codex 会确认范围，同时继续可执行的部分。审核完成或阶段交付时，打开本轮 `extraction/report.html`。

用户只需提供材料和业务要求；输入清单、依赖检查、提取、结果填写和网页生成由 agent 处理。

## 网页与审核规则

网页固定为三栏：**问题清单 → 详细说明 → 原版报告**。点击问题，可在原文中高亮并加下划线，查看对应底稿和处理建议。缺少底稿优先展示，盈利预测表问题独立归组，材料规范单列；已有支持和未完成项分别保留。界面采用蓝灰配色。

- 核验客观事实、金额与增速、具体事件及状态、期间、单位和可复算关系。
- 事实支持和材料规范分开：事实有可靠依据，但底稿错放或错标时，可同时给出支持与整理提醒。
- 盈利预测默认只做基础财务逻辑、简单计算和平衡、正文与预测输出的一致性检查。复杂模型推导和预测合理性不默认深入审核。
- 证据限本轮上传材料；原始报告和底稿只读。未执行或读取失败的部分明确列出。

完整口径见 [workpack/RULES.md](workpack/RULES.md)，输入及结果格式见 [workpack/README.md](workpack/README.md)。

## 每次复用同一模板

[report_template.html](workpack/report_template.html) 固定版式和交互；[render.py](workpack/render.py) 校验本轮结果并填入模板。日常审核只填写数据，无需重新编写前端。每轮从当前工作包复制一份，保留与结果配套的版本。

```text
workpack/                通用规则、脚本、模板与合成检查
runs/本轮目录/            本地生成，默认不提交
  workpack/              本轮使用的工作包副本
  case/                  原材料副本与 case.json
  result.json            本轮实际审核结果
  extraction/            材料索引、图片与 report.html
```

生成的网页无需网络或服务器。分享某次审核结果时，要保留该轮 `case/` 与 `extraction/` 的相对结构；单独复制 HTML 会缺少图片和证据。业务结果文件、原材料及人工审核意见不随本仓库公开。

## 运行环境（由 agent 处理）

要求 Python 3.11+ 和 Poppler 的 `pdftoppm`。当前在 macOS、Python 3.12 上运行合成检查；Windows 尚未实机验收。优先复用现有依赖；没有合适环境时，可以在仓库根目录建立虚拟环境：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# macOS 缺少 pdftoppm 时，使用已安装的 Homebrew：
brew install poppler
```

依赖安装需要网络；材料提取和网页生成脚本不发起模型请求。业务判断由你使用的 Codex / agent 执行，其材料处理方式仍由所用平台和机构要求决定。

## 培训怎么演示

可以按“提供材料 → 按规则核验 → 找出缺口 → 点击原文与证据 → 人工复核”的顺序分享。重点展示业务规则、可追溯结果与人工责任。

仓库附带完全虚构的合成材料生成检查，可演示模板和定位功能，无需使用真实客户或研报资料。由 agent 在仓库根目录执行：

```sh
.venv/bin/python workpack/test_synthetic.py
.venv/bin/python workpack/test_template.py --output local-checks/demo
```

第二条命令运行后可打开 `local-checks/demo/extraction/report.html`。演示目录需为新目录；重复演示时换一个目录名。

**该演示的意见由测试程序预设，不是 AI 实际审核结果。** 要展示实际审核过程，应另开任务，由 agent 读取允许使用的材料并填写新结果。合成检查通过只证明提取、校验、定位与套版机制，不证明全文无遗漏或业务准确率。验证范围见 [workpack/BUILD_REPORT.md](workpack/BUILD_REPORT.md)。
