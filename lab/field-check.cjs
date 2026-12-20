'use strict';
// Evaluate the declared check order with Boolean scope probes. No engine effects.
const assert=require("node:assert/strict"),{get,parse}=require("./syntax.cjs");
const ev=parse("events/sihai_field.txt").find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.16')[2];
const checks=get(ev,"immediate").filter(([k])=>k==="if"||k==="else_if").slice(0,-1);
const ef=parse("common/scripted_effects/sihai_field.txt"),begin=get(ef,"sh_begin_inquiry");
const days=Object.fromEntries(begin.filter(([k])=>k==='set_timed_country_flag').map(([,,v])=>[get(v,'flag'),+get(v,'days')]));
const step=+get(get(begin,'country_event'),'days');
assert(step===30&&days.sh_watch===days['sh_case@from']&&days.sh_spent>days.sh_watch);
const recheck=get(get(ev,'immediate').at(-1)[2],'country_event');
assert.equal(+get(recheck,'days'),step);
assert.equal(get(get(recheck,'scopes'),'from'),'from');
assert.equal(get(recheck,'id'),'sihaiwater.16');
const branch=env=>{
 function test([k,op,v]){
   if(k==='NOT')return !v.every(test);
   if(k==='has_country_flag')return !!env[v];
   if(k==='has_intel'){assert.equal(get(v,'intel'),'relative_fleet');return env.fresh}
   assert(k in env,k);
   return env[k]===(v==='yes');
 }
 const b=checks.find(([,,t])=>get(t,'limit').every(test));
 if(!b)return 'wait';
 const block=b[2];
 const name=block.find(([k])=>k==='log')?.[2];
 if(name)return JSON.parse(name).replace("SIHAI CLOSED ","");
 const [field]=block[1];
 if(field==='sh_wait_for_result')return 'await existing';
 if(field==='sh_closed_with_intel')return 'assess';
 if(field==='if')return get(get(block[1][2],'set_timed_country_flag'),'flag');
 throw Error(field)
};
const terms=['sh_valid_case','fresh','sh_horizon','sh_own_operation','sh_gathering','sh_watch_budget','sh_assigned','sh_field','sh_dispatch','sh_staff_case'];
const outcomes={};
for(let i=0;i<2**terms.length;i++){
 const e=Object.fromEntries(terms.map((t,j)=>[t,!!(i&(1<<j))]));
 const outcome=branch(e);
 const expected=!e.sh_valid_case?'new circumstances':e.fresh?'assess':!e.sh_horizon?(e.sh_own_operation?'await existing':'horizon'):
    e.sh_own_operation?'sh_gathering':e.sh_gathering?'operation no longer observed':
    !e.sh_watch_budget?'changed costs':e.sh_assigned?'sh_field':e.sh_field?'envoy reassigned':
    !e.sh_dispatch?'no assignment':!e.sh_staff_case?'competing assignment':'wait';
 assert.equal(outcome,expected);
 outcomes[outcome]=(outcomes[outcome]||0)+1;
}
const cutoff=t=>Math.ceil(t/step)*step;
assert.equal(cutoff(days.sh_dispatch),150);
assert.equal(cutoff(days.sh_horizon),540);
assert(days.sh_watch>cutoff(days.sh_horizon));
console.log(JSON.stringify({scope:'abstract branch priorities from live script, Boolean native inputs',cases:2**terms.length,step,days,outcomes},null,2));
const ops=get(parse('common/ai_espionage/operations/sihai.txt'),'sihai_collect');
const strategy=get(parse('common/ai_espionage/spynetworks/sihai.txt'),'sihai_border_inquiry');
const network=parse('common/scripted_triggers/sihai_network.txt');
const gate=get(network,'sh_ready_operation');
assert.equal(get(gate,'sh_network_case'),'yes');
assert.equal(get(gate,'is_running_espionage_operation'),'no');
assert.equal(get(gate,'exists'),'leader');
assert.equal(get(gate,'has_available_spy_power'),'10');
assert.equal(get(get(get(ops,'weight'),'modifier'),'sh_ready_operation'),'yes');
assert.equal(get(get(ops,'weight'),'base'),'0');
assert.equal(get(get(get(strategy,'network_weight'),'modifier'),'sh_network_case'),'yes');
assert.equal(get(get(strategy,'network_weight'),'base'),'0');
assert.equal(get(get(strategy,'strategy_weight'),'base'),'0');
assert.deepEqual(get(strategy,'operations').map(([k])=>k),['operation_gather_information']);
assert.equal(get(get(get(strategy,'operations'),'operation_gather_information'),'operation_policy'),'sihai_collect');
