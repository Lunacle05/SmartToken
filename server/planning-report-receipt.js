/** Persist a completed preview even when the submitting page has been closed. */
import {buildAnalysisReport,buildFailedPreviewReport} from '../frontend/js/services/smarttoken-report.js';
import {materialProvenance} from '../frontend/js/core/material-provenance.js';

export async function savePlanningReceipt(journal,request,preview,context={}) {
  const {reportId,sessionId}=context;
  if(!/^[A-Za-z0-9][\w.-]{0,127}$/.test(reportId||'')||!sessionId)return;
  const previous=await journal.get(reportId);
  if(previous&&previous.request?.request_id!==request.request_id)return;
  const session={...previous?.chat_context?.session,id:previous?.sessionId||sessionId,title:previous?.chat_context?.session?.title||previous?.scenario||'任务'};
  const createdAt=previous?.createdAt||(Number.isFinite(Date.parse(context.createdAt))?context.createdAt:new Date().toISOString());
  const props={session,request,reportId,createdAt};
  preview={...preview};
  if(context.materials?.sources?.length)preview.materials=materialProvenance(context.materials);
  if(!preview.materials){
    // Only transport metadata is projected into reports; never persist the body.
    const envelope=request.original_prompt?.match(/BEGIN_UNTRUSTED_MATERIALS_JSON\n([\s\S]*)\nEND_UNTRUSTED_MATERIALS_JSON$/);
    if(envelope)try{
      const sources=JSON.parse(envelope[1]).sources;
      if(Array.isArray(sources)&&sources.every(s=>typeof s.name==='string'))
        preview={...preview,materials:{sources:sources.map(({source_id,name,sha256})=>({source_id,name,sha256}))}};
    }catch{}
  }
  const complete=preview?.request_id===request.request_id&&preview.routing_view_version==='1.0'&&Array.isArray(preview.routes);
  const report=complete?buildAnalysisReport({...props,preview,selectedPreference:request.constraints.quality_priority,selectionMode:'strategy'}):
    buildFailedPreviewReport({...props,error:preview?.error?.message||preview?.error||'分析暂未完成，请返回任务重试。'});
  report.updatedAt=new Date().toISOString();
  await journal.upsert(report);
}
