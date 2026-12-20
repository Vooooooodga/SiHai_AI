'use strict';
// Runs the exact parsed gates over artificial scope graphs. The vanilla fiscal,
// local-sensor and eligibility gates are separate inputs (tested by response-check).
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const gates=parse('common/scripted_triggers/sihai_relief.txt'),events=parse('events/sihai_relief.txt');
const hooks=parse('common/on_actions/sihai.txt'),event=i=>events.find(([,,v])=>Array.isArray(v)&&get(v,'id')==='sihaiwater.'+i)[2];
const items=(key,list)=>list.filter(([k])=>k===key).map(x=>x[2]);
const flatten=(list)=>list.flatMap(([k,o,v])=>[[k,o,v],...Array.isArray(v)?flatten(v):[]]);
const all=flatten(events);
for(const [name,id] of [['on_fleet_destroyed_victim',107],['on_starbase_disabled',108]]){
 a(get(get(hooks,name),'events').some(x=>x[0]==='sihaiwater.'+id));
}
a.deepEqual(items('sh_shift_industry',all),['yes']);
a.deepEqual(items('set_policy',all),[]);
const times=Object.fromEntries(['set_timed_country_flag','set_timed_fleet_flag'].flatMap(k=>items(k,all)).map(x=>[get(x,'flag'),+get(x,'days')]));
a.deepEqual(times,{sh_relief_lock:360,sh_relief_open:90,'sh_relief_actor@from':200,'sh_relief_site@root':200,sh_relief_loss_seen:720,sh_relief_first:42,sh_relief_second:52,sh_yard_wait:26});
const due=[108,109].map(i=>{const list=items('country_event',flatten(get(event(i),'immediate')));a.equal(list.length,1);const e=list[0];a.equal(get(e,'id'),'sihaiwater.'+(i+1));a.equal(get(get(e,'scopes'),'from'),i===108?'from.owner':'from');return +get(e,'days')});
a.deepEqual(due,[35,45]);a(times.sh_relief_open+due[0]+due[1]<times['sh_relief_actor@from']&&times.sh_relief_lock>times['sh_relief_site@root']);
const reset=get(parse('common/scripted_effects/sihai.txt'),'sh_reopen');
for(const key of ['open','first','second'])a(items('remove_country_flag',reset).includes('sh_relief_'+key));
const me={name:'me'},foe={name:'foe'},other={name:'other'};
function scenario(edit={}){
 const t={phase:'early',native:true,level:4,war:false,duty:true,policy:true,antagonist:true,
 owner:true,control:true,port:true,reactor:true,platform:true,link:true,identified:true,visible:true,hostile:true,cloaked:false,
 place:true,actor:true,site:true,military:true,armed:true,recognized:true,open:true,locked:true,
 hostilePower:900,local:true,sameOwner:true,online:true,disabled:true,alloys:200,income:11,attention:true,civil:true,
 crisis:false,block:null,history:true,...edit};
 const empire={...me},b={...foe},x={...other,flags:new Set()};
 const home={name:'home'},away={name:'away'};
 const station={name:'installation',owner:t.owner?empire:x,controller:t.control?empire:x,solar_system:home,
    has_starbase_size:t.port?2:1};
 const field={name:'field',has_modifier:t.reactor,is_disabled:t.disabled,flags:new Set(t.site?['sh_relief_site@me']:[]),any_owned_ship:t.platform?[{is_defense_platform_ship:true}]:[]};
 home.starbase=station;station.fleet=field;
 const attackers={name:'assault',owner:t.sameOwner?b:x,is_in_sensor_range_of_country:t.visible?empire:x,is_cloaked:t.cloaked,is_ship_class:t.armed?'shipclass_military':'shipclass_mining_station',
 is_disabled:!t.online,fleet_power:t.hostilePower,solar_system:t.place?home:away,sh_inside:t.visible&&!t.cloaked&&t.local&&t.armed};
 b.any_controlled_fleet=[attackers];b.sh_line_enemy=t.identified;b.is_hostile=t.hostile?empire:x;
 const victim={name:'destroyed',solar_system:home,is_ship_class:t.military?'shipclass_military':'shipclass_mining_station'};
 const f={sh_line_country:t.native,is_difficulty:t.level,is_at_war:t.war,has_policy_flag:t.policy,sh_free:t.attention,sh_industry_room:t.civil,
    sh_crisis_severe:t.crisis,sh_early:t.phase==='early',sh_middle:t.phase==='middle',sh_late:t.phase==='late',has_communications:t.link?b:x,
    flags:new Set([t.duty&&'sh_line_duty',t.history&&'sh_relief_loss_seen',t.locked&&'sh_relief_lock',t.actor&&'sh_relief_actor@foe',t.open&&'sh_relief_open',t.block].filter(Boolean))};
 Object.assign(empire,f);
 function evaluate(name){
    const root=name==='sh_relief_breach'?station:empire;
    const env={root,from:root===station?attackers:b,fromfrom:victim,fromfromfrom:t.recognized?attackers:null};
    function test(node,[k,op,v]){
      const path=p=>{const [head,...rest]=p.split('.');return rest.reduce((cur,x)=>cur?.[x],env[head]||node[head])};
      if(k==='OR')return v.some(x=>test(node,x));
      if(k==='AND')return v.every(x=>test(node,x));
      if(k==='NOT')return !v.every(x=>test(node,x));
      if(k==='NOR')return !v.some(x=>test(node,x));
      if(gates.some(x=>x[0]===k))return get(gates,k).every(x=>test(node,x))===(v==='yes');
      if(k==='exists')return !!path(v);
      if(k==='has_country_flag'||k==='has_fleet_flag')return node.flags.has(v.replace(/@(.+)$/,(_,key)=>'@'+path(key).name));
      if(k==='is_owned_by')return node.owner===(v==='prev'?b:path(v));
      if(k==='is_controlled_by')return node.controller===path(v);
      if(k==='is_same_value')return node===path(v);
      if(['is_hostile','has_communications','is_in_sensor_range_of_country'].includes(k))return node[k]===path(v);
      if(['has_policy_flag','has_modifier'].includes(k)){
        a.equal(v,k==='has_policy_flag'?'defense_platform_reinforced_plating':'defense_platform_reinforced_field');
        return node[k];
      }
      if(k==='is_ship_class')return node[k]===v;
      if(k==='has_resource'||k==='resource_income_compare'){
        a.equal(get(v,k==='has_resource'?'type':'resource'),'alloys');
        const [,cmp,y]=v.find(x=>['amount','value'].includes(x[0]));
        a.equal(cmp,'<');return (k==='has_resource'?t.alloys:t.income)<+y;
      }
      if(k==='any_controlled_fleet'||k==='any_owned_ship')return node[k].some(child=>v.every(x=>test(child,x)));
      if(Array.isArray(v)){
        const child=path(k);return !!child&&v.every(x=>test(child,x));
      }
      if(k==='has_starbase_size'){a.equal(v,'starbase_starport');a.equal(op,'>=');return node[k]>=2}
      if(op==='>')return node[k]>+v;
      a(Object.hasOwn(node,k),'unknown '+k);a(['yes','no'].includes(v));
      return node[k]===(v==='yes');
    }
    return get(gates,name).every(x=>test(root,x));
 }
 return evaluate;
}
const shared=[{native:false},{level:3},{war:true},{duty:false},{policy:false},{owner:false},{control:false},{port:false},{reactor:false},{identified:false},{hostile:false},{link:false},{visible:false},{cloaked:true},{armed:false},{place:false}];
const bad={
 loss:[...shared,{locked:true},{disabled:true},{platform:false},{military:false},{sameOwner:false},{recognized:false}],
 breach:[...shared,{open:false},{actor:false},{site:false},{disabled:false}],
 need:[...shared,{attention:false},{civil:false},{crisis:true},{actor:false},{site:false},{disabled:false},{locked:false},{history:false},{online:false},{hostilePower:500},{local:false},{sameOwner:false},{alloys:300},{income:15},
 ...['sh_repeat','sh_assess','sh_cg_cost','sh_gate_due','sh_diplomatic_review'].map(block=>({block}))]
};
let refusals=0;
for(const [kind,rows] of Object.entries(bad)){
 const defaults=kind==='loss'?{locked:false,disabled:false}:{};
 const gate=edit=>scenario({...defaults,...edit})('sh_relief_'+kind);
 a(gate({}),kind);
 for(const edit of rows){a(!gate(edit),kind+' '+JSON.stringify(edit));refusals++}
}
const thresholds={early:15,middle:20,late:25};
let tests=0,passed=0;
for(let level=0;level<=6;level++)for(const [phase,limit] of Object.entries(thresholds))for(const income of [-1,0,14.99,15,17,20,24.99,25,40])for(const alloys of [50,299.99,300])for(const hostilePower of [380,500,500.01,1200])for(let mask=0;mask<32;mask++){
 const [actor,site,control,link,visible]=[1,2,4,8,16].map(b=>!!(b&mask));
 const answer=scenario({actor,site,control,link,visible,level,phase,income,alloys,hostilePower})('sh_relief_need');
 a.equal(answer,level>3&&mask===31&&alloys<300&&income<limit&&hostilePower>500);
 passed+=+answer;tests++;
}
const {weights}=require('./phase.cjs');
let preferences=0;
for(let level=4;level<=6;level++)for(let year of [2220,2315,2420])for(let gov of ['democratic_authority','dictatorial_authority','imperial_authority','machine_empire','hive_empire','megacorp','oligarchic_authority']){
 const f=(...history)=>weights({year,level,mid:2300,end:2400,energy:true,minerals:true,treaties:true,rivals:2,open:true,room:true,nomad:false,cover:false,character:['is_'+gov],civics:[],history});
 const loss=f('sh_relief_loss_seen'),clean=f();
 a(loss.home>clean.home&&loss.scout<clean.scout);
 a.deepEqual(loss,f('sh_raided_again'));a.deepEqual(loss,f('sh_relief_loss_seen','sh_raided_again'));
 preferences++;
}
console.log(JSON.stringify({scope:'Parsed triggers with simulated native conditions. Synthetic annual weights. No game simulation.',times,due,refusals,tests,passed,preferences},null,2));
