'use strict';
// Exercise the actual scoped trigger on synthetic inputs. No game code is executed.
const assert=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const plans=parse('common/economic_plans/sihai_mining.txt');
const triggers=parse('common/scripted_triggers/sihai_mining.txt');
assert.deepEqual(plans.map(x=>x[0]),['basic_economy_plan','intermediate_economy_plan']);
for(const [id,,data] of plans){
 assert.equal(data.length,1);
 const sub=get(data,'subplan');
 assert.deepEqual(sub.map(x=>x[0]),['set_name','optional','potential','focus']);
 assert.equal(get(sub,'optional'),'yes');
 assert.equal(get(get(sub,'focus'),'minerals'),'32');
 assert.equal(get(sub,'potential').length,1);
 assert.equal(get(get(sub,'potential'),'sh_mining_runway'),'yes');
}
const ok={sh_active:true,is_difficulty:4,sh_early:true,is_gestalt:false,is_nomadic:false,num_owned_colonies:1,is_at_war:false,sh_special_danger:false,flags:[],minerals:24,energy:5,food:1,consumer_goods:5,stock:600,planet:{free_housing:600,free_jobs:0,free_district_slots:4,mining:1}};
function compare(x,op,v){
 if(v==='yes'||v==='no')return x===(v==='yes');
 assert(Number.isFinite(x)&&Number.isFinite(+v));
 if(op==='=')return x===+v;
 if(op==='<')return x<+v;
 assert.equal(op,'>');return x>+v;
}
function test(state){
 function check([k,op,v],s){
  if(k==='NOR')return !v.some(c=>check(c,s));
  if(k==='has_country_flag')return s.flags.includes(v);
  if(k==='exists'){assert.equal(v,'capital_scope.planet');return !!s.planet}
  if(k==='capital_scope.planet')return v.every(c=>check(c,s.planet));
  if(k==='has_monthly_income')return compare(s[get(v,'resource')],v[1][1],get(v,'value'));
  if(k==='has_resource'){assert.equal(get(v,'type'),'minerals');return compare(s.stock,v[1][1],get(v,'amount'))}
  if(k==='num_free_districts'){assert.equal(get(v,'type'),'district_mining');return compare(s.mining,v[1][1],get(v,'value'))}
  assert(Object.hasOwn(s,k),k);return compare(s[k],op,v);
 }
 return get(triggers,'sh_mining_runway').every(c=>check(c,state));
}
const blocks=[{sh_active:false},{is_difficulty:2},{sh_early:false},{is_gestalt:true},{is_nomadic:true},{num_owned_colonies:2},{is_at_war:true},{sh_special_danger:true},{minerals:32},{stock:1600},{food:0},{energy:0},{consumer_goods:0},{planet:null},...['sh_reset','sh_defend','sh_scout'].map(x=>({flags:[x]})),...[{free_housing:400},{free_jobs:200},{free_district_slots:1},{mining:0}].map(p=>({planet:{...ok.planet,...p}}))];
assert(test(ok));
for(const change of blocks)assert(!test({...ok,...change}),JSON.stringify(change));
console.log({syntheticPass:1,syntheticExcluded:blocks.length});
