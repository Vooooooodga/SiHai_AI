'use strict';
const a=require('node:assert/strict'),p=require('node:path'),vm=require('node:vm');
const html=require('node:child_process').execFileSync(process.execPath,[p.join(__dirname,'view.cjs')],{encoding:'utf8'});
class Node{
 constructor(value){this.value=value;this.children=[];this.style={}}
 append(...items){this.children.push(...items)}
 replaceChildren(...items){this.children=items}
}
const els=Object.fromEntries([...html.split('<script>')[0].matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],new Node(0)]));
const document={getElementById:id=>els[id],createElement:()=>new Node()};
a(!/<script\s+src|<iframe|fetch\(|localStorage|XMLHttpRequest/.test(html));
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document},{timeout:2000});
a.equal(els.scenario.children.length,9);
let n=0;
for(let test=0;test<9;test++)for(let phase=0;phase<3;phase++)for(let level=0;level<7;level++){
 els.scenario.value=test;els.phase.value=phase;els.level.value=level;
 els[['scenario','phase','level'][n%3]].onchange();
 a.equal(els.rows.children.length,5);
 const widths=els.rows.children.map(row=>row.children[1].children.map(line=>{
   const width=parseFloat(line.children[0].children[0].style.width);
   a(width>=0&&width<=100);a.equal(line.children[1].textContent,width.toFixed(1)+'%');return width;
 }));
 for(const j of [0,1])a(Math.abs(widths.reduce((x,w)=>x+w[j],0)-100)<1e-8);
 if(test===0&&phase===1){a.deepEqual(widths[2].map(x=>x.toFixed(1)),['37.9','43.4'])}
 if(test===7||(test===6&&level<3))a(els.result.textContent.includes('没有变化'));
 if(test===8)a.equal(widths[3][1],100);
 n++;
}
console.log(n+' control combinations and both probability sums passed (synthetic DOM)');
