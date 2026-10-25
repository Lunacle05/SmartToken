/**
 * Small, dependency-free PDF exporter.
 *
 * It renders the structured report on A4 canvases and embeds each page as a
 * JPEG in a valid multipage PDF. This works offline and downloads a real PDF.
 * Tradeoff: PDF text is rasterized (not searchable/selectable). For production,
 * replace with a server PDF renderer or a library with CJK font embedding.
 */
import { downloadBlob } from './download.js';
import { formatDate, formatNumber, metricPercent, makeReportFilename } from '../core/utils.js';

const PW = 595.28;               // A4 page width, in PDF points
const PH = 841.89;               // A4 page height, in PDF points
const M = 45;
const TEXT_W = PW - 2 * M;
const DPR = 2;
const FONT = '"PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Arial", sans-serif';

function toBytes(source) {
  if (source instanceof Uint8Array) return source;
  return new TextEncoder().encode(source);
}
function concatBytes(chunks) {
  const total = chunks.reduce((sum, c) => sum + c.length, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) { out.set(chunk, offset); offset += chunk.length; }
  return out;
}
function jpegBytes(canvas) {
  const encoded = canvas.toDataURL('image/jpeg', 0.88).split(',')[1];
  const binary = atob(encoded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

/**
 * Construct a PDF using only standard PDF 1.4 image XObjects.
 * Each canvas becomes one page. No network/API/font files required.
 */
function assemblePdf(canvases) {
  const chunks = [];
  const offsets = [0];
  let length = 0;
  function append(value) {
    const bytes = toBytes(value);
    chunks.push(bytes);
    length += bytes.length;
  }
  function beginObject(id) { offsets[id] = length; append(`${id} 0 obj\n`); }
  function endObject() { append('\nendobj\n'); }

  const count = canvases.length;
  const maxObj = 2 + count * 3;
  append('%PDF-1.4\n%SmartSpace PDF exporter\n');
  beginObject(1);
  append('<< /Type /Catalog /Pages 2 0 R >>');
  endObject();
  beginObject(2);
  const refs = Array.from({length:count}, (_,i) => `${3+i*3} 0 R`).join(' ');
  append(`<< /Type /Pages /Kids [${refs}] /Count ${count} >>`);
  endObject();

  for (let i = 0; i < count; i++) {
    const pageId = 3+i*3, imageId = pageId+1, contentId = pageId+2;
    const canvas = canvases[i], jpg = jpegBytes(canvas);
    const command = `q\n${PW.toFixed(2)} 0 0 ${PH.toFixed(2)} 0 0 cm\n/Im0 Do\nQ\n`;
    const commandBytes = toBytes(command);
    beginObject(pageId);
    append(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PW.toFixed(2)} ${PH.toFixed(2)}] /Resources << /XObject << /Im0 ${imageId} 0 R >> >> /Contents ${contentId} 0 R >>`);
    endObject();

    beginObject(imageId);
    append(`<< /Type /XObject /Subtype /Image /Width ${canvas.width} /Height ${canvas.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpg.length} >>\nstream\n`);
    append(jpg);
    append('\nendstream');
    endObject();

    beginObject(contentId);
    append(`<< /Length ${commandBytes.length} >>\nstream\n`);
    append(commandBytes);
    append('endstream');
    endObject();
  }

  const xrefStart = length;
  append(`xref\n0 ${maxObj+1}\n`);
  append('0000000000 65535 f \n');
  for (let i=1; i<=maxObj; i++)
    append(String(offsets[i]).padStart(10, '0') + ' 00000 n \n');
  append(`trailer\n<< /Size ${maxObj+1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`);
  return new Blob([concatBytes(chunks)], {type:'application/pdf'});
}

function renderReportPages(report, logoImage) {
  const pages = [];
  let ctx, canvas, y;
  const textColor = '#3a3e46';

  function setFont(size, weight=400) { ctx.font = `${weight} ${size}px ${FONT}`; }

  function drawPageHeader() {
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0,0,PW,PH);
    if (logoImage) ctx.drawImage(logoImage, M, 19, 124, 35);
    else {
      ctx.fillStyle='#202228'; setFont(18,700); ctx.fillText('SmartSpace',M,39);
    }
    ctx.strokeStyle = '#ebedf0'; ctx.lineWidth = .8;
    ctx.beginPath(); ctx.moveTo(M,61); ctx.lineTo(PW-M,61); ctx.stroke();
    y = 86;
  }

  function newPage() {
    canvas=document.createElement('canvas');
    canvas.width=Math.round(PW*DPR);
    canvas.height=Math.round(PH*DPR);
    ctx=canvas.getContext('2d',{alpha:false});
    ctx.setTransform(DPR,0,0,DPR,0,0);
    ctx.textBaseline='alphabetic';
    drawPageHeader();
    pages.push(canvas);
  }
  function ensure(height) { if (y+height > PH-53) newPage(); }
  function wrap(text,maxWidth,size=11,weight=400) {
    setFont(size,weight);
    const lines=[];
    for (const para of String(text ?? '').replace(/\r/g,'').split('\n')) {
      if (!para) { lines.push(''); continue; }
      let line='';
      for (const char of Array.from(para)) {
        if (ctx.measureText(line+char).width > maxWidth && line) { lines.push(line); line=char; }
        else line+=char;
      }
      lines.push(line);
    }
    return lines;
  }
  function drawLines(text,{size=11,weight=400,color=textColor,lineHeight=18,indent=0,after=7}={}) {
    const lineWidth=TEXT_W-indent;
    const lines=wrap(text,lineWidth,size,weight);
    for (const line of lines) {
      ensure(lineHeight+2);
      ctx.fillStyle=color; setFont(size,weight);
      if (line) ctx.fillText(line,M+indent,y);
      y+=lineHeight;
    }
    y+=after;
  }
  function section(title,overline='') {
    ensure(60);
    y+=15;
    if (overline) {
      ctx.fillStyle='#a0a6af'; setFont(8.3,700);
      ctx.fillText(overline.toUpperCase(),M,y);
      y+=20;
    }
    drawLines(title,{size:16,weight:700,color:'#23262c',lineHeight:22,after:9});
  }
  function rule() {
    ensure(15);
    ctx.strokeStyle='#eceef1'; ctx.lineWidth=.8;
    ctx.beginPath();ctx.moveTo(M,y);ctx.lineTo(PW-M,y);ctx.stroke();
    y+=12;
  }
  function bullet(content) {
    ensure(20);
    ctx.fillStyle='#757c85';setFont(10,500);ctx.fillText('•',M+3,y);
    drawLines(content,{size:10.6,lineHeight:17,indent:16,after:3});
  }
  function drawRounded(x,top,w,h) {
    ctx.fillStyle='#f7f8fa';
    ctx.beginPath();ctx.roundRect(x,top,w,h,9);ctx.fill();
    ctx.strokeStyle='#e9ebef';ctx.lineWidth=.7;ctx.stroke();
  }
  function cards() {
    ensure(183);
    const gap=12,w=(TEXT_W-gap)/2,h=76;
    const m=report.metrics||{};
    const saving=metricPercent(report);
    const quality=(typeof m.optimizedQuality==='number')?`${m.optimizedQuality}/5`:'—';
    const items=[
      ['BASELINE TOKENS',formatNumber(m.baselineTokens)],
      ['OPTIMIZED TOKENS',formatNumber(m.optimizedTokens)],
      ['TOKEN REDUCTION',saving===null?'—':`${saving}%`],
      ['QUALITY SCORE',quality],
    ];
    for(let i=0;i<items.length;i++){
      const col=i%2,row=Math.floor(i/2);
      const x=M+col*(w+gap),top=y+row*(h+9);
      drawRounded(x,top,w,h);
      ctx.fillStyle='#8b919a';setFont(9,600);ctx.fillText(items[i][0],x+14,top+23);
      ctx.fillStyle='#25282e';setFont(22,700);ctx.fillText(items[i][1],x+14,top+55);
    }
    y+=h*2+9+16;
  }
  newPage();

  drawLines('OPTIMIZATION REPORT',{size:9,weight:700,color:'#90959e',lineHeight:16,after:15});
  drawLines(report.title,{size:23,weight:700,color:'#202329',lineHeight:31,after:14});
  drawLines(`SmartSpace  /  ${report.scenario||'通用对话'}  /  ${formatDate(report.createdAt)}`,
    {size:10,color:'#9ba1a9',lineHeight:18,after:13});
  const sourceNote=report.source==='example'
    ? '演示样例 · 所有数值均为虚构示意，不能用作客户决策依据。'
    : report.source==='backend'
      ? '后台生成 · 具体结论应核对指标的数据来源、样本规模及测量方法。'
      : '对话演示生成 · 未接入真实 Token/质量数据，指标显示为空值。';
  drawLines(sourceNote,{size:10,color:'#8b6b34',lineHeight:17,after:14});
  rule();
  section('执行摘要','01 / EXECUTIVE SUMMARY');
  drawLines(report.summary,{size:11.2,lineHeight:20,after:14});
  section('关键指标','02 / MEASUREMENT');
  cards();
  section('关键发现','03 / FINDINGS');
  for(const item of report.findings||[]) bullet(item);
  section('优化建议与实施步骤','04 / RECOMMENDATIONS');
  for (let i=0;i<(report.recommendations||[]).length;i++) {
    const rec=report.recommendations[i];
    ensure(84);
    drawLines(`${String(i+1).padStart(2,'0')}  ${rec.title}  (${rec.priority||'P2'})`,
      {size:12.2,weight:700,color:'#2d3139',lineHeight:20,after:3});
    drawLines(rec.reason,{size:10.5,lineHeight:18,after:6});
    for (const step of rec.steps||[]) bullet(step);
    drawLines('验证：'+(rec.validation||'需要通过业务数据验证'),
      {size:10,color:'#79818c',lineHeight:17,after:12});
    rule();
  }
  section('阶段性行动计划','05 / IMPLEMENTATION');
  for(const step of report.roadmap||[]) {
    ensure(55);
    drawLines(`${step.label||''} · ${step.title||''}`,{size:11.5,weight:700,lineHeight:19,after:2});
    drawLines(step.detail,{size:10.5,lineHeight:18,after:9});
  }
  section('方法与局限','06 / METHODOLOGY');
  drawLines(report.methodology||'报告内容需要结合后台真实统计结果校验。',{size:10.5,lineHeight:19,after:8});

  // ML/DL integration appendix: show predictions separately from actual usage.
  if (report.analysis?.subtasks?.length) {
    const analysis=report.analysis;
    section('任务拆分与 Token 预测','07 / ML & DL ANALYSIS');
    drawLines(`Prompt ID: ${analysis.prompt_id}  /  Planning: ${analysis.planning_method}`,
      {size:10.5,lineHeight:18,color:'#777e87',after:8});
    for (const step of analysis.subtasks) {
      ensure(60);
      drawLines(`Step ${step.order} · ${step.step_id}`,
        {size:11.6,weight:700,lineHeight:20,after:2});
      drawLines(`能力维度：${(step.dimensions||[]).join(', ')}`,
        {size:9.9,color:'#8a9099',lineHeight:17,after:3});
      drawLines(step.prompt_template,{size:10.5,lineHeight:18,after:6});
    }
    drawLines('候选模型的输出 Token 预测（非实际用量）',
      {size:11.3,weight:700,lineHeight:19,after:8});
    if (!(analysis.estimates||[]).length) {
      drawLines('尚无 DL 预测结果。',{size:10.5,lineHeight:18,after:7});
    } else {
      for (const item of analysis.estimates) {
        drawLines(`${item.step_id} / ${item.model_id}：预测输出 ${item.predicted_output_tokens} Token（${item.phase||'pre_execution'}）`,
          {size:10.3,lineHeight:18,after:4});
      }
    }
    drawLines('真实 Token 以执行日志为准。依赖任务需在上游完成后使用下游模型的 Tokenizer 重计。',
      {size:10,color:'#8e959f',lineHeight:17,after:8});
  }

  pages.forEach((page,index) => {
    const c=page.getContext('2d');
    c.setTransform(DPR,0,0,DPR,0,0);
    c.strokeStyle='#eceef1';c.lineWidth=.7;
    c.beginPath();c.moveTo(M,PH-39);c.lineTo(PW-M,PH-39);c.stroke();
    c.fillStyle='#a1a6ae';c.font=`9px ${FONT}`;
    c.fillText('SmartSpace  ·  Quality first. Token smart.',M,PH-23);
    const pageNumber=`${index+1} / ${pages.length}`;
    c.fillText(pageNumber,PW-M-c.measureText(pageNumber).width,PH-23);
  });
  return pages;
}
async function loadWordmark() {
  const url=new URL('../../assets/smartspace-wordmark.png',import.meta.url).href;
  const img=new Image();
  img.crossOrigin='anonymous';  // also works if logo is hosted on a separate static origin
  img.src=url;
  try { await img.decode(); return img; } catch { return null; }
}
export async function reportToPdfBlob(report) {
  await document.fonts?.ready;
  const logo=await loadWordmark();
  const pages=renderReportPages(report,logo);
  return assemblePdf(pages);
}
export async function downloadPdf(report) {
  const pdf=await reportToPdfBlob(report);
  downloadBlob(pdf,makeReportFilename(report,'pdf'));
}
