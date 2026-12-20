'use strict';
// Country-specific readbacks rather than counts of generic log messages (same-day
// duplicates can be suppressed). No running game or original user files needed.
const a=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path');
const read=(n,f='events.txt')=>fs.readFileSync(p.resolve(__dirname,'../evidence',n,f),'utf8');
const input=n=>read(n,'snapshot/mod/sihai_qa/events/assign.txt');
function parse(n){
 const r={global:[],actors:{}};
 for(const raw of read(n).split('\n')){
   const match=/\[(22\d\d)\.(\d+)\.(\d+)\] Log effect.*? (SHLAB N |SIHAI PORT |SHLIVE )(.+)$/.exec(raw);
   if(!match)continue;
   const [,y,m,d,key,row]=match,t=(y-2200)*360+(m-1)*30+(d-1);
   if(key!=='SHLAB N '||!/^\d+ /.test(row)){r.global.push([t,key+row]);continue}
   const id=row.split(' ')[0],event=row.slice(id.length+1),s=r.actors[id]??={events:[],frames:{}};
   if(event==='begin'){a(!s.reading&&!s.frames[t]);s.frames[t]=[];s.reading=true;}
   else if(event==='end'){a(s.reading&&s.frames[t]);delete s.reading;}
   else if(s.reading){a(s.frames[t]);s.frames[t].push(event)}
   else s.events.push([t,event]);
 }
 for(const s of Object.values(r.actors))a(!s.reading,n);
 return r;
}
const ids=['1','2','3'],tags=['base disabled','actual raider','seen','known','same','hostile','owner control'];
const hits=(s,e)=>s.events.filter(x=>x[1]===e).map(x=>x[0]);
const frameHas=(s,d,...keys)=>keys.every(x=>s.frames[d].includes(x));
const includes=(s,d,...keys)=>{a(s.frames[d],String(d));for(const k of keys)a(s.frames[d].includes(k),d+' lacks '+k)};
const excludes=(s,d,...keys)=>{a(s.frames[d],String(d));for(const k of keys)a(!s.frames[d].includes(k),d+' unexpectedly has '+k)};
function standard(s,d){
 includes(s,d,'standard','free','legal','port');
 excludes(s,d,'capital field','duty','reinforced');
}
function plating(s,d){
 includes(s,d,'capital field','reinforced','duty','port');excludes(s,d,'standard','free');
}
const bands=[5,10,22,40,54,60,76,84,89,104,139,184];
function records(n){
 const out=parse(n);
 a.deepEqual(Object.keys(out.actors),ids);
 for(const k of ['Apocalypse','Nemesis','level4','clans'])a(out.global.some(([d,x])=>d===4&&x==='SHLAB N '+k));
 a(!/\bset_policy\s*=/.test(input(n)));
 a(!read(n).includes('unconfirmed'));
 for(const id of ids){
  const s=out.actors[id];
  a.deepEqual(s.events.filter(x=>x[1].startsWith('host ')),parse('N2').actors[id].events.filter(x=>x[1].startsWith('host ')));
  for(const k of tags)a.deepEqual(hits(s,k),hits(s,'base disabled'),n+' '+id+' '+k);
 }
 return out;
}
function history(){
 const r=records('N5');
 for(const [i,id] of ids.entries()){
   const s=r.actors[id],start=i===2?82:81;
   a.deepEqual(hits(s,'base disabled'),[start-64]);
   a.deepEqual(hits(s,'native plating'),[start]);
   a.deepEqual(hits(s,'test force removed'),[160]);
   includes(s,54,'window','sample','lesson','known loss','margin','still hostile','tariffs 0 cannon 0');
   for(const d of [84,139,184,213,728,1624,2164,2524,2554,3604,3654]){
     plating(s,d);
     includes(s,d,'tariffs 0.3 cannon 0.3');
     if(d>=184)excludes(s,d,'still hostile','danger');
     if(d<=2524)includes(s,d,'lesson');
     else excludes(s,d,'lesson');
   }
   a.deepEqual(hits(s,'native change'),[start,i===0?3687:3682]);
   plating(s,3674);
   if(i===0)includes(s,3684,'duty','free','reinforced','can retire','capital field');
   else includes(s,3684,'standard','tariffs 0 cannon 0');
   for(const day of Object.keys(s.frames).map(Number).filter(x=>x>=3694)){
     includes(s,day,'standard','tariffs 0 cannon 0');
     excludes(s,day,'capital field','duty','reinforced','calm','retry','free');
   }
   a.equal(Object.keys(s.frames).length,59);
   a(s.frames[4214]);
 }
 a.deepEqual(r.global.filter(([d,x])=>d>180&&x.startsWith("SIHAI PORT ")),[[3682,"SIHAI PORT external"],[3687,"SIHAI PORT external"]]);
 return r;
}
function twin(r){
 const other=records('N6');
 const a1='limit = { has_country_flag = qa_one }',a2=a1.replace('qa_one','qa_two');
 a.equal(input('N5').replace(a1,a2),input('N6'));
 const subject='private record for raid on 3';
 const ignore=s=>s.events.filter(x=>x[0]<=213&&x[1]!==subject);
 for(const id of ids){
   const x=r.actors[id],y=other.actors[id];
   a.deepEqual(hits(x,subject),id==='1'?[7]:[]);
   a.deepEqual(hits(y,subject),id==='2'?[7]:[]);
   a.deepEqual(ignore(y),ignore(x));
   for(const d of [...bands,213])a.deepEqual(y.frames[d],x.frames[d],'N5 vs N6 '+id+' d'+d);
 }
 return other;
}

function waves(){
 const out={N7:records('N7'),N8:records('N8')};
 a.equal(input('N7').replace('# Keep the previous loss in memory.','remove_country_flag = sh_line_lesson'),input('N8'));
 for(const id of ids){
  const x=out.N7.actors[id],y=out.N8.actors[id];
  for(const s of [x,y]){
    a.deepEqual(hits(s,'raid placed'),[7,244]);a.deepEqual(hits(s,'test force removed'),[68]);
    a.deepEqual(hits(s,'before second wave'),[234]);a.deepEqual(hits(s,'reduced'),[269]);
    includes(s,54,'sample','known loss','lesson','lock');
    excludes(s,84,'reinforced','sample','window','danger');
    includes(s,230,'lesson','operational');excludes(s,230,'lock');
    a.equal(hits(s,'base disabled').length,2);
    includes(s,279,'small','still hostile','lesson','window');
    excludes(s,279,'danger');
  }
  a.deepEqual(hits(x,'base disabled'),[id==='3'?18:17,255]);
  for(const k of ['native change','native plating']){
   a.deepEqual(hits(x,k),[319]);a.deepEqual(hits(y,k),[]);
  }
  for(const t of [294,306,310,317]){
   includes(x,t,'small','sample','margin','available','recurrence');
   includes(y,t,'small','margin','available');excludes(y,t,'recurrence','sample');
  }
  for(const t of [322,328,336,344,360,367]){
   plating(x,t);standard(y,t);includes(x,t,'tariffs 0.3 cannon 0.3');includes(y,t,'tariffs 0 cannon 0');
  }
  a.deepEqual(hits(x,'base disabled'),hits(y,'base disabled'));
  includes(x,235,'lesson');excludes(y,235,'lesson');
  includes(x,279,'recurrence');excludes(y,279,'recurrence');
  for(const day of Object.keys(y.frames).map(Number).filter(d=>d<234))a.deepEqual(x.frames[day],y.frames[day]);
  for(const day of [235,242,248,254,260,269,274,279]){
     const sans=(s)=>s.frames[day].filter(t=>t!=='lesson'&&t!=='recurrence');
     a.deepEqual(sans(x),sans(y),id+' day '+day);
  }
 }
 return out;
}

function current(){
 const names=['N1','N2','N3','N4'],trials=Object.fromEntries(names.map(n=>[n,parse(n)]));
 for(const n of names){
   const r=trials[n];
   a.deepEqual(Object.keys(r.actors),ids);
   for(const key of ['Apocalypse','Nemesis','level4','clans'])a(r.global.some(([t,x])=>t===4&&x==='SHLAB N '+key));
   for(const [i,id] of ids.entries()){
     const s=r.actors[id];
     a.deepEqual(hits(s,'raid placed'),[7]);
     const lost=n==='N1'?[19,18,18][i]:[17,17,18][i];
     for(const k of tags)a.deepEqual(hits(s,k),[lost],n+' '+id+' '+k);
     if(n!=='N1'){
       a.deepEqual(Object.keys(s.frames).map(Number),bands,n+id);
       standard(s,5);standard(s,22);standard(s,54);standard(s,76);
       includes(s,22,'known loss');
       includes(s,54,'known loss','available','margin','danger');
       if(n==='N3')excludes(s,54,'lesson','window','sample');
       else includes(s,54,'lesson','window','sample');
       const proceeds=n==='N2'||(n==='N4'&&id==='3');
       for(const k of ['native change','native plating'])a.deepEqual(hits(s,k),proceeds?[lost+64]:[]);
       for(const d of [84,89,104,139,184]){
         (proceeds?plating:standard)(s,d);
         excludes(s,d,'window','sample');
       }
     }
   }
 }
 a(input('N1').includes('manual policy'));
 a.deepEqual(hits(trials.N1.actors[1],'native plating'),[7]);
 includes(trials.N1.actors[1],10,'reinforced','capital field');
 a.equal(input('N2'),input('N3'));
 for(const n of ['N2','N3','N4'])a(!/\bset_policy\s*=/.test(input(n)));
 a(!read('N3').includes('SIHAI PORT'));
 const excludeKnowledge=xs=>xs.filter(x=>!['lesson','window','sample'].includes(x));
 for(const id of ids){
   const s=trials.N2.actors[id],c=trials.N3.actors[id];
   for(const d of bands.filter(x=>x<80))a.deepEqual(excludeKnowledge(s.frames[d]),c.frames[d],id+' day '+d);
   const mix=trials.N4.actors[id];
   includes(mix,54,'still hostile','tariffs 0 cannon 0');
   includes(mix,76,'danger','sample','available');
   includes(mix,84,id==='3'?'tariffs 0.3 cannon 0.3':'tariffs 0 cannon 0');
 }
 const mix=trials.N4.actors;
 a.deepEqual(hits(mix[1],'ceasefire'),[69]);a.deepEqual(hits(mix[2],'low reserves'),[69]);
 includes(mix[1],76,'margin');excludes(mix[1],76,'still hostile');
 includes(mix[2],76,'severe','still hostile');excludes(mix[2],76,'margin');
 includes(mix[3],76,'margin','still hostile');
 trials.N5=history();trials.N6=twin(trials.N5);
 Object.assign(trials,waves());
 return {bands,trials};
}
module.exports={current,parse};
if(require.main===module)console.log(JSON.stringify(current(),null,2));
