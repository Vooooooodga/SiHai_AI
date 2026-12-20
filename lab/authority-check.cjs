'use strict';
// Independent favorable opportunities per column, no actual game orders.
// Evaluate the direct actor conditions instead of assuming sh_speaker everywhere.
const a=require('node:assert/strict');
const {parse,get}=require('./syntax.cjs');
const defs=['','_source','_passage','_context','_line','_security','_shelter']
 .flatMap(f=>parse('common/scripted_triggers/sihai'+f+'.txt'));
const keys=['sh_active','sh_can_ask','sh_update_channel','sh_cooperate','sh_gate_actor',
 'sh_may_call','sh_watch_budget','sh_local_work','sh_line_country'];
const pilots=['default','player','multiplayer','unregistered','retired','marauder_raiders',
 'dormant_marauders','gray_goo','fallen_empire','gate_builders','swarm','extradimensional','subject','nomad','inward','purifier',
 'devourer','terminator','scorched','hive_scorched','perpetual_hunger','despoiler','hive',
 'machine','ineligible_terminator','worker_coop'];
// 4.6.2 native scripted predicate results are inputs. This model does not
// decide which ethics, authorities and civics can actually coexist.
const excluded=['purifier','devourer','terminator','scorched','hive_scorched','perpetual_hunger'];
const outside=['player','multiplayer','unregistered','retired','marauder_raiders','dormant_marauders','gray_goo','fallen_empire','gate_builders','swarm','extradimensional'];
function evaluate(k,id,options={}){
 const rich=k==='sh_watch_budget';
 const balance={minerals:rich?12:-10,energy:20,food:5,...options.net};
 const stock={energy:1200,minerals:650,alloys:160,influence:260,trade:240,food:560,...options.stock};
 const flags=new Set(['sh_start','sh_loss','sh_home','sh_helped@root',...(options.add||[])]);
 if(['sh_update_channel','sh_cooperate'].includes(k))for(const f of ['sh_report','sh_source@root','sh_spare'])flags.add(f);
 if(id==='unregistered')flags.delete('sh_start');
 if(id==='retired')flags.add('sh_retired');
 for(const f of options.remove||[])flags.delete(f);
 const civic={inward:'civic_inwards_perfection',purifier:'civic_fanatic_purifiers',
  devourer:'civic_hive_devouring_swarm',terminator:'civic_machine_terminator'}[id];
 const state={
  is_multiplayer:id==='multiplayer',is_ai:id!=='player',is_subject:id==='subject',
  is_nomadic:id==='nomad',is_homicidal:excluded.includes(id),
  is_unfriendly:id==='despoiler'||excluded.slice(0,5).includes(id),
  is_gestalt:['devourer','hive_scorched','machine','hive','terminator'].includes(id),
  is_genocidal_infernal:['scorched','hive_scorched'].includes(id),has_borders_trigger:true,
  sh_special_danger:false,sh_runway_short:false,is_at_war:false,has_federation:false,
  sh_early:true,sh_late:false,has_ai_expansion_plan:false,is_running_espionage_operation:false,
  country_uses_bio_ships:false,is_xenophile:false,is_pacifist:false,is_megacorp:false,
  is_militarist:false,is_xenophobe:false,...options.state
 };
 const compare=(v,op,n)=>{a(['<','>','='].includes(op));a(Number.isFinite(v));
    return op==='<'?v<+n:op==='>'?v>+n:v===+n};
 const walk=rules=>rules.every(test);
 function test([name,op,v]){
  if(name==='is_difficulty')return compare(options.level??5,op,v);
  if(name==='used_naval_capacity_percent')return compare(.6,op,v);
  a.equal(op,'=');
  if(name==='AND')return walk(v);
  if(name==='OR')return v.some(test);
  if(name==='NOR')return !v.some(test);
  if(name==='NOT')return !walk(v);
  if(name==='is_country_type')return v==='default'&&!outside.slice(4).includes(id);
  if(name==='has_country_flag')return flags.has(v);
  if(name==='has_civic'||name==='has_valid_civic')return civic===v||
    (id==='ineligible_terminator'&&name==='has_civic'&&v==='civic_machine_terminator');
  if(name==='has_resource'||name==='has_monthly_income'){
    const money=name==='has_resource',store=money?stock:balance;
    const [,cmp,amount]=v.find(([field])=>field===(money?'amount':'value'));
    return compare(store[get(v,money?'type':'resource')],cmp,amount);
  }
  if(name==='has_policy_flag')return v==='diplo_stance_expansionist';
  if(name==='can_change_policy')return options.unlocked!==false;
  if(name==='can_set_policy'){a.equal(get(v,'option'),'diplo_stance_cooperative');return options.allowed!==false}
  if(name==='opinion')return false;
  if(name==='has_intel')return !!options.intel;
  if(name==='sh_sensitive_link')return !!options.burned;
  if(name==='sh_disputed')return !!options.disputed;
  if(name==='any_active_first_contact'||name==='any_envoy')return false;
  if(v==='root'){
    const answers={has_communications:options.comm!==false,has_rival:!!options.rival,
      is_neighbor_of:true,is_same_value:false,is_hostile:false,has_commercial_pact:false,
      has_defensive_pact:false};
    a(Object.hasOwn(answers,name),name);return answers[name];
  }
  a(['yes','no'].includes(v),name);
  const result=Object.hasOwn(state,name)?state[name]:walk(get(defs,name));
  return result===(v==='yes');
 }
 return walk(get(defs,k));
}
const table={};let count=0;
for(const id of pilots){
 const row=Object.fromEntries(keys.map(k=>[k,evaluate(k,id)]));table[id]=row;
 const active=!outside.includes(id),contact=active&&!excluded.includes(id)&&!['inward','nomad','subject'].includes(id);
 a.deepEqual(Object.values(row),[active,contact,contact,contact&&id!=='despoiler',
  contact&&id!=='ineligible_terminator',contact&&!['machine','hive'].includes(id),
  active&&id!=='subject',active&&id!=='nomad',active&&!['subject','nomad'].includes(id)],id);
 count+=keys.length;
}
const probes=[
 ['sh_can_ask',{add:['sh_pace']},false],['sh_can_ask',{add:['sh_out']},false],
 ['sh_update_channel',{add:['sh_pace']},true],['sh_update_channel',{add:['sh_watch']},true],
 ['sh_update_channel',{add:['sh_asking']},false],['sh_update_channel',{add:['sh_reset']},false],
 ['sh_update_channel',{remove:['sh_source@root']},false],
 ...[{comm:false},{intel:true},{burned:true},{rival:true},{state:{is_at_war:true}}].map(v=>['sh_update_channel',v,false]),
 ...[{allowed:false},{unlocked:false},{disputed:true},{add:['sh_commit']},{add:['sh_caution']},
  {add:['sh_edge_gap']},{state:{sh_runway_short:true}}].map(v=>['sh_cooperate',v,false]),
 ['sh_watch_budget',{stock:{alloys:99}},false],
 ['sh_watch_budget',{stock:{alloys:99},state:{country_uses_bio_ships:true}},true],
 ['sh_watch_budget',{stock:{food:300},state:{country_uses_bio_ships:true}},false],
 ['sh_local_work',{stock:{minerals:150}},false],['sh_line_country',{level:1},false],
 ['sh_gate_actor',{state:{has_borders_trigger:false}},false],
 ['sh_may_call',{add:['sh_pace']},false]
];
for(const [k,opts,expected] of probes)a.equal(evaluate(k,'default',opts),expected,JSON.stringify([k,opts]));
console.log(JSON.stringify({scope:'Offline actor predicates with separate favorable contexts. Not a legal empire generator, full event or orders.',count,probes,table},null,2));
