'use strict';
// Replay the first notification only. Conditions come from the shipped scripts.
// The game type index is static. The native is_pirate check is only approximated.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs'),t=require('./types-462.json');
const triggers=parse('common/scripted_triggers/sihai_external.txt'),entry=parse('common/scripted_triggers/sihai.txt');
const event=(file,id)=>{
 const e=parse('events/'+file+'.txt').find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+id)[2];
 a.equal(get(get(e,'trigger'),'sh_active'),'yes');
 const b=get(e,'immediate');
 a.equal(b[0][0],'if');a(b.slice(1).every(([k])=>k==='else_if'));
 return b;
};
const fire=event('sihai_attack',32),loss=event('sihai_external',31);
const evalBlock=(b,s)=>b.every(term=>evaluate(term,s));
function evaluate([k,op,v],s){
 a.equal(op,'=');
 if(k==='NOR'||k==='OR')return v.some(term=>evaluate(term,s))===(k==='OR');
 if(k==='NOT')return !evalBlock(v,s);
 if(k==='from')return evalBlock(v,{...s,subject:s.other,other:null});
 if(k==='has_communications'){a.equal(v,'from');return s.comm}
 if(k==='has_country_flag')return s.flags.includes(v);
 if(k==='is_country_type')return s.subject===v;
 a(['yes','no'].includes(v));
 let truth;
 if(['sh_wild','sh_raider'].includes(k))truth=evalBlock(get(triggers,k),s);
 else if(k==='sh_machine')truth=evalBlock(get(entry,k),s);
 else if(k==='is_ai')truth=s.ai;
 else if(k==='is_multiplayer')truth=s.multi;
 else {
    a(Array.isArray(t[k]),'unknown trigger '+k);
    a(s.comm,'queried unknown attacker type');truth=t[k].includes(s.subject);
 }
 return truth===(v==='yes');
}
function outcome(branch,s){
 const hit=branch.find(([,,b])=>evalBlock(get(b,'limit'),s));
 if(!hit)return '-';
 const inner=hit[2].find(([k])=>k==='if');
 if(inner&&!evalBlock(get(inner[2],'limit'),s))return '-';
 const f=get(inner?inner[2]:hit[2],'set_timed_country_flag');
 return get(f,'flag')+' '+get(f,'days');
}
const state={subject:'default',ai:true,multi:false,flags:['sh_start']},groups={};
a.equal(t.types.length,101);a.equal(new Set(t.types).size,101);
for(const other of t.types){
 for(const ai of [true,false])for(const multi of [true,false])for(const start of [true,false])for(const retired of [true,false]){
   const flags=[...(start?['sh_start']:[]),...(retired?['sh_retired']:[])];
   a.equal(evalBlock(get(entry,'sh_active'),{subject:other,ai,multi,flags}),other==='default'&&ai&&!multi&&start&&!retired);
 }
 const observe=comm=>[fire,loss].map(b=>outcome(b,{...state,other,comm}));
 a.deepEqual(observe(false),['sh_alert_unknown 45','sh_hit_unknown 90']);
 const [attack,damage]=observe(true);
 const key=attack+' / '+damage;
 (groups[key]??=[]).push(other);
 a.equal(attack.startsWith('sh_fire_crisis'),t.is_crisis_faction.includes(other));
 a.equal(damage.startsWith('sh_hit_crisis'),t.is_crisis_faction.includes(other));
 if(attack!=='-'){
  for(const [b,term] of [[fire,attack],[loss,damage]]){
    a.equal(outcome(b,{...state,other,comm:true,flags:['sh_start',term.split(' ')[0]]}),'-');
  }
 }
}
const expected={
 'sh_fire_crisis 120 / sh_hit_crisis 360':['gray_goo','awakened_marauders','swarm','voidworms_crisis'],
 'sh_fire_raid 60 / sh_hit_raid 180':['marauder_raiders','dormant_marauders','gate_builders','fallen_empire','awakened_fallen_empire','pirate'],
 'sh_hazard_contact 60 / sh_hazard 180':['ldragon_country','guardian_dragon','amoeba','voidworms'],
 '- / -':['gray','enclave','enclave_mercenary','caravaneer_fleet','primitive','default']
};
for(const [k,types] of Object.entries(expected))for(const id of types)a(groups[k]?.includes(id),id);
// Replay two deliveries to a single observer. Only compare the leading
// attack/loss timers. We do not run side effects or infer notifications.
const firstSignals=(kind,other,comm,flags=[])=>outcome(kind,{...state,other,comm,flags:[...state.flags,...flags]});
const active=name=>name.split(' ')[0];
const spans=([name,days])=>({name,days:+days});
function nextSignal(aType,identified,bType,visible,gap,follow){
  const old=firstSignals(loss,aType,identified);
  const flags=old!=='-'&&gap<spans(old.split(' ')).days?[active(old)]:[];
  const next=firstSignals(follow,bType,visible,flags);
  return {old,flags,next};
}
const comparisons=[
 ['marauder_raiders',true,'awakened_marauders',true,30],
 ['marauder_raiders',true,'dormant_marauders',true,30],
 ['marauder_raiders',true,'dormant_marauders',true,181],
 ['gray_goo',false,'gray_goo',true,30],
 ['gray_goo',true,'awakened_marauders',true,30],
 ['gray_goo',true,'awakened_marauders',true,361],
 ['gray_goo',false,'marauder_raiders',false,30],
 ['ldragon_country',true,'gray_goo',true,30]
].map(([source,known,second,seen,gap])=>({source,known,second,seen,gap,...nextSignal(source,known,second,seen,gap,loss)}));
a.deepEqual(comparisons.map(r=>r.next),['sh_hit_crisis 360','-','sh_hit_raid 180','sh_hit_crisis 360','-','sh_hit_crisis 360','-','sh_hit_crisis 360']);
let sequences=0;
for(const initial of t.types){
 for(const later of t.types){
  const knownBase=firstSignals(loss,later,true);
  const prior=firstSignals(loss,initial,true);
  const knownFire=firstSignals(fire,later,true);
  const same=knownBase===prior&&prior!=='-';
  // Country-wide cooldown, not per-actor attribution. A second attacker
  // from the same class can be suppressed even when its identity changed.
  const aKnown=nextSignal(initial,true,later,true,30,loss);
  a.equal(aKnown.next,same?'-':knownBase);
  const blocked=same&&['sh_hit_raid','sh_hit_crisis'].includes(active(prior));
  a.equal(nextSignal(initial,true,later,true,30,fire).next,blocked?'-':knownFire);
  a.equal(nextSignal(initial,true,later,true,361,loss).next,knownBase);
  a.equal(nextSignal(initial,false,later,true,30,loss).next,knownBase);
  a.equal(nextSignal(initial,true,later,false,30,loss).next,'sh_hit_unknown 90');
  a.equal(nextSignal(initial,false,later,false,30,loss).next,'-');
  a.equal(nextSignal(initial,false,later,false,91,loss).next,'sh_hit_unknown 90');
  sequences+=7;
 }
}
console.log(JSON.stringify({sequences,comparisons,timing:'Synthetic notification pairs, first timer only. Uninterrupted observer, no removal by other effects. No exposure or diplomatic inference.',scope:'Static 4.6.2 type names; distinct source assumed. No spawn, actual attack or DLC test. is_pirate approximated by pirate=yes in country type. A dash means no extra special response.',admission:t.types.length*16,anonymousSignals:t.types.length*2,knownSignals:t.types.length*2,groups},null,2));
