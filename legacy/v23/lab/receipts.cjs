'use strict';
// Offline log reconstruction only. Stocks from last daily sample, native queue hook and following day.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
function records(label){
 const file=path.join(__dirname,'..','evidence',label,'events.txt');
 const raw=fs.readFileSync(file,'utf8').split(/\r?\n/);
 const rows=raw.flatMap((s,i)=>{
  const m=s.match(/\[(22\d+)\.(\d+)\.(\d+)\].* (SHLAB|SHLIVE|SIHAI) (.+)$/);if(!m)return [];
  const [date,day]=[m.slice(1,4).join('.'),360*m[1]+30*m[2]+Number(m[3])];
  if(m[4]==='SIHAI')return [{date,day,line:i+1,id:null,action:m[5]}];
  const r=m[5].match(/^(\S+) (\d+) (.+)$/);if(!r||r[1]!==label)return [];
  return [{date,day,line:i+1,id:+r[2],action:r[3]}]
 });
 const queue=[],settlements=[];
 for(const x of rows){
  const m=x.action.match(/^(district|building)_(queued|unqueued|complete) ([0-9.-]+) ([0-9.-]+)$/);
  if(!m)continue;
  const peers=rows.filter(r=>r.day===x.day&&r.id===x.id);
  const window=rows.filter(r=>r.day===x.day+1&&r.id===x.id);
  const types=peers.filter(r=>r.action.startsWith('type '));
  const single=peers.filter(r=>/^(district|building)_/.test(r.action)).length===1;
  const has=(set,a)=>set.some(r=>r.action===a);
  const tick=window.find(r=>r.action.startsWith('tick '));
  const receipt={id:x.id,site:has(peers,'same_site'),line:x.line,date:x.date,day:x.day,
   kind:m[1],type:types.length===1&&single?types[0].action.slice(5):null,
   pre:+m[3],at:+m[4],delta:+(+m[4]-m[3]).toFixed(5),single,
   nextDayConfirmed:!!(tick&&tick.action.split(' ')[1]===m[3]&&tick.action.split(' ')[2]===m[4]),
   eligible:has(peers,'eligible'),booked:has(window,'booked'),reviewing:has(window,'tracking')};
  (m[2]==='queued'?queue:settlements).push({...receipt,step:m[2]});
 }
 // A unique compatible owner-time interval plus the QA site tag is necessary.
 // Reject overlaps, duplicate same-day keys and mixed event types. No inference from amount alone.
 for(const end of settlements){
  const possible=queue.filter(q=>q.id===end.id&&q.kind===end.kind&&q.day<end.day&&!q.end&&!q.uncertain&&end.day-q.day<750);
  if(possible.length!==1||!end.site||!end.single||!possible[0].single){
   for(const q of possible)q.uncertain=true;
   continue;
  }
  const q=possible[0];
  if(q.type!==end.type||q.type==='unknown'||queue.some(z=>z.id===q.id&&z.day>q.day&&z.day<=end.day)){
   q.uncertain=true;continue;
  }
  q.end=end;
  q.elapsed=end.day-q.day;
  q.typeConfirmed=!!q.type&&q.type!=='unknown';
  const follow=rows.filter(r=>r.day>=end.day+108&&r.day<=end.day+109&&r.id===q.id);
  assert(follow.filter(t=>t.action==='later').length<=1);
  const later=follow.find(r=>r.action==='later');
  if(later){ q.followDay=later.day-end.day; q.followLine=later.line; }
  q.memory=hasAction(follow,'positive')?'positive':hasAction(follow,'negative')?'negative':hasAction(follow,'later')?'neither':null;
 }
 function hasAction(r,a){return r.some(s=>s.action===a)}
 return {label,queued:queue.length,complete:settlements.filter(x=>x.step==='complete').length,
  cancelled:settlements.filter(x=>x.step==='unqueued').length,stockDrops:queue.filter(x=>x.delta<0).length,
  nextDayMatches:queue.filter(x=>x.nextDayConfirmed).length,sites:queue.filter(x=>x.end).length,queue,settlements};
}
module.exports=records;
if(require.main===module)console.log(JSON.stringify({scope:'Daily stocks and queue snapshots. Multiple changes may coincide. Country/site, kind and day joins, not a payment audit or evidence of incremental spending.',runs:['B1','B2'].map(records)},null,2));
