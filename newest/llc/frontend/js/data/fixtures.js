/**
 * Built-in sample data for a first-open experience.
 * These figures are examples, NOT observed measurements or actual model output.
 */
export function createFixtures() {
  const now = new Date().toISOString();
  const session = {
    id: 'demo-customer-service',
    title: '客服助手 Token 优化',
    createdAt: now,
    updatedAt: now,
    messages: [
      { id: 'demo-msg-1', role: 'user', content: '我们的客服机器人回答很完整，但每次回复偏长。希望不牺牲客户满意度，减少 token 消耗，请给出可实施的优化方向。', createdAt: now },
      { id: 'demo-msg-2', role: 'assistant', content: '可以先保留客服回答的核心结论与操作步骤，压缩重复的礼貌表达和背景描述。\n\n建议按三个层次处理：\n1. 短答优先：首轮只输出必要结论和 2–3 条操作建议。\n2. 按需展开：复杂说明仅在用户追问时出现。\n3. 高频模板：将常见问答模块化，并针对高消耗场景做 A/B 评估。\n\n完成调整后，应同时跟踪 token 用量、客户评分与问题解决率，再决定是否扩大范围。', createdAt: now }
    ],
  };

  const emptySession = {
    id:'demo-welcome',
    title:'新对话',
    createdAt:now,
    updatedAt:now,
    messages:[]
  };

  const report = {
    id: 'demo-report-001',
    sessionId: session.id,
    title: '客服助手 · Token 消耗优化报告',
    scenario: '客服与售后',
    createdAt: now,
    source: 'example',
    summary: '在保留问题解决路径与关键指引的前提下，建议优先精简冗余表达、采用分层回答结构，并建立高频问题模板。下方指标是用于演示报告样式的虚构样例，接入真实后台后应由 Token 使用记录和质量评测结果替换。',
    metrics: {
      baselineTokens: 18420,
      optimizedTokens: 12960,
      baselineQuality: 4.6,
      optimizedQuality: 4.5,
      evaluatedSamples: 120,
      qualityUnit: '5 分制'
    },
    findings: [
      '多轮会话常常重复输出已经解释过的背景信息。',
      '简单问题与复杂问题使用相近的回复篇幅，缺少分层。',
      '高频问题没有统一的回答骨架，容易产生重复内容。'
    ],
    recommendations: [
      {
        priority: 'P1', title: '建立“结论优先”的短答模板',
        reason: '减少首轮回答的非必要说明，同时保留关键操作指引。',
        steps: ['挑选 Top 20 高频问题，定义 1–2 句标准结论', '统一采用“结论 → 操作步骤 → 补充说明”结构', '首轮只输出用户完成任务所需的信息'],
        validation: '对比每轮输出 token、问题解决率与客户评分。'
      },
      {
        priority: 'P1', title: '把长解释改为按需展开',
        reason: '在用户确认需要更多细节时再增加推理、示例与背景。',
        steps: ['按问题复杂度定义简短/详细两档回复', '追问出现时再加载长篇说明', '保证安全、合规和关键限制说明不会被压缩掉'],
        validation: '检查二次追问率与完整问题解决率。'
      },
      {
        priority: 'P2', title: '复用高满意度回答骨架',
        reason: '将已经验证有效的表达变成可复用的结构，避免从零生成。',
        steps: ['整理高满意度样例，沉淀模块与变量字段', '将稳定语句纳入模板，动态信息单独生成', '每两周审查模板命中率与失效率'],
        validation: '比较模板命中时与未命中时的平均成本。'
      },
      {
        priority: 'P2', title: '建立带质量门槛的 A/B 评测',
        reason: '只有满足客户满意度门槛的方案，才进入更大范围推广。',
        steps: ['确定质量评分目标与关键问题解决率', '运行小流量 A/B 对照并采集真实用量', '未满足阈值的压缩策略立即回滚'],
        validation: '以实际 token 降幅和满意度差值共同决定是否上线。'
      }
    ],
    roadmap: [
      { label: '阶段一', title: '建立基线', detail: '采集 1–2 周代表性会话、token 使用量和质量评分。' },
      { label: '阶段二', title: '小规模实验', detail: '在高频场景试用短答模板与分层展开，验证质量门槛。' },
      { label: '阶段三', title: '持续优化', detail: '分批推广有效策略，每周更新评估报告与回滚标准。' }
    ],
    methodology: '本样例中的 token 和质量数据仅用于展示界面与导出格式，并非来自用户后台。正式环境需从模型供应商 usage、业务评分和实验日志中采集。'
  };
  return { sessions: [emptySession, session], reports: [report], activeSessionId: emptySession.id };
}
