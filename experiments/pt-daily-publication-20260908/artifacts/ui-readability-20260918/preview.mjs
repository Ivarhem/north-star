// Local synthetic QA only. No upstream access, credentials, writes or trading.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.dirname(fileURLToPath(import.meta.url)),source=path.resolve(root,'../../paper-trader/terminal/assets');
const fixture=JSON.parse(fs.readFileSync(path.join(root,'kis/fixture.json')));
const packet=structuredClone(fixture.current);
const rows=packet.scopes.recommendations.records;
const third=structuredClone(rows[0]);third.record_id='synthetic-long-name';third.symbol='LONG';third.price_reference.name='합성 장기성장 반도체와 첨단소재 연구기업';third.price_reference.levels_state='unavailable';third.price_reference.levels_reason='research_price_basis_unverified';third.current_validity='expired';rows.push(third);
const detailRecords=[...fixture.details,...rows];
const shell=fs.readFileSync(path.join(source,'index.html'),'utf8');
http.createServer((req,res)=>{
 const u=new URL(req.url,'http://127.0.0.1');let body,type='text/html; charset=utf-8';
 if(u.pathname==='/')body=`<!doctype html><html lang="ko"><meta charset="utf-8"><title>합성 UI 검증</title><style>body{background:#101317;color:#edf1f5;font:16px system-ui;margin:16px}a{color:#83d8c3;margin-right:20px}iframe{display:block;width:${u.searchParams.get('size')==='390'?'390px':'100%'};max-width:100%;height:1000px;border:1px solid #46515e;margin-top:12px}</style><h1>합성 UI 검증 · 운영 자료 아님</h1><a href="/?size=390">390px</a><a href="/">데스크톱</a><a href="/?size=390&version=before">이전 390px</a><a href="/after/#evidence?scope=recommendations">실제 앱 화면</a><iframe title="paper-trader 합성 검증" src="/${u.searchParams.get('version')==='before'?'before':'after'}/#evidence?scope=recommendations"></iframe></html>`;
 else if(/^\/(before|after)\/$/.test(u.pathname))body=shell;
 else if(/^\/(before|after)\/assets\/[\w.-]+$/.test(u.pathname)){const [,version,,file]=u.pathname.split('/');const p=path.join(version==='before'?path.join(root,'before/assets'):source,file);if(!fs.existsSync(p)){res.writeHead(404).end();return;}body=fs.readFileSync(p);type=file.endsWith('.css')?'text/css':file.endsWith('.js')?'text/javascript':'text/html';}
 else if(/^\/(before|after)\/api\/overview$/.test(u.pathname)){body=JSON.stringify(packet);type='application/json';}
 else if(/^\/(before|after)\/api\/evidence\//.test(u.pathname)){const id=decodeURIComponent(u.pathname.split('/').at(-1));const record=detailRecords.find(r=>r.record_id===id);if(!record){res.writeHead(404).end();return;}body=JSON.stringify(record);type='application/json';}
 else {res.writeHead(404).end();return;}
 res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store'});res.end(body);
}).listen(8766,'127.0.0.1',()=>console.log('Synthetic UI preview http://127.0.0.1:8766'));
