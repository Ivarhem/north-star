import fs from 'node:fs';import assert from 'node:assert/strict';import {fileURLToPath,pathToFileURL} from 'node:url';import path from 'node:path';
const v=path.dirname(fileURLToPath(import.meta.url)),w=path.resolve(v,'../../../..');
const before=await import(pathToFileURL(path.join(v,'baseline/source/terminal/assets/views.js')));
const after=await import(pathToFileURL(path.join(w,'paper-trader/terminal/assets/views.js')));
const oldComponents=await import(pathToFileURL(path.join(v,'baseline/source/terminal/assets/components.js')));
const newComponents=await import(pathToFileURL(path.join(w,'paper-trader/terminal/assets/components.js')));
const f=JSON.parse(fs.readFileSync(path.join(v,'ui-fixture/fixture.json'))),checks=[];
for(const group of Object.values(f.overview.scopes))for(const row of group.records){
 assert.equal(newComponents.card(row),oldComponents.card(row));checks.push('full-card:'+row.scope);
 assert.equal(after.detail(row,'evidence?scope=issues&search=공급&shown=40'),before.detail(row,'evidence?scope=issues&search=공급&shown=40'));checks.push('detail:'+row.scope);
}
for(const [name,data] of Object.entries(f.ui_scenarios)){
 assert.equal(after.browse(data,{scope:'issues',search:'공급',shown:'40'}),before.browse(data,{scope:'issues',search:'공급',shown:'40'}));checks.push('browse:'+name);
}
for(const [name,data] of [['performance',f.performance],['operations',f.operations],['history',f.history_page]]){assert.equal(after[name](data),before[name](data));checks.push(name);}
const result={status:'passed',checks,comparison:'exact HTML strings from same fresh synthetic query fixture',actual_browser:false};
fs.writeFileSync(path.join(v,'preserved-render-results.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify({status:'passed',comparisons:checks.length}));
