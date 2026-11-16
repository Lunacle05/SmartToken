from pathlib import Path
import csv,json,collections
P=Path(__file__).resolve().parent
D=json.loads((P/"11_build_manifest.json").read_text(encoding="utf-8"))
labels=("agents","multilingual","multimodal")
for filename,label in (("01_multilingual_ALL_pool_review_candidates.csv","multilingual"),("02_multimodal_ALL_pool_review_candidates.csv","multimodal"),("03_agents_ALL_pool_review_candidates.csv","agents")):
 with (P/filename).open(encoding="utf-8-sig",newline="") as f:rows=list(csv.DictReader(f))
 assert len(rows)==D["exported_rows_target"][label],(label,len(rows),D["exported_rows_target"][label])
 assert all(r["target_dimension"]==label for r in rows)
 assert len({r["sample_id"] for r in rows})==len(rows)
 assert all(r["adjudication_status"]=="PENDING_LY_YJR" for r in rows)
 assert all(r["model_exposure"]=="UNKNOWN_DO_NOT_CLAIM_BLIND" for r in rows)
 assert all(r["proposed_target_label"] in ("0","1","") for r in rows)
 if label=="multimodal":
  originally_weak=[r for r in rows if r["source_config"] in ("multimodal_geometry3k","multimodal_mathvista","video")]
  assert len(originally_weak)==1853
  assert all(r["simulated_media"]=="1" and r["media_input_missing"]=="1" for r in originally_weak)
 if label=="agents":
  bf=[r for r in rows if r["source_config"]=="external::bfcl"]
  assert len(bf)==400
  assert sum(r["proposed_target_label"]=="1" for r in bf)==172
  assert sum(r["proposed_target_label"]=="" for r in bf)==59
  assert sum(r["proposed_target_label"]=="0" for r in bf)==169
 print(label,"PASS",len(rows))
print("ALL CHECKS PASS; DATA NOT RATIFIED GOLD")
