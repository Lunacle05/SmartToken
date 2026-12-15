import {escapeHtml} from './utils.js';

export function materialProvenance(materials) {
  if(!materials?.sources?.length)return null;
  return {requires_review:materials.requires_review===true,warnings:[...(materials.warnings||[])],
    extracted_text_chars:materials.extracted_text_chars,
    sources:materials.sources.map(source=>({source_id:source.source_id,name:source.name,sha256:source.sha256,
      extraction_method:source.extraction_method,text_chars:source.text_chars,requires_review:source.requires_review===true,
      warnings:[...(source.warnings||[])],ocr_languages:[...(source.ocr_languages||[])],
      reference_count:source.reference_count??source.references?.length??0,
      references:(source.references||[]).slice(0,20).map(ref=>typeof ref==='string'?ref:ref.ref)}))};
}

export function materialMarkdown(materials,language='zh') {
  const m=materialProvenance(materials);if(!m)return [];
  const en=language==='en';
  return ['## '+(en?'Source Files':'参考文件'),'',...m.sources.map(s=>'- '+s.name),''];
}

export function materialAuditHtml(materials) {
  const m=materialProvenance(materials);if(!m)return '';
  return `<section class="report-section material-audit"><h2>参考文件</h2>
    ${m.sources.map(s=>`<p class="pipeline-footnote"><strong data-i18n-skip>${escapeHtml(s.name)}</strong></p>`).join('')}</section>`;
}
