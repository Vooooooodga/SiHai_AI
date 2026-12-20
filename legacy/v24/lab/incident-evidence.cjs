'use strict';
// Evidence reader. Does not load game scripts or create new logs.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const read=n=>fs.readFileSync(path.join(__dirname,'../evidence',n,'events.txt'),'utf8').trim().split('\n');
const actors=[11,12,21,22,31,32];
const clock=d=>d.split('.').reduce((n,x,i)=>n+Number(x)*[360,30,1][i],0);
function report(){
 const e1=read('E1'),e2=read('E2');
 const data=actors.map(id=>{
   const rows=e1.map((s,i)=>{
     const m=s.match(/\[(22[0-9.]+)\].* SHLAB E1 (\d+) (.*)$/);
     if(m&&+m[2]===id)return {label:m[3],date:m[1],line:i+1};
   }).filter(Boolean);
   const first=x=>rows.find(r=>r.label===x);
   const n=x=>rows.filter(r=>r.label===x).length;
   const rounds=rows.filter(r=>r.label.startsWith('round '));
   a.deepEqual(rounds.map(r=>r.label),Array.from({length:42},(_,i)=>'round '+(i+1)));
   a.equal(n('end'),42);a.equal(n('active'),42);
   for(const [i,r] of rounds.entries())a.equal(clock(r.date)-clock(rounds[0].date),20*i);
   const open=!!first('open'),armed=!!first('controlled intent');
   a.equal(open,!first('withheld'));a.equal(armed,!first('skipped'));a.equal(armed,!!first('PRE staff'));
   a.equal(n('PRE budget'),1);a.equal(n('PRE pressure'),1);
   for(const x of ['PRE fresh','PRE gather','PRE envoy','gather','operation','fresh'])a.equal(n(x),0);
   a.equal(rows.filter(r=>r.label.startsWith('engine ')&&r.label!=='engine network').length,0);
   a.equal(n('engine network'),Number(armed));
   a.equal(!!n('qualifying policy'),open&&armed);
   a.equal(!!n('qualifying network'),open&&armed);
   return {id,open,armed,rounds:rounds.length,network:first('engine network'),tasked:first('tasked'),ready:first('ready'),eligible:first('eligible'),strategy:n('evaluated strategy'),networkChecks:n('evaluated network'),policyChecks:n('evaluated policy'),qualified:n('qualifying policy'),gather:n('gather'),intel:n('fresh')};
 });
 const days=[4,34,45,65,190,210,405,750,770,1095,1120],snaps={};
 for(const id of actors){
   let start,box;
   const rec=snaps[id]=[];
   for(const [i,s] of e2.entries()){
     const m=s.match(/\[(22[0-9.]+)\].* SHLAB E2 (\d+) (.*)$/);
     if(!m||+m[2]!==id)continue;
     const [,date,,label]=m;
     if(label==='synthetic inquiry')start=clock(date);
     if(label==='snapshot'){a(!box);box={line:i+1,date,day:clock(date)-start,flags:[]}}
     else if(label==='end'){a(box);a.equal(date,box.date);rec.push(box);box=null}
     else if(box){a(!box.flags.includes(label));box.flags.push(label)}
   }
   a.deepEqual(rec.map(r=>r.day),days);
 }
 const flag=(id,d,k)=>snaps[id].find(v=>v.day===d).flags.includes(k);
 for(const d of days){
   a.equal(flag(11,d,'exposed'),d<41);
   a.equal(flag(11,d,'pause'),d>30&&d<1110);
   a.equal(flag(11,d,'blocked'),d<1110);
   a.equal(flag(12,d,'disputed'),d<41);
   a.equal(flag(21,d,'caught'),d<41);
   for(const id of actors){
     if(id!==11)a(!flag(id,d,'pause')&&!flag(id,d,'blocked'));
     a.equal(flag(id,d,'repeat'),id===31&&d>=205&&d<745);
     a.equal(flag(id,d,'first'),id===31&&d<205);
     a.equal(flag(id,d,'crisis'),id===22&&d<361);
     a.equal(flag(id,d,'raid'),id===31&&(d<181||d>=205&&d<385));
     a.equal(flag(id,d,'unknown'),id===32&&(d<91||d>=205&&d<295));
   }
 }
 a(flag(11,4,'watching'));a(!flag(11,34,'watching'));
 a(!flag(31,4,'watching')&&!flag(22,4,'watching')&&flag(32,4,'watching'));
 a(!flag(12,4,'sensitive')&&flag(21,4,'sensitive'));
 a(!e2.some(s=>s.includes('source mismatch')));
 for(const [x,n] of Object.entries({'EXPOSED bilateral pause':1,'RAID recorded':1,'RAID pattern':1,'RAID LOSS':2,'CRISIS LOSS':1})){
   a.equal(e2.filter(s=>s.endsWith('SIHAI '+x)).length,n,x);
 }
 return {scope:'E1 instrumented v12, E2 induced notices. Line numbers refer to the filtered evidence extracts.',data,days,snaps};
}
module.exports=report;
if(require.main===module)console.log(JSON.stringify(report(),null,2));
