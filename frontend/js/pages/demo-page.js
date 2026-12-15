/* Optimization Demo research page — historical scenario simulation, kept separate. */
import { icon } from '../core/icons.js';
import { requestDemoPlan, mountDemoWorkbench } from '/syh-assets/demo-workbench.js';
import { headerActions, showToast, renderSidebarHistory } from '../components/shell.js';

export function initDemoPage() {
  headerActions(`<span class="badge badge-warn">研究与实验工具</span>`);
  const view = document.getElementById('page-view');
  view.innerHTML = `
  <section class="reports-page">
    <div class="reports-container">
      <div class="reports-page-title">
        <div><div class="eyebrow" style="margin-bottom:17px">RESEARCH TOOL</div>
          <h1 class="page-heading">Optimization Demo · 历史数据情景估算</h1>
          <p class="page-lead">这是 Optimization 演示工作流的规则情景拆分与训练均值预测，不是本次 ML 分类，也不是 DL 本次实际 Predictor 推理。主工作台使用正式四人集成，不默认展示本工具。</p></div>
      </div>
      <div class="report-list-toolbar">
        <div><h2 class="section-title">情景输入</h2><p class="section-subtitle">输入与结果都用于演示交互，结果为标注的示例答案。</p></div>
        <button class="btn btn-primary" type="button" id="demo-run">${icon('spark',{size:'small'})} 运行演示情景</button>
      </div>
      <div class="report-list-toolbar">
        <label class="search-field">预算 USD<input id="demo-budget" type="number" min="0" step="0.001" value="0.05" style="width:110px" /></label>
        <label class="search-field">质量门槛<input id="demo-floor" type="number" min="0" max="1" step="0.05" value="0.5" style="width:90px" /></label>
      </div>
      <label class="sr-only" for="demo-prompt">演示任务</label>
      <textarea id="demo-prompt" class="demo-prompt" rows="3" placeholder="例如：先计算增长率，然后解释增长率（历史情景演示）…"></textarea>
      <div id="demo-output" style="margin-top:18px"><div class="card empty-report"><h2>尚未运行</h2><p>填入情景后点击运行演示情景。结果会明确标注为历史数据情景估算。</p></div></div>
    </div>
  </section>`;
  document.getElementById('demo-run').addEventListener('click', async () => {
    const prompt = document.getElementById('demo-prompt').value.trim();
    const output = document.getElementById('demo-output');
    if (!prompt) { showToast('请输入演示情景'); return; }
    output.innerHTML = '<p class="route-note">正在运行演示情景…</p>';
    try {
      const plan = await requestDemoPlan(prompt, {
        budget: Number(document.getElementById('demo-budget').value),
        floor: Number(document.getElementById('demo-floor').value)
      });
      output.replaceChildren();
      mountDemoWorkbench(output, plan);
    } catch (error) {
      console.error(error);
      output.innerHTML = '<div class="card empty-report"><h2>演示不可用</h2><p>' + String(error.message || error) + '</p></div>';
    }
  });
  renderSidebarHistory('demo');
}
