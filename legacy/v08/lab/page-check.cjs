'use strict';
// Evaluate only the bundled local report scripts with a minimal DOM. No graphical rendering.
const assert=require("node:assert/strict"), fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const page=fs.readFileSync(path.resolve(__dirname,'../annual.html'),'utf8');
const ids=Array.from(page.matchAll(/ id="([^"]+)"/g),m=>m[1]);
assert.equal(new Set(ids).size,ids.length);
const fields=Object.fromEntries(ids.map(k=>[k,{selectedIndex:0,value:'2',addEventListener(e,fn){this[e]=fn}}]));
const context=vm.createContext({document:{getElementById(id){assert(fields[id],id);return fields[id]}}});
for(const [,script] of page.matchAll(/<script>([\s\S]*?)<\/script>/g))vm.runInContext(script,context,{timeout:2000});
let variants=0;
for(let g=0;g<7;g++)for(let e=0;e<7;e++)for(let s=0;s<8;s++)for(let level of ['0','2','4','6']){
 if(g>4&&e!==6)continue;
 fields.gov.selectedIndex=g;fields.eth.selectedIndex=e;fields.env.selectedIndex=s;fields.lvl.value=level;
 fields.gov.onchange();
 assert(!/undefined|NaN/.test(fields.plot.innerHTML+fields.readout.textContent));
 assert.equal(fields.eth.disabled,g>4);variants++;
}
const settings=[[120,360],[60,180],[120,360],[60,180],[45,90]];
for(const [i,[a,b]] of settings.entries()){
 fields.encounter.selectedIndex=i;fields.encounter.change();
 assert.equal(parseInt(fields.attacked.textContent),a);
 assert.equal(parseInt(fields.destroyed.textContent),b);
 assert(fields.scope.textContent.length>10);
}
for(let i=0;i<3;i++){
 fields.brief.selectedIndex=i;fields.brief.change();
 assert.equal(fields.briefRows.innerHTML.match(/<tr>/g).length,4);
 assert(fields.briefNote.textContent.length>12);
}
let memoryCases=0;
for(let i=0;i<3;i++)for(let j=0;j<4;j++)for(let k=0;k<3;k++)for(let l=0;l<3;l++){
 fields.prior.selectedIndex=i;fields.news.selectedIndex=j;fields.depth.selectedIndex=k;fields.elapsed.selectedIndex=l;
 fields.news.change();
 assert(!/undefined|NaN/.test(fields.past.textContent+fields.truth.textContent+fields.others.textContent));
 if(k===0||l===2)assert.equal(fields.balance.textContent,'持中性看法');
 if(i===0&&j===0&&k===2&&!l)assert.equal(fields.balance.textContent,'仍有顾虑');
 const vs=(fields.truth.textContent+fields.others.textContent).match(/[0-9]+\.[0-9]/g).map(Number);
 assert.equal(vs.length,3);assert(Math.abs(vs.reduce((x,y)=>x+y)-100)<0.2);
 memoryCases++;
}
console.log(JSON.stringify({memoryCases,briefs:3,scope:"DOM stub, not screenshot validation",variants,settings},null,2));
