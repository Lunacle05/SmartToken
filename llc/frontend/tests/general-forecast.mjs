import assert from 'node:assert/strict';
import {File} from 'node:buffer';
import {renderRoutesHtml,encodeAttachments} from '../js/components/route-workbench.js';
import {bookForecast,reviewForecast,materialForecast} from './fixtures/general-forecast.mjs';

const book=renderRoutesHtml(bookForecast());
assert.match(book,/class="forecast-table"/,'A strict quality abstention must still show actual DL forecasts');
assert.equal((book.match(/class="forecast-model-row"/g)||[]).length,5);
assert.match(book,/预测已完成/);
assert.match(book,/330/);
assert.match(book,/DL 原始输出/);
assert.match(book,/超出预算/);
assert.match(book,/超出上下文窗口/);
assert.match(book,/超过输出上限/);
assert.match(book,/Fixture benchmark/);
assert.match(book,/68\.4 \/ 100/);
assert.match(book,/5-shot; original publisher setting/);
assert.match(book,/fixture-revision/);
assert.match(book,/2026-11-21/);
assert.match(book,/href="https:\/\/huggingface\.co\/meta-llama\/Llama-3\.1-8B-Instruct"/);
assert.doesNotMatch(book,/class="route-card"/,'Unknown quality must not fabricate ranked route cards');
assert.ok(book.indexOf('forecast-table')<book.indexOf('strict-routes'),'Forecasts come before gated recommendations');

const reviewed=renderRoutesHtml(reviewForecast());
assert.match(reviewed,/预测已完成/);
assert.match(reviewed,/部分内容待复核/);
assert.match(reviewed,/已完成全文直接预测/);
assert.doesNotMatch(reviewed,/尚未进行 DL Token 预测/);
const material=renderRoutesHtml(materialForecast());
assert.match(material,/任务与已提取材料文本/);
assert.match(material,/仅评估已提取文字/);
assert.match(material,/homework.pdf/);
assert.doesNotMatch(material,/已验证视觉理解/);

const boundedMaterial=materialForecast();
boundedMaterial.materials.warnings.push('OCR_REQUEST_BUDGET_EXCEEDED','MATERIAL_EMPTY_TEXT');
boundedMaterial.forecast.rows[0].context_tokens_reserved=32798;
boundedMaterial.forecast.rows[0].within_context_window=false;
const boundedHtml=renderRoutesHtml(boundedMaterial);
assert.match(boundedHtml,/本次文字识别时间预算已用尽.*仅将已提取内容计入预测/);
assert.match(boundedHtml,/此材料未提取到可用文字.*未计入预测/);
assert.match(boundedHtml,/上下文预留 32798 Token/,'Show backend reservation rather than substituting the 330-token point estimate');
assert.match(boundedHtml,/预计输出与请求输出上限中较大的值/);
assert.match(boundedHtml,/class="forecast-total">330</,'Reservation must not replace or clip the point total');

const injected=bookForecast();
injected.forecast.rows[1].model_id='<img src=x onerror=alert(1)>';
injected.forecast.warnings.push('<script>alert(1)</script>');
injected.forecast.rows[0].calibration.reason='<iframe>';
injected.forecast.rows[0].quality_evidence[0].setting='<svg onload=alert(1)>';
for(const source_url of ['javascript:alert(1)','//huggingface.co/x','https://huggingface.co.evil.example/x','https://user:secret@huggingface.co/x']){
  injected.forecast.rows[0].quality_evidence[0].source_url=source_url;
  const html=renderRoutesHtml(injected);
  assert.doesNotMatch(html,/<(?:img|script|iframe|svg)\b/);
  assert.doesNotMatch(html,/<a[^>]+href=/,'Unsafe/untrusted source hosts must not become links');
  assert.match(html,/&lt;img/);
}
const unavailable=bookForecast();unavailable.forecast={status:'unavailable',rows:[],warnings:['<unsafe>']};
assert.doesNotMatch(renderRoutesHtml(unavailable),/预测已完成/);
assert.match(renderRoutesHtml(unavailable),/暂无可用的 Token 预测/);
await assert.rejects(()=>encodeAttachments([new File([],'empty.txt')]),/文件为空/);
await assert.rejects(()=>encodeAttachments([new File(['x'],'old.xls')]),/不支持.*文件.*TXT/);
await assert.rejects(()=>encodeAttachments([new File([new Uint8Array(4*1024*1024+1)],'large.txt')]),/文件超过 4 MiB/);
console.log('General forecast rendering, strict quality separation, escaping, source links, and local file errors passed.');
