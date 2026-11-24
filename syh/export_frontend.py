"""Make an offline interactive HTML export of the existing rendered front end."""
import argparse
import base64
import json
from pathlib import Path
import re
import tempfile
from syh.src.demo_service import DemoService
from syh.src.showcase import SCENARIOS


def export(dom,output):
    root=Path(__file__).resolve().parents[1];frontend=root/'llc/frontend'
    html=Path(dom).read_text(encoding='utf-8')
    for old,new in {
        '算法 Demo · 模拟执行 · 零 LLM 调用':'SmartToken','产品原型 · Demo':'智能模型工作台',
        '下载演示数据':'下载任务数据','在每类最多三条路径中选择一条进行模拟。':'在每类最多三条路径中选择一条查看结果。',
        '算法计算真实运行；模型执行和示例回答使用明确标注的模拟。':'比较模型分工、费用和质量，选择适合你的任务路径。',
        'Demo 模拟 · 不调用 LLM · 不使用 API Key':'智能任务路由',
        'SmartSpace 的演示建议不代表真实效果。请结合模型 usage 与质量评测数据验证。':'选择适合你的任务路径。'
    }.items():html=html.replace(old,new)
    html=html.replace('SmartSpace','SmartToken').replace('SMARTSPACE','SMARTTOKEN')
    # Older page snapshots embed the obsolete wordmark as a PNG data URI.
    html=re.sub(r'(<img\b[^>]*class="logo-wordmark"[^>]*src=")[^"]+("[^>]*>)',
        r'\1./assets/smarttoken-wordmark.svg\2',html)
    html=re.sub(r'(<div class="syh-overview">.*?</span>)\s*<p>.*?</p>\s*<p>.*?</p>',r'\1',html,flags=re.S)
    html=re.sub(r'<script\b[^>]*>.*?</script>','',html,flags=re.S|re.I)
    def css(match):
        tag=match.group(0);found=re.search(r'href="([^"]+)"',tag)
        if not found:return ''
        href=found.group(1)
        path=root/'syh/web/demo.css' if href=='/syh-assets/demo.css' else frontend/href.removeprefix('./')
        if not path.is_file():return ''
        marker=' id="syh-demo-style"' if href=='/syh-assets/demo.css' else ''
        return '<style'+marker+'>'+path.read_text(encoding='utf-8')+'</style>'
    html=re.sub(r'<link\b[^>]*rel="stylesheet"[^>]*>',css,html)
    for name in ('smarttoken-wordmark.svg','smartspace-mark.png'):
        mime='image/svg+xml' if name.endswith('.svg') else 'image/png'
        uri='data:'+mime+';base64,'+base64.b64encode((frontend/'assets'/name).read_bytes()).decode()
        html=html.replace('./assets/'+name,uri)
    bundle=json.loads((root/'syh/data/offline/bundle.json').read_text(encoding='utf-8'))
    plan=json.loads((root/'syh/docs/user-demo-2026-11-21/plan.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory() as directory:
        service=DemoService(bundle,Path(directory)/'export.db')
        plan=service.plan(dict(prompt=plan['original_prompt'],budget_usd=.05))
        results={r['route_id']:service.simulate(dict(plan_id=plan['plan_id'],route_id=r['route_id']))
                 for g in plan['recommendations'] for r in g['routes']}
        showcases=[]
        for scenario in SCENARIOS:
            case=service.plan(dict(prompt=scenario['prompt']))
            case_results={r['route_id']:service.simulate(dict(plan_id=case['plan_id'],route_id=r['route_id']))
                for g in case['recommendations'] for r in g['routes']}
            showcases.append(dict(title=scenario['title'],plan=case,results=case_results))
    js=(root/'syh/web/demo-workbench.js').read_text(encoding='utf-8').replace('export ','')
    begin=js.index('async function post(');end=js.index('function demoCard',begin)
    js=js[:begin]+'''async function post(url,body){
      if(url.endsWith('/simulate')&&EXPORT_RESULTS[body.route_id]&&body.plan_id===EXPORT_PLAN.plan_id)return EXPORT_RESULTS[body.route_id];
      throw new Error('此文件为可离线查看的页面快照；新任务请在项目原网页中输入。');
    }
    '''+js[end:]
    data=lambda value:json.dumps(value,ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    initial=plan['recommendations'][0]['routes'][1]['route_id']
    boot='let EXPORT_PLAN='+data(plan)+';let EXPORT_RESULTS='+data(results)+';const SHOWCASES='+data(showcases)+';\n'+js+f'''
    const panel=document.querySelector('.syh-demo').parentElement;
    mountDemoWorkbench(panel,EXPORT_PLAN,{{result:EXPORT_RESULTS[{json.dumps(initial)}]}});
    const chooser=document.createElement('div');chooser.className='syh-demo';
    const label=document.createElement('label');label.textContent='选择展示任务 ';
    const select=document.createElement('select');select.className='input';
    const placeholder=document.createElement('option');placeholder.textContent='当前任务';placeholder.value='';placeholder.disabled=true;select.append(placeholder);
    SHOWCASES.forEach((c,i)=>{{const option=document.createElement('option');option.value=String(i);option.textContent=c.title;select.append(option);}});
    const prompt=document.createElement('p');prompt.textContent=EXPORT_PLAN.original_prompt;
    label.append(select);chooser.append(label,prompt);panel.before(chooser);
    select.onchange=()=>{{
      if(select.value==='')return;
      const c=SHOWCASES[Number(select.value)];EXPORT_PLAN=c.plan;EXPORT_RESULTS=c.results;
      prompt.textContent=c.plan.original_prompt;
      document.querySelectorAll('.user-bubble').forEach(b=>b.textContent=c.plan.original_prompt);
      mountDemoWorkbench(panel,EXPORT_PLAN,{{result:EXPORT_RESULTS[c.plan.recommendations[0].routes[1].route_id]}});
    }};
    document.querySelectorAll('input,textarea').forEach(input=>input.disabled=true);
    document.querySelectorAll('a').forEach(a=>a.addEventListener('click',event=>event.preventDefault()));
    document.querySelectorAll('button').forEach(button=>{{
      if(button.textContent.includes('下载任务数据'))button.onclick=()=>downloadDemo({{plan:EXPORT_PLAN,results:EXPORT_RESULTS}});
    }});
    '''
    html=html.replace('</body>','<script type="module">'+boot.replace('</script','<\\/script')+'</script></body>')
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text('\n'.join(line.rstrip() for line in ('<!doctype html>\n'+html).splitlines())+'\n',encoding='utf-8')
    return dict(file=str(output),bytes=output.stat().st_size,profiles=3,offline=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dom',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(export(args.dom,args.output),ensure_ascii=True))
