# 轻量研报底稿审核工作包

给已有 AI agent 的本地工作目录。业务规则在 RULES.md；agent 从 AGENTS.md 开始。凡任务目的是实际审核底稿、核验研报或报告自查，均按用户请求的范围执行既定流程；输入清单、提取和网页生成由 agent 完成，用户无需专用提示词。两支脚本负责提取、校验和静态展示，业务判断由 Codex 执行，不另接模型 API。

## 输入与运行

一个 case 对应一篇报告的一版材料，Word 为正式正文，PDF 用于版面与差异核查。agent 将本轮材料的副本放入单独的 case 目录；case.json 的 files 只列本轮材料，相对路径不得越界。盈利预测文件和 sheets 由用户明确选择；已识别文件但工作表待选择时 sheets 填 []，提取器标为 pending 并跳过其内容；未提供预测文件时 forecast 填 null。普通底稿仍正常提取，待确认范围和未审核事实在阶段网页中显式保留。

```json
{"case_id":"虚构星河公司","word":"report.docx","files":["report.docx","report.pdf","evidence.xlsx","forecast.xlsx"],"forecast":{"file":"forecast.xlsx","sheets":["预测"]}}
```

使用 Python 3.11 或更新版本（文件哈希功能要求），依赖见根目录 requirements.txt；PDF 页面渲染另需 Poppler 的 pdftoppm。优先复用 agent 环境中已有依赖，否则按根目录 README 安装。以下使用项目虚拟环境，也可以由 agent 将 PY 指向已具备依赖的解释器：

```sh
# 由 agent 设置实际项目位置，并为每轮选择一个尚不存在的目录：
AUDIT_PROJECT="/absolute/research-audit-workpack"
PY="$AUDIT_PROJECT/.venv/bin/python"
AUDIT_RUN="$AUDIT_PROJECT/runs/本轮目录"
mkdir -p "$AUDIT_PROJECT/runs"
mkdir "$AUDIT_RUN"
cp -R "$AUDIT_PROJECT/workpack" "$AUDIT_RUN/workpack"
# agent 将材料副本和 case.json 放入本轮 case/ 后提取：
"$PY" "$AUDIT_RUN/workpack/prepare.py" "$AUDIT_RUN/case" "$AUDIT_RUN/extraction"
# agent 实际审核并填写本轮 result.json 后套用固定模板：
"$PY" "$AUDIT_RUN/workpack/render.py" "$AUDIT_RUN/case" "$AUDIT_RUN/extraction" "$AUDIT_RUN/result.json"
```

以上命令由 agent 执行，用户只需提供材料和审核要求。`runs/` 不存在时先建立；`mkdir` 报目录已存在时另选新轮次，不继续写入旧轮次。输出目录必须与 case 目录分离，每轮使用新目录；拒绝覆盖非空提取目录或已有 HTML。脚本不会重算、保存原 Excel；结束与渲染时核验原文件及 case.json 的 SHA-256。

固定版式与交互的通用源文件是项目 `workpack/report_template.html`；`render.py` 始终读取与自身同目录的模板，校验并填入本轮数据，生成不依赖网络或服务的静态页面。每轮开始复制当前工作包，日常审核只填写 `result.json`，运行副本中的脚本；不从历史 runs 挑模板。模板或脚本缺失时，从项目当前 workpack/ 补齐配套文件。只有专门的展示优化任务才修改通用模板；旧运行副本保留原版。默认阅读入口是 extraction/report.html。部分审核也使用同一个 render.py 生成阶段网页，无需等待全部范围确认；未执行的检查填 unfinished，不能填业务结论。用户确认范围后新建轮次，保留原阶段结果。具体交付检查见 AGENTS.md。

## 提取结果与定位

- `manifest.json`：原文件名称、哈希、局部错误、局限、全部 locations、正式 Word regions、图片 images。稳定定位基于文件序号及 XML 部件/段落、sheet!坐标、PDF page。files 列表变化后 ID 可能改变，不混用不同轮次结果。
- `INDEX.md`：Word 区域与图片索引。Excel 的完整有效单元格、合并区、格式、公式和缓存值见 manifest。数值不是 Excel 完整格式化显示；单位和期间要结合相邻行列确认。`cache_missing=true` 代表无公式缓存，不能当零。
- `assets/`：Word 内嵌媒体、Excel 每次图片锚定原图、PDF 页面预览。Excel 锚点行列为 OOXML 的零起始值，显示坐标需要加一。保留重复引用，不默认 OCR 或切片。
- Word XML 按顺序保留段落（含表格单元格、页眉页脚与文本框），空段落也用于对象覆盖。页码、表格视觉结构、浮动对象、修订、域、SmartArt/OLE 需要对照 PDF/原应用。PDF 预览不代表已查看，也不代表版本相同。
- Excel 图表、背景图/VML 或其他非标准 drawing 图片可能需要原应用查看；提取器不宣称覆盖所有嵌入对象。`.xls` / `.pptx` 不支持，局部记录技术未完成。

## result.json 约定

`result.example.json` 是虚构格式示例，ID 必须替换为本轮 manifest 中的真实 ID，不能直接当审核结果。scope/model/memory_visibility 是非空文本，tokens 为实际非负整数或“未知”，limitations 为字符串数组。

`coverage` 每个 region_id 恰有一条：status 为 facts、excluded、no_facts、unfinished；fact_ids 为本区域事实 ID，reason 写排除/无事实/未完成原因。事实的 region_ids 与该表双向一致。`image_reviews` 每个 image_id 恰有一条，status 为 complete、partial、unreadable、unfinished，reason 写实际查看情况。

`facts` 包含 id、text、region_ids、technical_status、conclusion、references、reason、calculation、material_issues、suggestion。technical_status 为 complete 时，conclusion 只允许支持、不一致、证据缺失、无法判断；unfinished 时 conclusion 必须为 null。material_issues 为规范问题字符串数组，支持与规范错误可以并存。calculation 和 suggestion 可为空字符串。

### 展示分类与直白提示

模板 v2.1 上层仅区分“待处理”和“已有支持”；有未完成核验项时额外显示“尚未审核”。待处理内依次为缺少底稿、事实或数据不一致、盈利预测表、需要人工确认、材料规范，每条记录只归一组，数字可汇总为记录数，不代表独立错误数。分类使用既有结论及 material_issues，不根据理由关键词推断。支持但材料有误时进入材料规范；其他问题同时带规范提醒时保留原问题组，并在详情完整显示提醒。未覆盖范围单独在页首提示。预测表分组来自forecast_issues及其affected_fact_ids明确关联，历史assumption_reminders也归此组；不靠公司名、关键词或引用了预测文件就猜测归类，缺少底稿和技术未完成仍保留在各自分组。

新审核对每条证据缺失项填写 `display_summary` 和 `display_action`（旧结果可省略），分别用直白的一句话说明“缺什么”和“补什么／怎么改”，均为非空文本。例如 `"display_summary":"缺少所述耐久次数的原始证明。"`、`"display_action":"请补原始测试记录或披露；现有文章只转述研报。"`。不得新增判断或把尚未查看写成已确认缺失。保留 text、reason、suggestion 和证据；旧结果缺这两个字段时仍能生成页面，使用现有建议或通用补证提示。关键判断与证据缺口直接展示；较长计算和补充核验项可展开。

### 盈利预测基础范围

新审核遵循RULES第8节，只做基础财务逻辑、直接计算与正文／预测表一致性检查；scope或limitations写明范围，assumption_reminders默认空数组。旧的深入分析记录只归类留存，不自动重判或删除；新规则效果须通过新的审核验证。

### 原文高亮定位

事实可增加 `original_spans`，每项为 `{"region_id":"本事实的区域ID","quote":"逐字复制的原文片段"}`；片段须在该区域唯一出现。同一段重复出现时加 `start`，表示 Python `source.index(...)` 一类方法得到的从零开始字符位置；中文、标点和表情各按 Unicode 字符计算。渲染器验证 `source[start:start + len(quote)] == quote`，有误则拒绝生成，不能用近似词猜位置。

一句多问题、同一问题涉及多处原文时，直接在对应事实中列多个片段，不增加业务拆分要求。`region_id` 必须属于本事实的 `region_ids`。无法确认精确片段时用空数组，文字补充仅定位相关段落/单元格，PDF能可靠对齐整个区域时框出对应段落。兼容未填写此字段的旧结果：只有完整事实文字在所有关联区域中唯一出现时才自动高亮，否则退回区域定位。页眉、页脚和相同文字的其他段落互不串位。

每条 references 为 `{"location_id":"本轮真实位置ID","viewed":true}`，支持必须有引用；引用图片必须实际查看且可读。forecast_issues、assumption_reminders、version_differences 分开保存，每项包含 text 和 references。forecast_issues 另需 affected_fact_ids 数组，只列实际受影响的事实ID；无正文关联时填[]并说明仅属底稿内部问题。关联事实不能判支持，渲染校验会拒绝这种自相矛盾；校验器不自动判断遗漏的影响关系。即使没有问题也保留空数组。

页面默认左侧为问题清单，中间为独立的详细说明，右侧展示上传 PDF 的原版页面，保留分页、栏位、字体、图表及表格。列表与详情不再上下挤在同一窄栏；提供上一项／下一项，窄屏使用清单／详情／原文切换。点击意见更新详情，并在原页上高亮并加下划线；支持适宽、放大及缩小，标记随页面同比例缩放。界面固定为深蓝、灰白，支持状态也不使用绿色；原文件自己的颜色保持原样。文字补充保留为辅助核对入口。

PDF定位只忽略空白和全半角排版差异，以唯一对应的段落、表格行和相邻文字定位，重复数字必须有文字上下文，不按数值的出现次数猜配。跨页文字被页眉页脚打断、扫描页、旋转文字、Word/PDF不一致或存在多处候选时，无法可靠对齐就不绘制标记，明确提示可查看文字补充。没有PDF预览时明确显示原版不可用，保留阶段交付；定位失败不改变业务结论。HTML 全部文本转义、无外部脚本/CDN，图片限已验证位图；不嵌入可执行 SVG。文件移动后应保持 case 与提取目录相对位置或重新渲染。

格式校验不验证业务真实性、证据独立性、视觉已查看声明或计算正确性；这些由审核 agent 和人工负责。未可靠提取的内容须明确未覆盖，不能根据成功部分宣称全文审核完成。
