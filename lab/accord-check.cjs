'use strict';
const a=require('node:assert/strict'),{parse,get,read}=require('./syntax.cjs'),{setup}=require('./accord.cjs');
const hooks=parse('common/on_actions/sihai.txt').concat(parse('common/on_actions/sihai_accord.txt'));
for(const [key,n] of Object.entries({on_monthly_pulse_country:142,on_fleet_detected:150,on_ruler_removed:154,on_commercial_pact_broken:155})){
 a.equal(hooks.filter(t=>t[0]===key).flatMap(t=>get(t[2],'events')).filter(t=>t[0]==='sihaiwater.'+n).length,1);
}
const all=['common/scripted_triggers/','common/scripted_effects/','events/'].map(p=>read(p+'sihai_accord.txt')).join('\n');
a(!/\b(?:every_country|random_country|every_relation|every_fleet|any_owned_fleet|add_trust|add_resource|set_opinion|set_truce|make_special_trade|set_diplomacy_action_setting|end_rivalry|add_intel|declare_war)\b/.test(all));
a.equal(all.match(/set_closed_borders\s*=/g).length,1);
a(all.includes('set_closed_borders = { who = from status = no }'));
const defaults={marks:['start','helped@B']};
const open=(change={},bill='firm')=>{
 const m=setup({...change,a:{...defaults,...change.a}});m.begin(bill);return m
};
const finish=m=>{m.advance(310);a.equal(m.queue.length,0);for(const s of [m.A,m.B,m.C]){
 for(const k of ['access_out','access_in','access_promised','access_reply','access_confirm','access_observe','access_return','access_alone','stance_review','access_window'])a(!m.yes(s,k),k);
 a(s.hits.every((d,i)=>i===0||d>=90+s.hits[i-1]))
}return m};
const logs=m=>m.trace.map(t=>t[2]);
const record=m=>({sequence:m.trace,orders:m.orders,pace:{A:m.A.hits,B:m.B.hits}});
const trace={};
{
 const m=open();m.advance(19);m.fire(142);m.fire(143,m.B,m.A);
 m.advance(110);m.fire(145,m.A,m.C);a(!m.yes(m.A,'access_reply'));
 m.advance(121);a.equal(m.orders.length,0);m.advance(213);a.equal(m.orders.length,1);
 m.advance(230);m.detected();finish(m);
 a.deepEqual(m.orders,[[122,'A','open','B'],[214,'B','open','A']]);
 a.deepEqual(m.A.hits,[12,122]);a.deepEqual(m.B.hits,[109,214]);
 a(m.yes(m.A,'access_both@B'));a(m.yes(m.A,'access_used@B'));a(!m.yes(m.A,'access_one@B'));
 trace.mutual=record(m);
 m.advance(1120);a(!m.yes(m.A,'access_used@B'));a(m.yes(m.A,'access_both@B'));m.advance(1720);a(!m.yes(m.A,'access_both@B'));
}
for(const [name,tickets,n,last] of [['decline',[0,0,.63],0,'declined no blame'],['silence',[0,0,.99],0,'proposal expired'],['renege',[0,0,0,.99],1,'unilateral no attribution'],['reciprocate',[0,0,0,0],2,'mutual without sighting']]){
 const m=finish(open({draws:tickets}));a.equal(m.orders.length,n,name);a(logs(m).includes(last),name);
 a.equal(m.yes(m.A,'access_one@B'),n===1);a(!m.yes(m.A,'access_used@B'));trace[name]=record(m);
}
const interrupted={};
for(const [name,day,fn,n] of [
 ['first_vacancy',100,m=>m.fire(154,m.A),0],
 ['second_vacancy',145,m=>m.fire(154,m.B),1],
 ['revoked',150,m=>m.fire(154,m.A),1],
 ['pact',125,m=>m.fire(155,m.B,m.A),1],
 ['unrelated',125,m=>m.fire(155,m.B,m.C),2],
 ['handoff',120,m=>m.A.is_ai=false,0],
 ['senderWar',115,m=>{m.A.is_at_war=true;m.cancel(m.A)},0],
 ['partnerWar',180,m=>{m.B.is_at_war=true;m.cancel(m.B)},1],
 ['old_treaty',115,m=>{m.A.has_commercial_pact=false;m.A.has_research_agreement=true},0],
 ['capacity',119,m=>m.A.stock.energy=10,0],
 ['danger',187,m=>m.B.sh_special_danger=true,1],
 ['receiverGone',155,m=>m.B.is_ai=false,1],
 ['spyEvidence',182,m=>m.B.sh_sensitive_link=true,1],
 ['accessLost',150,m=>m.B.can_control_access_for=false,1],
 ['contactLost',107,m=>m.B.has_communications=false,0],
 ['refusalLater',255,m=>m.B.has_closed_borders=true,2],
 ['newTask',202,m=>m.add(m.B,'watch',90),1],
 ['noAck',119,m=>m.A.ignore=true,1],
 ['noEffect',201,m=>m.B.ignore=true,2],
 ['oldReport',95,m=>m.add(m.B,'deferred',30),0],
 ['cooldown',90,m=>m.add(m.B,'pace',60),0],
 ['incoming',110,m=>m.add(m.A,'pace',90),0],
 ['incomplete',100,m=>m.A.flags.delete('sh_access_trade'),0]
]){
 const m=open();m.advance(day);fn(m);finish(m);a.equal(m.orders.length,n,name);
 a.equal(m.yes(m.A,'access_both@B'),name==='unrelated',name);
 a(!m.yes(m.A,'access_used@B'));interrupted[name]=[n,logs(m).at(-1)];
}
for(const p of [{is_cloaked:true},{is_disabled:true},{is_in_sensor_range_of_country:false},{solar_system:{is_within_borders_of:false}},{is_ship_class:'shipclass_military'},{owner:null}]){
 const m=open();m.advance(135);m.detected(p);finish(m);a(!m.yes(m.A,'access_used@B'))
}
{
 const m=open({third:true});m.advance(217);m.detected({},m.C);a(!m.yes(m.A,'access_seen'));m.detected({is_ship_class:'shipclass_constructor'});finish(m);a(m.yes(m.A,'access_used@B'));
 const x=open({third:true,c:{is_ai:false},draws:[0,.999]});finish(x);a(x.orders.every(t=>!t.includes('C')));
}
for(const side of ['a','b'])for(const change of [{is_ai:false},{is_multiplayer:true},{is_country_type:'fallen_empire'},{is_nomadic:true},{is_subject:true},{is_homicidal:true},{is_genocidal_infernal:true},{has_borders_trigger:false},{is_unfriendly:true},{civics:['civic_inwards_perfection']},{civics:['civic_machine_terminator']},{marks:['retired','start']},{marks:[]}]){
 const m=finish(open({[side]:change}));a.equal(m.orders.length,0);a.equal(m.packets.length,1)
}
const variants={
 mercantile:['firm',{marks:['start','open_trade']},'mercantile'],
 cooperative:['pact',{marks:['start','ally_fighting'],has_federation:true},'cooperative'],
 expansionist:['site',{marks:['start','frontier_fit','scout'],stance:'diplo_stance_cooperative',ai_colonize_plans:2,sh_frontier:true,has_ai_expansion_plan:true},'expansionist']
};
for(const [k,[bill,base,target]] of Object.entries(variants)){
 const run=c=>finish(open({a:{...base,...c},b:{has_closed_borders:false}},bill));
 const m=run({});a.deepEqual(m.orders,[[12,'A','stance','diplo_stance_'+target]]);
 a(logs(m).includes('same stance at review'));trace[k]=record(m);
 for(const patch of [{can_change_policy:false},{can_set_policy:false},{forbidden:'diplo_stance_'+target},{is_ai:false},{is_subject:true},{is_at_war:true},{marks:[...base.marks,'commit']},{marks:[...base.marks,'access_lock']},{marks:[...base.marks,'observing']}]){
  a.deepEqual(run(patch).orders,[],k)
 }
 const failed=run({ignore:true});a(logs(failed).includes('stance unconfirmed'));a(!logs(failed).includes('same stance at review'));
}
const response={};let hidden=0;
for(let d=0;d<7;d++)for(const firstClosed of [false,true])for(const bill of ['firm','lab','site','pact'])for(const trait of ['none','is_xenophile','is_xenophobe'])for(const ticket of [.1,.50,.64,.9]){
 const cohort={is_difficulty:d,has_research_agreement:true,num_research_agreements:1,has_federation:true,ai_colonize_plans:1,sh_frontier:true,marks:['start','scout','helped@B']};
 const m=open({a:{...cohort,has_closed_borders:firstClosed},b:{...cohort,[trait]:true},draws:[0,0,ticket,.1]},bill);
 const poor=open({a:{...cohort,has_closed_borders:firstClosed},b:{...cohort,[trait]:true,stock:{energy:0},income:{minerals:-99}},draws:[0,0,ticket,.1]},bill);
 a.deepEqual(m.packets,poor.packets);a.deepEqual(m.draws,poor.draws);a.deepEqual(m.trace,poor.trace);
 hidden++;finish(m);finish(poor);a(!poor.orders.length);a(m.orders.length<=2);
 if(firstClosed&&d<4||d<2)a(!m.orders.length);
 const key=logs(m).at(-1);response[key]=(response[key]||0)+1;
}
a.equal(hidden,672);
// M2 used the same marker for both cases. M3 skips the draw if all options are blocked.
// Same local plan, same draw. Only the neighbor's public border setting changes.
function waitCase(closed,ticket){
 const research={has_research_agreement:true,num_research_agreements:1};
 const m=open({a:{...defaults,...research},b:{...research,has_closed_borders:closed},draws:[ticket]},'lab');
 const first=m.draws[0];if(first)a.equal(first.day,12);else a.equal(logs(m).at(-1),"no options");
 return {closed,ticket,weights:first?.weights??[],marker:logs(m).at(-1)}
}
const waits=[waitCase(false,.99),waitCase(true,.99),waitCase(true,.01)];
a.deepEqual(waits.map(x=>x.marker),['no options','wait','research offer']);
a.deepEqual(waits[0].weights,[]);
a.deepEqual(waits[1].weights,[0,0,0,40,35]);
a.deepEqual(waits[2].weights,waits[1].weights);
console.log(JSON.stringify({scope:'Offline event script with controlled game facts, scripted draws and mocked native responses. No game measured.',hidden,waits,trace,interrupted,response},null,2));
