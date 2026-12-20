'use strict';
// Exercise every mode against the numeric report using minimal DOM bindings.
const a=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const data=require('./choices.json');
const page=fs.readFileSync(path.join(__dirname,'view.html'),'utf8');
const js=page.split('<script>')[1].split('</script>')[0];
function element(){return {children:[],value:'0',setAttribute(k,v){this[k]=v},appendChild(child){this.children.push(child)}}}
const el={};for(const [,id] of page.matchAll(/ id="(\w+)"/g))el[id]=element();
vm.runInNewContext(js,{document:{getElementById:k=>el[k],createElement:element}},{timeout:1000});
let checks=0;
for(const s of data.scenarios){
 el.era.value=String(data.eras.indexOf(s.year));el.era.onchange();
 el.env.value=String(s.env);el.env.onchange();
 Object.values(s.rows).forEach((r,k)=>{
  el.choices.children[k].onclick();
  for(const rate of [0,60,90]){
   el.carry.value=String(rate);el.carry.oninput();
   a.equal(el.bits.textContent,r.between.toFixed(3)+' 比特');
   a.equal(el.changes.textContent,(r.switches*(1-rate/100)*100).toFixed(1)+'%');
   a.equal(el.choices.children.filter(b=>b['aria-pressed']==='true').length,1);
   a.equal(el.plot.innerHTML.match(/role="img"/g).length,9);
   a.doesNotMatch(el.plot.innerHTML,/NaN|undefined/);checks++;
  }
 });
}
console.log(checks+' chart states passed (synthetic DOM)');
