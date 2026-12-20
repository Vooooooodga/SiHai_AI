'use strict';
// Test the generated single-file report with a minimal DOM. No browser or network.
const vm=require('node:vm'),a=require('node:assert/strict'),p=require('node:path');
const html=require('node:child_process').execFileSync(process.execPath,[p.join(__dirname,'requirements.cjs')],{encoding:'utf8'});
class Node{
 constructor(){this.children=[];this.value='';this.textContent=''}
 append(...args){this.children.push(...args)}
 replaceChildren(...args){this.children=args}
 setAttribute(k,v){this[k]=v}
}
const els=Object.fromEntries([...html.split('<script>')[0].matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],new Node()]));
const document={getElementById:k=>els[k],createElement:()=>new Node()};
a(!/<script\s+src|<iframe|fetch\(|localStorage|XMLHttpRequest/.test(html));
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document},{timeout:2000});
let cases=0;
for(const [button,total] of [['rq',65],['op',59]]){
 els[button].onclick();a.equal(els.table.children.length,total+1);
 const all=els.table.children.slice(1).map(row=>row.children);
 if(button==='rq')for(const [, ,data] of all)a(data.children[2].href.startsWith('https://github.com/Vooooooodga/SiHai_AI/blob/study-uncertainty-1/'));
 for(const group of els.group.children)for(const status of els.state.children){
   els.group.value=group.value;els.state.value=status.value;els.state.onchange();
   const expected=all.filter(([name,tag])=>{
     const s=status.value;
     if(group.value&&!name.children[0].textContent.endsWith(' · '+group.value))return false;
     if(s==='集中看缺口')return ['仅离线','未通过','待实测','待开发'].includes(tag.textContent);
     return !s||s===tag.textContent;
   });
   a.equal(els.count.textContent,'显示 '+expected.length+' / '+total+' 条');cases++;
 }
 els.reset.onclick();a.equal(els.table.children.length,total+1);
 els.find.value='无此条目XYZ';els.find.oninput();a.equal(els.table.children[1].id,'empty');
 els.reset.onclick();
}
els.rq.onclick();els.state.value='集中看缺口';els.state.onchange();a.equal(els.count.textContent,'显示 17 / 65 条');
els.find.value='采矿';els.find.oninput();a.equal(els.count.textContent,'显示 1 / 65 条');
console.log(cases+' filter pairs, search, reset and evidence links passed (synthetic DOM)');
