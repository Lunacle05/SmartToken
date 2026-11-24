"""Existing-web demonstration: real allocation algorithm, explicit simulated execution."""
from copy import deepcopy
from contextlib import contextmanager, closing
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
from syh.src.contracts import require, number, topological
from syh.src.optimizer.costs import CostPolicy, usd
from syh.src.optimizer.routes import rank_routes
from syh.src.showcase import VERSION, build_artifact


class DemoService:
    def __init__(self,bundle,database):
        self.bundle=deepcopy(bundle);self.database=Path(database)
        self.database.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS results(plan_id TEXT, route_id TEXT, payload TEXT NOT NULL, PRIMARY KEY(plan_id,route_id))')

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.database)) as db:
            with db:yield db

    def plan(self,payload):
        prompt=payload.get('prompt');budget=payload.get('budget_usd',.05);floor=payload.get('minimum_quality',.5)
        require(isinstance(prompt,str) and 0<len(prompt.strip())<=12000,'请输入 1–12000 字符的任务')
        require(number(budget) and number(floor) and floor<=1,'预算或质量门槛无效')
        prompt=prompt.strip()
        coding=bool(re.search(r'代码|编程|python|javascript|程序|code|function|sql',prompt,re.I))
        maths=bool(re.search(r'计算|数学|复利|增长|平均|总和|利率|calculate|math|interest|sum|\d',prompt,re.I))
        dims=(['coding'] if coding else [])+(['math'] if maths else []) or ['knowledge']
        # Explicit authored simulation planner; it never impersonates LY's ML.
        instructions=[]
        if coding:instructions.append(('coding','根据用户任务设计并编写程序'))
        if maths:instructions.append(('math','根据用户提供的数据完成计算并检查单位'))
        if not instructions and re.search(r'并|然后|分析|报告|方案|计划|and|then',prompt,re.I):
            instructions.append(('knowledge','整理任务要求和已提供的信息'))
        if len(instructions)<2 and re.search(r'并|然后|再|分析|报告|方案|计划|and|then',prompt,re.I):
            instructions.append((dims[-1],'检查结果并整理用户要求的交付内容'))
        instructions=instructions[:4]
        if len(instructions)==1:instructions=[]
        delivery=build_artifact(prompt)
        if delivery:
            instructions=[(s['dimension'],s['function']) for s in delivery['stages']]
            dims=list(dict.fromkeys(d for d,_ in instructions))
        tasks=[]
        for i,(dim,text) in enumerate(instructions):
            deps=[f'T{i}'] if i else []
            tasks.append(dict(subtask_id=f'T{i+1}',instruction=text+'：'+prompt,dimensions=[dim],depends_on=deps,
                input_refs=['original_prompt']+[d+'.output' for d in deps],output_type='text'))
        pid='demo-'+hashlib.sha256(json.dumps([prompt,budget,floor,self.bundle['quality_source'],VERSION],ensure_ascii=False).encode()).hexdigest()[:24]
        request=dict(schema_version='1.0',request_id=pid,original_prompt=prompt,
            constraints=dict(budget_usd=budget,quality_priority='balanced',allow_split=True,max_subtasks=4),
            generation=dict(temperature=0,max_output_tokens=32768))
        plan=dict(schema_version='1.0',request_id=pid,subtasks=tasks,direct_task=dict(subtask_id='DIRECT',instruction=prompt,
            dimensions=dims,depends_on=[],input_refs=['original_prompt'],output_type='text'))
        models=deepcopy(self.bundle['models']);unsupported=sorted({d for t in [plan['direct_task']]+tasks for d in t['dimensions']
            if any(m['quality_scores'].get(d) is None for m in models)})
        source=self.bundle['quality_source'] if not unsupported else 'demo-assumed-missing-dimensions-v1:'+self.bundle['quality_source']
        for model in models:
            for d in unsupported:
                if model['quality_scores'].get(d) is None:model['quality_scores'][d]=.5
            model['quality_source']=source
        policy=CostPolicy(quality_mode='bottleneck_0_1',quality_source=source,input_includes_context=False,
            minimum_quality={d:floor for d in set(dims)|{d for t in tasks for d in t['dimensions']}})
        predictions=[]
        for task in [plan['direct_task']]+tasks:
            length=len(task['instruction'])
            for model in models:
                stats=self.bundle['training_statistics'][model['model_id']]
                predictions.append(dict(subtask_id=task['subtask_id'],model_id=model['model_id'],
                    input_tokens_est=max(1,math.ceil(length*stats['input_tokens_per_character'])),
                    output_tokens_est=max(1,math.ceil(stats['output_tokens_mean']*min(2,max(.25,length/300))))))
        candidates=dict(schema_version='1.0',request_id=pid,eligible_models={t['subtask_id']:[m['model_id'] for m in models]
            for t in [plan['direct_task']]+tasks})
        matrix=dict(schema_version='1.0',request_id=pid,predictor_version='demo_train_mean_length_scenario_v1',predictions=predictions)
        view=rank_routes(request,plan,candidates,matrix,models,policy=policy)
        direct=[m for m in models if min(m['quality_scores'][d] for d in dims)>=floor]
        strong=max(direct,key=lambda m:(min(m['quality_scores'][d] for d in dims),m['model_id'])) if direct else None
        baseline=None
        if strong:
            row=next(p for p in predictions if p['subtask_id']=='DIRECT' and p['model_id']==strong['model_id'])
            baseline=dict(label='固定较强模型直接完成同一任务（预计）',model_id=strong['model_id'],
                estimated_cost_usd=float(usd(row['input_tokens_est'],row['output_tokens_est'],strong)),
                quality_proxy=min(strong['quality_scores'][d] for d in dims),selection_basis='所需能力历史短板分最高的单一模型；费用同一价格/预测口径')
        for group in view['recommendations']:
            for route in group['routes']:
                identity=[route['plan_type'],[(s['subtask_id'],s['model_id']) for s in route['steps']]]
                route['route_id']=hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:16]
                base=Decimal(str(baseline['estimated_cost_usd'])) if baseline else None
                difference=base-Decimal(str(route['estimated_total_cost_usd'])) if base is not None else None
                route['comparison']=dict(estimated_saving_usd=float(difference) if difference is not None else None,
                    estimated_saving_percent=float(difference/base*100) if base else None,
                    quality_proxy_difference=route['estimated_quality']-baseline['quality_proxy'] if baseline else None)
        view.update(demo_version='1.0',plan_id=pid,original_prompt=prompt,task_plan=plan,baseline=baseline,
            data_mode='interactive_simulation',api_calls=0,real_execution_available=False,unsupported_quality_dimensions=unsupported,
            planner_source='SYH Demo 规则情景拆分，非 LY 真实 ML 结果',
            prediction_source='训练均值与文本长度的情景模拟，非本次 DL 推理',minimum_quality=floor,
            answer_notice='选择路径后返回明确标注的示例结果，不进行 LLM 调用；通用任务只展示交付草稿。')
        # Reproduction inputs are internal audit data, not a frozen V1.0 change.
        snapshot=dict(view=view,request=request,models=models,plan=plan,candidates=candidates,
            predictions=matrix,delivery=delivery,artifact_version=VERSION)
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO plans VALUES(?,?)',(pid,json.dumps(snapshot,ensure_ascii=False,allow_nan=False)))
        return view

    def simulate(self,payload):
        pid,rid=payload.get('plan_id'),payload.get('route_id')
        require(isinstance(pid,str) and isinstance(rid,str),'请先选择路径')
        with self.connect() as db:
            saved=db.execute('SELECT payload FROM plans WHERE id=?',(pid,)).fetchone()
            cached=db.execute('SELECT payload FROM results WHERE plan_id=? AND route_id=?',(pid,rid)).fetchone()
        require(saved is not None,'方案已过期，请重新计算','DEMO_PLAN_NOT_FOUND')
        snapshot=json.loads(saved[0]);view=snapshot['view']
        route=next((r for g in view['recommendations'] for r in g['routes'] if r['route_id']==rid),None)
        require(route is not None,'该路径不属于此方案','DEMO_ROUTE_NOT_FOUND')
        if cached:return json.loads(cached[0])
        answer,kind=self.example_answer(view['original_prompt'])
        delivery=snapshot.get('delivery')
        trace=[dict(subtask_id=s['subtask_id'],model_id=s['model_id'],function=s['function'],depends_on=s['depends_on'],
            status='simulated',input_tokens_est=s['input_tokens_est'],output_tokens_est=s['output_tokens_est'],
            actual_input_tokens=None,actual_output_tokens=None,actual_cost_usd=None,
            simulated_output=('示例步骤：'+s['function']+'。\n'+answer if i==len(route['steps'])-1 else '示例中间产物：已整理本步骤的处理要求；此文本由 Demo 模板提供。')) for i,s in enumerate(route['steps'])]
        outputs={}
        if delivery:
            for i,row in enumerate(trace):
                row['simulated_output']=delivery['body'] if route['plan_type']=='direct' else delivery['stages'][i]['output']
        for row in trace:
            require(set(row['depends_on'])<=outputs.keys(),'模拟路径依赖不完整','INVALID_DAG')
            row['simulated_context']={sid:outputs[sid] for sid in row['depends_on']}
            outputs[row['subtask_id']]=row['simulated_output']
        result=dict(demo_version='1.0',plan_id=pid,route_id=rid,status='simulated',execution_mode='simulation_only',
            original_prompt=view['original_prompt'],selected_route=route,trace=trace,example_answer=answer,answer_source=kind,
            estimated_cost_usd=route['estimated_total_cost_usd'],comparison=route['comparison'],baseline=view['baseline'],
            actual_cost_usd=None,actual_quality=None,api_calls=0,quality_verified=False,
            artifact_provenance=delivery['provenance'] if delivery else 'illustrative_template',
            artifact_inputs=delivery['inputs'] if delivery else {},artifact_version=snapshot.get('artifact_version'),
            real_execution=dict(enabled=False,adapter=None,key_configured=False,note='真实执行接入口保留；后续通过服务器配置接入，Demo 不读取或使用 API Key。'))
        with self.connect() as db:db.execute('INSERT OR IGNORE INTO results VALUES(?,?,?)',(pid,rid,json.dumps(result,ensure_ascii=False,allow_nan=False)))
        return result

    @staticmethod
    def example_answer(prompt):
        delivery=build_artifact(prompt)
        if delivery:return delivery['body'],delivery['source']
        nums=[Decimal(n) for n in re.findall(r'(?<![A-Za-z])\d+(?:\.\d+)?',prompt)]
        if re.search(r'增长|growth',prompt,re.I) and len(nums)>=2 and nums[0]!=0:
            return f'示例计算：若前两个数字依次为原值 {nums[0]}、新值 {nums[1]}，增长率为 {(nums[1]-nums[0])/nums[0]*100:.2f}%。\n这是参数顺序假设下的规则计算，非模型回答。','deterministic_growth_template'
        return ('模拟交付草稿\n\n任务：'+prompt+'\n\n1. 明确输入资料、目标和交付格式。\n2. 按已选择路径完成各步骤并传递中间结果。\n3. 汇总结果，检查数据与结论是否一致。\n\n这是适配该任务的流程草稿，用于演示产品交互；没有生成或验证真实任务答案。'),'illustrative_task_outline'
