#!/usr/bin/env python3
"""只读提取一个 case；业务结论由审核 agent 填写。"""
import argparse, hashlib, json, posixpath, shutil, subprocess, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
import openpyxl
from pypdf import PdfReader

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding='utf-8')

def bounded(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute() or '..' in Path(name).parts or '\\' in name:
        raise ValueError(f'不安全的相对路径：{name!r}')
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError('路径越界')
    return target

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def prepare(case, out):
    case, out = case.resolve(), out.resolve()
    if out.is_relative_to(case) or case.is_relative_to(out):
        raise ValueError('输出与原始材料目录必须分离，不能互相包含')
    if out.exists() and any(out.iterdir()):
        raise ValueError('拒绝覆盖非空输出目录')
    config = json.loads((case / 'case.json').read_text())
    files = config['files']
    if not isinstance(files, list) or not files or len(files) != len(set(files)):
        raise ValueError('files 必须是非空、无重复的文件路径列表')
    paths = [bounded(case, f) for f in files]
    if any(not p.is_file() for p in paths):
        raise ValueError('输入文件不存在')
    if config['word'] not in files or Path(config['word']).suffix.lower() != '.docx':
        raise ValueError('必须指定 files 内的 Word 正文')
    forecast = config['forecast']
    if forecast is not None:
        if not isinstance(forecast, dict) or forecast.get('file') not in files or Path(forecast['file']).suffix.lower() not in {'.xlsx', '.xlsm'}:
            raise ValueError('盈利预测必须为 files 内的 Excel 文件；未提供时填 null')
        sheets = forecast.get('sheets')
        if not isinstance(sheets, list) or not all(isinstance(s, str) and s.strip() for s in sheets) or len(sheets) != len(set(sheets)):
            raise ValueError('预测工作表必须为无重复名称列表；待确认时填 []')
    forecast_file = forecast['file'] if forecast is not None else None
    out.mkdir(parents=True, exist_ok=True)
    (out / 'assets').mkdir(exist_ok=True)
    result = {'case': config, 'files': [], 'locations': [], 'regions': [], 'images': [], 'errors': [], 'limitations': [
        'Word 段落 ID 基于 XML 顺序；页码以 PDF 辅助定位，不能自动认定两个版本一致。',
        'Word 提取包括表格内段落、页眉页脚、文本框；浮动对象的视觉顺序、域计算、修订显示与 SmartArt/OLE 需人工视觉核对。',
        'Excel 导出缓存原始值和数字格式；不模拟 Excel 全部显示规则，不计算公式。上下文保留为同一 sheet 的完整有效单元格，单位/期间由 agent 确认。',
        '图片只提取，不 OCR、不筛选；SVG/EMF/WMF 等无法直接展示的格式保留并提示人工查看。']}
    def loc(fid, key, text='', **extra):
        row = {'id': f'{fid}:{key}', 'file_id': fid, 'locator': key, 'text': text, **extra}
        result['locations'].append(row)
        return row['id']
    def asset(fid, key, data, suffix, **extra):
        dest = out / 'assets' / f'{fid}-{len(result["images"])+1}{suffix.lower()}'
        dest.write_bytes(data)
        iid = loc(fid, key, asset=dest.relative_to(out).as_posix(), **extra)
        result['images'].append({'id': iid, 'path': dest.relative_to(out).as_posix(), **extra})
        return iid
    hashes = {f: sha(p) for f, p in zip(files, paths)}
    hashes['case.json'] = sha(case / 'case.json')
    for index, (name, path) in enumerate(zip(files, paths), 1):
        fid = f'file{index}'
        record = {'id': fid, 'name': name, 'sha256': hashes[name], 'status': 'complete'}
        result['files'].append(record)
        if name == forecast_file and not forecast['sheets']:
            record.update(status='pending', selected_sheets=[])
            result['limitations'].append(f'{name}: 盈利预测工作表范围待用户确认，本文件尚未审核；确认后在新轮次继续。')
            continue
        try:
            if path.suffix.lower() == '.docx':
                with zipfile.ZipFile(path) as z:
                    parts = [n for n in z.namelist() if n == 'word/document.xml' or (n.startswith(('word/header', 'word/footer')) and n.endswith('.xml'))]
                    for part in parts:
                        root = ET.fromstring(z.read(part))
                        parents = {c: p for p in root.iter() for c in p}
                        tables = list(root.iter(W + 'tbl'))
                        for i, p in enumerate(root.iter(W + 'p'), 1):
                            texts = []
                            for t in p.iter(W + 't'):
                                ancestor = parents.get(t)
                                while ancestor is not None and ancestor.tag != W + 'p':
                                    ancestor = parents.get(ancestor)
                                if ancestor is p:
                                    texts.append(t.text or '')
                            text = ''.join(texts)
                            chain, node = [], p
                            while node in parents:
                                parent = parents[node]
                                chain.append(f'{node.tag.rsplit("}", 1)[-1]}[{list(parent).index(node)+1}]')
                                node = parent
                            table_position = None
                            node = p
                            while node in parents:
                                if node.tag == W + 'tc':
                                    tr = parents[node]
                                    table = parents.get(tr)
                                    if table is not None and table.tag == W + 'tbl':
                                        table_position = {'table': tables.index(table)+1, 'row': list(table.findall(W+'tr')).index(tr)+1, 'column': list(tr.findall(W+'tc')).index(node)+1, 'cell_xml': ET.tostring(node.find(W+'tcPr'), encoding='unicode') if node.find(W+'tcPr') is not None else ''}
                                        break
                                node = parents[node]
                            lid = loc(fid, f'{part}:p{i}', text, xml_path='/'.join(reversed(chain)), table_position=table_position)
                            if name == config['word']:
                                result['regions'].append({'id': lid, 'text': text, 'note': '含空段落/对象占位，须确认无事实或关联图像'})
                        objects = sum(1 for e in root.iter() if e.tag.rsplit('}', 1)[-1] in ('object', 'altChunk', 'pict', 'drawing'))
                        if objects:
                            result['limitations'].append(f'{name}/{part}: {objects} 个图形/嵌入对象节点需要结合 PDF 视觉核对。')
                    for n in z.namelist():
                        if n.startswith('word/media/') and not n.endswith('/'):
                            asset(fid, n, z.read(n), Path(n).suffix, origin=n)
            elif path.suffix.lower() == '.pdf':
                reader = PdfReader(path)
                record['pages'] = len(reader.pages)
                for i, page in enumerate(reader.pages, 1):
                    try:
                        loc(fid, f'page:{i}', page.extract_text() or '')
                        if not shutil.which('pdftoppm'):
                            raise RuntimeError('缺少 pdftoppm，页面未渲染')
                        prefix = out / 'assets' / f'{fid}-page-{i}'
                        subprocess.run(['pdftoppm', '-f', str(i), '-l', str(i), '-singlefile', '-scale-to', '1800', '-png', str(path), str(prefix)], check=True, capture_output=True)
                        rel = prefix.with_suffix('.png').relative_to(out).as_posix()
                        iid = loc(fid, f'page-image:{i}', asset=rel)
                        result['images'].append({'id': iid, 'path': rel, 'page': i, 'note': '整页预览；细节不清时需放大原 PDF'})
                    except Exception as e:
                        result['errors'].append({'file': name, 'location': f'page:{i}', 'error': str(e)})
                        record['status'] = 'partial'
            elif path.suffix.lower() in ('.xlsx', '.xlsm'):
                wb = openpyxl.load_workbook(path, data_only=False, read_only=False)
                cache = openpyxl.load_workbook(path, data_only=True, read_only=False)
                try:
                    if name == forecast_file and any(s not in wb.sheetnames for s in forecast['sheets']):
                        raise ValueError('指定盈利预测工作表不存在')
                    if name == forecast_file:
                        record['selected_sheets'] = forecast['sheets']
                        record['excluded_sheets'] = [s for s in wb.sheetnames if s not in forecast['sheets']]
                        if record['excluded_sheets']:
                            result['limitations'].append(f'{name}: 未选盈利预测 sheet 不进入本轮审核输入：{record["excluded_sheets"]}')
                    for sheet in wb:
                        if name == forecast_file and sheet.title not in forecast['sheets']:
                            continue
                        loc(fid, f'sheet:{sheet.title}', merges=[str(r) for r in sheet.merged_cells.ranges])
                        # 遍历实际存储的单元格，避免样式尾部扩大整张矩形网格。
                        for c in sorted(sheet._cells.values(), key=lambda cell: (cell.row, cell.column)):
                            if c.value is None:
                                continue
                            formula = c.value if c.data_type == 'f' else None
                            value = cache[sheet.title][c.coordinate].value if formula else c.value
                            loc(fid, f'{sheet.title}!{c.coordinate}', str(value) if value is not None else '', value=value, formula=formula, cache_missing=bool(formula and value is None), number_format=c.number_format, row=c.row, column=c.column, sheet=sheet.title)
                    # 图片使用 OOXML 关系提取，保留每一次锚定，避免 openpyxl 图片过滤。
                    with zipfile.ZipFile(path) as z:
                        def relations(part):
                            rp = posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')
                            if rp not in z.namelist():
                                return {}
                            found = {}
                            for e in ET.fromstring(z.read(rp)):
                                if e.get('TargetMode') == 'External':
                                    continue
                                target = e.get('Target', '')
                                resolved = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(part), target))
                                if resolved.startswith('../'):
                                    raise ValueError('OOXML 关系越界')
                                found[e.get('Id')] = resolved
                            return found
                        wr = relations('xl/workbook.xml')
                        for s in ET.fromstring(z.read('xl/workbook.xml')).iter():
                            if s.tag.rsplit('}', 1)[-1] != 'sheet':
                                continue
                            if name == forecast_file and s.get('name') not in forecast['sheets']:
                                continue
                            sheetpart = wr[s.get(R + 'id')]
                            sr = relations(sheetpart)
                            for node in ET.fromstring(z.read(sheetpart)).iter():
                                if node.tag.rsplit('}', 1)[-1] != 'drawing':
                                    continue
                                dp = sr[node.get(R + 'id')]
                                dr = relations(dp)
                                for ai, anchor in enumerate(ET.fromstring(z.read(dp)), 1):
                                    coords = {}
                                    for a in anchor:
                                        tag = a.tag.rsplit('}', 1)[-1]
                                        if tag in ('from', 'to', 'pos', 'ext'):
                                            coords[tag] = {c.tag.rsplit('}', 1)[-1]: c.text for c in a} or a.attrib
                                    drawing_text = ''.join(n.text or '' for n in anchor.iter() if n.tag.rsplit('}', 1)[-1] == 't')
                                    if drawing_text:
                                        loc(fid, f'{s.get("name")}:{dp}:anchor{ai}:text', drawing_text, sheet=s.get('name'), anchor=coords)
                                    for bi, blip in enumerate(anchor.iter(), 1):
                                        if blip.tag.rsplit('}', 1)[-1] == 'blip':
                                            target = dr.get(blip.get(R + 'embed'))
                                            if target:
                                                asset(fid, f'{s.get("name")}:{dp}:anchor{ai}:blip{bi}', z.read(target), Path(target).suffix, sheet=s.get('name'), anchor=coords, origin=target)
                                            else:
                                                result['errors'].append({'file': name, 'location': dp, 'error': '外链图片未提取'})
                        if any(n.endswith('.vml') for n in z.namelist()):
                            result['limitations'].append(f'{name}: 检测到 VML 对象，可能含旧式文本框/图片；需在原应用核对，未宣称覆盖。')
                        if any(n.startswith('xl/charts/') for n in z.namelist()):
                            result['limitations'].append(f'{name}: Excel 原生图表不渲染；agent 需通过 Excel/LibreOffice 查看并补录覆盖。')
                finally:
                    wb.close()
                    cache.close()
            else:
                raise ValueError('未支持的文件类型；需另行人工查看')
        except Exception as e:
            record['status'] = 'partial'
            result['errors'].append({'file': name, 'error': str(e)})
    result['source_unchanged'] = all(sha(bounded(case, n)) == digest for n, digest in hashes.items())
    result['source_hashes'] = hashes
    dump(out / 'manifest.json', result)
    lines = ['# 材料索引', '', '机器提取不代表 agent 已查看。完整清单和错误见 manifest.json。', '']
    lines += [f'- {r["id"]}: {r["text"]}' for r in result['regions']]
    lines += ['', '## 图片（全部逐一记录查看状态）', '']
    lines += [f'- {r["id"]}: [{r["path"]}]({r["path"]})' for r in result['images']]
    (out / 'INDEX.md').write_text('\n'.join(lines), encoding='utf-8')
    if not result['source_unchanged']:
        raise ValueError('检测到原始材料变化')
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path, help='包含 case.json 与原始文件的目录')
    parser.add_argument('output', type=Path, help='全新提取目录，必须位于 case 目录之外')
    args = parser.parse_args()
    prepare(args.case, args.output)
