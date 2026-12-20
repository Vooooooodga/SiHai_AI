'use strict';
// Interpret only the supply rule. Unimplemented operations must fail the check.
const a=require('node:assert/strict'), {parse, get, read}=require('./syntax.cjs');
const trg=parse('common/scripted_triggers/sihai_supply.txt');
const fx=parse('common/scripted_effects/sihai_supply.txt');
const events=parse('events/sihai_supply.txt').filter(x=>x[0]=='country_event').map(x=>x[2]);
const ev=Object.fromEntries(events.map(e=>[get(e,'id'),e]));
const hooks=parse('common/on_actions/sihai.txt');
a.deepEqual(get(get(hooks,'on_tradition_picked'),'events').map(e=>e[0]),['sihaiwater.117']);
a.equal(get(get(hooks,'on_monthly_pulse_country'),'events').filter(e=>e[0]=='sihaiwater.116').length,1);
a.equal(get(get(parse('common/scripted_effects/sihai.txt'),'sh_reopen'),'sh_sup_forget'),'yes');
a(!/(?<!\\)\[Root\./.test(read('common/scripted_effects/sihai_supply.txt')));
const native='trade_conversion_default', consumer='trade_conversion_consumer_goods';
const opts={sh_active:true,is_gestalt:false,is_nomadic:false,is_at_war:false,is_subject:false,
 is_homicidal:false,is_worker_coop_empire:false,is_militarist:false,is_difficulty:4,
 sh_special_danger:false,sh_joint_alert:false,sh_committed_build:false,sh_late:false,sh_middle:false,
 adopt:true,unlocked:false,legal:true,free:true,policy:native,energy:74,trade:40,consumer_goods:.8,minerals:20,
 stocks:{energy:420,minerals:400,consumer_goods:92},converted:40,cost:35,newGoods:0,planets:[]};
function compare(x,op,y){
 a(Number.isFinite(x)&&Number.isFinite(+y),String(x)+' '+op+' '+y);
 switch(op){case '>':return x>+y;case '<':return x<+y;case '>=':return x>=+y;case '<=':return x<=+y;case '=':return x===+y}
 throw Error(op)
}
function country(delta={}){
 let day=0;
 const c={...opts,...delta,stocks:{...opts.stocks,...delta.stocks}},flags=new Map(),vars={},pending=[],events=[],requests=[];
 const flag=k=>flags.get(k)>day;
 const value=x=>Object.hasOwn(vars,x)?vars[x]:+x;
 function raw(k,p){
  const r=get(p,'resource');
  if(k==='resource_income_compare')return c[r];
  if(k==='resource_expenses_compare'){a.equal(r,'consumer_goods');return c.cost}
  if(k==='resource_revenue_compare'){a.equal(get(p,'category'),'trade_policy');a(['energy','consumer_goods'].includes(r));return r==='energy'?c.converted:c.newGoods}
  throw Error(k)
 }
 const ok=(p,s=c)=>p.every(row=>one(row,s));
 function one([k,o,v],s){
  const yn=x=>{a(['yes','no'].includes(v));return Boolean(x)===(v==='yes')};
  const num=(x,n='value')=>compare(x,v.find(t=>t[0]===n)[1],get(v,n));
  if(k==='OR')return v.some(t=>one(t,s));
  if(k==='AND')return ok(v,s);
  if(k==='NOR')return !v.some(t=>one(t,s));
  if(k==='NOT')return !ok(v,s);
  if(k.startsWith('sh_sup_'))return yn(ok(get(trg,k),s));
  if(k==='has_country_flag')return flag(v);
  if(k==='has_policy_flag')return c.policy===v;
  if(k==='has_resource')return num(c.stocks[get(v,'type')],'amount');
  if(k==='check_variable')return num(vars[get(v,'which')]);
  if(k.startsWith('resource_'))return num(raw(k,v));
  if(k==='has_tradition'){
   a(['tr_mercantile_adopt','tr_mercantile_adaptive_economic_policies'].includes(v));
   return v==='tr_mercantile_adopt'?c.adopt:c.unlocked
  }
  if(k==='can_change_policy'){a.equal(v,'trade_policy');return c.free}
  if(k==='can_set_policy'){a.equal(get(v,'policy'),'trade_policy');a.equal(get(v,'option'),'trade_policy_consumer_goods');return c.legal}
  if(k==='any_owned_colony')return c.planets.some(p=>ok(v,{planet:p}));
  if(k==='planet')return ok(v,s.planet);
  if(k==='exists'){a.equal(v,'planet');return !!s.planet}
  if(k==='is_controlled_by'){a.equal(v,'root');return s.controlled}
  if(k==='free_jobs_of_type')return num(s[get(v,'job')]??0);
  if(k==='num_unemployed'||k==='is_difficulty')return compare(s[k],o,v);
  if(typeof s[k]==='boolean')return yn(s[k]);
  throw Error(k)
 }
 function run(p){
  for(let idx=0;idx<p.length;idx++){
   const [k,,v]=p[idx];
   if(k==='limit')continue;
   if(k==='if'){
    const alternative=p[idx+1]?.[0]==='else'?p[++idx][2]:null;
    if(ok(get(v,'limit')))run(v);
    else if(alternative)run(alternative);
   }else if(k.startsWith('sh_sup_')){a.equal(v,'yes');run(get(fx,k))}
   else if(k==='remove_country_flag')flags.delete(v);
   else if(k==='set_timed_country_flag')flags.set(get(v,'flag'),day+(+get(v,'days')));
   else if(k==='country_event')pending.push([day+(+get(v,'days')),get(v,'id')]);
   else if(k==='export_trigger_value_to_variable')vars[get(v,'variable')]=raw(get(v,'trigger'),get(v,'parameters'));
   else if(k==='export_resource_stockpile_to_variable')vars[get(v,'variable')]=c.stocks[get(v,'resource')];
   else if(k==='clear_variable')delete vars[v];
   else if(['set_variable','subtract_variable','multiply_variable','change_variable'].includes(k)){
    const n=get(v,'which'),x=value(get(v,'value'));
    if(k==='set_variable')vars[n]=x;
    if(k==='multiply_variable')vars[n]*=x;
    if(k==='change_variable')vars[n]+=x;
    if(k==='subtract_variable')vars[n]-=x;
    a(Number.isFinite(vars[n]),n);
   }else if(k==='set_policy'){
    a(c.free&&c.legal&&c.sh_active&&c.adopt&&c.unlocked&&c.policy===native);
    a.equal(get(v,'policy'),'trade_policy');a.equal(get(v,'option'),'trade_policy_consumer_goods');a.equal(get(v,'cooldown'),'yes');
    requests.push(day);
    if(!c.reject){c.policy=consumer;c.free=false}
   }else if(k==='log')events.push([day,v.slice(1,-1).split(' ').at(-1)]);
   else throw Error(k)
  }
 }
 function call(id){
  const body=ev[id];
  if(ok(get(body,'trigger')))run(get(body,'immediate'));
  a.deepEqual(vars,{})
 }
 function step(d,action=0){
  a(d>=day);
  while(pending.some(([date])=>date<=d)){
   pending.sort((l,r)=>l[0]-r[0]);let [when,k]=pending.shift();day=when;call(k)
  }
  day=d;if(action)call('sihaiwater.'+action)
 }
 function prepare(){
  step(30,116);step(60,116);step(90,116);c.unlocked=true;step(97,117);step(97,117);
 }
 return {c,prepare,step,events,requests,flag,pending,flags,reset:()=>run(get(fx,'sh_sup_forget'))}
}

let samples=0;
function trial(change={},later={},blocked=[],expected=true){
 const t=country(change);t.prepare();Object.assign(t.c,later);
 for(const key of blocked)t.flags.set(key,200);
 t.step(99);a.deepEqual(t.requests,expected?[99]:[],JSON.stringify({change,later,blocked}));samples++;return t
}
const t=trial();
a.deepEqual(t.events,[[99,'switched']]);a(t.flag('sh_pace')&&t.flag('sh_sup_lock'));
t.c.newGoods=20;t.c.energy=34;t.c.consumer_goods=20;t.step(174);a.deepEqual(t.events.at(-1),[174,'covered']);
t.step(189);a(!t.flag('sh_pace'));t.step(3699);a(!t.flag('sh_sup_lock'));
for(const patch of [{energy:0,newGoods:20},{consumer_goods:-1,newGoods:20},{is_at_war:true},{policy:native},{newGoods:0}]){
 const x=trial();Object.assign(x.c,patch);x.step(174);
 const costly=!!patch.newGoods;
 a.equal(x.events.at(-1)[1],costly?'exposed':'unknown');a.equal(x.flag('sh_sup_costly'),costly);
 if(costly){
  x.step(3699);a(x.flag('sh_sup_costly'));x.step(5574);a(!x.flag('sh_sup_costly'))
 }
}
a.deepEqual(trial({reject:true}).events,[[99,'unconfirmed']]);
for(const patch of [{sh_active:false},{is_subject:true},{is_nomadic:true},{is_gestalt:true},{is_worker_coop_empire:true},{is_homicidal:true},{is_at_war:true},{is_difficulty:2},{policy:consumer},{unlocked:false},{adopt:false},{legal:false},{free:false},{sh_special_danger:true},{sh_joint_alert:true},{consumer_goods:2},{converted:0},{energy:30},{stocks:{energy:180,minerals:300,consumer_goods:91}}]){
 trial({},patch,[],false)
}
for(const flag of ['sh_sup_cooling','sh_reset','sh_sup_lock','sh_sup_backoff','sh_commit_econ','sh_pace','sh_edge_gap','sh_defend','sh_observing','sh_watch','sh_asking']){
 trial({},{},[flag],false)
}
for(const delta of [{is_militarist:true},{sh_late:true},{}]){
 trial({...delta,consumer_goods:-4,energy:63},{},Object.keys(delta).length?[]:['sh_sup_costly'],false)
}
trial({consumer_goods:-4,energy:63});
trial({consumer_goods:-9,is_difficulty:3});
trial({consumer_goods:.2,is_difficulty:3},{},[],false);
trial({consumer_goods:-3,stocks:{consumer_goods:340}},{},[],false);
trial({consumer_goods:-3,stocks:{consumer_goods:340},sh_middle:true});
trial({consumer_goods:-3,stocks:{consumer_goods:810},sh_late:true});
trial({is_difficulty:5,trade:0},{},[],false);
const empty={controlled:true,num_unemployed:0,artisan:40};
const person={controlled:true,num_unemployed:15};
trial({planets:[empty,person]});
trial({planets:[{...person,artisan:40,controlled:false}]});
trial({planets:[{...person,artisan:40}],minerals:-10});
for(const choice of [{planets:[{...person,artisan:40}]},{planets:[{...person,artificer:1}]},{is_difficulty:6,sh_committed_build:true}]){
 const x=trial(choice,{},[],false);a.deepEqual(x.events,[[99,'wait']]);x.step(100,117);a(!x.pending.length);
 x.step(120,116);x.step(122);a.deepEqual(x.requests,[122])
}
const one=country();one.step(30,116);one.c.unlocked=true;one.step(31,117);one.step(32,117);one.step(76,116);
a(!one.pending.length&&!one.requests.length);
const reset=country();reset.prepare();reset.reset();reset.step(100);a(!reset.requests.length);
const restored=country();restored.step(30,116);restored.c.consumer_goods=5;restored.step(60,116);
restored.c.consumer_goods=-4;restored.c.unlocked=true;restored.step(90,116);a(!restored.pending.length);
for(const level of [2,3,4,5,6])for(const cash of [85,150,290,300,340])for(const net of [-24,-7,-1,0,1])for(const energy of [44,50,52,65,66,80])for(const cost of [0,25,50]){
 const margin=net+20, spare=energy-40;
 const deficit=net<-1&&cash<300;
 const fragile=level>=4&&net<1&&cash<150&&cash<cost*6&&net<cost/10&&margin>cost/10&&spare>25;
 const allowed=level>=3&&(deficit||fragile)&&spare>10&&margin>(level>=5?2:0);
 trial({is_difficulty:level,stocks:{consumer_goods:cash},consumer_goods:net,energy,cost},{},[],allowed)
}
console.log(JSON.stringify({mode:'offline supply script subset, synthetic countries, not engine observations',samples}));
