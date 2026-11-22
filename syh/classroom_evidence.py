"""Reproduce classroom comparisons using an independent exhaustive oracle."""
import argparse
from decimal import Decimal, ROUND_CEILING
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import tempfile
from syh.src.demo_service import DemoService
from syh.src.showcase import SCENARIOS


def enumerate_routes(snapshot, floor):
    # Deliberately does not import solver, objective, or cost functions.
    models={m['model_id']:m for m in snapshot['models']}
    preds={(p['subtask_id'],p['model_id']):p for p in snapshot['predictions']['predictions']}
    plan=snapshot['plan']; request=snapshot['request']; rows=[]
    for kind,tasks in [('direct',[plan['direct_task']]),('split',plan['subtasks'])]:
        if kind=='split' and not 2<=len(tasks)<=4:continue
        tasks=sorted(tasks,key=lambda t:t['subtask_id'])
        for mids in product(*[snapshot['candidates']['eligible_models'][t['subtask_id']] for t in tasks]):
            assignment=dict(zip([t['subtask_id'] for t in tasks],mids)); total=Decimal(0); quality=Decimal(1); valid=True
            for t,mid in zip(tasks,mids):
                m=models[mid]; p=preds[t['subtask_id'],mid]
                context=sum(preds[ref[:-7],assignment[ref[:-7]]]['output_tokens_est'] for ref in t['input_refs'] if ref.endswith('.output'))
                scores=[Decimal(str(m['quality_scores'][d])) for d in t['dimensions']]
                if (not m['callable'] or 'text' not in m['input_modalities'] or min(scores)<Decimal(str(floor)) or
                    p['input_tokens_est']+context+max(p['output_tokens_est'],request['generation']['max_output_tokens'])>m['context_window_tokens']):
                    valid=False;break
                quality=min(quality,*scores)
                total+=((p['input_tokens_est']+context)*Decimal(str(m['pricing']['input_usd_per_1m']))+
                        p['output_tokens_est']*Decimal(str(m['pricing']['output_usd_per_1m'])))/1000000
            if valid and total<=Decimal(str(request['constraints']['budget_usd'])):
                rows.append(dict(kind=kind,mids=mids,cost=total,quality=quality))
    return rows


def key(row, priority):
    c,q=row['cost'],row['quality']
    if priority=='cost_first':prefix=(c,-q)
    elif priority=='quality_first':prefix=(-q,c)
    else:prefix=(1,-Fraction(q)/Fraction(c),c,-q) if c else (0,-q,c)
    return (*prefix,row['kind']!='direct',row['mids'])


def verify_plan(service, prompt, budget=.05, floor=.5):
    view=service.plan(dict(prompt=prompt,budget_usd=budget,minimum_quality=floor))
    with service.connect() as db:
        snapshot=json.loads(db.execute('SELECT payload FROM plans WHERE id=?',(view['plan_id'],)).fetchone()[0])
    rows=enumerate_routes(snapshot,floor)
    for group in view['recommendations']:
        expected=sorted(rows,key=lambda r:key(r,group['preference']))[:3]
        actual=group['routes']
        assert len(actual)==len(expected)
        for route,ref in zip(actual,expected):
            assert route['plan_type']==ref['kind']
            assert tuple(s['model_id'] for s in sorted(route['steps'],key=lambda s:s['subtask_id']))==ref['mids']
            assert abs(Decimal(str(route['estimated_total_cost_usd']))-ref['cost'])<Decimal('1e-18')
            assert abs(Decimal(str(route['estimated_quality']))-ref['quality'])<Decimal('1e-15')
    return view, rows


def generate(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    bundle=json.loads((Path(__file__).parent/'data/offline/bundle.json').read_text(encoding='utf-8'))
    cases=[]; checks=0; selections=0
    with tempfile.TemporaryDirectory() as temp:
        service=DemoService(bundle,Path(temp)/'evidence.db')
        for scenario in SCENARIOS:
            view,rows=verify_plan(service,scenario['prompt']);checks+=1
            case_dir=output/scenario['id'];case_dir.mkdir(exist_ok=True)
            results={}
            for group in view['recommendations']:
                for route in group['routes']:
                    result=service.simulate(dict(plan_id=view['plan_id'],route_id=route['route_id']))
                    assert [(t['subtask_id'],t['model_id']) for t in result['trace']]==[(s['subtask_id'],s['model_id']) for s in route['steps']]
                    assert result['actual_cost_usd'] is None and result['actual_quality'] is None
                    assert result['api_calls']==0 and all(t['simulated_output'] for t in result['trace'])
                    results[route['route_id']]=result; selections+=1
            cheapest=min(r['cost'] for r in rows)
            boundaries=[]
            # HTTP budgets are JSON numbers. Use a declared 12-decimal grid:
            # binary source-price artifacts may place the exact cost between ticks.
            quantum=Decimal('0.000000000001')
            threshold=cheapest.quantize(quantum,rounding=ROUND_CEILING)
            for name,budget in [('zero',Decimal(0)),('below',threshold-quantum),('first_feasible_tick',threshold),('above',threshold+quantum)]:
                tested,valid=verify_plan(service,scenario['prompt'],float(budget));checks+=1
                counts=[len(g['routes']) for g in tested['recommendations']]
                assert ((not any(counts)) if name in ('zero','below') else all(counts)), (scenario['id'],name,str(budget),counts)
                boundaries.append(dict(name=name,budget_usd=str(budget),routes_per_strategy=counts))
            high,_=verify_plan(service,scenario['prompt'],floor=1);checks+=1
            assert all(not g['routes'] for g in high['recommendations'])
            direct=sorted([r for r in rows if r['kind']=='direct'],key=lambda r:key(r,'cost_first'))
            split=sorted([r for r in rows if r['kind']=='split'],key=lambda r:key(r,'cost_first'))
            serialize=lambda r:dict(cost_usd=str(r['cost']),quality_reference=str(r['quality']),models=list(r['mids'])) if r else None
            cases.append(dict(id=scenario['id'],title=scenario['title'],prompt=scenario['prompt'],
                best_direct=serialize(direct[0] if direct else None),best_split=serialize(split[0] if split else None),
                winners=[dict(strategy=g['preference'],plan_type=g['routes'][0]['plan_type'],
                    models=[s['model_id'] for s in g['routes'][0]['steps']],cost_usd=g['routes'][0]['estimated_total_cost_usd'],
                    quality_reference=g['routes'][0]['estimated_quality'],saving_percent=g['routes'][0]['comparison']['estimated_saving_percent']) for g in view['recommendations']],
                budget_boundaries=boundaries,budget_grid_usd=str(quantum),minimum_exact_cost_usd=str(cheapest),
                quality_one_no_solution=True,assumed_dimensions=view['unsupported_quality_dimensions']))
            for name,value in [('plan.json',view),('results.json',results)]:
                (case_dir/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    summary=dict(passed=True,scenario_count=len(cases),oracle_comparisons=checks,path_selections_checked=selections,
        cost_policy=dict(context='all dependency outputs added to next input',planner_calls=0,merge_calls=0,retries=0),
        evidence_scope='Exact rankings under historical prices, historical quality references and scenario token estimates; not measured model answer quality.',
        cases=cases)
    (output/'comparison.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    lines=['# 课堂展示：算法对比证据','', '以下由 `python -m syh.classroom_evidence` 重建。金额为 USD 预计值。独立全枚举不调用求解器、费用函数或排序函数。', '',
           '当前展示没有模型规划/汇总调用与重试，因此这三项为零；Split 已计入依赖输出作为后续输入的费用。配置额外调用后的完整费用另由原优化器测试覆盖。','']
    for c in cases:
        lines += ['## '+c['title'],'',c['prompt'],'']
        for label,ref in [('Direct',c['best_direct']),('Split',c['best_split'])]:
            lines.append(f"- 最低费用 {label}：预计 ${Decimal(ref['cost_usd']):.8f}，质量参考 {Decimal(ref['quality_reference']):.4f}，{' → '.join(ref['models'])}。" if ref else f'- {label} 无可行路径。')
        labels=dict(cost_first='省钱',balanced='均衡',quality_first='质量')
        for w in c['winners']:lines.append(f"- {labels[w['strategy']]}：{w['plan_type']}，{' → '.join(w['models'])}，预计 ${w['cost_usd']:.8f}，质量参考 {w['quality_reference']:.4f}，相对固定较强模型预计节省 {w['saving_percent']:.2f}%。")
        labels=dict(zero='零',below='首次可行刻度前一格',first_feasible_tick='首次可行刻度',above='后一格')
        for b in c['budget_boundaries']:lines.append(f"- 预算{labels[b['name']]} = ${b['budget_usd']}：三策略路径数 {b['routes_per_strategy']}。")
        lines += [f"- 质量门槛 1 时无解；缺证据的假设维度：{c['assumed_dimensions']}。",'']
    lines += [f"共 {checks} 次输入/约束组合与全枚举一致，{selections} 次路径选择与产物轨迹核对通过。",'',
              '预算刻度为0.000000000001 USD；首次可行刻度按精确成本向上取整，不将无法用JSON浮点表达的全部小数当作输入。',
              '三种策略允许选中同一路径；Split 不保证比 Direct 便宜。质量参考是历史所需能力最低分，缺失维度的 0.5 是明确情景假设。',
              '具体案例产物为规则计算或编写的展示样例；路径影响模型分工、依赖和预计费用，相同任务的规则答案不随模型改变。']
    (output/'COMPARISON.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return dict(passed=True,scenarios=len(cases),oracle_comparisons=checks,path_selections=selections)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(generate(parser.parse_args().output)))
