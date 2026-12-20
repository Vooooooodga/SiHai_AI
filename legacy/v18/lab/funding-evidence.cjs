'use strict';
// Evidence collected from disposable Stellaris worlds. Never infer affordability
// or causal attribution from a single positive strategy predicate.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {parse:timeline,first,entry,firstDiff}=require('./assignment-evidence.cjs');
const file=(n,f='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',n,f),'utf8');
const parse=n=>timeline(n,'K');
const mark=q=>q?{day:q.day,at:q.at,line:q.line}:null;
const firstDay=(p,k)=>first(p,k)?.day??null;
const has=(r,k)=>r.flags.includes(k);
const describe=p=>{
 const stamps=['observing peer','peer sample','cooling','edge gap','watching','tasked','envoy locked','paired network',
 'level 10','ready','level 15','level 20','eligible','native budget predicate','gather','operation','paired other','fresh','knowledge','recalled','empty','inactive spent','confirmed','funding','listening','parity','other crisis'];
 const samples=p.frames.filter(f=>has(f,'eligible'));
 const timeline=Object.fromEntries(stamps.map(k=>[k,mark(first(p,k))]));
 const cash=[];
 for(const [i,f] of p.frames.entries()){
   if(i===0)continue;
   const old=p.frames[i-1],delta=f.stock[0]-old.stock[0];
   if(delta<0)cash.push({from:old.day,to:f.day,delta:+delta.toFixed(5),line:f.line});
 }
 return {pair:p.pair,count:p.frames.length,callbacks:p.callbacks,timeline,cash,eligibleFrames:samples.length,
  affordableFrames:samples.filter(f=>has(f,'above floor')).length,overlap:samples.filter(f=>has(f,'native budget predicate')).length};
};
const ids=[11,12,21,22,31,32],bidders=[21,22,32];
const fixture=(n,f)=>file(n,'snapshot/mod/sihai_qa/'+f);
function qaFiles(n){
 const root=path.join(__dirname,'../evidence',n,'snapshot/mod');
 return fs.readdirSync(root,{recursive:true}).filter(f=>f.startsWith('sihai_qa')&&fs.statSync(path.join(root,f)).isFile()).sort();
}
function common(x,end){
 const n=x.id;
 a.equal(x.trace.at(-1).day,end);
 a.equal(x.trace.find(t=>t.msg.includes('specials_out end')).msg,'SHLIVE '+n+' player_out ai_in specials_out end');
 const test=fixture(n,'events/assign.txt');
 a(!/assign_envoy\s*=|create_spy_network\s*=|set_intel\s*=|add_intel\s*=|start_espionage_operation\s*=|add_spy_network_level\s*=/.test(test));
 const frames=1+17+Math.min(test.includes('qa_round value < 43')?26:40,Math.floor((end-207)/20));
 for(const p of Object.values(x.actors)){
   a.equal(p.frames.length,frames);
   const q=x.actors[p.id%2===0?p.id-1:p.id+1];
   a.equal(p.pair.split(' / ').reverse().join(' / '),q.pair);
   for(const f of p.frames)if(f.r){
     if(has(f,'native budget predicate'))a(has(f,'above floor'));
     if(has(f,'eligible'))a(has(f,'ready')&&has(f,'watching'));
     if(has(f,'gather'))a(has(f,'operation'));
   }
 }
 return Object.fromEntries(ids.map(i=>[i,describe(x.actors[i])]));
}
function compare(){
 const x=parse('K1'),y=parse('K2');
 a.deepEqual(qaFiles(x.id),qaFiles(y.id));a(qaFiles(x.id).length>=5);
 for(const f of qaFiles(x.id))a.equal(file(x.id,'snapshot/mod/'+f),file(y.id,'snapshot/mod/'+f));
 const base=common(x,600),extra=common(y,960);
 for(const id of ids){
   const p=x.actors[id],q=y.actors[id];
   a.equal(p.pair,q.pair);
   a.deepEqual(p.frames[0],q.frames[0]);
   a.equal(has(p.frames[0],'controlled intent'),bidders.includes(id));
   a.equal(has(p.frames[0],'skipped'),!bidders.includes(id));
   if(!bidders.includes(id)){
     a.equal(firstDay(p,'observing peer'),367);
     a.equal(firstDay(p,'edge gap'),427);
     a.equal(firstDay(p,'cooling'),427);
     continue;
   }
   const i=bidders.indexOf(id);
   for(const z of [p,q]){
     a.equal(entry(z).day,[52,49,46][i]);
     a.equal(firstDay(z,'envoy locked'),[57,57,47][i]);
     a.equal(firstDay(z,'level 10'),[307,307,347][i]);
     a(!first(z,'native budget predicate'));
   }
   a.equal(base[id].eligibleFrames,[9,8,12][i]);
   a.equal(base[id].affordableFrames,[8,8,12][i]);
   a(!first(p,'operation'));
   a.deepEqual(p.callbacks.map(t=>t.kind),['network']);
 }
 const delta=firstDiff(x,y);

 a.equal(delta.same,1948);
 a.equal(delta.left.day,327);a.equal(delta.right.day,327);
 a.equal(delta.left.line,1952);a.equal(delta.right.line,1952);
 a.equal(delta.left.msg,'SHLAB K 21 ledger 258.08814 1753.06937 130.59274 244.81489');
 a.equal(delta.right.msg,'SHLAB K 21 ledger 238.08814 1753.06937 130.59274 244.81489');
 const spending={};
 for(const [j,id] of bidders.entries()){
   const p=x.actors[id],q=y.actors[id],t=first(q,'gather');
   a.equal(t.day,[327,347,447][j]);
   const l=p.frames[t.r];a.equal(l.day,t.day);
   const diff=+(t.stock[0]-l.stock[0]).toFixed(5);
   a.equal(diff,[-20,-20,-25][j]);
   a(has(t,'operation')&&has(t,'tasked')&&has(t,'watching'));
   spending[id]={day:t.day,baseLine:l.line,extraLine:t.line,base:l.stock[0],extra:t.stock[0],diff};
   a.equal(firstDay(q,'empty'),587);a(has(q.frames.find(f=>f.day===587),'gather'));
   a.equal(entry(q,'gather finished')?.day??null,[685,659,null][j]);
 }
 a.equal(firstDay(y.actors[22],'fresh'),667);a.equal(firstDay(y.actors[22],'knowledge'),667);
 a(!first(y.actors[21],'fresh'));a(!file('K2').includes('SIHAI FINISHED matching inquiry'));
 a(file('K2').includes('SHLIVE K2 32 gather on 31'));
 a(y.trace.some(r=>r.day===600&&r.msg==='SHLIVE K2 paired window'));
 const z=parse('K3'),w=parse('K4'),q=parse('K5');
 const autonomous=common(z,1020),late=common(w,960),adaptive=common(q,1020);
 const prefix=path.join(__dirname,'../legacy');
 const list=d=>fs.readdirSync(d,{recursive:true}).filter(p=>fs.statSync(path.join(d,p)).isFile()).sort();
 const prior=path.join(prefix,'v17/mod'),funded=path.join(prefix,'v18a/mod'),timed=path.join(prefix,'v18b/mod'),live=path.join(__dirname,'../mod');
 const changed=(from,to)=>{
  a(list(from).every(f=>list(to).includes(f)));
  return list(to).filter(f=>!fs.existsSync(path.join(from,f))||!fs.readFileSync(path.join(from,f)).equals(fs.readFileSync(path.join(to,f))));
 };
 a.deepEqual(changed(prior,funded),['sihai/common/ai_budget/sihai_funding.txt','sihai/common/scripted_triggers/sihai_funding.txt']);
 a.deepEqual(changed(timed,live),['sihai/common/scripted_triggers/sihai_funding.txt']);
 for(const n of ['K3','K5','K7']){
   const test=fixture(n,'events/assign.txt');
   a(!/sh_begin_inquiry|sihaiwater\.|set_timed_country_flag|set_country_flag\s*=\s*sh_/.test(test));
   a(file(n).includes('SIHAI WATCH requested'));
   a(file(n).includes('SIHAI WAIT uncertain'));
 }
 function compareSnapshots(l,r,through){
  for(const id of ids){
   const left=l.actors[id],right=r.actors[id];
   a.equal(left.pair,right.pair);
   for(const f of left.frames.filter(f=>f.day<=through)){
    const g=right.frames[f.r];a.equal(f.day,g.day);
    a.deepEqual(f.stock,g.stock);
    for(const k of ['idle','spare','envoy locked','tasked','observing peer','pressure','tracking peer','watching','paired network','ready','eligible','gather','operation','level 10','fresh','inactive spent','known attribution','new choice','edge gap','spent','empty']){
       if(l.id==='K2'&&['new choice','tracking peer'].includes(k))continue;
       a.equal(has(f,k),has(g,k),id+' '+k+' '+f.day);
    }
   }
  }
 }
 for(const arm of [z,q]){
   for(const id of ids){
     const p=arm.actors[id];
     a(has(p.frames[0],'no request supplied'));
     a.equal(firstDay(p,'observing peer'),367);
     a.equal(firstDay(p,'cooling'),427);
     a(p.frames.filter(f=>f.day<=407).every(f=>!has(f,'watching')));
     a.equal(firstDay(p,'tracking peer'),[21,22].includes(id)?427:null);
   }
   a.equal(entry(arm.actors[21]).day,374);
   a.equal(entry(arm.actors[22]).day,98);
   a.equal(firstDay(arm.actors[22],'inactive spent'),467);
 }
 a.equal(firstDay(z.actors[21],'inactive spent'),767);
 a.equal(autonomous[21].eligibleFrames,6);a.equal(autonomous[21].affordableFrames,0);
 a.equal(autonomous[22].eligibleFrames,2);
 a.equal(firstDay(z.actors[21],'gather'),null);a.equal(firstDay(z.actors[22],'gather'),null);
 compareSnapshots(y,w,567);
 function firstDivergence(left,right){
   const deltas={};
   for(const i of ids){
      const p=left.actors[i],q=right.actors[i];a.equal(p.pair,q.pair);
      const idx=p.frames.findIndex((f,j)=>q.frames[j]&&f.stock.some((v,k)=>v!==q.frames[j].stock[k]));
      if(idx<0){deltas[i]=null;continue}
      const l=p.frames[idx],r=q.frames[idx];a.equal(l.day,r.day);
      deltas[i]={day:l.day,left:l.line,right:r.line,changes:r.stock.map((v,k)=>+(v-l.stock[k]).toFixed(5))};
   }
   return deltas;
 }
 compareSnapshots(z,q,347);
 const early=firstDivergence(z,q);
 a.deepEqual(early[21].changes,[0,-500,0,0]);a.equal(early[21].day,367);
 const seeker=q.actors[21];
 a.equal(firstDay(seeker,'eligible'),627);
 a.equal(firstDay(seeker,'confirmed'),647);
 a.equal(firstDay(seeker,'funding'),647);
 a.equal(firstDay(seeker,'gather'),667);
 a(!has(first(seeker,'funding'),'above floor'));
 a.equal(entry(seeker,'gather finished').day,954);
 a(q.trace.some(t=>t.day===954&&t.msg==='SIHAI FINISHED matching inquiry'));
 a(q.trace.some(t=>t.day===955&&t.msg==='SIHAI FINISHED fleet still unknown'));
 const revisit=seeker.frames.find(t=>t.day===967);
 for(const k of ['recalled','empty','intel 20'])a(has(revisit,k));
 for(const k of ['fresh','parity','gather','watching','listening'])a(!has(revisit,k));
 a(!has(seeker.frames.find(t=>t.day===947),'intel 20'));
 const qa3=fixture('K3','events/assign.txt').split('\n'),qa5=fixture('K5','events/assign.txt').split('\n');
 const additions=qa5.splice(252,12);a.deepEqual(qa3,qa5);
 for(const line of additions)a(/^\s+if = \{ limit = \{ .+ \} log = "SHLAB K /.test(line));
 a.deepEqual(qaFiles('K3'),qaFiles('K5'));
 for(const f of qaFiles('K3'))if(f!=='sihai_qa/events/assign.txt')a.equal(file('K3','snapshot/mod/'+f),file('K5','snapshot/mod/'+f));
 a(file('K4').includes('SHLIVE K4 32 gather on 31'));

 for(const id of bidders){
  const p=w.actors[id];
  const aft=p.frames.find(f=>f.day===587);
  a(['listening','listener peer','retired watch','linked operation','gather','inactive spent'].every(k=>has(aft,k)));
  for(const r of p.frames){
   if(has(r,'listening')){
     a(!has(r,'empty')&&!has(r,'funding')&&!has(r,'watching')&&!has(r,'funding clearance'));
     a(has(r,'listener peer'));
   }
  }
  a.equal(firstDay(p,'listening'),587);
  a.equal(firstDay(p,'gather'),firstDay(y.actors[id],'gather'));
  a(firstDay(p,'funding')<firstDay(p,'gather'));
 }
 const linked={
   21:{callback:685,checked:687,signal:'report technology',memory:'empty',next:'SIHAI FINISHED fleet still unknown'},
   22:{callback:659,checked:667,signal:'report military',memory:'parity',next:'SIHAI CURRENT fleet assessment'}
 };
 for(const [id,v] of Object.entries(linked)){
   const p=w.actors[id];
   const c=entry(p,'gather finished');a.equal(c.day,v.callback);
   const probe=s=>w.trace.find(t=>t.day===c.day&&t.msg===s);
   const due=probe('SIHAI LATE matching receipt');
   a(due&&due.line>c.line);a(probe('SIHAI FINISHED matching inquiry'));
   a(w.trace.some(t=>t.day===c.day+1&&t.msg===v.next));
   const f=p.frames.find(r=>r.day===v.checked);
   for(const k of [v.signal,v.memory,'recalled'])a.equal(firstDay(p,k),f.day);
   for(const k of ['listening','funding','watching','linked operation','gather'])a(!has(f,k));
   a.equal(has(f,'fresh'),id==='22');a.equal(has(f,'parity'),id==='22');a.equal(has(f,'empty'),id==='21');
   a(!first(y.actors[id],'recalled'));
   v.finished=c.line;v.receipt=due.line;v.check=f.line;
 }
 a(!first(y.actors[22],'parity'));
 a.equal(firstDay(w.actors[22],'fresh'),667);
 const interrupt=w.actors[32].frames.find(f=>f.day===687);
 a(has(interrupt,'other crisis')&&!has(interrupt,'listening')&&has(interrupt,'gather')&&has(interrupt,'linked operation'));
 a(!first(w.actors[32],'recalled'));
 a.equal(w.trace.filter(t=>t.msg==='SIHAI LATE matching receipt').length,2);
 const control=parse('K7'),limit250=common(control,1020);
 a.deepEqual(qaFiles('K5'),qaFiles('K7'));
 for(const f of qaFiles('K5'))a.equal(file('K5','snapshot/mod/'+f),file('K7','snapshot/mod/'+f));
 const separate=firstDivergence(q,control);
 const raw=firstDiff(q,control);
 a.equal(raw.same,2657);
 a.equal(raw.left.day,367);a.equal(raw.right.day,367);
 a.equal(separate[21].day,367);a.deepEqual(separate[21].changes,[0,500,0,0]);
 compareSnapshots(q,control,347);
 const differences=[];
 for(const id of ids){
  const p=q.actors[id],c=control.actors[id];a.equal(p.pair,c.pair);
  for(const left of p.frames){
   const right=c.frames[left.r];a.equal(left.day,right.day);
   const l=left.flags.filter(k=>!has(right,k)),r=right.flags.filter(k=>!has(left,k));
   const stock=left.stock.map((v,k)=>+(v-right.stock[k]).toFixed(5));
   if(l.length||r.length||stock.some(Boolean))differences.push({id,day:left.day,k5:left.line,k7:right.line,l,r,stock});
  }
 }
 differences.sort((a,b)=>a.day-b.day);
  const stop=control.actors[21];
 a.equal(firstDay(stop,'tracking peer'),427);
 a.equal(firstDay(stop,'confirmed'),647);
 a.equal(firstDay(stop,'funding'),null);
 a.equal(firstDay(stop,'gather'),null);
 a.equal(firstDay(stop,'inactive spent'),767);
 a(control.trace.some(t=>t.day===750&&t.msg==='SIHAI CLOSED envoy reassigned'));
 const close=day=>differences.filter(t=>t.day===day);
 for(const d of [607,627])a.deepEqual(close(d),[]);
 const drift=differences.filter(f=>f.day<647);a.equal(drift.length,12);
 drift.forEach((line,index)=>{
   a.equal(line.day,367+index*20);a.equal(line.id,21);
   a.deepEqual(line.stock,[0,-500,0,0]);a.deepEqual(line.l,[]);a.deepEqual(line.r,[]);
 });
 a.equal(close(647).length,1);
 a.deepEqual(close(647)[0].l,['funding']);a.deepEqual(close(647)[0].r,[]);
 a.deepEqual(close(647)[0].stock,[0,0,0,0]);
 const change=close(667).find(d=>d.id===21);
 a.deepEqual(change.stock,[-20,-4,-4,0]);
 for(const p of [seeker,stop]){
   const f=p.frames.find(r=>r.day===647);
   for(const k of ['high flow','finance','confirmed','energy flow','eligible','funding clearance','ready'])a(has(f,k));
   a(!has(f,'above floor'));
   a.deepEqual(f.stock,[226.25944,1743.54503,143.53664,244.29833]);
 }
 a.equal(limit250[21].eligibleFrames,6);
 compareSnapshots(z,control,1007);
 const verification={note:'K5 less K7; l and r contain distinct flags. Stock = influence, energy, energy flow, alloys. No hidden state assumptions.',separate,raw,differences};
const result={verification,scope:'Matched disposable galaxies, no observational rates',pairedWindow:600,linked,delta,spending,arms:{K1:base,K2:extra,K3:autonomous,K4:late,K5:adaptive,K7:limit250},early};
 const lookup={};
 for(const id of bidders){
  const f=first(y.actors[id],'gather');
  const samples=[f.r,f.r-1,y.actors[id].frames.findIndex(r=>r.day===587)].map(j=>[x,y].map(z=>{
   const u=z.actors[id].frames[j];
   return {...mark(u),influence:u.stock[0],eligible:has(u,'eligible'),running:has(u,'gather')};
  }));
  const ledger=[x,y,w].map(z=>{
    const p=z.actors[id];
    return {name:z.id,eligible:mark(first(p,'eligible')),collect:mark(first(p,'gather')),outcome:mark(entry(p,'gather finished')),fleet:mark(first(p,'fresh'))};
  });
  lookup[id]={samples,ledger};
 }
 return {...result,lookup};
}
module.exports={parse,describe,compare};
if(require.main===module)console.log(JSON.stringify(compare(),null,2));
