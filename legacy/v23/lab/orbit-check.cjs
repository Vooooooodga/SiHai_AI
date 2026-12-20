'use strict';
// Exercise exact guards parsed from the shipped files. Pure scenario evaluation.
const a=require('node:assert/strict');
const {get,parse,read}=require('./syntax.cjs');
const ev=parse('events/sihai_shelter.txt'),tr=parse('common/scripted_triggers/sihai_shelter.txt');
const effects=parse('common/scripted_effects/sihai_shelter.txt');
const byID=n=>ev.find(([,,s])=>Array.isArray(s)&&get(s,'id')==='sihaiwater.'+n)[2];
function walk(t,k){return t.flatMap(([name,,x])=>[...(k===name?[x]:[]),...(Array.isArray(x)?walk(x,k):[])])}
const timers=Object.fromEntries(['country','carrier'].flatMap(t=>walk([...effects,...ev],'set_timed_'+t+'_flag').map(x=>[get(x,'flag'),+get(x,'days')])));
const daily=get(byID(80),'trigger'),hit=get(get(byID(80),'immediate'),'if'),decision=get(get(byID(84),'immediate'),'if');
a.equal(get(get(hit,'limit'),'sh_sos_repeat_hit'),'yes');
a.equal(get(get(hit,'owner'),'remove_country_flag'),'sh_sos_attacker@from');
a.equal(get(get(get(hit,'owner'),'set_timed_country_flag'),'flag'),'sh_sos_echo');
a.equal(get(get(get(decision,'if'),'limit'),'sh_sos_corroborated'),'yes');
a.equal(get(get(decision,'if'),'sh_choose_asylum'),'yes');
a.equal(get(get(tr,'sh_asylum_possible'),'sh_sos_relevant'),'yes');
a.equal(get(get(get(get(byID(80),'immediate'),'else'),'if'),'limit')[0][2][0][2],'3');
const lapse=timers.sh_sos_early,stop=timers['sh_sos_attacker@from'],ttl=timers.sh_sos_echo;
a.equal(stop,timers['sh_sos_site@owner']);
a.equal(timers.sh_sos_orbit,timers.sh_sos_live);
a.equal(timers['sh_sos_named@root.species'],timers.sh_sos_live);
a.equal(get(get(get(get(effects,'sh_send_sos'),'random_relation'),'random_list')[0][2].find(([k])=>k==='country_event')[2],'days'),'12');
a.equal(get(walk(byID(83),'country_event')[0],'days'),'20');
a(lapse>12&&lapse+ttl>32&&stop<32&&stop>lapse&&timers.sh_sos_live>32);
for(const k of ['has_global_flag','set_global_flag','set_citizenship_type','create_pop_group','transfer_pop_amount','every_country','any_country','any_owned_pop_group','random_country','every_owned_planet','resettle_pop_group','refugee_pop_effect','any_fleet_in_orbit','any_controlled_fleet'])a.equal(walk([...ev,...tr,...effects],k).length,0,k);
function accept(t,s,scope='site'){
 return t.every(([k,op,v])=>{
   const eq=b=>{a(['yes','no'].includes(v),k);return !!b===(v==='yes')};
   if(k==='NOT')return !accept(v,s,scope);
   if(k==='OR')return v.some(x=>accept([x],s,scope));
   if(['owner','root','from','from.species'].includes(k))return accept(v,s,k);
   if(k==='exists')return ({owner:true,from:true,species:s.species})[v];
   if(k==='is_difficulty')return op==='<'?s.level<+v:s.level>+v;
   if(k==='has_carrier_flag'){a.equal(v,'sh_sos_site@owner');return s.sameWorld&&s.day<stop}
   if(k==='has_country_flag'){
     const flags={'sh_sos_live':s.live,'sh_sos_early':s.day<lapse,'sh_sos_attacker@from':s.sameAttacker&&s.day<stop&&!s.used,'sh_sos_orbit':s.orbit,'sh_sos_echo':s.echo,'sh_sos_named@from.species':s.disclosed};
     a(Object.hasOwn(flags,v),v);return flags[v];
   }
   if(k==='is_controlled_by'){a.equal(v,'owner');return s.control}
   if(k==='has_communications'){a.equal(v,'from');return s.contact}
   if(k==='has_citizenship_type'){a.equal(get(v,'country'),'root');return get(v,'type')===s.right}
   if(k==='has_policy_flag'){a.equal(v,'robots_allowed');return s.robotsAllowed}
   if(k==='has_trait'){a.equal(v,'trait_hive_mind');return s.hive}
   if(k==='sh_sos_repeat_hit')return eq(accept(get(tr,k),s));
   const test={sh_may_call:false,sh_speaker:s.valid,is_robotic:s.robot,is_gestalt:s.gestalt,is_crisis_faction:s.crisis};
   a(Object.hasOwn(test,k),k);return eq(test[k]);
 });
}
const repeat=Object.fromEntries(Array.from({length:10},(_,i)=>[16+i,0]));
let gates=0,rights=0,reviews=0;
for(let d=0;d<=55;d++)for(let m=0;m<512;m++){
 const [sameWorld,sameAttacker,used,live,control,valid,gestalt,crisis,contact]=Array.from({length:9},(_,j)=>!!(m&(1<<j)));
 const result=accept(daily,{day:d,sameWorld,sameAttacker,used,live,control,valid,gestalt,crisis,contact});
 a.equal(result,m===443&&d>=16&&d<=25,'repeat '+d+'/'+m);
 if(result)repeat[d]++;
 gates++;
}
for(const right of ['citizenship_limited','citizenship_full','citizenship_slavery','citizenship_purge','citizenship_organic_trophy'])for(let m=0;m<32;m++){
 const [species,disclosed,hive,robot,robotsAllowed]=Array.from({length:5},(_,j)=>!!(m&(1<<j)));
 const r=accept(get(tr,'sh_sos_relevant'),{right,species,disclosed,hive,robot,robotsAllowed},'root');
 a.equal(r,right==='citizenship_limited'&&species&&disclosed&&!hive&&(!robot||robotsAllowed));
 rights++;
}
for(let level=3;level<=6;level++)for(const orbit of [true,false])for(const echo of [true,false]){
 const r=accept(get(tr,'sh_sos_corroborated'),{level,orbit,echo},'root');
 a.equal(r,level===3||!orbit||echo);reviews++;
}
console.log(JSON.stringify({scope:'Offline parsed filters. Locked applicant, valid address. No assumption of engine scheduler precision.',gates,rights,reviews,repeat,lapse,stop,ttl},null,2));
