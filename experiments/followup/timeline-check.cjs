'use strict';
// Check all comparisons in a stand-in DOM, without launching a browser.
const a=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path'),vm=require('node:vm');
const text=fs.readFileSync(p.join(__dirname,'timeline.html'),'utf8');
a(!/<script[^>]+src=|\bfetch\(|\bXMLHttpRequest\b|https?:\/\/(?!github\.com)/.test(text));
const src=text.match(/<script>([\s\S]+)<\/script>/)[1];
const nodes=new Map();
const node=()=>({children:[],appendChild(t){this.children.push(t)},setAttribute(k,v){this[k]=v},replaceChildren(){this.children=[]}});
for(const [,id] of text.matchAll(/ id="([^"]+)"/g)){a(!nodes.has(id));nodes.set(id,node())}
const $=id=>{a(nodes.has(id));return nodes.get(id)};
vm.runInNewContext(src,{document:{getElementById:$,createElement:node}},{timeout:1200});
const results=JSON.parse(fs.readFileSync(p.join(__dirname,'live.json'),'utf8')).records;
let count=0;
for(const [mode,x,y] of [['own','X3','X4'],['normal','X1','X2'],['who','X3','X5']]){
  $(mode).onclick();
  a($('left').textContent.endsWith(x));a($('right').textContent.endsWith(y));
  const days=Object.keys(results[x]).map(Number);
  a.equal(days.length,19);a.equal(+$('index').max,18);
  for(const [i,d] of days.entries()){
    $('index').value=String(i);$('index').oninput();
    a.equal($('date').textContent,'第 '+d+' 天');
    a($('phase').textContent&&$('insight').textContent);
    for(const [z,id] of [[x,'t0'],[y,'t1']]){
      const v=results[z][d],t=$(id).children;
      const value=n=>t[n].children[1].textContent;
      a.equal(t.length,11);
      a.equal(value(0),Number(v.ledger.minerals).toFixed(2));
      a.equal(value(1),Number(v.ledger.net).toFixed(2));
      a.equal(value(4),v.observations.includes('sh_missed')?'有':'未见');
      a.equal(value(10),v.observations.includes('sh_late_peer')?'有迟报记录':v.observations.includes('sh_prompt')?'有守时记录':'暂无倾向');
      a.equal(value(8),v.observations.includes('cooperation')?'合作':'扩张');
      a.equal(value(9),v.observations.includes('locked')?'锁定':'可更改');
    }
    count++;
  }
  a.equal($('track').children.length,8);
  $('track').children[5].onclick();
  a.equal($('date').textContent,'第 553 天');
}
console.log('Checked',count,'paired observations and 3 jumps (mock DOM)');
