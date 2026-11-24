"""Live loopback verification; invokes ML/DL forecasts, never final-task models."""
import argparse
import base64
import io
import json
import math
from pathlib import Path
import time
import urllib.error
import urllib.request


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--port',type=int,default=6067)
    args.add_argument('--pid-file',default='outputs/general-web.pid')
    args.add_argument('--assignment-pdf',required=True)
    args.add_argument('--output',default='outputs/general-live-verification.json')
    options=args.parse_args()
    pid=Path(options.pid_file).read_text().strip()
    env=dict(x.split('=',1) for x in Path('/proc/'+pid+'/environ').read_text().split('\0') if '=' in x)
    auth='Basic '+base64.b64encode(('smartspace:'+env['SMARTSPACE_ACCESS_PASSWORD']).encode()).decode()
    base='http://127.0.0.1:'+str(options.port)
    def call(path,body=None,authorized=True):
        req=urllib.request.Request(base+path,headers={'Authorization':auth,'Content-Type':'application/json'} if authorized else {},
                                   data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req,timeout=115) as r:return r.status,r.read()
        except urllib.error.HTTPError as error:return error.code,error.read()
    def attachment(name,data):return dict(name=name,content_base64=base64.b64encode(data).decode())
    prompts=[('book','写一个300字的白夜行读后感'),('translate','把 Hello world 翻译成中文。'),
             ('math','计算 17 乘以 23，并解释计算步骤。'),('coding','Write a Python function that returns the median of a list of integers.'),
             ('email','写一封邮件，礼貌地申请延长作业提交时间。'),('summary','总结以下内容：本季度收入从100增长到120，成本从80增长到90。'),
             ('knowledge','解释什么是光合作用。'),('json','用JSON输出三个城市及其国家，字段为city和country。'),
             ('multi_step','先计算100增长到120的增长率，再写一段50字的业务总结。'),
             ('uncertain_split','Write a Python function to return the median of a list of numbers.')]
    from syh.tests.test_materials import docx,xlsx
    from syh.tests.test_pdf_ocr import scanned_pdf
    from PIL import Image,ImageDraw,ImageFont
    image=Image.new('RGB',(900,220),'white');draw=ImageDraw.Draw(image)
    draw.text((20,35),'Homework: calculate 6 x 7 = 42',font=ImageFont.truetype('DejaVuSans.ttf',36),fill='black')
    png,jpg=io.BytesIO(),io.BytesIO();image.save(png,format='PNG');image.save(jpg,format='JPEG')
    files=[('text_pdf','assignment.pdf',Path(options.assignment_pdf).read_bytes()),
           ('scan_pdf','scan.pdf',scanned_pdf()),('docx','assignment.docx',docx()),('xlsx','data.xlsx',xlsx()),
           ('csv','data.csv',b'value\n100\n120\n'),('txt','assignment.txt','作业：计算100增长到120的增长率。'.encode()),
           ('md','assignment.md',b'# Homework\nExplain what photosynthesis means.'),
           ('json','data.json',b'{"revenue":[100,120]}'),('png','scan.png',png.getvalue()),('jpeg','scan.jpg',jpg.getvalue())]
    checks=[]
    scenarios=[(name,prompt,[]) for name,prompt in prompts]+[(name,'帮我完成一下这个作业',[attachment(fn,data)]) for name,fn,data in files]
    for name,prompt,attachments in scenarios:
        body=dict(schema_version='1.0',request_id='general-verification-'+name,original_prompt=prompt,
            constraints=dict(budget_usd=.05,quality_priority='balanced',max_subtasks=4,allow_split=True),
            generation=dict(temperature=0,max_output_tokens=32768),attachments=attachments)
        start=time.monotonic();status,raw=call('/api/v1/recommendations',body);data=json.loads(raw)
        assert status==200,(name,status,data.get('error'))
        f=data['forecast'];assert len(f['rows'])==5,(name,f)
        assert data['actual_total_tokens'] is None and not data['execution_performed'] and not data['execution_supported']
        assert not f['quality_guaranteed']
        assert all(type(r['estimated_total_tokens']) is int and r['estimated_total_tokens']==r['input_tokens_est']+r['output_tokens_est'] for r in f['rows'])
        if attachments:assert data['materials']['sources'] and data['materials']['extracted_text_chars']>0
        if name in ('scan_pdf','png','jpeg'):assert f['status']=='partial' and data['materials']['requires_review']
        if name=='book':assert any(r['quality_evidence'] for r in f['rows'])
        checks.append(dict(case=name,http=status,strict_status=data['status'],forecast_status=f['status'],
            rows=len(f['rows']),total_tokens=[r['estimated_total_tokens'] for r in f['rows']],
            material_chars=data['materials']['extracted_text_chars'],material_warnings=data['materials']['warnings'],
            elapsed_seconds=round(time.monotonic()-start,3)))
    failures=[]
    for name,file in [('corrupt_pdf',attachment('bad.pdf',b'not pdf')),('unsupported',attachment('bad.exe',b'abc'))]:
        invalid=dict(body,request_id=name,attachments=[file])
        code,raw=call('/api/v1/recommendations',invalid)
        assert code==422,(name,code)
        failures.append(dict(case=name,http=code,error=json.loads(raw)['error']['code']))
    security={'unauthorized':call('/',authorized=False)[0]}
    assert security['unauthorized']==401
    for path in ['/api/chat','/api/v1/run','/api/executions','/api/reports/generate']:
        security[path]=call(path,{})[0];assert security[path]==405
    report=dict(verified=True,cases=checks,invalid_inputs=failures,security=security,
                task_executions=0,actual_tokens=None)
    Path(options.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(verified=True,cases=len(checks),invalid_inputs=len(failures),security=security,
                         book=checks[0],pdf=next(c for c in checks if c['case']=='text_pdf'),
                         scanned=next(c for c in checks if c['case']=='scan_pdf')),ensure_ascii=False))


if __name__=='__main__':main()
