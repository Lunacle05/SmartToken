/**
 * Strict ML -> DL contract validator (source: docs/ML_DL_接口约定.md).
 * This validation protects the UI from accidental contract drift.
 * It does NOT replace backend/executor validation or estimate any tokens.
 */
export const SCHEMA_VERSION = '1.0';
export const DIMENSIONS = Object.freeze([
  'agents','coding','reasoning','knowledge','math','multilingual',
  'multimodal','instruction_following'
]);
const METHODS = ['rules_ml', 'llm_assisted'];
const isPlain = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const hasText = (v) => typeof v === 'string' && v.trim().length > 0;

export function inspectTaskPlans(bundle) {
  const issues = [];
  const issue = (path, message) => issues.push({path,message});
  if (!isPlain(bundle)) return {valid:false, issues:[{path:'$',message:'根节点必须是 JSON 对象'}]};
  if (bundle.schema_version !== SCHEMA_VERSION) issue('schema_version','必须为字符串 "1.0"');
  if (!Array.isArray(bundle.plans) || !bundle.plans.length) {
    issue('plans','必须是非空数组');
    return {valid:false,issues};
  }
  const seenPlans = new Set();
  bundle.plans.forEach((plan,p) => {
    const label=`plans[${p}]`;
    if (!isPlain(plan)) return issue(label,'必须是对象');
    if (!hasText(plan.prompt_id)) issue(`${label}.prompt_id`,'必须提供非空稳定 ID');
    else if (seenPlans.has(plan.prompt_id)) issue(`${label}.prompt_id`,'同一文件内 prompt_id 必须唯一');
    else seenPlans.add(plan.prompt_id);
    if (!hasText(plan.original_prompt)) issue(`${label}.original_prompt`,'必须保留完整原始 Prompt');
    if (!METHODS.includes(plan.planning_method)) issue(`${label}.planning_method`,'仅允许 rules_ml 或 llm_assisted');
    if (!Array.isArray(plan.subtasks) || !plan.subtasks.length) {
      issue(`${label}.subtasks`,'至少包含一个可执行子任务（包括直接执行方案）');
      return;
    }
    const seenSteps = new Map();
    plan.subtasks.forEach((step,i) => {
      const at=`${label}.subtasks[${i}]`;
      if (!isPlain(step)) return issue(at,'子任务必须为对象');
      if (!hasText(step.step_id)) issue(`${at}.step_id`,'缺少 step_id');
      else if (seenSteps.has(step.step_id)) issue(`${at}.step_id`,'step_id 必须在该计划中唯一');
      else seenSteps.set(step.step_id,i);
      if (step.order !== i+1) issue(`${at}.order`,'需按从 1 开始的连续执行顺序排列');
      if (!hasText(step.prompt_template)) issue(`${at}.prompt_template`,'必须是完整可执行指令');
      if (!Array.isArray(step.dimensions) ||
          new Set(step.dimensions).size!==step.dimensions.length ||
          step.dimensions.some(v => !DIMENSIONS.includes(v))) {
        issue(`${at}.dimensions`,'需为不重复的八维标签数组；允许 [] 表示通用文本任务');
      }
      if (!Array.isArray(step.depends_on)) issue(`${at}.depends_on`,'必须是数组');
      if (!Array.isArray(step.context_from)) issue(`${at}.context_from`,'必须是数组');
    });
    plan.subtasks.forEach((step,i) => {
      if (!isPlain(step)) return;
      const at=`${label}.subtasks[${i}]`;
      const deps=Array.isArray(step.depends_on)?step.depends_on:[];
      const contexts=Array.isArray(step.context_from)?step.context_from:[];
      if(new Set(deps).size!==deps.length) issue(`${at}.depends_on`,'不能重复引用同一步骤');
      deps.forEach(dep => {
        if (!seenSteps.has(dep)) issue(`${at}.depends_on`,`${dep} 不存在`);
        else if (seenSteps.get(dep) >= i) issue(`${at}.depends_on`,`${dep} 必须先于当前步骤执行，不允许环或向前依赖`);
      });
      contexts.forEach((ctx,k) => {
        const c=`${at}.context_from[${k}]`;
        if (!isPlain(ctx) || !hasText(ctx.step_id)) return issue(c,'需要 step_id 和 mode');
        if (ctx.mode !== 'full_output') issue(c,'第一版仅允许 mode=full_output');
        if (!seenSteps.has(ctx.step_id) || seenSteps.get(ctx.step_id)>=i)
          issue(c,`${ctx.step_id} 必须是已定义的上游步骤`);
        if (!deps.includes(ctx.step_id)) issue(c,'传递上下文的步骤也应声明在 depends_on');
      });
      const matches = Array.from(String(step.prompt_template||'').matchAll(/\{\{([A-Za-z0-9_-]+)\.output\}\}/g));
      matches.forEach((match) => {
        if (!deps.includes(match[1])) issue(`${at}.prompt_template`,`占位符 ${match[0]} 对应的步骤必须在 depends_on 中`);
        if (!contexts.some(c=>isPlain(c)&&c.step_id===match[1]&&c.mode==='full_output'))
          issue(`${at}.prompt_template`,`占位符 ${match[0]} 未在 context_from 中声明 full_output`);
      });
    });
    if (plan.input_refs !== undefined &&
        (!Array.isArray(plan.input_refs) || plan.input_refs.some(ref => !isPlain(ref)))) {
      issue(`${label}.input_refs`,'如提供 input_refs，必须为对象数组；执行前须有实际内容或可靠长度信息');
    }
  });
  return {valid:issues.length===0,issues};
}

export function assertTaskPlans(bundle) {
  const result=inspectTaskPlans(bundle);
  if(!result.valid) {
    const error = new Error('task_plans.json 不符合约定：\n'+result.issues.map(i=>`${i.path}: ${i.message}`).join('\n'));
    error.issues=result.issues;
    throw error;
  }
  return bundle;
}

/**
 * Proposed FRONTEND prediction envelope — not prescribed by ML→DL source.
 */
export function assertPredictionEnvelope(value,plan) {
  if (!isPlain(value)||!Array.isArray(value.estimates)) throw new Error('预测响应需要 estimates 数组');
  if(value.prompt_id!==plan.prompt_id) throw new Error('预测 prompt_id 与当前任务计划不一致');
  const ids=new Set(plan.subtasks.map(s=>s.step_id));
  value.estimates.forEach((item,i) => {
    if(!isPlain(item)||!ids.has(item.step_id)||!hasText(item.model_id))
      throw new Error(`estimates[${i}] 必须提供合法 step_id 和 model_id`);
    if(typeof item.predicted_output_tokens!=='number'||
       !Number.isFinite(item.predicted_output_tokens)||item.predicted_output_tokens<0)
      throw new Error(`estimates[${i}].predicted_output_tokens 必须为非负数`);
    if(item.estimated_input_tokens!==null&&item.estimated_input_tokens!==undefined&&
       (typeof item.estimated_input_tokens!=='number'||item.estimated_input_tokens<0))
      throw new Error(`estimates[${i}].estimated_input_tokens 必须为非负数或 null`);
  });
  return value;
}
