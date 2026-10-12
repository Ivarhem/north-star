import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const [root,folder,out]=process.argv.slice(2).map(p=>path.resolve(p));
const views=await import(pathToFileURL(path.join(root,'terminal/assets/views.js')));
const f=JSON.parse(await fs.readFile(path.join(folder,'fixture.json'),'utf8'));
const css=await fs.readFile(path.join(root,'terminal/assets/tokens.css'),'utf8');
const shell=await fs.readFile(path.join(root,'terminal/assets/index.html'),'utf8');
await fs.mkdir(out,{recursive:false});
const pages={...Object.fromEntries(Object.entries(f.visibility_scenarios).map(([k,v])=>[k,views.overview(v)])),list:views.browse(f.visibility_scenarios.valid1,{scope:'recommendations'}),detail:views.detail(f.research_scenarios.detail),performance:views.performance(f.performance),operations:views.operations(f.operations)};
for(const [name,html] of Object.entries(pages))await fs.writeFile(path.join(out,name+'.html'),shell.replace('<link rel="stylesheet" href="assets/tokens.css">','<style>'+css+'</style>').replace('<p>자료를 불러오는 중이야.</p>',html).replace('<script type="module" src="assets/app.js"></script>',''),{flag:'wx'});
