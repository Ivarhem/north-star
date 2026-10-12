import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash, randomUUID } from 'node:crypto';
import { performance } from 'node:perf_hooks';
import { validatePacket, normalizeSeed, canonical, canonicalPacket } from './schema.mjs';
export const ROOT = fileURLToPath(new URL('../../', import.meta.url));
export const DEFAULT_STORE = path.join(ROOT, 'app/data');
export const hash = x => createHash('sha256').update(canonical(x)).digest('hex');
export async function inside(file) {
  const full = path.resolve(file);
  if (full === ROOT.slice(0,-1) || !full.startsWith(ROOT)) throw new Error('경로는 작업공간 내부여야 합니다');
  const relative = path.relative(ROOT, full);
  let cur = ROOT;
  for (const part of relative.split(path.sep)) {
    cur = path.join(cur, part);
    try { if ((await fs.lstat(cur)).isSymbolicLink()) throw new Error('심볼릭 링크 경로 거부'); }
    catch (e) { if (e.code !== 'ENOENT') throw e; }
  }
  return full;
}
export async function atomicWrite(file, value) {
  await inside(file); await fs.mkdir(path.dirname(file), { recursive: true });
  const temp = file + '.' + randomUUID() + '.tmp';
  let handle;
  try {
    handle = await fs.open(temp, 'wx', 0o600);
    await handle.writeFile(typeof value === 'string' ? value : JSON.stringify(value, null, 2) + '\n');
    await handle.sync(); await handle.close(); handle = null;
    await fs.rename(temp, file);
    const dir = await fs.open(path.dirname(file), 'r'); try { await dir.sync(); } finally { await dir.close(); }
  } finally { await handle?.close(); await fs.rm(temp, { force: true }); }
}
export async function readAccepted(store = DEFAULT_STORE) {
  const file = await inside(path.join(store, 'accepted.json'));
  try { const data = JSON.parse(await fs.readFile(file, 'utf8')); validateEnvelope(data); return data; }
  catch (e) { if (e.code === 'ENOENT') return null; throw e; }
}
export function validateEnvelope(e) {
  if (e?.schema_version !== 'event_flow.store.v1' || !Array.isArray(e.history)) throw new Error('저장소 구조 오류');
  const snapshots = [...e.history, e.current]; let previous = null;
  for (const s of snapshots) {
    validatePacket(s.packet);
    if (s.digest !== hash(s.packet) || !/^\d{4}-\d\d-\d\dT/.test(s.accepted_at) || !Number.isFinite(Date.parse(s.accepted_at)) || !Array.isArray(s.changes)) throw new Error('저장소 무결성 오류');
    if (previous && Date.parse(s.accepted_at) < Date.parse(previous.accepted_at)) throw new Error('수용 시각 역행');
    const expected = diffPackets(previous?.packet, s.packet);
    if (canonical(expected) !== canonical(s.changes)) throw new Error('변경 이력 무결성 오류');
    previous = s;
  }
  return e;
}
export function diffPackets(old, next) {
  const changes = [];
  if (old && next.review.reviewed_on < old.review.reviewed_on) throw new Error('검토일 역행');
  for (const kind of ['sources','events','edges','flows']) {
    const before = new Map((old?.[kind] || []).map(x => [x.id,x]));
    for (const item of next[kind]) {
      const prior = before.get(item.id);
      if (!prior) {
        if (item.revision !== 1) throw new Error('신규 ID는 revision 1 필요: ' + item.id);
        changes.push({ kind, id: item.id, type: old ? 'added' : 'initial', revision: 1 });
      } else if (canonical(prior) !== canonical(item)) {
        if (item.revision !== prior.revision + 1 || !item.correction_note) throw new Error('정정에는 다음 revision과 사유 필요: ' + item.id);
        changes.push({ kind, id: item.id, type: 'corrected', revision: item.revision, note: item.correction_note });
      }
      before.delete(item.id);
    }
    if (before.size) throw new Error('기존 ID 삭제 금지: ' + [...before.keys()].join(','));
  }
  if (old) {
    for (const field of ['display_notice','review','market_data']) if (canonical(old[field]) !== canonical(next[field])) changes.push({ kind:'metadata', id:field, type:'updated' });
  }
  return changes;
}
export async function importPacket(input, { store = DEFAULT_STORE } = {}) {
  const start = performance.now(), started = new Date().toISOString(), attemptId = randomUUID();
  store = await inside(store); await fs.mkdir(store, { recursive:true });
  const receipt = { attempt_id:attemptId, started_at:started, status:'failed', processing_counts:{ sources:0, events:0, edges:0, flows:0, changes:0 }, operator_review_time_ms:null };
  let lock, result, failure;
  const lockPath = path.join(store, '.import.lock');
  try {
    await inside(lockPath);
    lock = await fs.open(lockPath, 'wx', 0o600);
    await lock.writeFile(JSON.stringify({pid:process.pid, started_at:started}));
    const filename = await inside(input);
    if ((await fs.stat(filename)).size > 2_000_000) throw new Error('입력 2MB 한도 초과');
    const raw = await fs.readFile(filename, 'utf8');
    receipt.input_sha256 = createHash('sha256').update(raw).digest('hex');
    let packet = JSON.parse(raw);
    if (packet.schema_version === 'event_flow.evidence_seed.v1') packet = normalizeSeed(packet);
    packet = canonicalPacket(validatePacket(packet));
    for (const key of ['sources','events','edges','flows']) receipt.processing_counts[key] = packet[key].length;
    const existing = await readAccepted(store), digest = hash(packet);
    receipt.accepted_digest = existing?.current.digest ?? null;
    if (existing?.current.digest === digest) {
      receipt.status = 'unchanged';
      result = { status:'unchanged', envelope:existing };
    } else {
      const changes = diffPackets(existing?.current.packet, packet);
      const accepted_at = new Date().toISOString();
      if (existing && accepted_at < existing.current.accepted_at) throw new Error('시스템 시각 역행');
      const envelope = {
        schema_version:'event_flow.store.v1',
        current:{ packet, digest, accepted_at, changes },
        history:existing ? [...existing.history, existing.current] : []
      };
      await atomicWrite(path.join(store, 'accepted.json'), envelope);
      receipt.status = existing ? 'updated' : 'initial';
      receipt.processing_counts.changes = changes.length; receipt.accepted_digest = digest;
      result = { status:receipt.status, envelope };
    }
  } catch(e) { failure = e; receipt.status = e.code === 'EEXIST' ? 'busy' : 'failed'; receipt.error = String(e.message).slice(0,1200); }
  finally {
    receipt.finished_at = new Date().toISOString(); receipt.elapsed_ms = Math.round((performance.now()-start)*1000)/1000;
    try { await atomicWrite(path.join(store, 'receipts', attemptId + '.json'), receipt); }
    catch(e) { failure = new Error('영수증 기록 실패; accepted.json에서 commit 여부 확인: ' + e.message); }
    finally { if (lock) { await lock.close(); await fs.rm(lockPath, {force:true}); } }
  }
  if (failure) { failure.receipt = receipt; throw failure; }
  return { ...result, receipt };
}

