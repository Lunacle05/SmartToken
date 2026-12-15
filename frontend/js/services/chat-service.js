/**
 * Chat transport adapter
 *
 * LLM_DEMO_MODE=true  -> sample assistant response
 * LLM_DEMO_MODE=false -> your server's POST /api/chat
 * The browser NEVER stores a model API key.
 */
import { CONFIG } from '../config.js';
import { scenarioFromText } from '../core/utils.js';

const wait = (ms, signal) => new Promise((resolve, reject) => {
  const timer = setTimeout(() => { cleanup(); resolve(); }, ms);
  const onAbort = () => { clearTimeout(timer); cleanup(); reject(new DOMException('已取消', 'AbortError')); };
  const cleanup = () => signal?.removeEventListener('abort', onAbort);
  if (signal?.aborted) return onAbort();
  signal?.addEventListener('abort', onAbort, {once:true});
});

function mockReply(text) {
  const topic = scenarioFromText(text);
  if (/报告|结构|交付/.test(text)) {
    return `一份适合交付给客户的优化报告，建议采用以下结构：\n\n01｜执行摘要：目标、发现和建议结论。\n02｜使用与质量现状：真实 token 使用量、质量评分和样本规模。\n03｜优化建议：优先级、具体实施步骤和风险。\n04｜验证方法：A/B 实验、质量门槛与回滚条件。\n05｜行动计划：负责人、阶段及交付物。\n\n在 SmartToken 中，可直接点击“生成优化报告”，将本次对话整理为 Markdown 或 PDF。`;
  }
  return `针对「${topic}」场景，建议将优化目标定义为：在回答满意度达到既定门槛时，尽可能降低总 token 成本，而不是只追求更短的文本。\n\n建议优先采取这四个动作：\n\n1. **建立基线**：采集代表性任务的输入/输出 token、质量评分和问题解决率。\n2. **优化回答结构**：先提供结论与必要步骤，背景和示例改为按需展开。\n3. **精简模型上下文**：清理重复系统指令，并按任务选择必要的检索片段。\n4. **小流量验证**：比较不同策略的 token 消耗，未达到质量门槛则回滚。\n\n完成讨论后，可使用右上角“生成优化报告”，将建议整理成可下载的实施清单。\n\n（以上为本地演示回复，不代表已调用后台模型。）`;
}

export async function requestAssistantReply(session, { signal } = {}) {
  if (CONFIG.LLM_DEMO_MODE) {
    await wait(760, signal);
    const last = [...session.messages].reverse().find(m => m.role === 'user');
    return mockReply(last?.content || '优化');
  }
  const timeout = AbortSignal.timeout ? AbortSignal.timeout(CONFIG.REQUEST_TIMEOUT_MS) : undefined;
  const signals = [signal, timeout].filter(Boolean);
  const requestSignal = signals.length > 1 && AbortSignal.any ? AbortSignal.any(signals) : (signal || timeout);
  const base = CONFIG.API_BASE_URL.replace(/\/$/, '');
  const response = await fetch(`${base}/api/chat`, {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({
      sessionId:session.id,
      messages:session.messages.map(({role,content}) => ({role,content}))
    }),
    signal:requestSignal
  });
  if (!response.ok) throw new Error(`Chat API 请求失败 (${response.status})`);
  const data = await response.json();
  const reply = data.reply ?? data.message?.content;
  if (typeof reply !== 'string' || !reply.trim()) throw new Error('后端未返回有效 reply 字段');
  return reply;
}
