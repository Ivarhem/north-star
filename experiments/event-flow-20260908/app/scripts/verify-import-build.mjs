import { promises as fs } from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { performance } from 'node:perf_hooks';
import assert from 'node:assert/strict';
import { ROOT, DEFAULT_STORE, importPacket, atomicWrite } from '../src/store.mjs';
import { build } from './build.mjs';
const start=performance.now(),state=path.join(DEFAULT_STORE,'accepted.json');
const before=await fs.readFile(state),current=JSON.parse(before).current.packet,p=structuredClone(current);
// Verify the actual current snapshot instead of replaying a superseded packet.
const replayInput=path.join(ROOT,'app/qa/accepted-replay.json');await atomicWrite(replayInput,current);
p.edges[0].evidence_source_ids=['src_intentionally_invalid_qa'];
const input=path.join(ROOT,'app/qa/invalid-evidence.json');await atomicWrite(input,p);
let failedReceipt;
try{await importPacket(input);throw new Error('Invalid packet was accepted');}
catch(e){if(!e.receipt || e.receipt.status!=='failed')throw e;failedReceipt=e.receipt;}
assert.deepEqual(await fs.readFile(state),before);
const replay=await importPacket(replayInput);
assert.equal(replay.status,'unchanged');assert.deepEqual(await fs.readFile(state),before);
const built=await build(),out=path.join(ROOT,'app/dist/index.html'),first=await fs.readFile(out);
await build();const second=await fs.readFile(out);assert.deepEqual(first,second);
await atomicWrite(path.join(ROOT,'app/qa/import-build-verification.json'),{
  verified_at:new Date().toISOString(),status:'passed',invalid_evidence_status:failedReceipt.status,
  invalid_receipt:'app/data/receipts/'+failedReceipt.attempt_id+'.json',
  replay_receipt:'app/data/receipts/'+replay.receipt.attempt_id+'.json',
  accepted_bytes_unchanged_after_rejection_and_replay:true,
  replay_packet:'app/qa/accepted-replay.json',accepted_digest:replay.envelope.current.digest,
  reproducible_build:true,build_bytes:built.bytes,build_sha256:createHash('sha256').update(first).digest('hex'),
  elapsed_ms:Math.round((performance.now()-start)*1000)/1000,operator_review_time_ms:null
});
console.log('app/qa/import-build-verification.json');
