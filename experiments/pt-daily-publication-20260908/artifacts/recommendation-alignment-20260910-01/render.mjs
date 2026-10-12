import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const [root,folder,out]=process.argv.slice(2).map(p=>path.resolve(p));
const v=await import(pathToFileURL(path.join(root,'terminal/assets/views.js')));
const f=JSON.parse(await fs.readFile(path.join(folder,'fixture.json'),'utf8')).research_scenarios;
const css=await fs.readFile(path.join(root,'terminal/assets/tokens.css'),'utf8');await fs.mkdir(out,{recursive:false});
for(const name of ['current','past','unavailable','zero','failed','detail']){
 const body=name==='detail'?v.detail(f.detail):v.overview(f[name]);
 await fs.writeFile(path.join(out,name+'.html'),`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>합성 연구 시나리오 ${name}</title><style>${css}</style><body><main>${body}</main></body></html>`,{flag:'wx'});
}
