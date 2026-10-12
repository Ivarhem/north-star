import { promises as fs } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { ROOT, DEFAULT_STORE, inside, readAccepted, atomicWrite } from '../src/store.mjs';
import { safeJson } from '../src/schema.mjs';
export async function build({store=DEFAULT_STORE,out=path.join(ROOT,'app/dist/index.html')}={}) {
  const envelope=await readAccepted(store); if(!envelope) throw new Error('수용된 자료 없음. 먼저 npm run import 실행');
  let attempt=null;
  const receiptDir=await inside(path.join(store,'receipts'));
  try {
    for(const name of (await fs.readdir(receiptDir)).filter(n=>/^[a-f0-9-]+\.json$/.test(n))) {
      const r=JSON.parse(await fs.readFile(await inside(path.join(receiptDir,name)),'utf8'));
      if(!attempt || r.finished_at>attempt.finished_at) attempt=r;
    }
  } catch(e) {if(e.code!=='ENOENT') throw e;}
  // Operational error strings/paths are deliberately not exported to the reader surface.
  if(attempt) attempt={status:attempt.status,finished_at:attempt.finished_at};
  const read=name=>fs.readFile(path.join(ROOT,'app/src',name),'utf8');
  const [template,css,...modules]=await Promise.all(['index.html','style.css','schema.mjs','view-model.mjs','ui.mjs'].map(read));
  const js=modules.map(s=>s.replace(/^import .+;\n/gm,'').replace(/^export /gm,'')).join('\n');
  if(/<\/script/i.test(js)||/<\/style/i.test(css)) throw new Error('자산에 닫기 태그 포함');
  const html=template.replace('/*__CSS__*/',()=>css).replace('/*__DATA__*/',()=>safeJson({envelope,attempt})).replace('/*__JS__*/',()=>'{\n'+js+'\n}');
  await atomicWrite(out,html);
  return {output:path.relative(ROOT,out),bytes:Buffer.byteLength(html),data_digest:envelope.current.digest};
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  try {
    const args=process.argv.slice(2);
    if(args.length && !(args.length===2&&args[0]==='--store')) throw new Error('사용법: npm run build -- [--store app/data]');
    console.log(JSON.stringify(await build({store:args[1]||DEFAULT_STORE}),null,2));
  } catch(e) {console.error(e.message);process.exitCode=1;}
}

