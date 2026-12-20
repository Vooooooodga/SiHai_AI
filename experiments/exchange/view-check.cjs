'use strict';
// No browser setup or network. Validate the generated timeline against the redacted markers.
const a=require('node:assert/strict'),vm=require('node:vm'),path=require('node:path');
const live=require('./live.json'),events=live.arms.mod.events;
const html=require('node:child_process').execFileSync(process.execPath,[path.join(__dirname,'view.cjs')],{encoding:'utf8'});
a(!/fetch\(|<iframe|<script\s+src|XMLHttpRequest|localStorage|\/Users\/|localhost|undefined|NaN/.test(html));
const fields=Array.from(html.split('<tbody id="rows">')[1].split('</tbody>')[0].matchAll(/<tr><td>([\d.]+)<\/td><td>([^<]+)<\/td><\/tr>/g),m=>[m[1],m[2]]);
a.deepEqual(fields,events);
const rows=fields.map(parts=>({textContent:parts.join('')}));let on;
const controls={rows:{rows},filter:{value:'',addEventListener(key,f){a.equal(key,'input');on=f}},count:{}};
const document={getElementById:k=>controls[k]};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document},{timeout:1500});
a.equal(controls.count.textContent,rows.length+' / '+rows.length);
const queries=new Set(['   Plan  ','not a hit','ACCORD','review','project','',...events.flat()]);
for(const value of queries){
 controls.filter.value=value;on();const query=value.trim().toLowerCase();
 const expected=events.map(x=>x.join('')).filter(s=>s.toLowerCase().includes(query));
 a.deepEqual(rows.filter(x=>!x.hidden).map(x=>x.textContent),expected);
 a.equal(controls.count.textContent,expected.length+' / '+rows.length)
}
console.log(rows.length+' engine markers, '+queries.size+' timeline searches checked (synthetic DOM)');
