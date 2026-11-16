"""Smoke 10 V1.0 plans + legacy conversion using explicit demo labels (NO LLM)."""
from __future__ import annotations
import json
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from ly.src.task_decomposer.demo_classifier import DemoRuleClassifier
from ly.integration.bridge import PlannerBridge
from ly.src.task_decomposer.validator import validate_plan_for_request
from ly.src.task_decomposer.adapter import task_plan_to_task_plans

PROMPTS=[
 '解释机器学习的基本概念。',
 '同时总结A文档和B文档，分别输出三个要点。',
 '先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。',
 '先写Python计算增长率，然后用中文解释结果，最后给出两条建议。',
 '同时翻译A文档和B文档，分别输出中文要点。',
 '第一步清洗数据，第二步训练模型，第三步生成报告。',
 '先读取数据，接着同时检索和校验，再分析原因，最终生成说明。',
 '请用中文解释什么是梯度下降。',
 '先生成产品文案，然后翻译成日语。',
 '写SQL计算总销售额，最后生成Markdown表格。',
]

def run():
    bridge=PlannerBridge(classifier=DemoRuleClassifier())
    report={'mode':'TRAINED_DATA_B_SPLITTER_WITH_DEMO_CLASSIFIER_NOT_REAL_V5',
            'classifier_source':'DEMO_RULE_MOCK',
            'splitter_source':bridge.splitter_evidence,
            'real_llm_calls':0,'real_usage':None,'real_cost':None,'cases':[]}
    for index,prompt in enumerate(PROMPTS,1):
        req={'schema_version':'1.0','request_id':f'repair-smoke-{index:02d}',
            'original_prompt':prompt,
            'constraints':{'budget_usd':0.05,'quality_priority':'balanced',
                           'max_subtasks':4,'allow_split':True},
            'generation':{'temperature':0.2,'max_output_tokens':1024}}
        plan=bridge.analyze(req)
        validate_plan_for_request(plan,req)
        converted=task_plan_to_task_plans(plan,prompt)
        assert converted['canonical_task_plan']['direct_task']==plan['direct_task']
        report['cases'].append({'request_id':req['request_id'],'subtasks':len(plan['subtasks']),
             'depends_on':[t['depends_on'] for t in plan['subtasks']],
             'valid_schema':True,'direct_preserved':True,
             'split_strategy':bridge.decomposer.last_plan_strategy,
             'fallback_reason':bridge.decomposer.last_fallback_reason})
    report['total']=len(report['cases'])
    report['passed']=sum(int(x['valid_schema']) for x in report['cases'])
    output=Path(__file__).resolve().parents[1]/'evaluation/repair_taskplan_smoke_20261116.json'
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('MOCK / TaskPlan validation',report['passed'],'/',report['total'])
    return report
if __name__=='__main__':run()
