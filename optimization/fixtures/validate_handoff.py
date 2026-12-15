"""SmartToken SYH 上游 JSON 交付最小验收。运行：python validate_handoff.py"""
from pathlib import Path
import json
ROOT = Path(__file__).parent

def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))

request=load("01_run_request.json")
plan=load("02_task_plan_LY.json")
models=load("03_models_YJR.json")
candidates=load("04_candidate_matrix_YJR.json")
pred=load("05_prediction_matrix_LLC.json")
call_input=load("06_call_llm_input_SYH.json")
llm_ok=load("07_llm_call_result_success_LLC.json")
llm_bad=load("08_llm_call_result_failed_LLC.json")
objects=[request,plan,candidates,pred,call_input,llm_ok,llm_bad]
assert len({o["request_id"] for o in objects}) == 1, "request_id 不一致"
assert all(o.get("schema_version")=="1.0" for o in [request,plan,candidates,pred,llm_ok,llm_bad]), "schema_version 错误"
allowed={"agents","coding","reasoning","knowledge","math","multilingual","multimodal","instruction_following"}
ids=[t["subtask_id"] for t in plan["subtasks"]]
assert len(ids)==len(set(ids)) and 1<=len(ids)<=request["constraints"]["max_subtasks"]
assert plan["direct_task"]["subtask_id"]=="DIRECT"
for t in plan["subtasks"]+[plan["direct_task"]]:
    assert t["dimensions"] and set(t["dimensions"])<=allowed
    assert all(0<=v<=1 for v in t["dimension_confidence"].values()) if "dimension_confidence" in t else True
    assert t["subtask_id"] not in t["depends_on"]
    assert set(t["depends_on"])<=set(ids)
    assert all(r=="original_prompt" or (r.endswith(".output") and r[:-7] in t["depends_on"]) for r in t["input_refs"])
# 检查 DAG 无环
edges={t["subtask_id"]:set(t["depends_on"]) for t in plan["subtasks"]}
def visit(node,seen):
    assert node not in seen,"DAG 有环"
    for dep in edges[node]:visit(dep,seen|{node})
for node in edges:visit(node,set())
model_map={x["model_id"]:x for x in models}
expected={(sid,mid) for sid,mids in candidates["eligible_models"].items() for mid in mids}
assert set(candidates["eligible_models"])==set(ids)|{"DIRECT"}
assert all(mid in model_map and model_map[mid]["callable"] for (_,mid) in expected)
actual=[(x["subtask_id"],x["model_id"]) for x in pred["predictions"]]
assert len(actual)==len(set(actual)),"预测有重复组合"
assert set(actual)==expected,f"预测缺少或多出组合：缺 {expected-set(actual)} / 多 {set(actual)-expected}"
assert all(isinstance(x[k],int) and x[k]>=0 for x in pred["predictions"] for k in ("input_tokens_est","output_tokens_est"))
assert call_input["model_id"] in model_map and call_input["subtask_id"] in ids
assert llm_ok["status"]=="succeeded" and llm_ok["error"] is None
assert llm_ok["usage_source"]=="provider" and isinstance(llm_ok["input_tokens"],int)
assert llm_bad["status"]=="failed" and llm_bad["usage_source"]=="unavailable" and llm_bad["error"]
print("PASS：request_id / LY TaskPlan / DAG / YJR 候选池 / LLC 预测覆盖 / LLM 成功与失败响应")
