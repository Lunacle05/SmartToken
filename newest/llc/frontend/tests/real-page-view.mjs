import assert from 'node:assert/strict';

const elements = new Map();
globalThis.document = {
  getElementById(id) {
    if (!elements.has(id)) {
      elements.set(id, {
        addEventListener() {},
        replaceChildren() {},
        textContent: '',
        className: ''
      });
    }
    return elements.get(id);
  },
  createElement() {
    return { append() {}, replaceChildren() {}, textContent: '', className: '' };
  }
};
globalThis.fetch = async () => ({ ok: true, json: async () => ({ mode: 'unspecified' }) });

const { safeView } = await import('../js/pages/real-page.js');

const request = { request_id: 'negative-test' };

function view(mode, provenance, stepUsage = 'provider') {
  return {
    execution_view_version: '1.1',
    request_id: request.request_id,
    status: 'completed',
    mode,
    source: { planner: 'planner', predictor: 'predictor', usage_provenance: provenance },
    selected_plan: 'direct',
    error: null,
    steps: [
      {
        subtask_id: 'DIRECT',
        display_name: 'DIRECT',
        model_id: 'model-a',
        planned_model_id: 'model-a',
        step_kind: 'task',
        is_overhead: false,
        attempt: 1,
        attempt_source: 'call_started',
        dimensions: [],
        depends_on: [],
        input_tokens_est: 1,
        output_tokens_est: 1,
        estimated_task_cost_usd: 0,
        actual_input_tokens: 1,
        actual_output_tokens: 1,
        actual_cost_usd: 0,
        reported_input_tokens: 1,
        reported_output_tokens: 1,
        usage_source: stepUsage,
        reported_usage_source: stepUsage,
        usage_provenance: provenance,
        execution_status: 'succeeded',
        latency_ms: 1,
        error: null,
        ledger_cost_usd: 0,
        pricing: {
          pricing: { input_usd_per_1m: 0, output_usd_per_1m: 0 },
          price_date: '2026-11-23'
        },
        cost_matches_catalog: true
      }
    ],
    attempt_count: 1,
    overhead_attempt_count: 0,
    estimated_total_cost_usd: 0,
    overhead_cost_est_usd: 0,
    actual_total_cost_usd: 0,
    actual_overhead_cost_usd: 0,
    actual_usage_complete: true,
    total_latency_ms: 1,
    accounting: {
      journal_receipts_verified: true,
      catalog_prices_verified: true,
      ledger_accounting_consistent: true,
      ledger_total_cost_usd: 0,
      ledger_overhead_cost_usd: 0,
      trace_task_cost_usd: 0,
      trace_overhead_cost_usd: 0
    }
  };
}

for (const [name, data] of [
  ['unspecified with provider provenance', view('unspecified', 'provider')],
  ['course_mock with provider provenance', view('course_mock', 'provider')],
  ['unknown provenance', view('real_execution', 'mystery')],
  ['contradictory step source', view('real_execution', 'provider', 'estimated')]
]) {
  const projected = safeView(data, request);
  assert.equal(projected.actual_usage_complete, false, name);
  assert.equal(projected.actual_total_cost_usd, null, name);
  assert.equal(projected.steps[0].actual_input_tokens, null, name);
  assert.equal(projected.steps[0].actual_output_tokens, null, name);
  assert.equal(projected.steps[0].actual_cost_usd, null, name);
  assert.notEqual(projected.steps[0].usage_source, 'provider', name);
}

console.log('real-page safeView negative usage provenance tests passed.');
