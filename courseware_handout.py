"""Screen courseware + original timed speech. No camera or text generation."""
from __future__ import annotations
import argparse
import html
import io
import importlib.util
import json
import math
from pathlib import Path
import re
from urllib.parse import parse_qs, quote, urlsplit

VERSION = 1


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return default


def timestamp(value):
    value = max(0, int(value))
    return f'{value//3600:02d}:{value//60%60:02d}:{value%60:02d}'


def parse_vtt(text):
    def seconds(value):
        parts = value.replace(',', '.').split(':')
        return sum(float(v) * 60**i for i,v in enumerate(reversed(parts)))
    rows = []
    for block in re.split(r'\n\s*\n', text.replace('\r', '')):
        lines = block.splitlines()
        timing = next((i for i,line in enumerate(lines) if '-->' in line), None)
        if timing is None:
            continue
        match = re.match(r'([\d:.,]+)\s+-->\s+([\d:.,]+)', lines[timing])
        if not match:
            raise ValueError('字幕时间格式无效')
        start,end = (seconds(v) for v in match.groups())
        if not all(math.isfinite(v) for v in (start,end)) or start < 0 or end < start:
            raise ValueError('字幕时间范围无效')
        content = html.unescape(re.sub(r'<[^>]*>', '', '\n'.join(lines[timing+1:])))
        if content.strip():
            rows.append({'start':start,'end':end,'text':content})
    return rows


def align(events, segments):
    """Preserve every occurrence; assign each cue once by maximum overlap."""
    end = max([float(s['end']) for s in segments] + [float(e['time']) for e in events] + [0])
    ordered = sorted(enumerate(events), key=lambda pair:(float(pair[1]['time']),pair[0]))
    sections = []
    for i,(_,event) in enumerate(ordered):
        start = float(event['time'])
        if not math.isfinite(start) or start < 0:
            raise ValueError('课件时间无效')
        stop = float(ordered[i+1][1]['time']) if i+1 < len(ordered) else max(start,end)
        sections.append({'start':start,'end':stop,'file':event['file'], 'cues':[]})
    if not sections:
        return [{'start':0,'end':end,'file':None,'cues':segments}] if segments else []
    for cue in segments:
        def score(index):
            section=sections[index]
            overlap=max(0,min(cue['end'],section['end'])-max(cue['start'],section['start']))
            distance=max(section['start']-cue['end'],cue['start']-section['end'],0)
            # The player also selects the last event at an identical timestamp.
            return overlap,-distance,section['end']>section['start'],index
        index=max(range(len(sections)),key=score)
        sections[index]['cues'].append(cue)
    return sections


def lesson_model(folder, stem):
    folder=Path(folder)
    assets=folder/(stem+'.assets')
    if assets.is_symlink() or not assets.resolve().is_relative_to(folder.resolve()):
        raise ValueError('课件目录路径无效')
    events=read_json(assets/'timeline.json',[])
    for event in events:
        original=assets/event['file']
        target=original.resolve()
        if not target.is_relative_to(assets.resolve()) or original.is_symlink():
            raise ValueError('课件图片路径无效')
    vtt=folder/(stem+'.vtt')
    segments=parse_vtt(vtt.read_text(encoding='utf-8-sig')) if vtt.exists() else []
    meta=read_json(folder/(stem+'.lesson.json'),{})
    return {'version':VERSION,'mode':'screen','course':read_json(folder/'course.json',{}).get('title',folder.name),
            'lesson':stem,'sub_id':meta.get('sub_id'),'date':meta.get('date',''),
            'status':'ready' if segments and events else 'waiting_subtitles' if events else 'missing_courseware',
            'cue_count':len(segments),'sections':align(events,segments)}


def html_document(model, prefix, download_url=None):
    esc=html.escape
    title=model['course']+' '+model['lesson']+' 课件图文讲义'
    chunks=[]
    for i,section in enumerate(model['sections'],1):
        image=''
        if section['file']:
            src=prefix+quote(section['file'],safe='')
            image=f'<img loading="lazy" src="{esc(src,quote=True)}" alt="课件 {i}">'
        cues=''.join(f'<button class="cue" data-time="{c["start"]}"><time>{timestamp(c["start"])}</time><span>{esc(c["text"])}</span></button>' for c in section['cues'])
        if not cues:
            cues='<p class="muted">此画面时段暂无转写。字幕更新后会自动补齐。</p>'
        chunks.append(f'<section id="page-{i}"><div class="screen"><p class="label">课件画面 {i} · {timestamp(section["start"])} 至 {timestamp(section["end"])}</p>{image}</div><div class="speech">{cues}</div></section>')
    note='按课件翻页时间配对老师的语音转写。文字未经人工校订，点击时间可回到录像核对。'
    if model['status']=='waiting_subtitles':note='课件已归档，正在等待字幕转写。字幕到达后自动补齐讲解。'
    if model['status']=='missing_courseware':note='本节暂无课件画面。现有转写完整保留，待课件到达后重新配对。'
    download=f'<a href="{esc(download_url,quote=True)}">下载 Word</a>' if download_url else ''
    identity=json.dumps({'folder':model.get('folder'),'lesson':model['lesson']},ensure_ascii=True).replace('<','\\u003c')
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>
<style>:root{{color-scheme:light dark;--paper:#fff;--ink:#20262c;--muted:#66717a;--line:#d8dfe3;--accent:#285b78}}@media(prefers-color-scheme:dark){{:root{{--paper:#171b1f;--ink:#e6ebee;--muted:#a4afb7;--line:#39434b;--accent:#9ccae4}}}}*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;line-height:1.8}}header,main{{max-width:1320px;margin:auto;padding:28px 32px}}header{{border-bottom:1px solid var(--line)}}h1{{font-size:27px;line-height:1.4;margin:6px 0 12px;font-weight:600}}.muted,.label{{color:var(--muted);font-size:13px}}nav{{display:flex;gap:22px}}a{{color:var(--accent)}}section{{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:32px;padding:30px 0;border-bottom:1px solid var(--line);align-items:start}}.screen{{position:sticky;top:16px}}img{{width:100%;height:auto;display:block;background:#fff}}.cue{{display:flex;width:100%;gap:14px;text-align:left;background:none;border:0;color:inherit;font:inherit;padding:8px 2px;cursor:pointer}}.cue:hover,.cue:focus-visible{{background:color-mix(in srgb,var(--accent) 10%,transparent)}}time{{flex:none;color:var(--accent);font:12px ui-monospace,monospace;padding-top:8px}}.cue span{{white-space:pre-wrap}}@media(max-width:800px){{section{{grid-template-columns:1fr;gap:12px}}.screen{{position:static}}header,main{{padding:20px}}}}@media print{{.screen{{position:static}}section{{display:block;break-inside:auto}}img{{max-height:14cm;object-fit:contain}}nav{{display:none}}.cue{{break-inside:avoid}}}}</style>
<header><p class="label">课件画面 · {esc(str(model.get('date','')))}</p><h1>{esc(title)}</h1><p class="muted">{esc(note)}</p><nav>{download}<a href="#page-1">开始阅读</a></nav></header><main>{''.join(chunks) or '<p>本节的课件与字幕尚未归档。</p>'}</main>
<script>const identity={identity};document.querySelectorAll('[data-time]').forEach(b=>b.onclick=()=>{{if(window.opener)window.opener.postMessage({{type:'icourse-handout-seek',...identity,time:Number(b.dataset.time)}},location.origin)}});</script></html>'''


def docx_bytes(model, assets):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml.ns import qn
    from PIL import Image
    doc=Document()
    section=doc.sections[0]
    section.top_margin=section.bottom_margin=Inches(.7)
    section.left_margin=section.right_margin=Inches(.75)
    for name in ('Normal','Title','Heading 1','Heading 2'):
        style=doc.styles[name]
        style.font.name='Arial'
        style.font.color.rgb=RGBColor(0,0,0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Arial Unicode MS')
        for border in list(style.element.iter(qn('w:pBdr'))):
            border.getparent().remove(border)
    # Some office templates inherit a colored rule from the base style.
    for border in list(doc.styles.element.iter(qn('w:pBdr'))):
        border.getparent().remove(border)
    doc.styles['Normal'].font.size=Pt(10.5)
    doc.styles['Normal'].paragraph_format.space_after=Pt(5)
    doc.styles['Title'].font.size=Pt(22)
    doc.add_paragraph(model['course']+' '+model['lesson']+' 课件图文讲义','Title')
    doc.add_paragraph('课件画面与老师原始语音转写按录像时间配对。转写未经人工校订，可按时间回到录像核对。')
    for i,item in enumerate(model['sections'],1):
        p=doc.add_paragraph('课件画面 '+str(i),'Heading 1')
        p.paragraph_format.keep_with_next=True
        p=doc.add_paragraph(timestamp(item['start'])+' 至 '+timestamp(item['end']))
        p.paragraph_format.keep_with_next=True
        target=Path(assets)/item['file'] if item['file'] else None
        if target and target.is_file():
            p=doc.add_paragraph()
            # Platform JPEGs can omit JFIF/EXIF; normalize in memory so Word's
            # image parser and different office suites accept the same bytes.
            image=io.BytesIO()
            with Image.open(target) as source:
                source.convert('RGB').save(image,format='JPEG',quality=95,subsampling=0,dpi=(96,96))
            image.seek(0)
            p.add_run().add_picture(image,width=Inches(6.5))
            p.paragraph_format.keep_with_next=True
        elif target:
            doc.add_paragraph('课件图片尚未归档')
        if not item['cues']:
            doc.add_paragraph('此画面时段暂无语音转写。')
        for cue in item['cues']:
            p=doc.add_paragraph()
            run=p.add_run(timestamp(cue['start'])+'  ')
            run.font.size=Pt(9)
            p.add_run(cue['text'])
    output=io.BytesIO()
    doc.save(output)
    return output.getvalue()


def build_library(root):
    result={'ready':0,'waiting_subtitles':0,'missing_courseware':0,'updated':0,'errors':[]}
    for folder in sorted(Path(root).iterdir()):
        if not folder.is_dir() or folder.name.startswith('.'):continue
        for video in sorted(folder.glob('*.mp4')):
            stem=video.stem
            try:
                inputs=[folder/(stem+'.vtt'),folder/(stem+'.lesson.json'),folder/(stem+'.assets')/'timeline.json']
                signature=[(p.name,p.stat().st_mtime_ns,p.stat().st_size) if p.exists() else (p.name,None,None) for p in inputs]
                output=folder/(stem+'.handout.json')
                old=read_json(output,{})
                if old.get('version')==VERSION and old.get('signature')==[list(x) for x in signature]:
                    result[old['status']]+=1
                    continue
                model=lesson_model(folder,stem)
                model['signature']=signature
                # Word export is generated on request; the small alignment model
                # is refreshed automatically as subtitles arrive.
                pending=output.with_suffix('.json.tmp')
                pending.write_text(json.dumps(model,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                pending.replace(output)
                result[model['status']]+=1
                result['updated']+=1
            except (OSError,ValueError,KeyError,TypeError) as error:
                result['errors'].append({'course':folder.name,'lesson':stem,'error':type(error).__name__})
    return result


def serve(handler, root, path, head=False):
    if path!='/handout':return False
    try:
        query=parse_qs(urlsplit(handler.path).query)
        folder_name,stem=query['folder'][0],query['lesson'][0]
        if any(v.startswith('.') or '/' in v or '\\' in v or ':' in v for v in (folder_name,stem)):
            raise ValueError('讲义路径无效')
        root=Path(root).resolve()
        folder=(root/folder_name).resolve()
        if not folder.is_relative_to(root) or not (folder/(stem+'.mp4')).is_file():
            raise ValueError('课次不存在')
        model=lesson_model(folder,stem)
        model['folder']=folder_name
        if query.get('format')==['docx']:
            if model['status']!='ready':
                raise ValueError('课件和字幕齐备后可下载 Word 讲义')
            body=docx_bytes(model,folder/(stem+'.assets'))
            kind='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            disposition="attachment; filename*=UTF-8''"+quote(model['course']+' '+stem+' 课件图文讲义.docx')
        else:
            prefix='/media/0/'+quote(folder_name,safe='')+'/'+quote(stem+'.assets',safe='')+'/'
            url='/handout?folder='+quote(folder_name,safe='')+'&lesson='+quote(stem,safe='')+'&format=docx'
            word_available=all(importlib.util.find_spec(name) for name in ('docx','PIL'))
            body=html_document(model,prefix,url if model['status']=='ready' and word_available else None).encode('utf-8')
            kind='text/html; charset=utf-8'
            disposition=None
        status=200
    except (ValueError,KeyError,OSError,ImportError) as error:
        body=str(error).encode('utf-8');kind='text/plain; charset=utf-8';status=400;disposition=None
    handler.send_response(status)
    handler.send_header('Content-Type',kind)
    handler.send_header('Content-Length',str(len(body)))
    handler.send_header('Cache-Control','no-store')
    if disposition:handler.send_header('Content-Disposition',disposition)
    handler.end_headers()
    if not head:handler.wfile.write(body)
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    print(json.dumps(build_library(args.root),ensure_ascii=False))


if __name__=='__main__':main()
