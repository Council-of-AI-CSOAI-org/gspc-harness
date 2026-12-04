/** Read-only proposed work packets, derived from an authenticated local receipt/ledger replay.
 * These are not assignments, actual actions, votes, approvals or new producer results.
 */
import {verifyReportSet,reportHash} from './reports.mjs';
const BASE='https://councilof.ai';
const SOURCE='https://github.com/CSOAI-ORG/councilof-ai/blob/6d5525efc2994f09cb7382db8e5d7efb961516a4/';
const producerPaths={
 self_parity:['scripts/self-parity/self_parity.py','packages/venturi-capsule/adapters/self_parity.py'],
 tool_drift:['packages/venturi-capsule/adapters/tool_drift.py'],
 public_signals:['packages/venturi-capsule/adapters/public_signals.py'],
 cross_ledger:['scripts/readers/cross_ledger_xl.py','packages/venturi-capsule/adapters/cross_ledger.py'],
 claim_watch:['scripts/pod-loops/claim-watch-measure.sh']
};
export const gates=['discover','qualify','route','produce_evidence','verify_producer_provenance','measure_or_preserve_unmeasured','admission_decision','wrap','publish','deliver','receipt','watch','reverify','confirm_or_supersede'];
export function workPackets(o,ledger){
 if(o.slot!==ledger.slot||ledger.production_authority!==false||o.production_release_authority!==false)throw Error('WORK_SCOPE');
 const reports=verifyReportSet(o);if(reports.binding!=='COMMITTED_IN_OBSERVATION_RECEIPT')throw Error('REPORT_UNBOUND');
 const byId=new Map(reports.reports.map(r=>[r.id,r]));
 const rows=ledger.cases.map(c=>{
  const r=byId.get(c.report_id),type=r?.kind??'system',refs=(r?.evidence??[]).map(e=>({source:e.source,url:e.url,sha256:e.sha256,state:e.state}));
  const critical=type==='system'||type==='index'||c.current_causes.some(x=>x==='SOURCE_INTEGRITY_HOLD'||x==='REQUIRED_SOURCE_OR_INTEGRITY_HOLD'||x==='OBSERVATION_GAP');
  let owner,action,tests,links=[];
  if(type==='axis'){
   owner=r.specialist.reviewer_role;
   action=c.current_causes.includes('QUOTATION_HOLD_OR_UNKNOWN')?'Revalidate the cited correction and original measurement, then obtain scoped human disposition.':'Recheck the changed or aged appraisal against original evidence; retain historical measurement.';
   tests=[...r.specialist.required_negative_controls];
   links=[BASE+'/api/claims/reactions',BASE+'/api/corrections',BASE+'/api/gspc'];
  }else if(type==='adapter'){
   owner='Source adapter owner';
   action='Recover and rerun the pinned producer in an isolated unsigned lane; verify source coverage, errors, observation time and exact output before admission.';
   tests=['Missing source remains UNOBSERVABLE','Partial catalogue never implies absence','Producer result cannot self-authorize signing'];
   links=(producerPaths[r.adapter]??[]).map(p=>SOURCE+p);
  }else if(type==='index'){
   owner='Capsule index owner';action='Reconcile fresh admitted adapter batches and verify child proofs, predecessor and batch counts before invoking the existing authorised root writer.';
   tests=['Reject missing or duplicated batch','Reject count mismatch','Reject stale or unapproved successor'];
   links=[BASE+'/measurement-capsules/v0.2/index.json',BASE+'/api/root'];
  }else if(type==='summary'){
   owner='Council evidence review';action='Reconcile dependent reports and unresolved cases; preserve all unmeasured, stale and held states.';
   tests=['No aggregate release while dependencies unresolved','Unknown never converted to a measured result'];
   links=[BASE+'/api/claims/events/head',BASE+'/api/claims/reactions'];
  }else{
   owner='Infrastructure and evidence integrity';action='Recover the missing receipt, source or report projection and verify predecessor linkage before further case transitions.';
   tests=['Modified predecessor rejected','Failed memory cannot reset the review ledger'];
   links=[];
  }
  return {work_id:c.case_id,report_id:c.report_id,priority:critical?'P0':'P1',signal_state:c.signal_state,
   owner_role:owner,proposed_next_action:action,required_negative_controls:tests,required_evidence:r?.specialist?.required_fields??[],
   historical_causes:c.causes,current_causes:c.current_causes,first_seen_slot:c.first_seen_slot,
   report_url:r?'/api/reports/'+o.slot+'/'+r.id:null,evidence_refs:refs,related_existing_sources:links,
   state:'PROPOSED_PENDING_QUALIFIED_REVIEW',authority:'NONE',can_execute:false};
 });
 const body={schema:'csoai.reactive-work-packets/0.1',slot:o.slot,source_review_ledger_sha256:ledger.ledger_sha256,
  source_report_root_sha256:o.report_manifest.root_sha256,workflow_source:SOURCE+'public/interop/hx-plugin-sovx-convergence.json',
  gates,work_count:rows.length,rows,scope:'READ_ONLY_PROPOSALS_NOT_ASSIGNMENTS_OR_EXECUTION',production_authority:false};
 return {...body,packet_sha256:reportHash(body)};
}
