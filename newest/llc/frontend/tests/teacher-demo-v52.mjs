import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {reportHref, reportIdForTask} from '../js/core/report-navigation.js';
import {displayCost} from '../js/core/cost-display.js';
import {routesPanelHtml} from '../js/core/formal-routes.js';

const loc=path.dirname(fileURLToPath(import.meta.url));
const source=async name=>readFile(path.resolve(loc,'../',name),'utf8');
// Two tasks inside one chat, plus a completed run: only the current task's own
// report ID can be used. Never use the old session-wide initial bookmark.
const first={reportId:'rep-older-analysis',runs:{balanced:{reportId:'rep-older-run'}}};
const second={reportId:'rep-latest-analysis',runs:{balanced:{reportId:'rep-latest-run'}}};
assert.equal(reportIdForTask(first,'balanced'),'rep-older-run');
assert.equal(reportIdForTask(second,'balanced'),'rep-latest-run');
assert.equal(reportIdForTask(second,'cost_first'),'rep-latest-analysis');
assert.equal(reportHref(reportIdForTask(second,'balanced')),'./report.html?id=rep-latest-run');
assert.equal(reportIdForTask(null),null);
assert(!(await source('js/pages/chat-page.js')).includes('id="prior-report"'));
assert((await source('js/pages/chat-page.js')).includes('reportIdForTask(data,pref)'));

// A course/local zero API rate must not render as $0 total computing cost.
assert.equal(displayCost(0,{cost_basis:'local_compute_unpriced'}),'未核算');
assert.equal(displayCost(0,{cost_basis:'configured_token_pricing'}),'$0.00000000');
assert.equal(displayCost(0.0012,{cost_basis:'configured_token_pricing'}),'$0.00120000');
const step={subtask_id:'DIRECT',model_id:'qwen3-8b',function:'问答',depends_on:[],input_refs:['original_prompt'],
 input_tokens_est:20,output_tokens_est:40,quality_evidence:[]};
const route={plan_type:'direct',label:'Direct',cost_basis:'local_compute_unpriced',estimated_total_cost_usd:0,
 quality_evidence_status:'incomplete',steps:[step]};
const preview={routing_view_version:'1.0',request_id:'req-1',callable_model_count:1,
 cost_basis:'local_compute_unpriced',routes:[route],
 recommendations:['cost_first','balanced','quality_first'].map(preference=>({preference,route})),
 reference_model_pool:[{model_id:'historical-model-A',provider:'historical',price_date:'2026-11-01',
 input_usd_per_1m:1.2,output_usd_per_1m:3.4,callable:false}]};
const html=routesPanelHtml(preview,{selectedPreference:'balanced'});
assert(html.includes('未核算'));
assert(!html.includes('$0.00000000'));
assert(html.includes('historical-model-A'));
assert(html.includes('$1.20')&&html.includes('$3.40'));
assert(html.includes('参考价格，不代表该模型已接入本次执行'));
assert(html.includes('1 个执行模型'));

// Rename visible product everywhere but preserve old storage/API keys to keep history.
const shell=await source('js/components/shell.js');
assert(shell.includes('<span class="logo-name">SmartToken</span>'));
assert(!shell.includes('smartspace-wordmark.png'));
assert(!(await source('js/pages/report-detail-page.js')).includes('request_id: ${escapeHtml'));
assert(!(await source('js/pages/pipeline-page.js')).includes('request_id：'));
assert(!(await source('js/pages/pipeline-page.js')).includes('[COURSE_MOCK]'));
assert(!(await source('js/pages/report-detail-page.js')).includes('<pre class="report-answer">${escapeHtml(run.course_mock_answer)}'));
assert(!(await source('js/pages/chat-page.js')).includes('[COURSE_MOCK]'));
assert(!(await source('js/services/pdf-export.js')).includes('smartspace-wordmark.png'));
assert(!(await source('js/services/smarttoken-report.js')).includes('[COURSE_MOCK]'));
console.log('V5.2: latest report navigation, unpriced local costs, YJR price metadata and teacher-facing UI PASS');
