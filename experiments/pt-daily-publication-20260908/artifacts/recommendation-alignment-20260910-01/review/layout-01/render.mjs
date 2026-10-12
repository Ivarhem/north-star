import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const [root,folder,out]=process.argv.slice(2).map(p=>path.resolve(p));
const {overview}=await import(pathToFileURL(path.join(root,'terminal/assets/views.js')));
const fixture=JSON.parse(await fs.readFile(path.join(folder,'fixture.json'),'utf8'));
const css=await fs.readFile(path.join(root,'terminal/assets/tokens.css'),'utf8');
await fs.mkdir(out,{recursive:false});
for(const [n,data] of Object.entries(fixture.preview_layout_scenarios)){
 await fs.writeFile(path.join(out,`layout-${n}.html`),`<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>합성 미리보기 ${n}건</title><style>${css}</style><body><main id="screen">${overview(data)}</main></body></html>`,{flag:'wx'});
}
