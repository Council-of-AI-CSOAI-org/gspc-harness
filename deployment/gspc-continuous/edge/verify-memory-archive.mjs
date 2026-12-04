/** Offline-only replay of a bounded receipt archive. No network or production keys. */
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {sha,verifyStoredRow} from './reconcile.mjs';
import {verifyReportSet} from './reports.mjs';
import {verifyMemory} from './memory.mjs';
import {verifyReview} from './review.mjs';
const dir=process.argv[2];
if(!dir)throw Error('USAGE: verify-memory-archive.mjs <archive>');
const m=JSON.parse(readFileSync(join(dir,'inventory.json'),'utf8'));
if(m.schema!=='csoai.memory-recovery-archive/0.1'||!Array.isArray(m.rows)||m.rows.length<2||m.rows.length>25)throw Error('ARCHIVE_ROSTER');
const entries=[];let prev=null,committed=0,legacy=0,reviews=0;
for(const x of m.rows){
 if(!Number.isSafeInteger(x.slot)||x.slot<=0||!(/^[a-f0-9]{64}$/).test(x.sha256))throw Error('ARCHIVE_METADATA');
 const raw=readFileSync(join(dir,String(x.slot)+'.json'),'utf8');if(sha(raw)!==x.sha256)throw Error('ARCHIVE_FILE_HASH_MISMATCH');
 const o=JSON.parse(raw);
 const row={body:raw,body_sha256:x.sha256,slot:x.slot,observed_at:o.observed_at,state:o.state,trigger_kind:o.trigger_kind,predecessor_sha256:o.predecessor_sha256};
 if(!verifyStoredRow(row)||o.slot!==x.slot||o.predecessor_sha256!==x.predecessor_sha256)throw Error('ARCHIVE_RECEIPT_INVALID');
 if(verifyReportSet(o).binding!=='COMMITTED_IN_OBSERVATION_RECEIPT')throw Error('REPORT_UNBOUND');
 if(prev){
  if(o.slot!==prev.o.slot+1||o.predecessor_sha256!==prev.sha256)throw Error('ARCHIVE_GAP_OR_FORK');
  const r=verifyMemory(o,prev.o);
  if(r.binding==='COMMITTED_IN_OBSERVATION_RECEIPT')committed++;else legacy++;
  let review=null;if(o.review_status){review=verifyReview(o,prev.o);reviews++;}
  entries.push({review_ledger_sha256:review?.ledger_sha256??null,slot:o.slot,checkpoint_sha256:r.manifest.checkpoint_sha256,roots:r.manifest.roots,binding:r.binding,recheck_count:r.manifest.recheck_count,existing_review_count:r.manifest.existing_review_count});
 }
 prev={o,sha256:x.sha256};
}
console.log(JSON.stringify({schema:'csoai.memory-recovery-replay/0.1',archive_receipts:m.rows.length,report_manifests_verified:m.rows.length,linked_pairs:entries.length,committed_memory_manifests:committed,legacy_memory_replays:legacy,review_ledgers_verified:reviews,first_receipt_predecessor_outside_archive:m.rows[0].predecessor_sha256!==null,entries,scope:'EXACT_BYTES_AND_LOCAL_PROJECTION_REPLAY_NOT_ORIGINAL_SOURCE_RETRIEVAL_OR_EXTERNAL_WITNESS',production_authority:false},null,2));
