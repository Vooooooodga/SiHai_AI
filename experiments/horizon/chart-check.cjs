'use strict';
// Exercise the self-contained report without loading a browser or making requests.
const a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'chart.html'),'utf8');
const nodes=new Map();
function node(){
 return {children:[],setAttribute(k,v){this[k]=v},appendChild(b){this.children.push(b)},
  replaceChildren(){this.children=[]},getBoundingClientRect(){return {left:3,width:620}}}
}
for(const [,id] of html.matchAll(/ id="([^"]+)"/g)){
 a(!nodes.has(id));nodes.set(id,node())
}
function g(k){a(nodes.has(k),k);return nodes.get(k)}
a(!/<script[^>]+src=|\bfetch\(|\bXMLHttpRequest\b|https?:\/\/(?!github\.com)/.test(html));
const src=html.match(/<script>([\s\S]+)<\/script>/)[1];
const inputs=JSON.parse(src.match(/const runs=(.+);/)[1]);
vm.runInNewContext(src,{document:{getElementById:g,createElement:node}},{timeout:2000});
a.match(g('summary').textContent,/419.+1 项和 0 项/);
let cases=0;
for(let i=0;i<2;i++){
 const sample=inputs[i],rows=sample.observations;
 g(i?'shock':'normal').onclick();
 a.equal(g('colA').textContent,sample.ids[0]);a.equal(g('colB').textContent,sample.ids[1]);
 a.equal(rows.length,i?67:111);a.equal(g('position').max,rows.length-1);
 for (const key of ['unity','goods','trade']){
  g(key).onclick();a.equal(g(key)['aria-pressed'],'true');
  rows.forEach(([day,A,B],n)=>{
   g('position').value=String(n);g('position').oninput();
   a.equal(g('day').textContent,'第 '+day+' 天');
   a(!/NaN|undefined|Infinity/.test(g('values').innerHTML+g('chart').innerHTML));
   a.equal(g('chart').innerHTML.match(/<polyline/g).length,2);
   const values=Array.from(g('values').innerHTML.matchAll(/<td>(-?[0-9.]+)<\/td>/g),m=>m[1]);
   a.deepEqual(values,A.flatMap((v,j)=>[v.toFixed(2),B[j].toFixed(2)]));
   const label=sample.picks.map(ds=>ds.filter(d=>d<=day).length);
   a(g('summary').textContent.endsWith(label[0]+' 项和 '+label[1]+' 项。'));cases++;
  });
  g('chart').onclick({clientX:0});a.equal(g('position').value,0);
  g('chart').onclick({clientX:621});a.equal(g('position').value,rows.length-1);
 }
 const items=g('milestones').children;
 a.equal(items.length,5);
 items.forEach((b,j)=>{b.onclick();a.equal(rows[g('position').value][0],(i?[99,164,179,299,599]:[99,254,419,509,869])[j])})
}
g('normal').onclick();g('milestones').children[1].onclick();a.match(g('summary').textContent,/多 50.19/);
g('goods').onclick();a.match(g('summary').textContent,/少 100.38/);
g('shock').onclick();a.match(g('values').innerHTML,/38.15.+78.23/);
console.log(cases+' selections across two paired tests, three metrics, and all sampled dates (mock DOM)');
