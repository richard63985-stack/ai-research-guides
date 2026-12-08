"""固定模板与原文定位的合成检查；--output 可保留独立浏览器演示材料。"""
import argparse, copy, hashlib, json, re, tempfile
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
from docx import Document
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from PIL import Image, ImageDraw
from reportlab.pdfgen.canvas import Canvas
from prepare import prepare, dump, sha
from render import original_targets, render, validate, pdf_index, pdf_target, compact_text


def checks(root):
    assert compact_text('１ ２．３％') == '12.3%' and compact_text('①²') == '①²'
    case, output = root / 'case', root / 'extraction'
    case.mkdir(parents=True)
    doc = Document()
    doc.add_paragraph('澄远材料 · 公司研究')
    doc.add_paragraph('高端产品放量，利润率持续改善')
    doc.add_paragraph('2026年9月18日　｜　事件点评')
    doc.add_paragraph('核心观点')
    repeated = '海外收入增长20%。'
    original = '公司2025年收入8.40亿元，同比增长20%，主要受益于高端产品放量。经营现金流2.10亿元，同比增长35%。'
    doc.add_paragraph(original)
    doc.add_paragraph('高端产品销量持续提升，订单结构有所改善。产能利用率由72%提升至81%，研发费用率维持在6.2%。')
    doc.add_paragraph('海外市场')
    doc.add_paragraph(repeated + '公司继续拓展新客户。' + repeated)
    doc.add_paragraph(repeated)
    doc.add_paragraph('展望与风险')
    doc.add_paragraph('公司计划于2027年投产新生产线，目前仍处于建设阶段。需求不及预期、产能爬坡与原料价格波动可能影响后续利润。')
    emoji = '新产品🧪收入120万元，同比增长30%。'
    doc.add_paragraph(emoji)
    table = doc.add_table(rows=4, cols=3)
    for row, values in zip(table.rows, [('指标（亿元）','2024A','2025A'),('营业收入','7.00','8.40'),('经营现金流','1.90','2.10'),('净利润','0.86','1.05')]):
        for cell, text in zip(row.cells, values): cell.text = text
    doc.add_paragraph('风险提示：需求波动、客户集中度提升、项目延期。')
    malicious = '原文保留：<img src=x onerror=alert(1)> & </script><script>alert(1)</script>'
    doc.add_paragraph(malicious)
    mismatch = '计划建设的新生产线预计于2028年完成投产。'
    doc.add_paragraph(mismatch)
    merged = doc.add_table(rows=2, cols=2)
    merged.cell(0,0).merge(merged.cell(0,1)).text = '合并标题，版面见 PDF'
    merged.cell(1,0).text = '左侧单元格'
    merged.cell(1,1).text = '右侧单元格'
    doc.save(case/'report.docx')
    picture = root/'statement.png'; im = Image.new('RGB',(800,420),'#f6f8fa'); drawing = ImageDraw.Draw(im)
    for index, line in enumerate(['CHENGYUAN MATERIALS | ANNUAL STATEMENT', 'Metric                     2024        2025', 'Revenue                    7.00        8.40', 'Operating cash flow        1.90        2.10', 'Revenue growth                         20%', 'Cash flow growth                      10.53%']):
        drawing.text((40,40+index*55),line,fill='#18382d',font_size=23)
    im.save(picture)
    wb=Workbook(); sheet=wb.active;sheet.title='披露数据';sheet['A1']='2025年营业收入';sheet['B1']=8.4;sheet['A2']='2025年经营现金流';sheet['B2']=2.1;sheet['A3']='2024年经营现金流';sheet['B3']=1.9;sheet.add_image(XLImage(picture),'D4');wb.save(case/'evidence.xlsx');wb.close()
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    pdf=Canvas(str(case/'report.pdf'), pagesize=(595,842))
    pdf.setFillColorRGB(.12,.22,.38);pdf.rect(0,803,595,39,fill=1,stroke=0)
    pdf.setFillColorRGB(1,1,1);pdf.setFont('STSong-Light',12);pdf.drawString(40,816,'合成测试报告 · 原版页面')
    pdf.setFillColorRGB(.1,.14,.2);y=778
    def paragraph(text):
        nonlocal y
        pdf.setFont('STSong-Light',11)
        line=''
        for char in text:
            if pdfmetrics.stringWidth(line+char,'STSong-Light',11)>510:
                pdf.drawString(42,y,line);y-=19;line=''
            line+=char
        pdf.drawString(42,y,line);y-=27
    for para in doc.paragraphs[:12]:paragraph(para.text)
    for row, values in enumerate([('指标（亿元）','2024A','2025A'),('营业收入','7.00','8.40'),('经营现金流','1.90','2.10'),('净利润','0.86','1.05')]):
        if row==0:
            pdf.setFillColorRGB(.92,.94,.97);pdf.rect(42,y-7,510,25,stroke=0,fill=1)
        pdf.setFillColorRGB(.1,.14,.2);pdf.setFont('STSong-Light',11)
        for x,text in zip([48,300,425],values):pdf.drawString(x,y,text)
        pdf.setStrokeColorRGB(.8,.84,.9);pdf.line(42,y-8,552,y-8);y-=25
    pdf.showPage();y=790
    for para in doc.paragraphs[12:]:paragraph(para.text.replace('2028年', '2030年'))
    for text in ['合并标题，版面见 PDF','左侧单元格','右侧单元格']:paragraph(text)
    pdf.save()
    dump(case/'case.json',{'case_id':'template-synthetic','word':'report.docx','files':['report.docx','evidence.xlsx','report.pdf'],'forecast':None})
    manifest=prepare(case,output);regions={r['id']:r for r in manifest['regions']}
    ids=lambda text:[r['id'] for r in manifest['regions'] if r['text']==text]
    rid=ids(original)[0]; repeat_id=ids(repeated+'公司继续拓展新客户。'+repeated)[0]; other_repeat=ids(repeated)[0]; emoji_id=ids(emoji)[0]
    facts=[]
    def add(fid,text,rids,conclusion,reason,quote=None,start=None):
        fact={'id':fid,'text':text,'region_ids':rids,'technical_status':'unfinished' if conclusion is None else 'complete','conclusion':conclusion,'references':[{'location_id':'file2:披露数据!B1','viewed':True}],'reason':reason,'calculation':'','material_issues':[],'suggestion':'核对原始披露口径，按适用证据修改或补充材料。'}
        if quote is not None:
            fact['original_spans']=[{'region_id':rids[0],'quote':quote}]
            if start is not None:fact['original_spans'][0]['start']=start
        facts.append(fact);return fact
    add('S01','经营现金流同比增长35%',[rid],'不一致','底稿显示当期2.10亿元、上期1.90亿元，复算增速为10.53%，原文35%不一致。','同比增长35%')
    image_id=next(i['id'] for i in manifest['images'] if i['id'].startswith('file2:'))
    facts[-1]['references'].append({'location_id':image_id,'viewed':True});facts[-1]['calculation']='(2.10 / 1.90 - 1) × 100% = 10.53%'
    add('S02','公司2025年收入8.40亿元，同比增长20%',[rid],'支持','收入与增速分别核对，均与本期材料相符。','公司2025年收入8.40亿元，同比增长20%')
    add('S03','重复表述的第二处海外收入增速',[repeat_id],'证据缺失','本例只定位同一段落中的第二次出现。',repeated,(repeated+'公司继续拓展新客户。').__len__())
    add('S04','另一段同文表述',[other_repeat],'无法判断','相同文字只定位到指定段落，不标注其他段落。',repeated)
    add('S05','新产品收入增长30%',[emoji_id],'不一致','中文与表情混排不应导致高亮偏移。','同比增长30%')
    add('S06','表格：2025年经营现金流2.10亿元',[ids('2.10')[0]],'无法判断','按实际单元格定位，保留行列上下文。','2.10')
    add('S07','概括性的项目进度疑问',[ids('公司计划于2027年投产新生产线，目前仍处于建设阶段。需求不及预期、产能爬坡与原料价格波动可能影响后续利润。')[0]],'无法判断','该意见不是原文原句，只定位相关段落，不能伪造精确高亮。')
    add('S08','新产线后续审核',[facts[-1]['region_ids'][0]],None,'尚未完成检查，不标为支持。')
    add('S09','同一句中多个重叠片段',[rid],'证据缺失','用多个精确片段测试重复和重叠，原文必须保持完整。','经营现金流2.10亿元')
    facts[-1]['original_spans'].append({'region_id':rid,'quote':'2.10亿元，同比增长35%'})
    add('S10',malicious,ids(malicious),'无法判断','原文中的HTML和脚本符号只作为文字呈现。')
    add('S11',mismatch,ids(mismatch),'无法判断','PDF与Word文字不同，页面应说明未能定位，不能在相近语句上伪造高亮。',mismatch)
    result={'scope':'虚构澄远材料 · 固定模板合成交互演示（不是实际业务审核）','model':'合成数据，无模型调用','tokens':0,'memory_visibility':'无历史答案','limitations':['合成演示，验证页面与定位，不代表业务准确率。'],'facts':facts,'coverage':[{'region_id':r['id'],'status':'facts' if any(r['id'] in f['region_ids'] for f in facts) else 'unfinished','fact_ids':[f['id'] for f in facts if r['id'] in f['region_ids']],'reason':'合成检查按声明范围记录'} for r in manifest['regions']],'image_reviews':[{'image_id':i['id'],'status':'complete','reason':'程序生成的合成图片，仅用于交互测试。'} for i in manifest['images']],'forecast_issues':[],'assumption_reminders':[],'version_differences':[]}
    facts[1]['material_issues']=['来源年份标签写错，请按实际材料年份修正。']
    facts[2]['material_issues']=['缺失项也可能同时存在整理问题，不能从缺少底稿分类消失。']
    facts[2]['display_summary']='缺少海外收入增长的原始依据。'
    facts[2]['display_action']='请补含本期与上期海外收入的原始材料。'
    facts[8]['display_summary']='缺少依据：<img src=x onerror=alert(1)>'
    for key in ('display_summary','display_action'):
        for value in (None, [], 0, ' '):
            bad=copy.deepcopy(result);bad['facts'][2][key]=value
            try:validate(bad,manifest,case,output)
            except ValueError:pass
            else:raise AssertionError('展示摘要和动作必须为非空文本')
    before={p.name:sha(p) for p in case.iterdir()}
    validate(result,manifest,case,output)
    assert original_targets(facts[0],regions)[0]['quote']=='同比增长35%'
    assert original_targets(facts[2],regions)[0]['start']==len(repeated+'公司继续拓展新客户。')
    assert original_targets(facts[4],regions)[0]['start']==emoji.index('同比增长30%')
    assert original_targets(facts[6],regions)[0]['start'] is None
    old_ambiguous=copy.deepcopy(facts[2]);old_ambiguous.pop('original_spans');old_ambiguous['text']=repeated
    assert all(t['start'] is None for t in original_targets(old_ambiguous,regions))
    old_cross=copy.deepcopy(old_ambiguous);old_cross['region_ids'].append(other_repeat)
    assert all(t['start'] is None for t in original_targets(old_cross,regions))
    for span in [{'region_id':rid,'quote':'不存在的原句'}, {'region_id':repeat_id,'quote':repeated}, {'region_id':rid,'quote':'同比增长35%','start':0}, {'region_id':other_repeat,'quote':repeated}]:
        bad=copy.deepcopy(result);bad['facts'][0]['original_spans']=[span]
        try:validate(bad,manifest,case,output)
        except ValueError:pass
        else:raise AssertionError('无效原文片段未被拒绝')
    dump(root/'result.json',result);render(result,manifest,case,output,output/'report.html')
    forecast_case=copy.deepcopy(result)
    forecast_case['forecast_issues']=[{'text':'基础现金余额不能为负。','references':[],'affected_fact_ids':['S01','S03','S08']},{'text':'仅预测表内部合计与明细不符。','references':[],'affected_fact_ids':[]}]
    forecast_case['assumption_reminders']=[{'text':'旧版留存的预测假设提醒。','references':[]}]
    render(forecast_case,manifest,case,output,output/'forecast-group.html')
    forecast_page=(output/'forecast-group.html').read_text()
    forecast_data=json.loads(re.search(r'<script id="review-data" type="application/json">(.*?)</script>',forecast_page,re.S).group(1))
    assert forecast_data[0]['category']=='forecast'
    assert forecast_data[2]['category']=='missing' and forecast_data[7]['category']=='unfinished'
    assert [row['category'] for row in forecast_data[-3:]]==['forecast']*3
    assert all(forecast_page.count(f'class="review-item" href="#{row["key"]}"')==1 for row in forecast_data)
    no_missing=copy.deepcopy(result)
    for fact in no_missing['facts']:
        if fact['conclusion']=='证据缺失':fact['conclusion']='无法判断'
    render(no_missing,manifest,case,output,output/'without-missing.html')
    page=(output/'report.html').read_text()
    data=json.loads(re.search(r'<script id="review-data" type="application/json">(.*?)</script>',page,re.S).group(1))
    assert len(data)==11 and '<img src=x onerror=alert(1)>' not in page
    assert data[0]['category']=='issues' and data[1]['category']=='material'
    assert data[2]['category']=='missing' and data[2]['material'] is True
    assert '缺失项也可能同时存在整理问题，不能从缺少底稿分类消失。' in re.search(r'<article class="detail-card" id="fact-2".*?</article>',page,re.S).group(0)
    assert data[3]['category']=='uncertain' and data[7]['category']=='unfinished'
    assert 'data-mode="review" aria-pressed="true"' in page
    assert 'data-filter=' not in page and 'data-group-toggle="missing"' in page
    assert page.count('class="detail-pane"') == 1 and 'max-height:22vh' not in page
    assert page.index('data-select="fact-2"') < page.index('data-select="fact-0"') < page.index('data-select="fact-1"')
    assert all(page.count(f'data-select="{row["key"]}"') == 1 for row in data)
    assert '缺少海外收入增长的原始依据。' in page and '请补含本期与上期海外收入的原始材料。' in page
    assert '已有材料与缺口' in page and 'id="previous-entry"' in page
    assert all(data[i]['targets'][0]['pdf_rects'] for i in (0,1,2,3,4,5,6,8,9))
    assert 'data-view="pdf" aria-pressed="true"' in page and 'id="pdf-view" hidden' not in page
    assert '--accent:#254f86' in page and '#126b61' not in page
    assert not data[-1]['targets'][0]['pdf_rects']
    assert abs(data[5]['targets'][0]['pdf_rects'][0]['x'] - 425 / 595 * 100) < .01
    assert data[2]['targets'][0]['pdf_rects'][0]['y'] < data[3]['targets'][0]['pdf_rects'][0]['y']
    pages, chars, notes = pdf_index(manifest,case)
    pdf_text = ''.join(c['text'] for c in chars)
    word_text = compact_text(''.join(r['text'] for r in manifest['regions']))
    locations = {r['id']:r for r in manifest['locations']}
    assert not pdf_target(original_targets(facts[0],regions)[0],regions,locations,chars+chars,pdf_text+pdf_text,word_text)
    assert not pdf_target(original_targets(facts[0],regions)[0],regions,locations,[], '',word_text)
    for entry in data:
        for target in entry['targets']:
            for rect in target['pdf_rects']:
                assert 0 <= rect['x'] < rect['x'] + rect['width'] <= 100
                assert 0 <= rect['y'] < rect['y'] + rect['height'] <= 100
    assert page.count('<table class="source-table">') == 1 and '合并标题，版面见 PDF' in page
    assert '</script><script>alert(1)</script>' not in page and '\\u003c' in page
    script=re.search(r'<script id="review-script">(.*?)</script>',page,re.S).group(1)
    import base64
    assert 'sha256-'+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() in page
    assert before=={p.name:sha(p) for p in case.iterdir()}
    class Scan(HTMLParser):
        def __init__(self):super().__init__();self.ids=set();self.links=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if 'id' in a:assert a['id'] not in self.ids;self.ids.add(a['id'])
            self.links.extend(a[k] for k in ('href','src') if k in a)
    scan=Scan();scan.feed(page)
    for value in scan.links:
        url=urlsplit(value);assert not url.scheme and not url.netloc
        if url.path:assert (output/unquote(url.path)).is_file(),value
        if url.fragment:assert url.fragment in scan.ids,value
    assert set(region['node'] for e in data for region in e['targets'])<=scan.ids
    print('PASS: 三栏阅读/互斥分组/材料并存提醒/直白摘要与动作/旧数据兼容/定位边界/HTML注入/固定脚本哈希/原件与链接/PDF坐标/蓝灰配色')
    return output/'report.html'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);args=parser.parse_args()
    if args.output:print(checks(args.output))
    else:
        with tempfile.TemporaryDirectory(prefix='audit-template-check-') as temp:checks(Path(temp))
