/**
 * Frontend <-> Backend adapter map.
 *
 * ⚠️ HTTP paths below are OUR PROPOSED front-end API paths.
 * The uploaded ML→DL agreement defines task_plans.json, not URLs.
 * Never place provider API keys in frontend code.
 */
export const CONFIG = Object.freeze({
  DEMO_MODE: false,
  LLM_DEMO_MODE: false,
  EXECUTION_DEMO_MODE: false,
  API_BASE_URL: '',
  REQUEST_TIMEOUT_MS: 120000,
  PRODUCT_NAME: 'SmartToken',
  STORAGE_KEY: 'smartspace-web-starter-v1',
  ML_PLAN_PATH: '/api/plans',                  // suggested POST -> task_plans.json
  DL_PREDICTION_PATH: '/api/token-predictions',// suggested POST -> prediction envelope
  MODEL_POOL_PATH: '/api/model-pool',          // optional GET -> model metadata
  EXECUTION_PATH: '/api/executions'            // suggested POST and GET /:run_id
});
