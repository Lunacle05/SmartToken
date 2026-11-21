"""Six explicitly synthetic file bundles; no task classifier or token model."""
from copy import deepcopy
import json
from pathlib import Path
from syh.src.handoff import FILES
from syh.src.mocks import load


CASES = [
    ('sales_2_steps', '写Python计算Q1=100、Q2=120的增长率，再用中文解释。', [
        ('编写Python计算季度增长率', ['coding', 'math'], []),
        ('根据计算结果用中文解释', ['reasoning', 'multilingual'], [1])]),
    ('sorting_2_steps', '实现插入排序，并根据代码解释时间复杂度。', [
        ('实现插入排序函数', ['coding'], []),
        ('根据排序代码分析复杂度', ['reasoning', 'math'], [1])]),
    ('interest_3_steps', '计算本金1000年利率5%的三年复利，解释公式并翻译为英文。', [
        ('计算三年复利金额', ['math'], []),
        ('解释复利公式和计算步骤', ['reasoning'], [1]),
        ('将计算与解释翻译为英文', ['multilingual'], [1, 2])]),
    ('report_4_steps', '根据给定销售额100、120整理数据，计算增长率，解释变化，输出中文JSON总结。', [
        ('整理给定销售数据', ['knowledge'], []),
        ('计算销售增长率', ['math'], [1]),
        ('依据给定数据解释变化', ['reasoning'], [1, 2]),
        ('输出中文JSON总结', ['multilingual', 'instruction_following'], [2, 3])]),
    ('parallel_3_steps', '分别计算10到20的增长率与20到30的增长率，然后比较结果。', [
        ('计算10到20的增长率', ['math'], []),
        ('计算20到30的增长率', ['math'], []),
        ('比较两个增长率', ['reasoning'], [1, 2])]),
    ('simple_direct', '计算2加3。', []),
]


def build(directory):
    directory = Path(directory)
    paths = []
    for name, prompt, steps in CASES:
        request = load('01_')
        request.update(request_id='mock-' + name, original_prompt=prompt)
        plan = {'schema_version': '1.0', 'request_id': request['request_id'], 'subtasks': []}
        for i, (instruction, dimensions, deps) in enumerate(steps, 1):
            plan['subtasks'].append(dict(subtask_id=f'T{i}', instruction=instruction, dimensions=dimensions,
                depends_on=[f'T{x}' for x in deps], input_refs=['original_prompt'] + [f'T{x}.output' for x in deps], output_type='text'))
        dimensions = sorted({d for _, ds, _ in steps for d in ds}) or ['math']
        plan['direct_task'] = dict(subtask_id='DIRECT', instruction=prompt, dimensions=dimensions,
                                   depends_on=[], input_refs=['original_prompt'], output_type='text')
        eligible = {'DIRECT': ['demo-model-b']}
        eligible.update({t['subtask_id']: ['demo-model-a', 'demo-model-b'] for t in plan['subtasks']})
        candidates = dict(schema_version='1.0', request_id=request['request_id'], eligible_models=eligible, rejected=[])
        predictions = dict(schema_version='1.0', request_id=request['request_id'], predictor_version='synthetic-handoff-v1', predictions=[
            dict(subtask_id=s, model_id=m, input_tokens_est=500 if s=='DIRECT' else 200,
                 output_tokens_est=900 if s=='DIRECT' else 120) for s, mids in eligible.items() for m in mids])
        sid = 'T1' if steps else 'DIRECT'
        mid = eligible[sid][0]
        call = dict(request_id=request['request_id'], subtask_id=sid, model_id=mid,
                    messages=[{'role': 'user', 'content': prompt}], generation=deepcopy(request['generation']))
        ok, bad = load('07_'), load('08_')
        for response in (ok, bad):
            response.update(request_id=request['request_id'], subtask_id=sid, model_id=mid)
        ok['text'] = f'[MOCK ONLY: {name}] Synthetic response for scheduling/accounting; not a verified answer.'
        data = dict(request=request, plan=plan, models=load('03_'), candidates=candidates,
                    predictions=predictions, call_input=call, success=ok, failure=bad)
        path = directory / name
        path.mkdir(parents=True, exist_ok=True)
        for key, filename in FILES.items():
            (path / filename).write_text(json.dumps(data[key], ensure_ascii=False, indent=2), encoding='utf-8')
        paths.append(path)
    return paths


if __name__ == '__main__':
    paths = build(Path(__file__).resolve().parent / 'handoffs')
    print(f'Created {len(paths)} MOCK handoffs; no real ML/DL/API inference')
