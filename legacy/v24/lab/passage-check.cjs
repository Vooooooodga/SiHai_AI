'use strict';
// Restricted evaluator: native diplomacy/status predicates are inputs.
// No fleet, path, expiry scheduler or random-number generator is emulated.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const all=(xs,key)=>xs.flatMap(([k,,v])=>[...(k===key?[v]:[]),...(Array.isArray(v)?all(v,key):[])]);
const tr=key=>parse('common/scripted_triggers/sihai'+key+'.txt');
const data=tr('_passage'),fx=parse('common/scripted_effects/sihai_passage.txt');
const events=parse('events/sihai_passage.txt');
const event=id=>events.find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+id)[2];
const defs=[...data,...tr(''),...tr('_warning'),...tr('_external')];
const special=new Set(['sh_disputed','sh_sensitive_link','sh_deficit']);
const getFlag=(code,side)=>side.flags.includes(code);
const blank=()=>({flags:['sh_start'],civics:[],is_ai:true,is_country_type:'default',is_multiplayer:false,
 is_subject:false,is_homicidal:false,is_nomadic:false,has_borders_trigger:true,is_genocidal_infernal:false,
 is_neighbor_of:true,has_communications:true,has_defensive_pact:false,is_in_federation_with:false,is_at_war:false,
 is_at_war_with:false,is_hostile:false,has_rival:false,sh_sensitive_link:false,sh_disputed:false,sh_deficit:false,
 is_harming_relations_with:false,has_truce:false,has_closed_borders:true,can_control_access_for:true,opinion:-5,stock:200,energy:2});
function input(){
 const r=blank();r.flags.push('sh_first@from','sh_notice');
 return {r,p:blank(),level:4,exists:true};
}
function allowed(x,name='sh_gate_option'){
 const group=(xs,s)=>xs.every(t=>test(t,s));
 function test([k,op,v],s){
  if(k==='OR')return v.some(t=>test(t,s));
  if(k==='NOR')return !v.some(t=>test(t,s));
  if(k==='NOT')return !group(v,s);
  if(k==='AND')return group(v,s);
  if(k==='root')return group(v,x.r);
  if(k==='from')return group(v,x.p);
  if(k==='exists'){a.equal(v,'from');return x.exists;}
  if(k==='is_same_value'){a.equal(v,'root');return s===x.r;}
  if(k==='has_country_flag')return getFlag(v,s);
  if(k==='is_difficulty'){a.equal(op,'>');return x.level>+v;}
  if(k==='has_valid_civic'||k==='has_civic')return s.civics.includes(v);
  if(k==='opinion'){a.deepEqual(v[0],['who','=','from']);a.equal(v[1][1],'<');return s.opinion<+get(v,'value');}
  if(k==='has_resource'){a.equal(get(v,'type'),'energy');a.equal(v[1][1],'>');return s.stock>+get(v,'amount');}
  if(k==='resource_income_compare'){a.equal(get(v,'resource'),'energy');a.equal(v[1][1],'>');return s.energy>+get(v,'value');}
  if(k.startsWith('sh_')&&!special.has(k)){
    a(['yes','no'].includes(v),k);
    return group(get(defs,k),s)===(v==='yes');
  }
  a(Object.hasOwn(s,k),k);
  if(k==='is_country_type')return s[k]===v;
  if(special.has(k)&&k!=='sh_deficit'){a.equal(get(v,'PEER'),'prev');return s[k];}
  if(v==='yes'||v==='no')return s[k]===(v==='yes');
  a(['root','prev','from'].includes(v),k);return s[k];
 }
 return group(get(data,name),x.r);
}
let matrices=0,eligible=0;
for(let i=0;i<7;i++)for(let m=0;m<4096;m++){
 const b=idx=>!!(m&1<<idx);
 const x=input(),{r,p}=x;x.level=i;
 r.has_closed_borders=b(0);p.has_closed_borders=b(1);
 r.can_control_access_for=b(2);x.exists=b(3);
 r.is_neighbor_of=b(4);r.is_at_war=b(5);
 if(b(6))r.flags.push('sh_pace');
 if(b(7))r.flags.push('sh_hit_unknown');
 if(b(8))r.flags.push('sh_recent_gate@from');
 r.has_communications=b(9);p.has_communications=b(10);r.sh_sensitive_link=b(11);
 const expect=i>=3&&b(0)&&(!b(1)||i>=4)&&b(2)&&b(3)&&b(4)&&!b(5)&&!b(6)&&!b(7)&&!b(8)&&b(9)&&b(10)&&!b(11);
 const actual=allowed(x);a.equal(actual,expect,'matrix '+i+' '+m);
 matrices++;eligible+=Number(actual);
}
a(eligible>0);
let exclusions=0;
const deny=x=>{a(!allowed(x));exclusions++;};
for(const role of ['r','p']){
 for(const key of ['is_multiplayer','is_subject','is_homicidal','is_nomadic','is_genocidal_infernal']){
    const x=input();x[role][key]=true;deny(x);
 }
 for(const key of ['is_ai','has_borders_trigger','has_communications']){
    const x=input();x[role][key]=false;deny(x);
 }
 for(const flag of ['sh_reset','sh_retired']){
    const x=input();x[role].flags.push(flag);deny(x);
 }
 for(const k of ['civic_fanatic_purifiers','civic_machine_terminator','civic_hive_devouring_swarm','civic_inwards_perfection']){
    const x=input();x[role].civics=[k];deny(x);
 }
 for(const type of require('./types-462.json').types.filter(t=>t!=='default')){
    const x=input();x[role].is_country_type=type;deny(x);
 }
}
for(const flag of ['sh_gate_rest','sh_asking','sh_watch','sh_listening','sh_observing','sh_ward_pending','sh_commit','sh_diplomatic_review','sh_hit_raid','sh_hit_crisis','sh_fire_raid','sh_fire_crisis','sh_alarm','sh_edge_gap','sh_hazard','sh_defend','sh_former@from','sh_alert_unknown']){
 const x=input();x.r.flags.push(flag);deny(x);
}
for(const s of ['sh_start','sh_first@from','sh_notice']){
 const x=input();x.r.flags=x.r.flags.filter(t=>t!==s);deny(x);
}
for(const k of ['is_harming_relations_with','has_truce','is_in_federation_with','sh_disputed','is_hostile','has_rival','is_at_war_with','sh_deficit']){
 const x=input();x.r[k]=true;deny(x);
}
let money=0;
for(const op of [-51,-50,0])for(const stock of [100,100.1,400,400.1])for(const income of [-2,0,1]){
 const x=input();Object.assign(x.r,{stock,energy:income,opinion:op});
 a.equal(allowed(x),op>=-50&&stock>100&&(income>0||stock>400));money++;
}
const grant=get(fx,'sh_grant_entry');
a.deepEqual(all(fx,'set_closed_borders'),[[['who','=','from'],['status','=','no']]]);
a.equal(grant[2][0],'set_closed_borders');
for(const key of ['establish_communications','set_policy','add_opinion_modifier','create_fleet','add_resource','add_modifier','forced','any_country','every_country','set_variable','every_relation'])a.equal(all([...events,...fx,...data],key).length,0,key);
const review=get(get(fx,'sh_gate_invite'),'if');
a.equal(get(get(review,'limit'),'sh_gate_option'),'yes');
a.equal(get(get(get(get(event(90),'immediate'),'if'),'limit'),'sh_gate_option'),'yes');
for(const pairing of [[review,90,36],[grant,91,30],[event(91),92,60]]){
 const [tree,id,delay]=pairing;
 const seq=all(tree,'country_event');a.equal(seq.length,1);
 a.deepEqual(seq[0],[['id','=','sihaiwater.'+id],['days','=',String(delay)],['scopes','=',[['from','=','from']]]]);
}
a.equal(all(event(92),'country_event').length,0);
for(const id of [90,91,92])a.equal(get(get(event(id),'trigger'),'sh_active'),'yes');
for(const f of ['sihai','sihai_interrupt'])a.equal(all(parse('common/scripted_effects/'+f+'.txt'),'sh_gate_cancel').length,1);
const times=Object.fromEntries(all([...fx,...events],'set_timed_country_flag').map(x=>[get(x,'flag'),+get(x,'days')]));
a.deepEqual(times,{sh_gate_due:45,sh_pace:90,'sh_recent_gate@from':720,sh_gate_review:110,sh_gate_rest:360,sh_gate_single:70,sh_gate_return:70,'sh_mutual@from':1080,'sh_unreturned@from':1080});
console.log(JSON.stringify({scope:'Passage script truth table. Native legality and historical timers supplied. Does not estimate in-game probabilities.',matrices,eligible,exclusions,money,times},null,2));
