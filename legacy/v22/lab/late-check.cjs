'use strict';
// Check ownership and callback matching from the game files. Native objects,
// scheduling and visibility are substituted, not claimed to be emulated.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const t=parse('common/scripted_triggers/sihai_field.txt');
const e=parse('common/scripted_effects/sihai_field.txt');
const evt=[...parse('events/sihai_security.txt'),...parse('events/sihai_field.txt')];
const event=id=>evt.find(([k,,v])=>k.endsWith('_event')&&get(v,'id')==='sihaiwater.'+id)[2];
const count=(list,k,v)=>list.filter(([x,,y])=>x===k&&y===v).length;
const duration=(list,flag)=>+get(list.find(([k,,v])=>k.startsWith('set_timed_')&&get(v,'flag')===flag)[2],'days');
const identity=get(t,'sh_matched_finish');
const wait=get(e,'sh_wait_for_result');
a.equal(wait[0][0],'sh_end_inquiry');
const outer=get(wait,'every_spynetwork');
a.deepEqual(get(outer,'limit'),[['owner','=',[['is_same_value','=','root']]],['exists','=','target'],['target','=',[['is_same_value','=','from']]]]);
const op=get(outer,'every_espionage_operation');
a.equal(get(get(op,'limit'),'has_espionage_type'),'operation_gather_information');
const owner=get(op,'root');
const span=duration(op,'sh_inflight');
a.equal(span,360);a.equal(duration(owner,'sh_listener@from'),span);a.equal(duration(owner,'sh_listening'),span);
const end=get(e,'sh_end_inquiry');
for(const flag of ['sh_listening','sh_watch','sh_gathering','sh_field','sh_dispatch','sh_horizon'])a.equal(count(end,'remove_country_flag',flag),1);
for(const [f,k] of [['sihai','sh_reopen'],['sihai_interrupt','sh_displace']]){
 a.equal(get(get(parse('common/scripted_effects/'+f+'.txt'),k),'sh_end_inquiry'),'yes');
}
const money=get(parse('common/scripted_triggers/sihai_security.txt'),'sh_watch_reserve');
a(money.some(([k,,v])=>k==='NOT'&&count(v,'has_country_flag','sh_listening')===1));
const sec=get(t,'sh_valid_case');
a(sec.some(([k,,v])=>k==='OR'&&count(v,'has_country_flag','sh_returned@from')===1));
for(const id of [12,13]){
 const ev=event(id);a.deepEqual(get(ev,'trigger'),[['sh_matched_finish','=','yes']]);
 const b=get(get(ev,'immediate'),'owner');
 a.equal(get(b,'sh_end_inquiry'),'yes');a.equal(duration(b,'sh_recall'),id===12?360:720);
 if(id===12){
  const ifLate=get(b,'if');a.equal(get(get(ifLate,'limit'),'has_country_flag'),'sh_listening');
  a.equal(duration(ifLate,'sh_returned@root.spynetwork.target'),4);
  const next=get(b,'country_event');a.equal(get(next,'id'),'sihaiwater.18');a.equal(+get(next,'days'),1);
  a.equal(get(get(next,'scopes'),'from'),'root.spynetwork.target');
 }else{a.equal(duration(b,'sh_cancel@root.spynetwork.target'),1080);a(!b.some(([k])=>k==='country_event'));}
}
a.equal(get(get(event(18),'trigger'),'sh_valid_case'),'yes');
const next=get(event(18),'immediate');
a.equal(get(get(get(get(next,'if'),'limit'),'has_intel'),'intel'),'relative_fleet');
a.equal(get(get(next,'if'),'sh_closed_with_intel'),'yes');
a.equal(get(get(next,'else'),'sh_inconclusive'),'yes');
function accepts(c){
 const filter=(rows,scope='operation')=>{
  const test=([k,op,v])=>{
   a.equal(op,'=');
   if(k==='OR')return v.some(test);
   if(k==='AND')return v.every(test);
   if(k==='NOT')return !v.every(test);
   if(k==='exists'){a.equal(scope,'operation');a(['owner','spynetwork.target'].includes(v));return c[v];}
   if(k==='owner'||k==='spynetwork.target')return filter(v,k);
   if(k==='has_espionage_type'){a.equal(v,'operation_gather_information');return c.gather;}
   if(k==='has_espionage_operation_flag'){a.equal(v,'sh_inflight');a.equal(scope,'operation');return c.tag;}
   if(k==='has_country_flag'){a.equal(scope,'owner');a(Object.hasOwn(c,v));return c[v];}
   if(k==='sh_active'){a.equal(v,'yes');return scope==='owner'?c.me:c.them;}
   throw Error(k);
  };
  return rows.every(test);
 };
 return filter(identity);
}
const flags=['owner','spynetwork.target','me','them','gather','tag','sh_watch','sh_listening','sh_case@root.spynetwork.target','sh_listener@root.spynetwork.target'];
let direct=0,delayed=0;
for(let i=0;i<2**flags.length;i++){
 const c=Object.fromEntries(flags.map((k,j)=>[k,!!(i&2**j)]));
 const known=c.owner&&c['spynetwork.target']&&c.me&&c.them&&c.gather;
 const live=c.sh_watch&&c['sh_case@root.spynetwork.target'];
 const late=!c.sh_watch&&c.sh_listening&&c.tag&&c['sh_listener@root.spynetwork.target'];
 a.equal(accepts(c),known&&(live||late));
 if(known&&live)direct++;
 if(known&&late)delayed++;
}
const all=Object.fromEntries(flags.map(k=>[k,true]));all.sh_watch=false;all['sh_case@root.spynetwork.target']=false;
const tests=[];
for(const delay of [1,90,359,360,361])for(const interruption of [null,'new operation','lost contact binding','emergency','player','invalid target']){
 const c={...all,tag:delay<span,sh_listening:delay<span};
 const k={'new operation':'tag','lost contact binding':'sh_listener@root.spynetwork.target',emergency:'sh_listening',player:'me','invalid target':'them'}[interruption];
 if(k)c[k]=false;
 const ok=accepts(c);a.equal(ok,delay<span&&!interruption);
 tests.push({delay,interruption,ok});
}
console.log(JSON.stringify({scope:'Callback truth table and synthetic flag lifetimes. No game execution.',combinations:2**flags.length,direct,delayed,tests},null,2));
