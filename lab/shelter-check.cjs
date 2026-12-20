'use strict';
// Evaluate the new branches in the shipped trees. Existing legality, geography
// and opinion triggers are sampled inputs, not a second game simulation.
const {parse,get}=require('./syntax.cjs'),a=require('node:assert/strict');
const triggers=parse('common/scripted_triggers/sihai_shelter.txt'), effects=parse('common/scripted_effects/sihai_shelter.txt');
const events=parse('events/sihai_shelter.txt').concat(parse('events/sihai_warning.txt')),hooks=parse('common/on_actions/sihai.txt');
const byID=i=>events.find(([,,s])=>Array.isArray(s)&&get(s,'id')==='sihaiwater.'+i)[2];
const gate=i=>get(byID(i),'trigger'),body=i=>get(byID(i),'immediate');
function walk(t,k){return t.flatMap(([name,,x])=>[...(k===name?[x]:[]),...(Array.isArray(x)?walk(x,k):[])])}
for(const [name,i] of [['on_planet_bombarded',80],['on_colony_attackers_win',81],['on_policy_changed',87]]) a(get(get(hooks,name),'events').some(v=>v[0]==='sihaiwater.'+i));
for(const n of [80,81]){
 const call=get(walk(body(n),'country_event')[0],'scopes');
 a.equal(get(call,'from'),n===80?'from':'root');
}
const send=get(effects,'sh_send_sos'),open=get(effects,'sh_choose_asylum');
a.deepEqual(walk(send,'country_event').map(x=>[get(x,'id'),get(x,'days')]),[['sihaiwater.83','12']]);
a.equal(walk(send,'random_relation').length,1);
a.equal(get(get(get(send,'random_relation'),'limit'),'sh_warning_link'),'yes');
for(const k of ['has_resource','resource_income_compare','has_policy_flag','fleet_power','any_owned_planet','has_intel','sh_provisions','is_crisis_faction'])a.equal(walk(send,k).length,0,k);
for(const n of [83,84,85,86,87])for(const k of ['is_crisis_faction','is_country_type','every_country','random_country'])a.equal(walk(byID(n),k).length,0,k);
const live=get(triggers,'sh_sos_live');
a.deepEqual(get(live,'from').map(x=>x[0]),['has_country_flag','has_country_flag','sh_warning_link']);
const durations=Object.fromEntries(walk([...effects,...events],'set_timed_country_flag').map(x=>[get(x,'flag'),+get(x,'days')]));
const days=b=>+get(walk(b,'country_event')[0],'days');
a(durations.sh_sos_lock>durations.sh_sos_live);
a.equal(durations['sh_sos_to@prev'],durations.sh_sos_live);
a.equal(durations.sh_ward_pending,durations['sh_ward_from@from']);
a.equal(days(body(83)),20);
a(days(send)+days(body(83))<durations.sh_sos_live);
a(days(body(83))<durations.sh_ward_pending);
a(days(open)+days(body(85))<durations.sh_ward_track);
a(days(body(85))<durations.sh_ward_first);
a.equal(durations.sh_ward_load,720);
a.equal(durations.sh_ward_lock,3600);
a.equal(walk(effects,'set_policy').length,1);
a.deepEqual(walk(effects,'set_policy')[0].map(x=>x[2]),['refugees','refugees_allowed','yes']);
a.equal(get(get(get(body(83),'if'),'limit'),'sh_asylum_possible'),'yes');
a.equal(get(get(get(body(84),'if'),'limit'),'sh_asylum_possible'),'yes');
a.equal(get(get(get(body(84),'if'),'if'),'sh_choose_asylum'),'yes');
a.equal(get(get(get(get(body(84),'if'),'if'),'limit'),'sh_sos_corroborated'),'yes');
a.equal(walk(body(84),'remove_country_flag')[0],'sh_ward_pending');
for(const [f,k] of [['sihai','sh_reopen'],['sihai_interrupt','sh_displace']])a.equal(get(get(parse('common/scripted_effects/'+f+'.txt'),k),'sh_clear_shelter_review'),'yes');
a.equal(get(body(87),'sh_clear_shelter_review'),'yes');
const baseline=()=>({
    level:4,ai:true,multi:false,speaker:true,host:true,war:false,danger:false,deficit:false,
    contact:true,link:true,source:true,encounter:true,fx:new Set(),flags:new Set(),
    peer:new Set(['sh_sos_live','sh_sos_to@root','sh_sos_named@from.species']),rights:'citizenship_limited',species:true,citizen:true,can:true,permitted:true,
    opinion:20,food:700,energy:700,consumer_goods:700,flow:{food:8,energy:8,consumer_goods:8},
    free_housing:200,free_jobs:5,planet_stability:55,is_controlled_by:true,hostile:false,
    ownsPlanet:true,relativeFleet:1,economicPower:1,attackerIdentity:'unknown',
    is_ai:true,sh_speaker:true,sh_active:true,is_multiplayer:false,
    sh_early:false,sh_middle:true,sh_late:false
});
const cmp=(n,o,v)=>o==='>'?n>v:o==='<'?n<v:o==='>='?n>=v:o==='='?n===v:false;
function query(s,terms,peer=false){
 const test=([k,op,v])=>{
  const bool=x=>{a(['yes','no'].includes(v),k);return !!x===(v==='yes')};
  if(k==='OR'||k==='NOR')return v.some(test)===(k==='OR');
  if(k==='NOT'||k==='AND')return v.every(test)===(k==='AND');
  if(k==='from')return query(s,v,true);
  if(k==='exists'){if(v==='species')return s.species;a.equal(v,'from');return s.source}
  if(k==='from.species')return s.species&&v.every(test);
  if(k==='has_citizenship_type'){a.equal(get(v,'country'),'root');return get(v,'type')===s.rights}
  if(k==='is_robotic')return bool(s.robot);
  if(k==='root')return v.every(test);
  if(k==='has_trait'){a.equal(v,'trait_hive_mind');return !!s.hive}
  if(k==='has_policy_flag'&&v==='robots_allowed')return !!s.robotsAllowed;
  if(k==='has_country_flag')return (peer?s.peer:s.flags).has(v);
  if(k==='sh_warning_link')return bool(s.link&&s.contact);
  if(k==='sh_speaker'||k==='sh_active')return bool(s.ai&&!s.multi&&s.speaker&&s.host);
  if(k==='is_difficulty')return cmp(s.level,op,+v);
  if(k==='has_policy_flag')return v==='refugees_only_citizens'?s.citizen:v==='refugees_allowed'&&!s.citizen;
  if(k==='can_change_policy'){a.equal(v,'refugees');return s.can}
  if(k==='can_set_policy'){a.equal(get(v,'policy'),'refugees');a.equal(get(v,'option'),'refugees_allowed');return s.permitted}
  if(k==='has_resource'||k==='resource_income_compare'){
     const isStock=k==='has_resource',resource=get(v,isStock?'type':'resource');
     a.equal(v[1][0],isStock?'amount':'value');
     const n=(isStock?s:s.flow)[resource];a(Number.isFinite(n));return cmp(n,v[1][1],+v[1][2]);
  }
  if(k==='any_owned_planet')return s.ownsPlanet&&v.every(test);
  if(k==='is_controlled_by'){a.equal(v,'owner');return s.is_controlled_by}
  if(k==='is_planet_class')return s.fx.has(v);
  if(['free_jobs','free_housing','planet_stability'].includes(k))return cmp(s[k],op,+v);
  if(k==='opinion'){a.equal(get(v,'who'),'from');return cmp(s.opinion,v[1][1],+v[1][2])}
  if(['has_commercial_pact','has_defensive_pact','is_in_federation_with'].includes(k)){a.equal(v,'from');return s.fx.has(k)}
  if(k==='factor')return true;
  if(triggers.some(t=>t[0]===k))return bool(get(triggers,k).every(test));
  if(k==='has_encountered_other_species')return bool(s.encounter);
  if(k==='is_at_war')return bool(s.war);
  if(k==='sh_special_danger')return bool(s.danger);
  if(k==='sh_deficit')return bool(s.deficit);
  if(k==='sh_free')return bool(!['sh_pace','sh_watch','sh_asking','sh_reset'].some(f=>s.flags.has(f)));
  a(['is_xenophobe','is_gestalt','is_xenophile','is_pacifist','is_militarist','is_egalitarian','is_authoritarian','is_fanatic_egalitarian','is_fanatic_authoritarian','has_ai_expansion_plan','is_democratic_authority','sh_committed_build','is_under_colonization','has_orbital_bombardment','sh_late','sh_early','sh_middle'].includes(k),k);
  return bool(s[k]||s.fx.has(k));
 };
 return terms.every(test);
}
const can=s=>query(s,get(triggers,'sh_asylum_possible'));
function chance(s){
 if(!can(s))return null;
 const choices=get(open,'random_list');
 const w=choices.map(([n,,b])=>b.filter(t=>t[0]==='modifier').reduce((weight,[,,v])=>weight*(query(s,v)?+get(v,'factor'):1),+n));
 a(w.every(n=>Number.isFinite(n)&&n>0));
 return w[0]/(w[0]+w[1]);
}
const negatives={noSpecies:{species:false},unreported:{peer:new Set(['sh_sos_live','sh_sos_to@root'])},alreadyFull:{rights:'citizenship_full'},excluded:{rights:'citizenship_purge'},hive:{hive:true},robot:{robot:true},actor:{ai:false},multiplayer:{multi:true},invalid:{host:false},retired:{speaker:false},war:{war:true},danger:{danger:true},hungry:{deficit:true},low:{level:2},broken:{link:false},source:{source:false},noContact:{contact:false},expired:{peer:new Set(['sh_sos_to@root'])},wrong:{peer:new Set(['sh_sos_live'])},government:{is_gestalt:true},closed:{is_xenophobe:true},ineligible:{encounter:false},policy:{citizen:false},locked:{can:false},disallowed:{permitted:false},hostile:{opinion:-26},food:{food:300},energy:{energy:300},goods:{consumer_goods:200},housing:{free_housing:99},jobs:{free_jobs:0},stability:{planet_stability:39},control:{is_controlled_by:false},planet:{ownsPlanet:false},settling:{is_under_colonization:true},bombed:{has_orbital_bombardment:true},horizon:{level:5,sh_committed_build:true},noHistory:{level:6}};
for(const key of ['sh_ward_lock','sh_reset','sh_screen','sh_defend','sh_edge_gap','sh_hit_unknown','sh_alert_unknown','sh_asking','sh_watch','sh_diplomatic_review','sh_due','sh_observing','sh_cg_cost','sh_loss','sh_many_fronts'])negatives[key]={flags:new Set([key])};
for(const key of ['food','consumer_goods','energy'])negatives['negative_'+key]={flow:{...baseline().flow,[key]:-0.01}};
for(const [k,mod] of Object.entries(negatives)){
 const s={...baseline(),...mod};
 a.equal(can(s),false,k);
 a.equal(query(s,get(get(body(84),'if'),'limit')),false,k);
}
const strength=[];
for(const [ethic,sign] of [['egalitarian',1],['authoritarian',-1]]){
 const test=(fan,change={})=>chance({...baseline(),fx:new Set(['is_'+ethic,...(fan?['is_fanatic_'+ethic]:[])]),...change});
 const usual=test(false),strong=test(true);
 a(usual>0&&strong>0&&strong<1&&(strong-usual)*sign>0);
 for(const patch of [{war:true},{permitted:false},{ai:false},{free_jobs:0},{level:2},{level:6},{deficit:true}])
   a.equal(test(true,patch),null);
 strength.push({ethic,usual,strong});
}
const curves=[];
for(const level of [0,1,2,3,4,5,6])for(const stage of ['sh_early','sh_middle','sh_late'])for(const traits of [[],['is_authoritarian'],['is_pacifist','is_democratic_authority'],['is_egalitarian','is_xenophile'],['is_xenophobe']]){
 const s={...baseline(),level,sh_middle:false,[stage]:true,fx:new Set([...traits,'has_ai_expansion_plan'])};
 const ordinary=chance(s);s.flags=new Set(['sh_helped@from','sh_warned@from']);const past=chance(s);
 if(level<3||traits.includes('is_xenophobe'))a(ordinary===null&&past===null);
 else if(level===3)a(past===ordinary&&past>0);
 else if(level===6)a(ordinary===null&&past>0);
 else a(past>ordinary);
 curves.push({level,stage,traits,ordinary,past});
}
// Sender ticket and attention are distinct from the untrusted report.
let orders=0,admitted=0;
const warning=get(parse('common/scripted_triggers/sihai_warning.txt'),'sh_warnable');
a(get(warning,'NOR').some(([k,,v])=>k==='has_country_flag'&&v==='sh_inbox'));
for(const first of ['shelter','warning'])for(let delta=0;delta<=60;delta++){
 const s=baseline();
 const previous=body(first==='shelter'?83:33).find(([name,,v])=>name==='set_timed_country_flag'&&get(v,'flag')==='sh_inbox')[2];
 if(delta<+get(previous,'days'))s.flags.add('sh_inbox');
 // Shared inbox gate only. Independent valid contacts, no other locks.
 const next=first==='warning'?query(s,gate(83)):!get(warning,'NOR').some(([k,,v])=>k==='has_country_flag'&&s.flags.has(v));
 a.equal(next,delta>=30);orders++;admitted+=Number(next);
}
const stress=[];
for(const shock of [{},{free_jobs:0},{food:220,flow:{food:-4}},{consumer_goods:95,flow:{consumer_goods:-2}},{food:220}]){
 for(const end of [{},{free_jobs:0},{food:220,flow:{food:-4}},{consumer_goods:95,flow:{consumer_goods:-2}},{food:220}]){
 const cases=[shock,end].map(x=>({...baseline(),...x,citizen:false,flags:new Set(['sh_ward_track','sh_ward_first'])}));
 const result=cases.every((state,i)=>query(state,gate(85+i))&&query(state,get(get(body(85+i),'if'),'limit')));
 const pressure=x=>x.free_jobs===0||(x.food<300&&x.flow?.food<-1)||(x.consumer_goods<200&&x.flow?.consumer_goods<-1);
 a.equal(result,Boolean(pressure(shock)&&pressure(end)));
 for(const v of [{war:true},{danger:true},{citizen:true},{multi:true},{ai:false},{flags:new Set()}])a(!query({...cases[1],...v},gate(86)));
 stress.push(result);
 }}
const {weights}=require('./phase.cjs');
const budgets=[2220,2320,2420].map(year=>{
 const s={year,mid:2300,end:2400,room:true,energy:true,minerals:true,rivals:1,level:4,nomad:false,treaties:true,cover:false,open:true,civics:[],character:['is_democratic_authority']};
 const plain=weights({...s,history:[]}),after=weights({...s,history:['sh_ward_load']});
 a(plain.home<after.home&&after.hold>0);return {year,plain,after};
});
// Annual assessment only. The table uses the on-disk sequence and assumes one
// candidate orbiting fleet. Valid contacts and no additional neighbors.
const current=get(parse('common/scripted_triggers/sihai_context.txt'),'sh_crisis_here');
const planet=get(get(get(current,'OR'),'any_owned_colony'),'planet');
a.deepEqual(planet.map(x=>x[0]),['has_orbital_bombardment','any_fleet_in_orbit']);
const orbit=get(planet,'any_fleet_in_orbit');
a.deepEqual(orbit.map(x=>x[0]),['is_in_sensor_range_of_country','is_cloaked','exists','owner']);
a.deepEqual(get(orbit,'owner').map(x=>x[0]),['has_communications','is_hostile','is_crisis_faction']);
let spaceCases=0,annualAlarms=0;
for(let n=0;n<128;n++){
 const [bomb,seen,cloak,owned,met,hostile,crisis]=Array.from({length:7},(_,i)=>!!(n&(1<<i)));
 const facts={has_orbital_bombardment:bomb,is_in_sensor_range_of_country:seen,is_cloaked:cloak,exists:owned,has_communications:met,is_hostile:hostile,is_crisis_faction:crisis};
 const evaluate=([k,,v])=>{
   if(k==='owner'||k==='any_fleet_in_orbit')return v.every(evaluate);
   a(Object.hasOwn(facts,k));if(k==='is_crisis_faction')a(seen&&!cloak&&met&&owned);
   if(k==='exists')a.equal(v,'owner');
   if(['is_in_sensor_range_of_country','is_hostile','has_communications'].includes(k))a.equal(v,'root');
   return facts[k]===(v!=='no');
 };
 let alarm=planet.every(evaluate);
 a.equal(alarm,bomb&&seen&&!cloak&&owned&&met&&hostile&&crisis);
 annualAlarms+=Number(alarm);spaceCases++;
}
console.log(JSON.stringify({spaceCases,annualAlarms,strength,scope:'Static checks and parsed condition models. No movement of refugees, no inference of observed acceptance frequencies. Inbox checks hold all other locks open.',durations,negatives:Object.keys(negatives),orders,admitted,stress,curves,budgets},null,2));
