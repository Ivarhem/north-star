// Export the actual renderer's price states, no browser/layout-success claim.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [source,fixture,output]=process.argv.slice(2).map(p=>path.resolve(p));
const views=await import(pathToFileURL(path.join(source,'terminal/assets/views.js')));
const f=JSON.parse(await fs.readFile(path.join(fixture,'fixture.json'),'utf8')).price_recovery;
const css=await fs.readFile(path.join(source,'terminal/assets/tokens.css'),'utf8');
await fs.mkdir(output,{recursive:false});
for(const state of ['current','past','last_good','zero','failed']){
 const html=`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>합성 가격 표시 · ${state}</title><style>${css}</style><body><main>${views.overview(f[state])}</main></body></html>`;
 await fs.writeFile(path.join(output,state+'.html'),html,{flag:'wx'});
}
await fs.writeFile(path.join(output,'detail.html'),`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>${css}</style><body><main>${views.detail(f.detail)}</main></body></html>`,{flag:'wx'});
