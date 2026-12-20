'use strict';
// Restricted evaluator for the added budget gate. Native predicates are
// inputs. This tests timing and exclusions, not AI budget implementation.
const a=require('node:assert/strict'),{get,parse}=require('./syntax.cjs');
const [budget]=parse('common/ai_budget/sihai_funding.txt');
const [finance,trigger]=parse('common/scripted_triggers/sihai_funding.txt');
a.equal(finance[0],'sh_inquiry_finance');
a.equal(budget[0],'sihai_inquiry_reserve');
a.equal(trigger[0],'sh_inquiry_envelope');
for(const [k,v] of Object.entries({resource:'influence',type:'expenditure',category:'operations'}))a.equal(get(budget[2],k),v);
a.deepEqual(get(budget[2],'potential'),[[trigger[0],'=','yes']]);
for(const k of ['desired_min','desired_max'])a.deepEqual(get(budget[2],k),[['base','=','20']]);
a.deepEqual(get(budget[2],'weight'),[['weight','=','0.05']]);
const ready=get(parse('common/scripted_triggers/sihai_network.txt'),'sh_ready_operation');
a.deepEqual(ready,[['sh_network_case','=','yes'],['exists','=','leader'],['has_available_spy_power','>=','10'],['is_running_espionage_operation','=','no']]);
function permits(c,records){
 function evalGroup(group,scope){
  const match=([k,op,v])=>{
   if(k==='OR')return v.some(match);
   if(k==='NOR')return !v.some(match);
   if(k==='NOT')return !v.every(match);
   if(k==='AND')return v.every(match);
   if(k==='any_spynetwork'){a(!scope);return records.some(n=>evalGroup(v,n));}
   if(k==='owner'){a.deepEqual(v,[['is_same_value','=','root']]);return scope.mine;}
   if(k==='exists'){a.equal(v,'leader');return scope.staff;}
   if(k==='has_country_flag'){a(!scope);a(Object.hasOwn(c,v));return c[v];}
   if(k==='sh_inquiry_finance'){a(!scope);a.equal(v,'yes');return evalGroup(finance[2],null);}
   if(k==='is_difficulty'){a.equal(op,'>');return c.level>+v;}
   if(k==='resource_income_compare'){
    a(!scope);const name=get(v,'resource');
    a(['influence','energy'].includes(name));
    const [,cmp,t]=v.find(([x])=>x==='value');
    a(['>','>='].includes(cmp));const n=c[name];
    return cmp==='>'?n>+t:n>=+t;
   }
   if(k==='has_resource'||k==='has_monthly_income'){
    a(!scope);
    const own=k==='has_resource',t=own?'amount':'value';
    a.equal(get(v,own?'type':'resource'),'influence');
    const [,op2,val]=v.find(([tag])=>tag===t);a.equal(op2,'>');
    return (own?c.stock:c.flow)>+val;
   }
   if(k==='is_spynetwork_level'||k==='has_available_spy_power'){
    a.equal(op,'>=');
    return (k==='is_spynetwork_level'?scope.level:scope.power)>=+v;
   }
   if(k==='sh_ready_operation'){a.equal(v,'yes');return evalGroup(ready,scope);}
   if(k==='sh_network_case'){a.equal(v,'yes');return scope.matches;}
   if(k==='is_running_espionage_operation'){a.equal(v,'no');return !scope.busy;}
   a(!scope);a.equal(v,'yes');a(Object.hasOwn(c,k),k);return c[k];
  };
  return group.every(match);
 }
 return evalGroup(trigger[2],null);
}
const must=['sh_active','sh_watch','sh_field','sh_horizon','sh_watch_budget'];
const forbid=['sh_joint_alert','sh_hit_unknown','sh_observing','sh_gathering','sh_defend'];
const ok={...Object.fromEntries(must.map(k=>[k,true])),...Object.fromEntries(forbid.map(k=>[k,false])),stock:251,flow:1,level:3,sh_capacity:false,sh_hazard:false,influence:1,energy:4};
const net={mine:true,level:10,power:10,staff:true,matches:true,busy:false};
const checks={country:0,network:0,pooling:0,finance:0};
for(let mask=0;mask<1024;mask++)for(let stock of [20,249,250,251,800])for(let flow of [-1,0,0.5]){
 const c={...ok,stock,flow};[...must,...forbid].forEach((k,i)=>c[k]=Boolean(mask&(1<<i)));
 a.equal(permits(c,[net]),must.every(k=>c[k])&&!forbid.some(k=>c[k])&&stock>250&&flow>0);
 checks.country++;
}
for(let mask=0;mask<16;mask++)for(let level of [0,9,10,11,19,20,21,100])for(let power of [0,9,10,11,19,20]){
 const n={mine:!!(mask&1),matches:!!(mask&2),busy:!!(mask&4),staff:!!(mask&8),level,power};
 const yes=n.mine&&n.matches&&!n.busy&&n.staff&&power>=10&&level>=10&&level<20;
 a.equal(permits(ok,[n]),yes); checks.network++;
 const allowed=!(n.mine&&(n.level>=20||n.staff&&!n.matches));
 a.equal(permits(ok,[net,n]),allowed);a.equal(permits(ok,[n,net]),allowed);checks.pooling+=2;
}
a(!permits(ok,[]));
for(let level=0;level<=6;level++)for(const stock of [0,180,199,200,201,220,249,250,251,300])
for(const influence of [-1,0,3.99,4,6])for(const energy of [-1,0,9,9.01,100])
for(const sh_hazard of [false,true])for(const sh_capacity of [false,true]){
 const c={...ok,level,stock,influence,energy,sh_hazard,sh_capacity};
 const fallback=level>=4&&sh_capacity&&stock>180+20&&influence*5>=20&&energy>9&&!sh_hazard;
 a.equal(permits(c,[net]),stock>250||fallback);
 if(fallback){
  for(const gate of forbid)a(!permits({...c,[gate]:true},[net]));
  for(const gate of must)a(!permits({...c,[gate]:false},[net]));
 }
 checks.finance++;
}
console.log(JSON.stringify({scope:'Extra category entry, synthetic inputs. No inferred engine spending.',checks,empty:false},null,2));
