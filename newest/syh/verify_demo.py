"""Reproducible existing-front-end Demo evidence; no LLM calls."""
import argparse
import json
from pathlib import Path
import tempfile
from syh.src.demo_service import DemoService


def verify(output):
    bundle=json.loads((Path(__file__).parent/'data/offline/bundle.json').read_text(encoding='utf-8'))
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        service=DemoService(bundle,Path(directory)/'demo.sqlite3')
        plan=service.plan(dict(prompt='请用Python编写复利程序，再计算本金100、利率10%、2期后的金额。'))
        assert [len(g['routes']) for g in plan['recommendations']]==[3,3,3]
        route=plan['recommendations'][0]['routes'][1]
        result=service.simulate(dict(plan_id=plan['plan_id'],route_id=route['route_id']))
        assert result['route_id']==route['route_id'] and '121.00' in result['example_answer']
        assert result['actual_cost_usd'] is None and result['api_calls']==0
        generic=service.plan(dict(prompt='为一家小企业设计市场调研方案，并整理报告。'))
        assert generic['unsupported_quality_dimensions']
        negative=service.plan(dict(prompt='写Python计算复利100、10%、2期',budget_usd=0))
        assert all(not g['routes'] for g in negative['recommendations'])
    summary=dict(passed=True,free_input=True,paths_per_category=[3,3,3],selected_alternative_exact=True,
        compound_example='121.00',actual_cost_usd=None,actual_quality=None,llm_calls=0,
        generic_quality_assumptions_visible=True,zero_budget_no_fake_routes=True,real_execution_enabled=False)
    for name,value in [('plan.json',plan),('simulation.json',result),('summary.json',summary)]:
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(verify(parser.parse_args().output)))
