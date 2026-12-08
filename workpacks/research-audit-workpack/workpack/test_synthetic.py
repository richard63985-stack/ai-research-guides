#!/usr/bin/env python3
"""一个合成端到端检查，无真实报告、模型调用或网络。"""
import copy, json, tempfile, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from docx import Document
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from prepare import prepare, dump, sha
from render import render, validate


def main():
    with tempfile.TemporaryDirectory(prefix='audit-synthetic-') as temp:
        root = Path(temp)
        case, out = root / 'case', root / 'run'
        case.mkdir()
        doc = Document()
        doc.add_paragraph('虚构星河公司收入120万元')
        doc.add_table(rows=1, cols=1).cell(0, 0).text = '2025年'
        doc.add_paragraph('利润18万元')
        doc.sections[0].header.paragraphs[0].text = '合成页眉'
        doc.sections[0].footer.paragraphs[0].text = '合成页脚'
        # 实际 XML 文本框，验证内嵌文本不被外层段落重复提取。
        from docx.oxml import parse_xml
        doc.paragraphs[-1]._p.append(parse_xml('<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:pict><w:txbxContent><w:p><w:r><w:t>文本框事实</w:t></w:r></w:p></w:txbxContent></w:pict></w:r>'))
        doc.save(case / 'report.docx')
        im = root / 'image.png'
        Image.new('RGB', (40, 40), 'white').save(im)
        wb = Workbook()
        ws = wb.active
        ws.title = '底稿'
        ws['A1'], ws['B1'] = '单位：万元；2025年', '收入'
        ws['B2'], ws['C2'] = 120, '=B2*0.15'
        ws.merge_cells('D1:E1')
        ws['XFD1048576'].font = Font(bold=True)
        ws.add_image(XLImage(im), 'B20')
        ws.add_image(XLImage(im), 'C200')
        wb.create_sheet('未选预测')['A1'] = '不应进入审核输入'
        wb.save(case / 'evidence.xlsx')
        wb.close()
        (case / 'ordinary.xlsx').write_bytes((case / 'evidence.xlsx').read_bytes())
        pdf = Canvas(str(case / 'report.pdf'))
        pdf.drawString(50, 800, 'Synthetic revenue 120')
        pdf.save()
        dump(case / 'case.json', {'case_id': 'synthetic', 'word': 'report.docx', 'files': ['report.docx', 'evidence.xlsx', 'report.pdf', 'ordinary.xlsx'], 'forecast': {'file': 'evidence.xlsx', 'sheets': ['底稿']}})
        before = {p.name: sha(p) for p in case.iterdir()}
        manifest = prepare(case, out)
        assert manifest['source_unchanged'] and before == {p.name: sha(p) for p in case.iterdir()}
        assert not manifest['errors'], manifest['errors']
        body = [r['text'] for r in manifest['regions']]
        assert body[:4] == ['虚构星河公司收入120万元', '2025年', '利润18万元', '文本框事实'], body
        assert '合成页眉' in body and '合成页脚' in body
        locations = {r['id']: r for r in manifest['locations']}
        assert locations['file2:底稿!C2']['cache_missing'] and locations['file2:底稿!C2']['value'] is None
        assert locations['file2:底稿!B2']['value'] == 120
        assert not any(key.startswith('file2:未选预测') for key in locations)
        assert locations['file4:未选预测!A1']['value'] == '不应进入审核输入'
        assert manifest['files'][1]['excluded_sheets'] == ['未选预测']
        assert locations[manifest['regions'][1]['id']]['table_position']['column'] == 1
        pictures = [r for r in manifest['images'] if r.get('sheet') == '底稿' and r['id'].startswith('file2:')]
        assert len(pictures) == 2 and pictures[0]['anchor']['from']['row'] == '19'
        assert any(r.get('page') == 1 for r in manifest['images'])
        assert len(manifest['locations']) < 40  # 样式尾部不生成虚假有效单元格。
        rid = manifest['regions'][0]['id']
        result = {'scope': '<script>alert(1)</script>', 'model': '未知', 'tokens': '未知', 'memory_visibility': '合成检查无历史答案', 'limitations': [], 'facts': [{'id': 'F1', 'text': body[0], 'region_ids': [rid], 'technical_status': 'complete', 'conclusion': '支持', 'references': [{'location_id': 'file2:底稿!B2', 'viewed': True}], 'reason': '合成收入一致', 'calculation': '', 'material_issues': ['原组年份误放，实际证据在底稿!B2'], 'suggestion': '调整归放'}], 'coverage': [{'region_id': r['id'], 'status': 'facts' if r['id'] == rid else 'unfinished', 'fact_ids': ['F1'] if r['id'] == rid else [], 'reason': '合成测试只完成第一事实'} for r in manifest['regions']], 'image_reviews': [{'image_id': r['id'], 'status': 'unfinished', 'reason': '测试未执行业务视觉审核'} for r in manifest['images']], 'forecast_issues': [], 'assumption_reminders': [], 'version_differences': []}
        result['facts'][0]['references'].append({'location_id': pictures[0]['id'], 'viewed': True})
        next(r for r in result['image_reviews'] if r['image_id'] == pictures[0]['id'])['status'] = 'complete'
        render(result, manifest, case, out, out / 'report.html')
        page = (out / 'report.html').read_text()
        assert '<script>alert(1)</script>' not in page and '&lt;script&gt;' in page
        assert '材料规范' in page and '支持' in page and '未完成正文区域' in page
        assert '<img ' in page and 'evidence.xlsx' in page
        assert 'xl/worksheets' not in page  # 页面不展开底层 XML 内容。
        bad = copy.deepcopy(result)
        next(r for r in bad['image_reviews'] if r['image_id'] == pictures[0]['id'])['status'] = 'unfinished'
        try:
            validate(bad, manifest, case, out)
        except ValueError:
            pass
        else:
            raise AssertionError('未查看图片被接受为正式证据')
        def rejected(r=result, m=manifest):
            try:
                validate(r, m, case, out)
            except (ValueError, KeyError, TypeError):
                return
            raise AssertionError('错误输入被接受')
        conflict = copy.deepcopy(result)
        conflict['forecast_issues'] = [{'text': '明确数值勾稽错误影响正文收入', 'references': [], 'affected_fact_ids': ['F1']}]
        rejected(conflict)
        conflict['facts'][0]['conclusion'] = '不一致'
        validate(conflict, manifest, case, out)
        render(conflict, manifest, case, out, out / 'linked-issue.html')
        linked = (out / 'linked-issue.html').read_text()
        assert 'href="#fact-0" data-select="fact-0">F1</a>' in linked and 'id="fact-0"' in linked
        for ids in (['missing'], ['F1', 'F1']):
            conflict['forecast_issues'][0]['affected_fact_ids'] = ids
            rejected(conflict)
        del conflict['forecast_issues'][0]['affected_fact_ids']
        rejected(conflict)
        conflict['forecast_issues'][0]['affected_fact_ids'] = []
        conflict['forecast_issues'][0]['text'] = '仅底稿内部另一科目错误，正文未引用该科目'
        conflict['facts'][0]['conclusion'] = '支持'
        validate(conflict, manifest, case, out)
        bad = copy.deepcopy(result)
        bad['facts'][0]['references'][0]['location_id'] = '../../secret'
        rejected(bad)
        bad = copy.deepcopy(result)
        bad['facts'][0]['technical_status'] = 'unfinished'
        rejected(bad)
        bad['facts'][0]['conclusion'] = None
        validate(bad, manifest, case, out)
        bad = copy.deepcopy(result)
        bad['coverage'].pop()
        rejected(bad)
        bad = copy.deepcopy(result)
        bad['facts'].append(copy.deepcopy(bad['facts'][0]))
        rejected(bad)
        bad = copy.deepcopy(manifest)
        bad['locations'][0]['asset'] = '../../secret.png'
        rejected(m=bad)
        for target in (out, case / 'run'):
            try:
                prepare(case, target)
            except ValueError:
                pass
            else:
                raise AssertionError('覆盖/原件目录写入未被阻止')
        (case / 'report.pdf').write_bytes(b'changed')
        rejected()
        # 选表待确认时也能交付网页，并且绝不读取未授权的预测内容。
        config = json.loads((case / 'case.json').read_text())
        config['files'] = ['report.docx', 'evidence.xlsx', 'ordinary.xlsx']
        config['forecast']['sheets'] = []
        dump(case / 'case.json', config)
        pending_out = root / 'pending'
        pending_manifest = prepare(case, pending_out)
        assert pending_manifest['files'][1]['status'] == 'pending'
        assert not any(r['file_id'] == 'file2' for r in pending_manifest['locations'])
        assert not any(r['id'].startswith('file2:') for r in pending_manifest['images'])
        assert any(r['id'] == 'file3:底稿!B2' for r in pending_manifest['locations'])
        assert pending_manifest['source_unchanged'] and not pending_manifest['errors']
        partial = copy.deepcopy(result)
        partial['facts'][0]['references'] = [{'location_id': 'file3:底稿!B2', 'viewed': True}]
        partial['image_reviews'] = [{'image_id': r['id'], 'status': 'unfinished', 'reason': '阶段检查尚未查看图片'} for r in pending_manifest['images']]
        render(partial, pending_manifest, case, pending_out, pending_out / 'report.html')
        pending_page = (pending_out / 'report.html').read_text()
        assert '阶段结果 · 仍有待确认或未完成项' in pending_page
        assert 'evidence.xlsx 的盈利预测工作表范围；该文件尚未审核' in pending_page
        assert 'id="issues"' in pending_page and 'id="evidence"' in pending_page
        config['files'].remove('evidence.xlsx')
        config['forecast'] = None
        dump(case / 'case.json', config)
        no_forecast = prepare(case, root / 'without-forecast')
        assert not no_forecast['errors'] and all(f['status'] == 'complete' for f in no_forecast['files'])
        assert any(r['id'] == 'file2:底稿!B2' for r in no_forecast['locations'])
        for invalid in ({'file': 'ordinary.xlsx', 'sheets': '底稿'}, {'file': 'ordinary.xlsx', 'sheets': ['底稿', '底稿']}, {'file': 'report.docx', 'sheets': []}):
            config['forecast'] = invalid
            dump(case / 'case.json', config)
            try:
                prepare(case, root / 'invalid-selection')
            except ValueError:
                pass
            else:
                raise AssertionError('非法预测选择被接受')
        print('PASS: 待确认预测不读取内容、普通底稿继续、阶段网页及待确认提示、无预测文件、非法选择拒绝')
        print('PASS: Word混合顺序/文本框/页眉页脚，Excel数值/无缓存公式/合并区/图片锚点/样式尾部，PDF文本与渲染，哈希，T02，问题与事实一致性及链接，注入转义，坏引用，覆盖/重复ID/未完成校验，路径与覆盖保护')

if __name__ == '__main__':
    main()
