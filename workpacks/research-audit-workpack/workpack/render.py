#!/usr/bin/env python3
"""校验 agent 结果并渲染静态报告；不产生业务判断。"""
import argparse, html, json, os
from pathlib import Path
from urllib.parse import quote
from prepare import bounded, sha

CONCLUSIONS = {'支持', '不一致', '证据缺失', '无法判断'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def fields(obj, keys):
    require(isinstance(obj, dict), '应为对象')
    require(all(k in obj for k in keys), f'缺少必填字段：{keys}')

def strings(values):
    require(isinstance(values, list) and all(isinstance(x, str) for x in values), '应为字符串数组')

def unique(rows, key):
    require(isinstance(rows, list), f'{key} 集合应为数组')
    found = {}
    for row in rows:
        fields(row, [key])
        require(isinstance(row[key], str) and row[key] and row[key] not in found, f'无效或重复 ID：{row.get(key)}')
        found[row[key]] = row
    return found

def validate(result, manifest, case, extraction):
    fields(result, ['scope', 'model', 'tokens', 'memory_visibility', 'limitations', 'coverage', 'image_reviews', 'facts', 'forecast_issues', 'assumption_reminders', 'version_differences'])
    for k in ('scope', 'model', 'memory_visibility'):
        require(isinstance(result[k], str) and result[k].strip(), f'{k} 必须为非空文本；未知请填未知')
    require(result['tokens'] == '未知' or (type(result['tokens']) is int and result['tokens'] >= 0), 'tokens 只能是未知或实际非负整数')
    strings(result['limitations'])
    require(manifest.get('source_unchanged') is True, '源文件哈希未通过')
    for name, digest in manifest['source_hashes'].items():
        p = bounded(case, name)
        require(p.is_file() and sha(p) == digest, f'源文件不存在或已改变：{name}')
    files = unique(manifest['files'], 'id')
    locations = unique(manifest['locations'], 'id')
    regions = unique(manifest['regions'], 'id')
    images = unique(manifest['images'], 'id')
    for f in files.values():
        bounded(case, f['name'])
    for row in locations.values():
        require(row['file_id'] in files and isinstance(row['locator'], str), '材料位置文件无效')
        if 'asset' in row:
            require(bounded(extraction, row['asset']).is_file(), '提取图像不存在')
    for row in images.values():
        require(row['id'] in locations and row['path'] == locations[row['id']].get('asset'), '图像索引无效')
        require(bounded(extraction, row['path']).is_file(), '图像文件不存在')
    reviews = unique(result['image_reviews'], 'image_id')
    require(set(reviews) == set(images), '每张图片必须有且仅有一条查看记录')
    for row in reviews.values():
        fields(row, ['status', 'reason'])
        require(row['status'] in {'complete', 'partial', 'unreadable', 'unfinished'}, '无效图片状态')
        require(isinstance(row['reason'], str) and bool(row['reason'].strip()), '图片查看需说明')
    def refs(rows):
        require(isinstance(rows, list), 'references 应为数组')
        seen = set()
        for ref in rows:
            fields(ref, ['location_id', 'viewed'])
            lid = ref['location_id']
            require(isinstance(lid, str) and lid in locations and lid not in seen, '引用不存在或重复')
            seen.add(lid)
            require(ref['viewed'] is True, '正式引用必须声明实际查看')
            if lid in images:
                require(reviews[lid]['status'] in {'complete', 'partial'}, '引用图像未查看或不可读')
    facts = unique(result['facts'], 'id')
    for row in facts.values():
        fields(row, ['text', 'region_ids', 'technical_status', 'conclusion', 'references', 'reason', 'calculation', 'material_issues', 'suggestion'])
        for k in ('text', 'reason', 'calculation', 'suggestion'):
            require(isinstance(row[k], str), f'{k} 应为文本')
        require(row['text'].strip() and row['reason'].strip(), '原文和理由不能为空')
        for k in ('display_summary', 'display_action'):
            if k in row:
                require(isinstance(row[k], str) and row[k].strip(), f'{k} 应为非空文本')
        strings(row['material_issues'])
        strings(row['region_ids'])
        require(row['region_ids'] and set(row['region_ids']) <= set(regions), '事实正文区域无效')
        require(row['technical_status'] in {'complete', 'unfinished'}, '技术状态无效')
        if row['technical_status'] == 'unfinished':
            require(row['conclusion'] is None, '技术未完成不得填业务结论')
        else:
            require(isinstance(row['conclusion'], str) and row['conclusion'] in CONCLUSIONS, '业务结论无效')
        refs(row['references'])
        if row['conclusion'] == '支持':
            require(row['references'], '支持必须有实际证据引用')
    for row in facts.values():
        original_targets(row, regions)
    coverage = unique(result['coverage'], 'region_id')
    require(set(coverage) == set(regions), '每个正文区域必须有且仅有一条覆盖记录')
    for rid, row in coverage.items():
        fields(row, ['status', 'fact_ids', 'reason'])
        require(row['status'] in {'facts', 'excluded', 'no_facts', 'unfinished'}, '区域状态无效')
        strings(row['fact_ids'])
        require(len(row['fact_ids']) == len(set(row['fact_ids'])), '区域事实 ID 重复')
        require(set(row['fact_ids']) <= set(facts), '区域引用事实不存在')
        require(isinstance(row['reason'], str), '区域理由应为文本')
        if row['status'] == 'facts':
            require(row['fact_ids'], 'facts 区域必须关联事实')
        else:
            require(row['reason'].strip(), '排除/无事实/未完成必须说明理由')
        if row['status'] in {'excluded', 'no_facts'}:
            require(not row['fact_ids'], '排除/无事实区域不能关联事实')
        for fid in row['fact_ids']:
            require(rid in facts[fid]['region_ids'], '区域与事实必须双向关联')
    for fid, fact in facts.items():
        for rid in fact['region_ids']:
            require(fid in coverage[rid]['fact_ids'], '事实未被正文覆盖清单关联')
    for key in ('forecast_issues', 'assumption_reminders', 'version_differences'):
        require(isinstance(result[key], list), f'{key} 应为数组')
        for row in result[key]:
            fields(row, ['text', 'references'])
            require(isinstance(row['text'], str) and row['text'].strip(), '问题文本不能为空')
            refs(row['references'])
            if key == 'forecast_issues':
                fields(row, ['affected_fact_ids'])
                affected = row['affected_fact_ids']
                strings(affected)
                require(len(affected) == len(set(affected)), '受影响事实 ID 重复')
                require(set(affected) <= set(facts), '受影响事实不存在')
                require(all(facts[fid]['conclusion'] != '支持' for fid in affected), '明确预测问题影响的事实不能仍标支持')
    return locations, files

def original_targets(fact, regions):
    """精确片段逐字验证；旧结果只允许唯一全文匹配，否则保留区域定位。"""
    targets = []
    if 'original_spans' in fact:
        spans = fact['original_spans']
        require(isinstance(spans, list), 'original_spans 应为数组')
        for span in spans:
            fields(span, ['region_id', 'quote'])
            rid, text = span['region_id'], span['quote']
            require(rid in fact['region_ids'], '原文片段必须属于本事实关联区域')
            require(isinstance(text, str) and text.strip(), '原文片段不能为空')
            source = regions[rid]['text']
            start = span.get('start')
            if start is None:
                start = source.find(text)
                require(start >= 0 and source.find(text, start + 1) < 0, '原文片段不存在或不唯一；请提供准确片段或 start')
            require(type(start) is int and start >= 0 and source[start:start + len(text)] == text, '原文片段与指定位置不一致')
            targets.append({'region_id': rid, 'start': start, 'end': start + len(text), 'quote': text})
    else:
        matches = []
        for rid in fact['region_ids']:
            source, text = regions[rid]['text'], fact['text']
            start = source.find(text)
            while start >= 0:
                matches.append({'region_id': rid, 'start': start, 'end': start + len(text), 'quote': text})
                start = source.find(text, start + 1)
        if len(matches) == 1:
            targets = matches
    found = {t['region_id'] for t in targets}
    return targets + [{'region_id': rid, 'start': None, 'end': None, 'quote': None} for rid in fact['region_ids'] if rid not in found]


def compact_text(text):
    return ''.join(chr(ord(c)-0xFEE0) if '\uff01' <= c <= '\uff5e' else c for c in text if not c.isspace())


def pdf_index(manifest, case):
    """只读 PDF 字符坐标，沿用已提取的原页图片；失败不伪造标注。"""
    pages, chars, notes = {}, [], []
    previews = {r['id'] for r in manifest['images'] if r.get('page')}
    for file in manifest['files']:
        if Path(file['name']).suffix.lower() != '.pdf':
            continue
        try:
            import pdfplumber
            with pdfplumber.open(bounded(case, file['name'])) as doc:
                for number, page in enumerate(doc.pages, 1):
                    lid = f'{file["id"]}:page-image:{number}'
                    if lid not in previews:
                        chars.append({'text': '\0', 'node': '', 'page': number, 'box': [0, 0, 0, 0]})
                        continue
                    node = f'pdf-{file["id"]}-{number}'
                    pages[lid] = {'node': node, 'page': number, 'width': float(page.width), 'height': float(page.height)}
                    if page.rotation:
                        notes.append(f'{file["name"]} 第{number}页为旋转页面，仅显示原页，不自动标注。')
                        chars.append({'text': '\0', 'node': node, 'page': number, 'box': [0, 0, 0, 0]})
                        continue
                    for char in page.dedupe_chars().chars:
                        # ponytail: 只标可核对的横排文字；旋转文字/扫描图保留原页，待人工定位。
                        if not char.get('upright', True):
                            chars.append({'text': '\0', 'node': node, 'page': number, 'box': [0, 0, 0, 0]})
                            continue
                        for value in compact_text(char['text']):
                            chars.append({'text': value, 'node': node, 'page': number, 'box': [float(char['x0']) / page.width * 100, float(char['top']) / page.height * 100, float(char['x1']) / page.width * 100, float(char['bottom']) / page.height * 100]})
            chars.append({'text': '\0', 'node': '', 'page': 0, 'box': [0, 0, 0, 0]})
        except Exception as exc:
            notes.append(f'{file["name"]}：PDF文字定位不可用（{type(exc).__name__}），可查看原页及文字补充。')
    return pages, chars, notes


def pdf_target(target, regions, locations, chars, pdf_text, word_text):
    """在完整段落/表格行及邻近原文内唯一对齐，绝不按数字出现序号猜测。"""
    import re
    rid = target['region_id']
    source = regions[rid]['text']
    start = target['start'] if target['start'] is not None else 0
    end = target['end'] if target['end'] is not None else len(source)
    text = compact_text(source[start:end])
    if not text or not chars:
        return []
    candidates = []
    rows = list(regions.values())
    index = next(i for i, r in enumerate(rows) if r['id'] == rid)
    pos = locations[rid].get('table_position')
    if pos:
        group = [r for r in rows if locations[r['id']]['locator'].split(':p')[0] == locations[rid]['locator'].split(':p')[0] and (locations[r['id']].get('table_position') or {}).get('table') == pos['table'] and (locations[r['id']].get('table_position') or {}).get('row') == pos['row']]
        prefix = ''.join(r['text'] for r in group[:next(i for i, r in enumerate(group) if r['id'] == rid)])
        candidates.append((''.join(r['text'] for r in group), len(compact_text(prefix + source[:start]))))
    # 邻近段落/单元格用于区分同文与重复数字。正文顺序不吻合时宁可不标。
    left = ''.join(r['text'] for r in rows[max(0, index-2):index])[-80:]
    right = ''.join(r['text'] for r in rows[index+1:index+3])[:80]
    candidates.append((left + source + right, len(compact_text(left + source[:start]))))
    candidates.append((source, len(compact_text(source[:start]))))
    a, b = max(0, start-40), min(len(source), end+40)
    candidates.append((source[a:b], len(compact_text(source[a:start]))))
    if len(text) >= 4 and re.search(r'[^\d\W]', text):
        candidates.append((source[start:end], 0))
    match = None
    for context, offset in candidates:
        context = compact_text(context)
        if not context or not re.search(r'[^\d\W]', context):
            continue  # 纯数字及符号必须有指标/表头等文字上下文。
        at = pdf_text.find(context)
        word_at = word_text.find(context)
        if at >= 0 and pdf_text.find(context, at+1) < 0 and word_at >= 0 and word_text.find(context, word_at+1) < 0:
            begin = at + offset
            if pdf_text[begin:begin+len(text)] == text:
                match = chars[begin:begin+len(text)]
                break
    if not match:
        return []
    lines = []
    for char in match:
        x0, y0, x1, y1 = char['box']
        if not all(0 <= value <= 100 for value in (x0, y0, x1, y1)) or x1 <= x0 or y1 <= y0:
            return []
        last = lines[-1] if lines else None
        if last and last['node'] == char['node'] and abs(last['y'] - y0) < (y1-y0)*.35 and -.2 <= x0-last['right'] <= (y1-y0)*2:
            last['right'] = max(last['right'], x1)
            last['bottom'] = max(last['bottom'], y1)
        else:
            lines.append({'node': char['node'], 'page': char['page'], 'x': x0, 'y': y0, 'right': x1, 'bottom': y1})
    return [{'node': line['node'], 'page': line['page'], 'x': line['x'], 'y': line['y'], 'width': line['right'] - line['x'], 'height': line['bottom'] - line['y']} for line in lines]


def render(result, manifest, case, extraction, output):
    from itertools import groupby
    import base64, hashlib, re
    case, extraction, output = case.resolve(), extraction.resolve(), output.resolve()
    require(output.parent == extraction and output.suffix == '.html' and not output.exists(), 'HTML 必须为提取目录内不存在的 .html 文件')
    locations, files = validate(result, manifest, case, extraction)
    esc = lambda value: html.escape(str(value), quote=True)
    regions = {r['id']: r for r in manifest['regions']}
    region_ids = {rid: f'region-{i}' for i, rid in enumerate(regions)}
    evidence_ids = {lid: f'location-{i}' for i, lid in enumerate(locations)}
    pdf_pages, pdf_chars, pdf_notes = pdf_index(manifest, case)
    pdf_text = ''.join(c['text'] for c in pdf_chars)
    word_text = compact_text(''.join(r['text'] for r in regions.values()))

    def position(lid):
        row = locations[lid]
        locator = row['locator']
        if ':p' in locator and locator.rsplit(':p', 1)[-1].isdigit():
            part, paragraph = locator.rsplit(':p', 1)
            area = '正文' if part == 'word/document.xml' else ('页眉' if 'header' in part else '页脚')
            table = row.get('table_position')
            return f'表{table["table"]} · 第{table["row"]}行第{table["column"]}列' if table else f'{area}第{paragraph}段'
        if locator.startswith(('page:', 'page-image:')):
            return f'PDF 第{locator.split(":")[-1]}页'
        if row.get('anchor'):
            origin = row['anchor'].get('from', {})
            return f'{row.get("sheet", "")} · 第{int(origin.get("row", -1))+1}行第{int(origin.get("col", -1))+1}列图片'
        return locator

    def file_link(fid, label='打开原文件'):
        source = bounded(case, files[fid]['name'])
        if source.suffix.lower() not in {'.docx', '.pdf', '.xlsx', '.xlsm'}:
            return ''
        url = quote(os.path.relpath(source, output.parent), safe='/')
        return f'<a href="{url}" target="_blank" rel="noopener">{esc(label)}</a>'

    def image_tag(row, label):
        asset = bounded(extraction, row['asset'])
        if asset.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'}:
            return '<p class="muted">此图像格式需用本地应用查看。</p>'
        from PIL import Image
        with Image.open(asset) as im:
            im.verify()
        url = quote(row['asset'], safe='/')
        return f'<a class="image-link" href="{url}" target="_blank" rel="noopener" aria-label="放大：{esc(label)}"><img loading="lazy" src="{url}" alt="{esc(label)}"></a>'

    def source_block(region, compact=False):
        lid, text = region['id'], region['text']
        label = position(lid)
        cls = 'source-block' + (' empty-source' if not text else '') + (' cell-source' if compact else '')
        part = locations[lid]['locator'].rsplit(':p', 1)
        short = f'段 {part[-1]}' if len(part) == 2 else label
        return f'<div class="{cls}" id="{region_ids[lid]}" data-region-id="{esc(lid)}" tabindex="-1"><span class="paragraph-label">{esc(short)}</span><span class="source-text">{esc(text)}</span></div>'

    document = []
    def table_key(region):
        loc = locations[region['id']]
        pos = loc.get('table_position')
        return (loc['locator'].split(':p')[0], pos['table']) if pos else (region['id'], None)
    for key, values in groupby(manifest['regions'], table_key):
        group = list(values)
        positions = [locations[r['id']].get('table_position') for r in group]
        tabular = key[1] is not None and len({p['row'] for p in positions}) > 1 and len({p['column'] for p in positions}) > 1
        if tabular:
            columns = [{p['column'] for p in positions if p['row'] == row} for row in dict.fromkeys(p['row'] for p in positions)]
            tabular = all(cols == columns[0] for cols in columns) and not any(re.search(r'gridSpan|[vh]Merge', p.get('cell_xml', '')) for p in positions)
        if not tabular:
            document.extend(source_block(r) for r in group)
            continue
        # ponytail: 仅重建普通矩形表；合并/复杂表按段落阅读，精确版面用 PDF 对照。
        document.append(f'<div class="table-scroll"><table class="source-table"><caption>原文表格 · 表{esc(key[1])}</caption><tbody>')
        for row, values in groupby(group, lambda r: locations[r['id']]['table_position']['row']):
            document.append('<tr>')
            for col, cell in groupby(values, lambda r: locations[r['id']]['table_position']['column']):
                document.append('<td>' + ''.join(source_block(r, True) for r in cell) + '</td>')
            document.append('</tr>')
        document.append('</tbody></table></div>')

    forecast_fact_ids = {fid for row in result['forecast_issues'] for fid in row['affected_fact_ids']}
    entries = []
    for index, fact in enumerate(result['facts']):
        targets = original_targets(fact, regions)
        for target in targets:
            target['pdf_rects'] = pdf_target(target, regions, locations, pdf_chars, pdf_text, word_text)
        category = 'unfinished' if fact['technical_status'] == 'unfinished' else {'证据缺失': 'missing', '不一致': 'issues', '无法判断': 'uncertain', '支持': 'material' if fact['material_issues'] else 'supported'}[fact['conclusion']]
        if category in {'issues', 'uncertain'} and fact['id'] in forecast_fact_ids:
            category = 'forecast'
        entries.append({'key': f'fact-{index}', 'id': fact['id'], 'text': fact['text'], 'status': fact['conclusion'] or '未完成', 'category': category, 'reason': fact['reason'], 'calculation': fact['calculation'], 'suggestion': fact['suggestion'], 'material': fact['material_issues'], 'references': fact['references'], 'targets': targets, 'summary': fact.get('display_summary', ''), 'action': fact.get('display_action', '')})
    by_fact = {e['id']: e for e in entries}
    for key, title in [('forecast_issues', '预测勾稽问题'), ('assumption_reminders', '假设提醒'), ('version_differences', '版本差异')]:
        for index, row in enumerate(result[key]):
            affected = row.get('affected_fact_ids', [])
            entries.append({'key': f'{key}-{index}', 'id': title, 'text': row['text'], 'status': title, 'category': 'forecast' if key in {'forecast_issues', 'assumption_reminders'} else 'issues', 'reason': '', 'calculation': '', 'suggestion': '', 'material': [], 'references': row['references'], 'targets': [t for fid in affected for t in by_fact[fid]['targets']], 'affected': affected})

    groups = [('missing', '缺少底稿', '优先补齐事实依据'), ('issues', '事实或数据不一致', '核对差异并修正'), ('forecast', '盈利预测表', '表内问题及关联的待确认项'), ('uncertain', '需要人工确认', '材料或判断仍有疑问'), ('material', '材料规范', '来源标签与整理提醒'), ('unfinished', '尚未完成审核', '查看原因与未覆盖范围'), ('supported', '已有底稿支持', '未记录其他问题的核验项')]
    items = {key: [] for key, _, _ in groups}
    details, payload = [], []
    for index, item in enumerate(entries):
        targets = [{**t, 'node': region_ids[t['region_id']], 'label': position(t['region_id'])} for t in item['targets']]
        exact = sum(t['start'] is not None for t in targets)
        mapped = sum(bool(t.get('pdf_rects')) for t in targets)
        precision = f'{mapped}/{len(targets)}处已在原版页面定位；文字补充中{exact}处精确片段' if targets else '底稿问题，无对应原文'
        labels = list(dict.fromkeys(t['label'] for t in targets))
        position_label = ' · '.join(labels[:2]) + (f' 等{len(labels)}处' if len(labels) > 2 else '') if labels else '底稿独立检查'
        pages = list(dict.fromkeys(rect['page'] for t in targets for rect in t.get('pdf_rects', [])))
        if pages:
            position_label = '原文第' + '、'.join(map(str, pages)) + '页'
        status_class = 'error' if item['status'] in {'不一致', '证据缺失'} else ('support' if item['status'] == '支持' else 'notice')
        status_label = ('缺少底稿' if item['status'] == '证据缺失' else item['status']) + (' · 材料规范' if item['material'] else '')
        headline = item.get('summary') or ('；'.join(item['material']) if item['category'] == 'material' else item['text'])
        action = item.get('action') or item['suggestion']
        items[item['category']].append(f'<a class="review-item" href="#{item["key"]}" data-select="{item["key"]}" data-category="{item["category"]}"><span class="item-copy"><strong>{esc(headline)}</strong><span class="item-location">{esc(position_label)} · {esc(item["id"])}</span></span></a>')
        details.append(f'<article class="detail-card" id="{item["key"]}" data-detail="{item["key"]}"><div class="detail-heading"><span class="badge {status_class}">{esc(status_label)}</span><span class="muted">{esc(item["id"])}</span></div><h3 class="detail-title">{esc(headline)}</h3>')
        if item['category'] == 'missing':
            details.append(f'<div class="action-note missing-note"><p>{esc(action or "请补充能证明这项表述的原始材料；补齐前不能确认它有底稿支持。")}</p></div>')
        if item['material']:
            details.append(f'<div class="action-note"><h4>{"事实有支持，材料整理需修正" if item["status"] == "支持" else "同时存在材料规范问题"}</h4><p>{esc(chr(10).join(item["material"]))}</p></div>')
        quoted = list(dict.fromkeys(t['quote'] for t in targets if t.get('quote')))
        details.append(f'<section class="detail-section"><h4>{"核验原文" if quoted else "核验内容"}</h4><blockquote>{esc(chr(10).join(quoted) if quoted else item["text"])}</blockquote></section>')
        if item['reason']:
            title = '已有材料与缺口' if item['category'] == 'missing' else '判定依据'
            details.append(f'<div class="detail-section"><h4>{title}</h4><p>{esc(item["reason"])}</p></div>')
        if item['suggestion'] and (item['category'] != 'missing' or item['suggestion'] != action):
            details.append(f'<div class="detail-section"><h4>处理建议</h4><p>{esc(item["suggestion"])}</p></div>')
        details.append(f'<button type="button" class="locate-button" data-locate="{item["key"]}" {"disabled" if not targets else ""}>查看原文位置</button><p class="precision-note">{esc(precision)}</p>')
        if item.get('affected'):
            details.append('<div class="detail-section"><h4>关联正文核验点</h4>' + '、'.join(f'<a href="#{by_fact[fid]["key"]}" data-select="{by_fact[fid]["key"]}">{esc(fid)}</a>' for fid in item['affected']) + '</div>')
        if item['references']:
            details.append('<div class="detail-section"><h4>已查看的底稿</h4>')
            for ref in item['references']:
                lid = ref['location_id']
                details.append(f'<a class="evidence-link" href="#{evidence_ids[lid]}" data-evidence="{evidence_ids[lid]}"><span>{esc(position(lid))}</span><small>{esc(files[locations[lid]["file_id"]]["name"])}</small><span aria-hidden="true">查看证据 ↗</span></a>')
            details.append('</div>')
        else:
            details.append('<p class="muted">本项未记录可展示的证据引用。</p>')
        more = []
        if item['calculation']:
            more.append(f'<h4>计算过程</h4><p>{esc(item["calculation"])}</p>')
        if quoted and '\n'.join(quoted) != item['text']:
            more.append(f'<h4>审核记录中的核验项</h4><p>{esc(item["text"])}</p>')
        if more:
            details.append('<details class="audit-basis"><summary>更多核验信息</summary>' + ''.join(more) + '</details>')
        details.append('</article>')
        payload.append({'key': item['key'], 'category': item['category'], 'material': bool(item['material']), 'targets': targets, 'search': '\n'.join([item['id'], item['text'], '\n'.join(quoted), headline, action, item['reason'], item['suggestion'], '\n'.join(item['material'])])})

    items = [f'<section class="issue-group" data-group="{key}"><button type="button" class="group-toggle" data-group-toggle="{key}" aria-expanded="false" aria-controls="group-{key}"><span>{label} <small>{len(items[key])}</small></span><span class="group-hint">{hint}</span></button><div class="group-items" id="group-{key}">' + ''.join(items[key]) + '<p class="group-empty" hidden>此类没有匹配记录。</p></div></section>' for key, label, hint in groups]
    counts = {key: sum(e['category'] == key for e in entries) for key, _, _ in groups}
    needs_review = len(entries) - counts['supported'] - counts['unfinished']

    used = {ref['location_id'] for item in entries for ref in item['references']}
    evidence = []
    for lid in locations:
        if lid not in used:
            continue
        row = locations[lid]
        evidence.append(f'<section class="evidence-section" id="{evidence_ids[lid]}" tabindex="-1"><h3>{esc(position(lid))}</h3><p class="filename">{esc(files[row["file_id"]]["name"])}</p>{file_link(row["file_id"])}<p class="evidence-text">{esc(row.get("text", ""))}</p>')
        if row.get('formula'):
            evidence.append(f'<p>公式：{esc(row["formula"])}<br>缓存：{esc("缺失，不能当零" if row.get("cache_missing") else row.get("value"))}</p>')
        if row.get('number_format'):
            evidence.append(f'<p class="muted">单元格格式：{esc(row["number_format"])}</p>')
        if 'asset' in row:
            evidence.append(image_tag(row, position(lid)))
        evidence.append('</section>')
    pdf = []
    for row in manifest['images']:
        if not row.get('page'):
            continue
        info = pdf_pages.get(row['id'])
        if not info:
            from PIL import Image
            with Image.open(bounded(extraction, row['path'])) as im:
                width, height = im.size
            info = {'node': f'pdf-{locations[row["id"]]["file_id"]}-{row["page"]}', 'width': width, 'height': height}
        pdf.append(f'<figure class="pdf-page"><figcaption>{esc(files[locations[row["id"]]["file_id"]]["name"])} · 第{row["page"]}页</figcaption><div class="pdf-sheet" id="{esc(info["node"])}" tabindex="-1" style="aspect-ratio:{info["width"]}/{info["height"]}">{image_tag(locations[row["id"]], position(row["id"]))}</div></figure>')

    unfinished = [r for r in result['coverage'] if r['status'] == 'unfinished']
    incomplete_images = [r for r in result['image_reviews'] if r['status'] != 'complete']
    pending = [r for r in manifest['files'] if r['status'] == 'pending']
    partial = bool(pending or unfinished or incomplete_images or manifest['errors'] or any(e['category'] == 'unfinished' for e in entries))
    not_done = bool(pending or unfinished or manifest['errors'] or any(r['status'] == 'unfinished' for r in result['image_reviews']) or any(e['category'] == 'unfinished' for e in entries))
    coverage_notice = '仍有未完成范围 · 查看原因' if not_done else '部分材料读取受限 · 查看详情'
    status = '阶段结果 · 仍有待确认或未完成项' if partial else '审核记录已生成 · 请人工复核'
    summary = [f'<p class="scope-text">{esc(result["scope"])}</p>', f'<p>正文区域 {len(result["coverage"])} 处，未完成 {len(unfinished)} 处；图片 {len(result["image_reviews"])} 张，部分可读 / 不可读 / 未完成 {len(incomplete_images)} 张；提取错误 {len(manifest["errors"])} 项。</p>']
    summary.extend(f'<p class="pending">待确认：{esc(f["name"])} 的盈利预测工作表范围；该文件尚未审核。</p>' for f in pending)
    summary.extend(f'<p>{esc(note)}</p>' for note in pdf_notes)
    summary.append('<ul>' + ''.join(f'<li>{esc(t)}</li>' for t in result['limitations']) + '</ul><details><summary>提取限制与未完成明细</summary><ul>')
    summary.extend(f'<li>{esc(t)}</li>' for t in manifest['limitations'])
    summary.extend(f'<li>提取错误：{esc(e.get("file", ""))} {esc(e.get("location", ""))}：{esc(e.get("error", ""))}</li>' for e in manifest['errors'])
    summary.extend(f'<li>未完成正文区域：{esc(position(r["region_id"]))}；{esc(r["reason"])}</li>' for r in unfinished)
    summary.extend(f'<li>图片 {esc(position(r["image_id"]))}：{esc(r["status"])}；{esc(r["reason"])}</li>' for r in incomplete_images)
    summary.append('</ul></details><details><summary>全部覆盖与图片查看记录</summary><ul>')
    summary.extend(f'<li>{esc(position(r["region_id"]))}：{esc(r["status"])}；事实 {esc(", ".join(r["fact_ids"]))}；{esc(r["reason"])}</li>' for r in result['coverage'])
    summary.extend(f'<li>{esc(position(r["image_id"]))}：{esc(r["status"])}；{esc(r["reason"])}</li>' for r in result['image_reviews'])
    summary.append(f'</ul></details><details><summary>运行记录</summary><p>模型：{esc(result["model"])}；Token：{esc(result["tokens"])}</p><p>记忆可见性：{esc(result["memory_visibility"])}</p></details>')

    template = Path(__file__).with_name('report_template.html').read_text(encoding='utf-8')
    script = re.search(r'<script id="review-script">(.*?)</script>', template, re.S).group(1)
    script_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    data = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    word_id = next(f['id'] for f in files.values() if f['name'] == manifest['case']['word'])
    substitutions = {'TITLE': esc(Path(manifest['case']['word']).stem), 'STATUS': esc(status), 'DOCUMENT': '\n'.join(document), 'ITEMS': '\n'.join(items), 'DETAILS': '\n'.join(details), 'EVIDENCE': '\n'.join(evidence) or '<p>本轮尚无已记录的证据引用。</p>', 'PDF': '\n'.join(pdf) or '<p class="empty-state">未提供PDF预览，请查看原文件或范围说明。</p>', 'SUMMARY': '\n'.join(summary), 'SOURCE_LINKS': ' · '.join([file_link(word_id, '原始 Word')] + [file_link(f['id'], '原始 PDF') for f in files.values() if Path(f['name']).suffix.lower() == '.pdf']), 'COUNT': str(len(entries)), 'REVIEW_COUNT': str(needs_review), 'SUPPORTED_COUNT': str(counts['supported']), 'UNFINISHED_COUNT': str(counts['unfinished']), 'COVERAGE_NOTICE': esc(coverage_notice), 'PARTIAL_HIDDEN': '' if partial else 'hidden', 'UNFINISHED_HIDDEN': '' if counts['unfinished'] else 'hidden', 'DATA': data, 'SCRIPT_HASH': script_hash}
    page = re.sub(r'<!--([A-Z_]+)-->', lambda match: substitutions[match.group(1)], template)
    output.write_text(page, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path, help='原始 case 目录，用于核验文件哈希')
    parser.add_argument('extraction', type=Path, help='prepare.py 输出目录')
    parser.add_argument('result', type=Path, help='agent 填写的 result.json')
    parser.add_argument('--output', default='report.html', help='提取目录内新的 HTML 文件名')
    args = parser.parse_args()
    render(json.loads(args.result.read_text()), json.loads((args.extraction / 'manifest.json').read_text()), args.case, args.extraction, bounded(args.extraction, args.output))
