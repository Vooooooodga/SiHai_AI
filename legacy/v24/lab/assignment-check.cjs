'use strict';
// Enumerate guard expressions as written, with mocked engine facts and one
// owner and one network. No emulation of native scheduling or country generation.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const triggers=n=>parse('common/scripted_triggers/sihai_'+n+'.txt');
const field=triggers('field'),security=triggers('security'),warning=triggers('warning');
const strategy=get(parse('common/ai_espionage/spynetworks/sihai.txt'),'sihai_border_inquiry');
const launch=get(get(strategy,'strategy_weight'),'modifier');
const target=get(security,'sh_watch_target');
const networkGate=target.filter(([k,,v])=>k==='OR'&&v.some(([x])=>x==='sh_dispatch_room'));
a.equal(networkGate.length,1);
a.equal(get(launch,'weight'),'12');
a.equal(get(launch,'sh_mission_priority'),'yes');
a.equal(get(launch,'sh_watch_budget'),'yes');
a.equal(get(launch,'has_country_flag'),'sh_watch');
a.equal(get(get(get(triggers('network'),'sh_network_case'),'owner'),'sh_watch_target'),'yes');
a.equal(get(get(security,'sh_watch_reserve'),'NOR').find(([k])=>k==='sh_special_danger')[2],'yes');
const all=[...field,...warning];
function allow(list,c,scope='country'){
 const test=([k,op,v])=>{
  if(k==='OR')return v.some(test);
  if(k==='NOR')return !v.some(test);
  if(k==='NOT')return !v.every(test);
  if(k==='AND')return v.every(test);
  if(k==='prev'){a.equal(scope,'country');return allow(v,c,'network');}
  if(k==='exists'){a.equal(scope,'network');a.equal(v,'leader');return c.leader;}
  a.equal(scope,'country');
  if(k==='is_difficulty'){a.equal(op,'<');return c.level<+v;}
  if(k==='has_country_flag'){a(Object.hasOwn(c,v),v);return c[v];}
  if(k==='any_active_first_contact'){a.equal(get(v,'always'),'yes');return c.contact;}
  if(k==='count_envoy'||k==='any_envoy'){
   const f=k==='count_envoy'?get(v,'limit'):v;
   a.equal(get(f,'has_envoy_cooldown'),'no');
   a.equal(get(get(f,'has_envoy_task'),'task'),'none');
   if(k==='any_envoy')return c.free>0;
   const [,cmp,t]=v.find(([x])=>x==='count');
   a(['<','>='].includes(cmp));return cmp==='<'?c.free<+t:c.free>=+t;
  }
  a(['yes','no'].includes(v));
  const truth=Object.hasOwn(c,k)?c[k]:allow(get(all,k),c);
  return truth===(v==='yes');
 };
 return list.every(test);
}
let cases=0,held=0;
const bits=['sh_hit_unknown','sh_notice','sh_extra','sh_speaker','contact','sh_assigned','sh_field','leader'];
for(let level=0;level<=6;++level)for(let free=0;free<=3;++free)for(let i=0;i<2**bits.length;i++){
 const c={level,free,...Object.fromEntries(bits.map((f,j)=>[f,Boolean(i&(1<<j))]))};
 const hold=level>=4&&free<2&&(c.sh_hit_unknown||(c.sh_speaker&&c.sh_notice&&c.sh_extra));
 const hire=c.sh_assigned||(!hold&&free>0&&(level<3||free>=2||!c.contact));
 a.equal(allow(get(field,'sh_dispatch_room'),c),!hold);
 a.equal(allow(get(field,'sh_mission_priority'),c),!hold||c.sh_field);
 a.equal(allow(networkGate,c),!hold||c.leader);
 a.equal(allow(get(field,'sh_staff_case'),c),hire);
 cases++;if(hold)held++;
}
console.log(JSON.stringify({scope:'Boolean inputs and per-guard checks only',cases,held,checks:cases*4},null,2));
