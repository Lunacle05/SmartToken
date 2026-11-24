import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {candidateEvidenceTableHtml,primarySourceUrl} from '../js/services/candidate-evidence-view.js';

const dims=['knowledge','instruction_following'];
const row=(id,status,cost,score,metric)=>({
  model_id:id,planning_status:status,all_task_dimensions:dims,
  missing_quality_dimensions:score===null?dims:[],
  known_comparable_historical_scores:score===null?{}:{knowledge:score},
  estimated_cost_usd:cost,price_date:'2026-11-05',
  official_raw_evidence_by_dimension:{
    knowledge:metric?{status:'published_raw_benchmark',benchmarks:[{
      benchmark:'GDPval-AA v2.1',value:metric,unit:'benchmark_points',
      evaluation_notes:'Real-world professional work benchmark',
      source_url:'https://www.anthropic.com/claude-opus-5-5'}]}:
      {status:'not_published_for_exact_version',benchmarks:[]},
    instruction_following:{status:'documented_capability_without_comparable_score',benchmarks:[],
      claim_source_url:'https://platform.claude.com/docs/en/models/overview'}
  }
});
const html=candidateEvidenceTableHtml([
  row('claude-opus-5-5','provisional',.045,null,1846),
  row('deepseek-flash','provisional',.003,null,null),
  row('claude-sonnet-5-5','qualified',.032,50,1844)
],{selectedModelId:'deepseek-flash'});
assert.match(html,/本任务重点能力：/);
assert.match(html,/知识应用/);
assert.match(html,/指令遵循/);
assert.match(html,/GDPval-AA v2.1/);
assert.match(html,/1846 分/);
assert.match(html,/当前路线采用/);
assert.match(html,/质量仍需验证/);
assert.match(html,/暂无.*统一评分|尚需统一评测/);
assert.match(html,/50\/100/);
assert.match(html,/\$0\.00300000/);
assert.match(html,/查看评测依据与质量说明/);
assert.doesNotMatch(html,/provisional|not_published_for_exact_version|benchmark_points|<th>状态与缺口|<th>原始官网能力指标/);
assert.equal(primarySourceUrl('https://evil.example.com/'),null);
const evil=candidateEvidenceTableHtml([row('<img src=x onerror=alert(1)>','provisional',0,null,0)]);
assert.doesNotMatch(evil,/<img src=x onerror/);
const detail=readFileSync(new URL('../js/pages/report-detail-page.js',import.meta.url),'utf8');
assert.match(detail,/candidateEvidenceTableHtml/);
assert.doesNotMatch(detail,/<th>状态与缺口/);
const md=readFileSync(new URL('../js/services/markdown-export.js',import.meta.url),'utf8');
assert.match(md,/各 Task 前三名模型对比/);
const pdf=readFileSync(new URL('../js/services/pdf-export.js',import.meta.url),'utf8');
assert.match(pdf,/各 Task 前三名候选与选择依据/);
console.log('V5.6.1 candidate evidence readability and provenance checks PASS');
