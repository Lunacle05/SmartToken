"""Isolated zero-API planning/replay. This class has no LLM adapter or runner."""
from copy import deepcopy
import json
from decimal import Decimal
from pathlib import Path
from optimization.src.contracts import require, validate_request, validate_models
from optimization.src.optimizer.costs import CostPolicy
from optimization.src.optimizer.routes import rank_routes


class OfflineRouting:
    def __init__(self,bundle):
        require(bundle.get('offline_bundle_version')=='1.0','Invalid offline bundle')
        self.bundle=deepcopy(bundle)
        self.models=self.bundle['models']
        validate_models(self.models)
        require(len(self.models)>=3 and all(m['provider']=='offline_history_only' for m in self.models),'Invalid offline-only model pool')
        require(all(m['quality_source']==bundle['quality_source'] for m in self.models),'Quality cohort mismatch')
        floor=bundle['minimum_quality']
        require(type(floor) in (int,float) and 0<=floor<=1,'Invalid experimental quality floor')
        self.policy=CostPolicy(quality_mode='bottleneck_0_1',quality_source=bundle['quality_source'],
            minimum_quality={d:floor for d in {d for m in self.models for d in m['quality_scores']}},input_includes_context=False)
        self.samples=self.bundle['samples'];self.simulations=self.bundle.get('simulations',[])

    @classmethod
    def load(cls,path):
        return cls(json.loads(Path(path).read_text(encoding='utf-8')))

    def catalog(self):
        return dict(mode='offline',execution_supported=False,inference_api_calls=0,
            minimum_quality=self.bundle['minimum_quality'],quality_source=self.bundle['quality_source'],
            pricing_basis=self.bundle['pricing_basis'],context_basis=self.bundle['context_basis'],
            model_ids=[m['model_id'] for m in self.models],
            samples=[dict(sample_id=s['sample_id'],prompt=s['prompt'],label=s.get('dataset','示例拆分'),
                          mode='offline_replay' if 'outcomes' in s else 'offline_simulation') for s in self.samples+self.simulations])

    def preview(self,request):
        validate_request(request)
        sample=next((s for s in self.samples+self.simulations if s['prompt']==request['original_prompt']),None)
        require(sample is not None,'Choose a loaded historical question or the labeled Split simulation', 'OFFLINE_SAMPLE_NOT_FOUND')
        if 'task_plan' in sample:
            plan=deepcopy(sample['task_plan']);plan['request_id']=request['request_id']
        else:
            plan=dict(schema_version='1.0',request_id=request['request_id'],subtasks=[],
                direct_task=dict(subtask_id='DIRECT',instruction=sample['prompt'],dimensions=sample['dimensions'],
                    depends_on=[],input_refs=['original_prompt'],output_type='text'))
        candidates=dict(schema_version='1.0',request_id=request['request_id'],eligible_models={
            t['subtask_id']:[m['model_id'] for m in self.models] for t in [plan['direct_task']]+plan['subtasks']})
        predictions=dict(schema_version='1.0',request_id=request['request_id'],
            predictor_version=self.bundle['predictor_version']+':offline-cache',predictions=deepcopy(sample['predictions']))
        # Outcomes are intentionally not passed to the optimizer.
        view=rank_routes(request,plan,candidates,predictions,self.models,policy=self.policy)
        view.update(data_mode='offline_replay' if 'outcomes' in sample else 'offline_simulation',
            execution_supported=False,inference_api_calls=0,offline_model_count=len(self.models),callable_model_count=0,
            sample_id=sample['sample_id'],minimum_quality=self.bundle['minimum_quality'],
            pricing_basis=self.bundle['pricing_basis'],input_estimator=self.bundle['input_estimator'])
        if 'outcomes' in sample:
            for recommendation in view['recommendations']:
                route=recommendation['route']
                if route:
                    mid=route['steps'][0]['model_id']
                    recommendation['historical_outcome']=deepcopy(sample['outcomes'][mid])
        view['notes']=[
            '离线模型池仅用于真实历史数据评估和估算优化，不能通过此入口实际调用模型。',
            f"质量门槛 {self.bundle['minimum_quality']} 为显式实验配置，不是已验证的答案正确率保证。",
            '价格由训练部分历史账单拟合；费用是历史价格情景估计，非当前报价或新发生的 API 支出。',
            '输入 Token 按训练字符比例近似；输出 Token 使用已标明的预测器。',
            '历史评分仅在选路后查询；原记录生成设置与页面约束未证实相同。',
            '示例 Split 没有真实生成的上下文与答案，不能计入真实链路质量结论。']+view['notes']
        return view

    def evaluate(self):
        rows=[]
        for index,sample in enumerate(self.samples):
            request=dict(schema_version='1.0',request_id=f'offline-eval-{index}',original_prompt=sample['prompt'],
                constraints=dict(budget_usd=.05,quality_priority='balanced',max_subtasks=4,allow_split=True),
                generation=dict(temperature=0,max_output_tokens=32768))
            view=self.preview(request)
            for recommendation in view['recommendations']:
                route=recommendation['route'];outcome=recommendation.get('historical_outcome')
                rows.append(dict(sample_id=sample['sample_id'],dataset=sample['dataset'],preference=recommendation['preference'],
                    model_id=route['steps'][0]['model_id'] if route else None,
                    predicted_cost_usd=route['estimated_total_cost_usd'] if route else None,
                    historical_score=outcome['score'] if outcome else None,
                    historical_cost_usd=outcome['cost'] if outcome else None))
        aggregates={}
        for priority in ('cost_first','balanced','quality_first'):
            selected=[r for r in rows if r['preference']==priority];completed=[r for r in selected if r['model_id']]
            aggregates[priority]=dict(samples=len(selected),selected=len(completed),
                historical_score_mean=sum(r['historical_score'] for r in completed)/len(completed) if completed else None,
                historical_cost_total_usd=float(sum((Decimal(str(r['historical_cost_usd'])) for r in completed),Decimal(0))),
                forecast_cost_total_usd=float(sum((Decimal(str(r['predicted_cost_usd'])) for r in completed),Decimal(0))))
        return dict(mode='offline_historical_routing_evaluation',inference_api_calls=0,
            quality_reference_split='train',evaluation_split='held-out project test display sample',
            aggregates=aggregates,records=rows,limitations=self.bundle['limitations'],
            split_end_to_end_quality=None,split_quality_reason='No matching multi-step historical execution records')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,default=Path(__file__).resolve().parents[1]/'data/offline/bundle.json')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=OfflineRouting.load(args.bundle).evaluate()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(report['aggregates'],indent=2))
