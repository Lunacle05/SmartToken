import {getSearchParams} from '../core/utils.js';
import {getSession} from '../core/store.js';
import {headerActions} from '../components/shell.js';
import {mountRouteWorkbench} from '../components/route-workbench.js';

export function initRecommendationPage() {
  headerActions('<span class="badge">ML + DL · 执行前预测</span> <a class="btn" href="./index.html">返回统一任务工作台</a>');
  document.getElementById('page-view').innerHTML=`
    <div class="pipeline-page"><div class="pipeline-container">
      <section class="pipeline-hero"><div>
        <div class="eyebrow">SMARTSPACE · TOKEN PREDICTION</div>
        <h1>看看你的任务需要多少 Token</h1>
        <p>提交写作、问答、编程、数学等实际任务与材料，查看各参考模型的 Token 预测。质量证据充分时，再比较直接完成与分步完成方案。</p>
      </div></section>
      <div class="pipeline-alert">当前只预测用量，不执行任务。未通过质量或规划检查时，仍可查看全文直接预测；材料未读取部分会明确标注。实际用量、回答质量与真实节省仍未知。</div>
      <div class="pipeline-stack">
        <section class="pipeline-panel">
          <div class="pipeline-panel-head"><div><h2>1 · 输入要评估的任务</h2>
            <p>描述最终要完成的工作、输出要求和约束。Enter 运行预测，Shift + Enter 换行。</p></div>
            <button class="btn" id="load-prediction-example" type="button">填入编程测试任务</button>
          </div>
          <div class="pipeline-field">
            <label for="original-prompt">完整任务 Prompt</label>
            <textarea class="pipeline-textarea" id="original-prompt" rows="5" placeholder="例如：Write a Python function that returns the median of a list of integers."></textarea>
          </div>
          <details class="pipeline-advanced"><summary>补充说明 / 文本材料</summary>
            <div class="pipeline-field"><label for="supplementary-material">随任务一起提交的文本</label>
              <textarea class="pipeline-textarea" id="supplementary-material" rows="3" placeholder="可粘贴背景或约束；图片和文件可在下方上传。"></textarea></div>
          </details>
        </section>
        <section class="pipeline-panel" id="recommendation-workbench"></section>
      </div>
    </div></div>`;
  const prompt=document.getElementById('original-prompt');
  const material=document.getElementById('supplementary-material');
  const requested=getSearchParams().get('chat');
  const prior=requested?getSession(requested):null;
  prompt.value=prior?.messages.filter(message=>message.role==='user').at(-1)?.content||'';
  const getPrompt=()=>material.value.trim()
    ?`${prompt.value}\n\n补充材料：\n${material.value}`:prompt.value;
  mountRouteWorkbench(document.getElementById('recommendation-workbench'),getPrompt,{recommendationOnly:true});
  document.getElementById('load-prediction-example').addEventListener('click',()=>{
    prompt.value='Write a Python function that returns the median of a list of integers.';
    prompt.dispatchEvent(new Event('input',{bubbles:true}));
    prompt.focus();
  });
  prompt.addEventListener('keydown',event=>{
    if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing&&event.keyCode!==229){
      event.preventDefault();document.getElementById('route-preview').click();
    }
  });
}
