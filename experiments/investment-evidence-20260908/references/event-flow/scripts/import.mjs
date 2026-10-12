import { importPacket, DEFAULT_STORE } from '../src/store.mjs';
const args = process.argv.slice(2);
if (!args[0] || (args.length !== 1 && !(args.length === 3 && args[1] === '--store'))) {
  console.error('사용법: npm run import -- <검토된 패킷.json> [--store app/data]'); process.exitCode = 1;
} else {
  try { const r = await importPacket(args[0], {store:args[2] || DEFAULT_STORE}); console.log(JSON.stringify(r.receipt, null, 2)); }
  catch(e) { console.error(JSON.stringify(e.receipt || {status:'failed',error:e.message}, null, 2)); process.exitCode=1; }
}

