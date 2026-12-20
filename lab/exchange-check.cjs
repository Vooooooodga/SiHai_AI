'use strict';
// Execute the shipped M3 predicates and event bodies. Inputs are invented, not telemetry.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs'),{setup}=require('./accord.cjs');
const hooks=['','_plan'].flatMap(s=>parse('common/on_actions/sihai'+s+'.txt'));
for(const [action,id] of [['on_fleet_detected',158],['on_branch_office_established',129],['on_branch_office_closed',130]]){
 a.equal(hooks.filter(t=>t[0]===action).flatMap(t=>get(t[2],'events')).filter(t=>t[0]==='sihaiwater.'+id).length,1);
}
const q={has_research_agreement:true,num_research_agreements:1,has_closed_borders:false};
const opened=(A={},B={},draws=[],others={})=>{
 const m=setup({a:{...q,...A},b:{...q,...B},draws,...others});m.begin('lab');return m
};
const has=(m,marker)=>m.trace.some(t=>t[2]===marker);
const record=m=>({sequence:m.trace,orders:m.orders,attentionDays:m.A.hits});
function done(m,day=310){
 m.advance(day);a.equal(m.queue.length,0);
 for(const s of [m.A,m.B,m.C]){
  a(s.hits.every((d,i)=>!i||d-s.hits[i-1]>=90));
  for(const k of s.flags.keys())a(!/^sh_(?:study_pending|study_seen|study_peer@|option_|access_used|access_both|helped|unreturned|decline@)/.test(k),k);
 }
 return m
}
const study=[],office=[],guards=[],rejected=[],depth=[],privacy={pairs:0};
{
 const m=opened();m.advance(45);m.fire(159,m.A,m.C);a(m.yes(m.A,'study_pending'));m.detected({},m.C);
 a(!m.yes(m.A,'study_seen'));m.detected();m.detected();
 a.equal(m.trace.filter(t=>t[2]==='civilian sighted during study').length,1);
 m.advance(116);a.equal(m.orders.length,0);done(m);
 a.deepEqual(m.orders,[[117,'A','stance','diplo_stance_cooperative']]);
 a.deepEqual(m.A.hits,[12,117]);a(has(m,'same stance at review'));
 a.deepEqual(m.packets.filter(t=>t[2]===159),[[12,117,159,'A','B']]);
 study.push(record(m))
}
for(const [name,patch] of Object.entries({
 fog:{is_in_sensor_range_of_country:false},cloaked:{is_cloaked:true},disabled:{is_disabled:true},
 warship:{is_ship_class:'shipclass_military'},outside:{solar_system:{is_within_borders_of:false}},
 lostLocation:{solar_system:null},lostOwner:{owner:null}
})){
 const m=opened();m.detected(patch);done(m);a(!m.orders.length&&has(m,'study no sighting'));rejected.push(name)
}
for(const [name,edit] of Object.entries({
 leader:m=>m.fire(154),war:m=>m.A.is_at_war=true,expansion:m=>m.A.has_ai_expansion_plan=true,
 subject:m=>m.B.is_subject=true,player:m=>m.B.is_ai=false,playerObserver:m=>m.A.is_ai=false,
 emergency:m=>m.A.sh_special_danger=true,shock:m=>m.add(m.A,'pact_shock'),
 lostContact:m=>m.B.has_communications=false,lostPact:m=>m.B.has_research_agreement=false,
 closedHere:m=>m.A.has_closed_borders=true,closedThere:m=>m.B.has_closed_borders=true,
 dispute:m=>m.A.sh_disputed=true,rival:m=>m.A.has_rival=true,hostile:m=>m.A.is_hostile=true,
 locked:m=>m.A.can_change_policy=false,illegal:m=>m.A.can_set_policy=false,
 costs:m=>m.A.stock.minerals=0,occupied:m=>m.add(m.A,'pace',90),
 mandate:m=>m.cancel(m.A),truce:m=>m.A.has_truce=true
})){
 const m=opened();m.advance(40);m.detected();m.advance(70);edit(m);done(m);a.equal(m.orders.length,0,name);
 guards.push([name,m.trace.filter(t=>t[0]===117||t[0]===70).map(t=>t[2])])
}
for(const [name,patch] of Object.entries({player:{is_ai:false},subject:{is_subject:true},nomad:{is_nomadic:true},
 fallen:{is_country_type:'fallen_empire'},purifier:{is_homicidal:true},uncontacted:{has_communications:false},
 terminator:{civics:['civic_machine_terminator']}})){
 const m=opened({},patch);done(m);a(!m.orders.length&&!has(m,'study started'),name);rejected.push(name)
}
for(let level=0;level<=6;level++){
 const simulate=(sight,day=360,cut=false)=>{
  const m=opened({is_difficulty:level});if(sight)m.detected({is_ship_class:'shipclass_constructor'});
  done(m,day);const first=m.orders.length;
  if(cut)m.B.has_research_agreement=false;
  m.begin('lab');done(m,day+310);return {first,all:m.orders.length,m}
 };
 const bare=simulate(false),visible=simulate(true),expired=simulate(false,580),broken=simulate(false,360,true);
 a.equal(visible.first,Number(level>=3));a.equal(bare.first,0);a.equal(bare.all,Number(level>=4));
 a.equal(expired.all,0);a.equal(broken.all,0);
 depth.push({level,visible:visible.first,absentNow:bare.first,threeChecks:bare.all,expired:expired.all,broken:broken.all});
 if(level===4)study.push(record(bare.m),record(expired.m))
}
{
 const m=opened({}, {},[0,.99],{third:true,c:q});m.detected({},m.B);done(m);
 a(m.yes(m.A,'science_twice@C')&&!m.yes(m.A,'science_twice@B'));a.equal(m.orders.length,0);
 m.C.has_research_agreement=false;m.advance(360);m.begin('lab');a(!m.orders.length);
 const noWrite=opened({ignore:true});noWrite.detected();done(noWrite);
 a(has(noWrite,'stance unconfirmed'));a(!has(noWrite,'same stance at review'));
 const held=opened({},{},[0,0,.99]);held.detected();done(held);a(has(held,'study held'));a(!held.orders.length)
}
for(const [name,edit,expect] of [
 ['none',()=>{},0],['recent',m=>m.fire(129,{},m.A),1],
 ['cooldown',m=>{m.fire(129,{},m.A);m.A.can_change_policy=false},0],
 ['closed',m=>{m.fire(129,{},m.A);m.fire(130,{},m.A)},0],
 ['lostPartner',m=>{m.fire(129,{},m.A);m.B.has_commercial_pact=false},0],
 ['expired',m=>{m.fire(129,{},m.A);m.advance(541)},0],
 ['decliningTrade',m=>{m.fire(129,{},m.A);m.A.income.trade=0},0]
]){
 const m=setup({a:q,b:q});edit(m);m.begin('firm');done(m,900);
 a.equal(m.orders.length,expect,name);if(expect)a.equal(m.orders[0][3],'diplo_stance_mercantile');
 office.push({name,...record(m)})
}
const culture=[];
for(const stance of ['neutral','is_xenophile','is_xenophobe']){
 let starts=0,switches=0;
 for(let i=0;i<100;i++){
  const patch=stance==='neutral'?{}:{[stance]:true},u=(i+.5)/100;
  const run=(peer,draws)=>{const m=opened(patch,peer,draws);m.detected();return done(m)};
  const poor={stock:{minerals:0,energy:0},income:{energy:-100},marks:['start','pace','observing','hazard']};
  for(const tickets of [[u,0,0],[0,0,u]]){
   const m=run({},tickets),n=run(poor,tickets);
   a.deepEqual(record(m),record(n));a.deepEqual(m.draws,n.draws);privacy.pairs++;
   if(tickets[0])starts+=Number(has(m,'study started'));else switches+=m.orders.length
  }
 }
 culture.push({stance,starts,switches})
}
for(const k of ['starts','switches'])a(culture[1][k]>culture[0][k]&&culture[0][k]>culture[2][k]);
const outcomes=[
 opened({has_closed_borders:true}),opened({}, {},[.99]),opened({can_change_policy:false}),
 opened({marks:['start','pace']}),opened({is_difficulty:1})
].map(m=>record(done(m)).sequence.at(-1)[2]);
a.deepEqual(outcomes,['no options','wait','no options','SIHAI REVIEW unavailable or lapsed','SIHAI REVIEW tier']);
console.log(JSON.stringify({scope:'M3 offline only. Enacted bills injected, observed callbacks, supplied policies, fixed draws and mocked native changes. Culture totals per 100 at each isolated decision. No game observations.',outcomes,depth,culture,privacy,study,office,guards,rejected},null,2));
