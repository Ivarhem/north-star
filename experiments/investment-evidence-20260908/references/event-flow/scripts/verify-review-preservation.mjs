import { promises as fs } from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { ROOT, readAccepted, atomicWrite } from '../src/store.mjs';
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const baseline=JSON.parse(await fs.readFile(path.join(ROOT,'app/qa/review-baseline.json'),'utf8'));
for(const [file,digest] of Object.entries(baseline.protected_files_sha256))assert.equal(sha(await fs.readFile(path.join(ROOT,file))),digest,file+' changed');
const accepted=await readAccepted();
assert.deepEqual(accepted.history.map(s=>s.digest),baseline.accepted_snapshot_digests);
assert.deepEqual(accepted.history.map(s=>sha(JSON.stringify(s))),baseline.accepted_snapshot_sha256);
const result=async file=>{
  const text=await fs.readFile(path.join(ROOT,file),'utf8');
  return JSON.parse(text.slice(text.indexOf('{')));
};
const imported=await result('app/qa/scope-import-result.txt'),replay=await result('app/qa/scope-replay-result.txt');
assert.equal(imported.status,'updated');assert.equal(replay.status,'unchanged');
assert.equal(imported.accepted_digest,accepted.current.digest);assert.equal(replay.accepted_digest,accepted.current.digest);
await atomicWrite(path.join(ROOT,'app/qa/review-preservation.json'),{
  review_id:baseline.review_id,verified_at:new Date().toISOString(),status:'passed',
  original_seed_and_earlier_packet_unchanged:true,
  all_prior_receipts_unchanged:true,browser_failure_report_unchanged:true,
  protected_file_count:Object.keys(baseline.protected_files_sha256).length,
  prior_snapshots_preserved_in_full:accepted.history.length,
  import_status:imported.status,replay_status:replay.status,
  correction_accepted_at:accepted.current.accepted_at,
  event_date:accepted.current.packet.events.find(e=>e.id==='evt_stargate_sites').event_date,
  accepted_digest:accepted.current.digest,
  import_elapsed_ms:imported.elapsed_ms,replay_elapsed_ms:replay.elapsed_ms,
  import_receipt:'app/data/receipts/'+imported.attempt_id+'.json',
  replay_receipt:'app/data/receipts/'+replay.attempt_id+'.json'
});
console.log('app/qa/review-preservation.json');

