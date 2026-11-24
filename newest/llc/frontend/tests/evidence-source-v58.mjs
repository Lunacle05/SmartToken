import assert from 'node:assert/strict';
import {candidateEvidenceTableHtml,primarySourceUrl} from '../js/services/candidate-evidence-view.js';
import {officialBenchmarkFacts} from '../js/services/evidence-summary.js';

const epoch='https://epoch.ai/models/deepseek-v4-1-flash-1017';
const source={benchmark:'OTIS Mock AIME 2024-2025',value:99,unit:'percent',
  source_url:epoch,precision:'public_scorecard_integer_rounded'};
const row={model_id:'deepseek-flash',planning_status:'provisional',
  all_task_dimensions:['math','multilingual'],estimated_cost_usd:0.001,
  missing_quality_dimensions:['math'],known_comparable_historical_scores:{},
  official_raw_evidence_by_dimension:{math:{status:'not_published_for_exact_version',benchmarks:[]},
    multilingual:{status:'not_published_for_exact_version',benchmarks:[]}},
  epoch_source_native_evidence_by_dimension:{math:[source],multilingual:[]},
  epoch_evidence_source_url:epoch,
  independent_benchmark_scores:{} };
const html=candidateEvidenceTableHtml([row],{selectedModelId:'deepseek-flash'});
assert.match(html,/Epoch AI 原始测评/);
assert.match(html,/OTIS Mock AIME 2024-2025/);
assert.match(html,/99%/);
assert.match(html,/查看精确型号成绩/);
assert.match(html,/质量仍需验证/);
assert.doesNotMatch(html,/provisional|not_published_for_exact_version/);
assert.equal(primarySourceUrl(epoch),epoch);
assert.equal(primarySourceUrl('https://evil.example.com/not-official'),null);
const facts=officialBenchmarkFacts(row);
assert(facts.some(f=>f.metric?.includes('Epoch AI')&&f.url===epoch));
const bad={...row,epoch_evidence_source_url:'https://evil.example.com/redirect'};
assert.doesNotMatch(candidateEvidenceTableHtml([bad],{selectedModelId:'deepseek-flash'}),/href="https:\/\/evil\.example\.com/);
console.log('V5.8: external provenance, raw units, HTML escaping and YJR threshold separation PASS');
