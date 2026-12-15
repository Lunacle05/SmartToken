/**
 * Report builder and backend adapter.
 *
 * The local demo creates actionable plans but CANNOT calculate real token
 * savings or quality scores. Those fields remain null unless the backend
 * supplies measured results.
 */
import { CONFIG } from '../config.js';
import { makeId, scenarioFromText, truncate } from '../core/utils.js';
import {getWorkflow} from '../core/store.js';


/** Snapshot for report presentation. Draft client data is not trusted usage. */
export function buildWorkflowSummary(sessionId) {
  const wf=getWorkflow(sessionId);
  const bundle=wf?.planBundle;
  const plan=bundle?.plans?.find(p=>p.prompt_id===wf.selectedPromptId)||bundle?.plans?.[0];
  if(!plan)return null;
  const estimate=wf.predictions?.prompt_id===plan.prompt_id
    ?wf.predictions.estimates||[]:[];
  const execution=wf.execution?.source==='backend'?wf.execution:null;
  return {
    prompt_id:plan.prompt_id,
    planning_method:plan.planning_method,
    source:wf.planSource||'ML 数据',
    plan_count:bundle.plans.length,
    subtasks:plan.subtasks.map(step=>({
      step_id:step.step_id,order:step.order,prompt_template:step.prompt_template,
      dimensions:step.dimensions,depends_on:step.depends_on,context_from:step.context_from
    })),
    estimates:estimate,
    prediction_source:wf.predictions?.source||'not_connected',
    execution_run_id:execution?.run_id||null,
    execution_status:execution?.status||'not_started',
    // Used for display only, not as an actual usage ledger.
    execution_steps:execution?.steps||[],
    note:'预测 Token 和实际使用量分开呈现；上下文依赖步骤执行后必须使用目标模型 Tokenizer 重计。'
  };
}

function buildDraftFromConversation(session) {
  const input = session.messages.filter(m => m.role === 'user').map(m => m.content).join('\n');
  const scenario = scenarioFromText(input);
  const theme = truncate(input || '当前对话', 48);
  return {
    id: makeId('rep'),
    sessionId: session.id,
    title: `${scenario} · 对话优化建议报告`,
    scenario,
    createdAt:new Date().toISOString(),
    source:'conversation-demo',
    analysis:buildWorkflowSummary(session.id),
    summary:`本报告基于「${theme}」这一需求生成实施方向。建议优先建立真实 token 与质量基线，随后测试回答压缩、上下文精简和任务分层策略。当前属于前端演示报告：尚未收到模型的真实 token usage 或质量评测结果，因此不会提供虚构的节省百分比。`,
    metrics:{
      baselineTokens:null,
      optimizedTokens:null,
      baselineQuality:null,
      optimizedQuality:null,
      evaluatedSamples:null,
      qualityUnit:'5 分制'
    },
    findings:[
      `本次对话关注「${scenario}」场景的回答质量与 token 成本。`,
      '尚未接入后台 usage、满意度评分及样本明细，需要先建立可核验的测量基线。',
      '建议优先评估可重复、高频、回复较长的业务问题，确保优化能持续复现。'
    ],
    recommendations:[
      {
        priority:'P1',title:'建立质量与 Token 的双指标基线',
        reason:'只有同时衡量质量与消耗，才能判断“节省 token”是否真的具有商业价值。',
        steps:['收集代表性任务的输入与输出 token','确定满意度/正确率与任务解决率门槛','按任务场景、模型与提示模板划分统计口径'],
        validation:'形成基线数据表，确保所有实验使用相同样本集。'
      },
      {
        priority:'P1',title:'设计“先结论、后细节”的回复结构',
        reason:'减少重复说明，同时保持关键结论和操作步骤的完整性。',
        steps:['识别常见的冗余段落和无效铺垫','将回答拆为结论、执行步骤和可选解释','设置高风险内容不得压缩的白名单'],
        validation:'进行盲测，比较回答是否仍被用户认为充分、准确。'
      },
      {
        priority:'P2',title:'优化上下文与路由策略',
        reason:'在不减少必要信息的情况下，避免重复提交不相关的历史或检索结果。',
        steps:['压缩重复系统提示和冗余上下文','为简单任务配置轻量推理路径','只注入相关的历史摘要及知识片段'],
        validation:'监测输入 token、输出 token、响应时延和错误率的变化。'
      },
      {
        priority:'P2',title:'上线小规模 A/B 试验和回滚机制',
        reason:'优先保证满意度和任务完成率达标，再扩大节省 token 的策略范围。',
        steps:['对照旧方案与新方案开展小流量实验','设置质量底线与显著性判定规则','记录失败样本并形成下一版改进清单'],
        validation:'只有达到质量门槛且真实 token 消耗下降才进入推广。'
      }
    ],
    roadmap:[
      {label:'阶段一',title:'采集基线',detail:'接入模型 usage、历史对话和质量评分，完成分场景统计。'},
      {label:'阶段二',title:'验证方案',detail:'选择 2–3 个重点场景，对提示词、回答长度及路由策略开展 A/B 测试。'},
      {label:'阶段三',title:'持续交付',detail:'输出真实 ROI 报告、问题清单和下一阶段实施建议。'}
    ],
    methodology:'此文档由前端规则模板根据对话内容构建，仅用于产品交互演示。真实的节省率和满意度必须由服务端测试与统计数据计算，不能仅靠生成模型猜测。'
  };
}

export async function generateReport(session) {
  if (!session || !session.messages?.length) throw new Error('当前会话没有内容，请先进行对话');
  if (CONFIG.LLM_DEMO_MODE) {
    await new Promise(resolve => setTimeout(resolve, 460));
    return buildDraftFromConversation(session);
  }
  const base = CONFIG.API_BASE_URL.replace(/\/$/, '');
  const response = await fetch(`${base}/api/reports/generate`, {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({
      sessionId:session.id,
      messages:session.messages.map(({role,content}) => ({role,content})),
      // Client analysis is CONTEXT ONLY. Backend must validate / lookup
      // canonical plan, predictions and actual usage by IDs before reporting.
      analysisContext: {
        task_plans:getWorkflow(session.id)?.planBundle||null,
        predictions:getWorkflow(session.id)?.predictions||null,
        run_id:getWorkflow(session.id)?.execution?.run_id||null
      }
    })
  });
  if (!response.ok) throw new Error(`Report API 请求失败 (${response.status})`);
  const data = await response.json();
  const report = data.report ?? data;
  if (!report || !Array.isArray(report.recommendations) || typeof report.summary !== 'string')
    throw new Error('报告返回格式不正确，请参照 docs/API_CONTRACT.md');
  return {
    ...report,
    id: report.id || makeId('rep'),
    sessionId: report.sessionId || session.id,
    createdAt: report.createdAt || new Date().toISOString(),
    source: report.source || 'backend',
    analysis:report.analysis || buildWorkflowSummary(session.id),
    metrics: report.metrics || null
  };
}
