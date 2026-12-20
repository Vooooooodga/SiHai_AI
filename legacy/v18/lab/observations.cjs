'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const rows=fs.readFileSync(path.resolve(__dirname,'../evidence/V/events.txt'),'utf8').trimEnd().split(/\r?\n/).flatMap((row,i)=>{
 const m=row.match(/\[(22\d+)\.(\d+)\.(\d+)\].* (SHLAB V|SIHAI PROJECT|SHLIVE V) (.+)/);
 if(!m)return [];
 return [{line:i+1,date:[m[1],m[2],m[3]].join('.'),day:+m[1]*360+ +m[2]*30+ +m[3],type:m[4],text:m[5]}];
});
const only=(set,key)=>{ assert.equal(set.length,1,key); return set[0] };
const receipts=[];
for(const x of rows.filter(x=>x.type==='SIHAI PROJECT'&&/(COMPLETED|VERIFIED)$/.test(x.text))){
 const home=x.text==='DISTRICT COMPLETED';
 assert(home||x.text==='MINING VERIFIED');
 const candidate=rows.filter(y=>y.day===x.day-(home?0:1)&&y.text.endsWith(home?'callback district':'callback mining')).map(y=>y.text.split(' ')[0]);
 const tracks=rows.filter(y=>y.day>=x.day&&y.day<=x.day+30&&y.text.endsWith(home?'track domestic':'track orbital')&&candidate.includes(y.text.split(' ')[0]));
 const id=only(tracks,'handler '+x.line).text.split(' ')[0];
 const receipt=only(rows.filter(y=>y.day===x.day-(home?0:1)&&y.text===id+(home?' callback district':' callback mining')),'callback '+x.line);
 const delta=home?104:105;
 const due=x.day+delta;
 const status=due<=rows.at(-1).day?only(rows.filter(y=>y.day===due&&y.type==='SIHAI PROJECT'&&/STABLE|STRAIN|INCONCLUSIVE/.test(y.text)),'review '+x.line):null;
 if(status)assert(['INCONCLUSIVE',(home?'DOMESTIC':'ORBITAL')+' STABLE'].includes(status.text));
 receipts.push({actor:id,route:home?'home':'scout',callback:receipt.date,accepted:x.date,outcome:status?.text||'observation ended',end:status?.date||null,delta:status?delta:null,lines:[receipt.line,x.line,tracks[0].line,status?.line??null]});
}
module.exports=receipts;
if(require.main===module)console.log(JSON.stringify({mode:'Date joins between native callbacks, tagged QA receipts and untagged outcome dates, not spending or causality',receipts},null,2));
