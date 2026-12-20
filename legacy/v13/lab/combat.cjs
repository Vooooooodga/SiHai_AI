'use strict';
// Read actor-tagged receipts only. No attribution of global SIHAI logs to a specific observer.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
function record(n){
 const s=fs.readFileSync(path.join(__dirname,'../evidence',n,'events.txt'),'utf8').split(/\r?\n/);
 const actors={},global=[];
 for(const [index,line] of s.entries()){
  const hit=line.match(/\[(22\d+\.\d+\.\d+)\].* (SIHAI|SHLAB) (.+)$/);
  if(!hit)continue;
  const [,date,kind,detail]=hit,ref={date,line:index+1};
  if(kind==='SIHAI'){global.push({...ref,detail});continue}
  const m=detail.match(/^(C\d+) (\d+) (.+)$/);
  if(!m||m[1]!==n)continue;
  const [,trial,id,label]=m;
  const person=actors[id]??={id:+id,type:'',checks:[],signals:[]};
  if(label.startsWith('assigned '))person.type=label.slice(9);
  if(/^(loss)?day /.test(label)){
    person.checks.push({...ref,since:label.startsWith('loss')?'loss':'deployment',day:+label.split(' ')[1],values:[]});continue;
  }
  if(/^(assigned |native |home lost|military lost|inside loss|visible at detection|deployed|linked|hostile$|fixture )/.test(label)){
    person.signals.push({...ref,label});continue;
  }
  const last=person.checks.at(-1);
  assert(last&&last.date===date,label+' '+date);
  last.values.push(label);
 }
 const day=s=>s.split('.').map(Number).reduce((u,x,j)=>u+x*[360,30,1][j],0);
 for(const a of Object.values(actors)){
  for(const x of a.checks){
   const origin=a.signals.find(r=>r.label===(x.since==='loss'?'military lost':'deployed'));
   if(origin)x.elapsed=day(x.date)-day(origin.date);
  }
 }
 return {trial:n,actors:Object.values(actors),global};
}
module.exports=record;
if(require.main===module)console.log(JSON.stringify(['C1','C2','C3','C4','C5','C6'].map(record),null,2));
