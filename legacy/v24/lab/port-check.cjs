'use strict';
// Restricted interpreter for line decisions only. Inputs stand in for the native
// engine's own scopes, sensor reads, policy legality, asset state and costs.
// No game files are opened. Hidden sponsor data deliberately have no getter.
const a=require('node:assert/strict'), {parse,get,read}=require('./syntax.cjs');
const src='common/scripted_triggers/sihai', line=parse(src+'_line.txt');
const reserve=get(parse('common/scripted_effects/sihai_ledger.txt'),'sh_line_budget');
const defs=[...line,...['','_external','_orders'].flatMap(x=>parse(src+x+'.txt'))];
const triggers=Object.fromEntries(defs.map(([k,,v])=>[k,v]));
const events=Object.fromEntries(parse('events/sihai_line.txt').filter(([k])=>k.endsWith('_event')).map(([,,v])=>[+get(v,'id').split('.')[1],v]));
const callbacks=parse('common/on_actions/sihai.txt');
const bind=(name,id)=>get(get(callbacks,name),'events').some(([x])=>x==='sihaiwater.'+id);
a(bind('on_starbase_disabled',100)&&bind('on_policy_changed',106));
a.deepEqual(Object.keys(events),['100','101','102','103','104','105','106']);
for(const f of ['common/scripted_effects/sihai_ledger.txt',src+'_line.txt','events/sihai_line.txt']){
 const code=read(f).replace(/#.*/g,'');
 a(!/employer|sponsor|target_of_hired|raid_target_of|hired[_@]|current_target|parent_of|[gs]et_global|any_country|every_country|every_relation|add_modifier|add_resource|add_opinion|declare_war|remove_modifier|set_resource/.test(code));
}
const comparison=(x,op,y)=>{
 a.equal(typeof x,'number');
 if(op==='>')return x>+y;if(op==='<')return x<+y;
 if(op==='>=')return x>=+y;if(op==='=')return x===+y;throw Error(op);
};
function world(level=4,source='marauder_raiders'){
 const us={is_country_type:'default',is_ai:true,is_multiplayer:false,is_nomadic:false,is_subject:false,is_at_war:false,
  is_militarist:false,is_gestalt:false,is_xenophobe:false,is_difficulty:level,stock:{energy:700,alloys:210,minerals:700},
  monthly:{energy:12,alloys:5,minerals:2},ratio:{energy:.45,alloys:.36},expenses:{energy:26.67,alloys:13.89},parts:{energy:4,alloys:1},any_owned_ship:[]};
 const them={is_country_type:source,is_hostile:us,any_controlled_fleet:[]};
 us.has_communications=them;
 const site={any_neighbor_system:[]},home={any_neighbor_system:[site]};
 site.any_neighbor_system.push(home);
 const post={owner:us,is_controlled_by:us,solar_system:site};
 const bastion={is_controlled_by:us,is_owned_by:us,has_starbase_size:2,fleet:{is_disabled:false,is_defense_platform_fleet:true,is_in_combat:false}};
 home.starbase=bastion;
 const ship={owner:them,is_ship_class:'shipclass_military',is_owned_by:them,is_in_sensor_range_of_country:us,is_cloaked:false,
   is_within_borders_of:us,fleet_power:1200,is_disabled:false,solar_system:site};
 them.any_controlled_fleet.push(ship);
 return {us,them,site,home,post,bastion,ship,now:0,variables:new Map(),flags:new Map([['sh_start',Infinity]]),queue:[],decisions:[],notes:[],
    policy:'defense_platform_standard',available:0,forbidden:new Set(),prior:0};
}
const mark=(w,key,duration)=>w.flags.set(key,w.now+duration);
const has=(w,key)=>w.flags.get(key)>w.now;
const ctx=(w,id=101,who=w.them)=>id===100?{w,root:w.post,from:w.ship,s:w.post}:{w,root:w.us,from:who,s:w.us};
const at=(c,s)=>({...c,s,prev:c.s});
const ref=(c,key)=>{
 const [h,...p]=key.split('.');
 let s=h==='owner'?c.s.owner:c[h]??c.s[h];
 for(const v of p)s=s?.[v];
 return s;
};
const keyOf=(c,v)=>v.replace('@from',()=>{a(c.from);return '@'+(c.from===c.w.them?'A':'B')});
const group=(xs,c)=>xs.every(t=>test(t,c));
function test([k,op,v],c){
 const {w,s}=c;
 const bool=val=>{a(v==='yes'||v==='no',k);return !!val===(v==='yes')};
 const block=(xs,obj)=>obj!=null&&group(xs,at(c,obj));
 if(k==='AND')return group(v,c);
 if(k==='OR')return v.some(t=>test(t,c));
 if(k==='NOT')return !group(v,c);
 if(k==='NOR')return !v.some(t=>test(t,c));
 if(k==='exists')return ref(c,v)!=null;
 if(['from','from.owner','root','owner','fleet','solar_system','starbase'].includes(k))return block(v,ref(c,k));
 if(['any_controlled_fleet','any_neighbor_system','any_owned_ship'].includes(k)){
   a(Array.isArray(s[k]),k);return s[k].some(x=>block(v,x));
 }
 if(k==='is_same_value')return s===ref(c,v);
 if(k==='check_variable'){const t=v.find(x=>x[0]==='value');a(s===w.us);return comparison(w.variables.get(get(v,'which')),t[1],t[2])}
 if(k==='resource_expenses_compare'){const t=v.find(x=>x[0]==='value');a(s===w.us);return comparison(s.expenses[get(v,'resource')],t[1],t[2])}
 if(k==='has_country_flag'){a(s===w.us);return has(w,keyOf(c,v))}
 if(k==='has_policy_flag'){a(s===w.us);return w.policy===v}
 if(k==='can_change_policy'||k==='last_changed_policy'){
   a(s===w.us);a.equal(v,'defense_platform_protocols');return k==='can_change_policy'?w.now>=w.available:w.last;
 }
 if(k==='can_set_policy'){a(s===w.us);a.equal(get(v,'policy'),'defense_platform_protocols');return !w.forbidden.has(get(v,'option'))}
 if(k==='has_resource'){const t=v.find(x=>x[0]==='amount');return comparison(s.stock[get(v,'type')],t[1],t[2])}
 if(['resource_income_compare','resource_income_to_expenditure_balance_ratio','has_monthly_income'].includes(k)){
   const t=v.find(x=>x[0]==='value'),kind=k.includes('ratio')?'ratio':'monthly';return comparison(s[kind][get(v,'resource')],t[1],t[2]);
 }
 if(k==='sh_joint_alert')return bool(w.joint);
 if(k in triggers)return bool(group(triggers[k],c));
 a(Object.hasOwn(s,k),'no native input '+k);
 if(k==='is_difficulty'||k==='fleet_power')return comparison(s[k],op,v);
 if(k==='has_starbase_size'){a.equal(v,'starbase_starport');return comparison(s[k],op,2)}
 if(k==='is_ship_class'||k==='is_country_type')return s[k]===v;
 if(['has_communications','is_controlled_by','is_in_sensor_range_of_country','is_hostile','is_owned_by','is_within_borders_of'].includes(k)){
   const other=ref(c,v);return !!other&&s[k]===other;
 }
 return bool(s[k]);
}
function work(xs,c){
 const w=c.w;let taken=false;
 for(const [k,,v] of xs){
   if(k==='if'||k==='else_if'){
     if(k==='if')taken=false;
     if(!taken&&group(get(v,'limit'),c)){taken=true;work(v.filter(x=>x[0]!=='limit'),c)}
   }else if(k==='else'){if(!taken)work(v,c)}
   else if(k==='owner'){a(c.s===w.post);work(v,at(c,w.us))}
   else if(k==='log')w.notes.push([w.now,v.slice(1,-1)]);
   else if(k==='sh_line_budget'){a(c.s===w.us&&v==='yes');work(reserve,c)}
   else if(k==='set_country_flag'){a(c.s===w.us&&v==='sh_line_funded');mark(w,v,Infinity)}
   else if(k==='export_trigger_value_to_variable'){
     a(c.s===w.us);const trig=get(v,'trigger'),p=get(v,'parameters'),r=get(p,'resource');
     let n;if(trig==='resource_income_compare'){n=w.us.monthly[r];a.equal(p.length,1)}
     else {a.equal(trig,'resource_expenses_compare');a.equal(get(p,'category'),'ship_components');n=w.us.parts[r]}
     a(Number.isFinite(n));w.variables.set(get(v,'variable'),n);
   }
   else if(k==='multiply_variable'||k==='subtract_variable'){
     a(c.s===w.us);const name=get(v,'which'),val=get(v,'value'),x=w.variables.get(name);
     const y=k==='multiply_variable'?x*(+val):x-w.variables.get(val);
     a(Number.isFinite(y));w.variables.set(name,y);
   }
   else if(k==='clear_variable'){a(c.s===w.us&&w.variables.delete(v))}
   else if(k==='set_timed_country_flag'){a(c.s===w.us);mark(w,keyOf(c,get(v,'flag')),+get(v,'days'))}
   else if(k==='remove_country_flag'){a(c.s===w.us);w.flags.delete(keyOf(c,v))}
   else if(k==='country_event'){
     a(c.s===w.us);
     const id=+get(v,'id').split('.')[1],scope=v.find(x=>x[0]==='scopes');
     const peer=scope?ref(c,get(scope[2],'from')):undefined;
     if(v.some(x=>x[0]==='days'))w.queue.push([w.now+ +get(v,'days'),id,peer]);
     else fire(w,id,peer);
   }
   else if(k==='set_policy'){
     a(c.s===w.us&&w.now>=w.available);
     a.equal(get(v,'cooldown'),'yes');a.equal(get(v,'policy'),'defense_platform_protocols');
     const option=get(v,'option');a(!w.forbidden.has(option));
     if(!w.reject){
       w.policy=option;w.available=w.now+3600;w.last=true;
       w.decisions.push([w.now,option]);
       fire(w,106);
     }
   }
   else throw Error('unsupported effect '+k);
 }
}
function fire(w,id=100,peer=w.them){
 const xs=events[id], c=ctx(w,id,peer);
 if(group(get(xs,'trigger'),c))work(get(xs,'immediate'),c);
}
function advance(w,end){
 a(end>=w.now);
 while(w.queue.length){
   w.queue.sort((x,y)=>x[0]-y[0]);if(w.queue[0][0]>end)break;
   const [time,id,peer]=w.queue.shift();w.now=time;
   fire(w,id,peer===w.them&&w.gone?null:peer);
 }
 w.now=end;
}
const bare=w=>w.decisions.map(([d,x])=>[d,x==='defense_platform_reinforced_plating'?'reinforce':'standard']);
function simulate(changes={},end=4400){
 const w=world();
 for(const [day,fn] of Object.entries(changes)){
   advance(w,+day);fn(w);
 }
 advance(w,end);
 return w;
}
const scenario=(partial={},end=4400)=>simulate({0:w=>fire(w),...partial},end);
const start=[64,'reinforce'],back=[3764,'standard'];
const echo=scenario();
a.deepEqual(bare(echo),[start,back]);
a(!has(echo,'sh_line_duty'));
const single=scenario({30:w=>fire(w),77:w=>fire(w)});
a.deepEqual(bare(single),[start,back]);
a(!single.notes.some(([,v])=>v.endsWith('recurrence')));
const late=scenario({180:w=>fire(w)});
a(late.notes.some(([,v])=>v.endsWith('recurrence')));
a.deepEqual(bare(late),[start,back]);
const resets=scenario({3670:w=>mark(w,'sh_reset',95)});
a.deepEqual(bare(resets),[start,[4124,'standard']]);
const long=scenario({3601:w=>fire(w)});
a.deepEqual(bare(long),[start]);
const stress=scenario({3601:w=>fire(w),3900:w=>w.us.monthly.energy=-1});
a.deepEqual(bare(stress),[start,[4124,'standard']]);
const switchAway=scenario({3668:w=>{w.policy='defense_platform_resilient_frames';w.last=true;fire(w,106)}});
a(!has(switchAway,'sh_line_duty'));a.deepEqual(bare(switchAway),[start]);
a.deepEqual(bare(scenario({3745:w=>{w.us.is_at_war=true}})),[start]);
a.deepEqual(bare(scenario({3745:w=>{w.us.is_ai=false}})),[start]);
a.deepEqual(bare(scenario({3745:w=>{w.joint=true}})),[start]);
a.deepEqual(bare(scenario({3745:w=>{w.available=3790}})),[start]);
a.deepEqual(bare(scenario({44:w=>{w.reject=true}})),[]);
a.deepEqual(bare(scenario({28:w=>{w.us.monthly.energy=-1},57:w=>{w.us.monthly.energy=15}})),[]);
const exits=[
 w=>w.us.is_ai=false,w=>w.us.is_multiplayer=true,w=>w.us.is_subject=true,w=>w.us.is_nomadic=true,
 w=>w.us.is_country_type='awakened_marauders',w=>mark(w,'sh_reset',95),
 w=>mark(w,'sh_watch',100),w=>mark(w,'sh_hit_crisis',360),w=>w.us.is_at_war=true,
 w=>mark(w,'sh_commit_econ',100),w=>mark(w,'sh_gate_due',50),w=>mark(w,'sh_pace',90),
 w=>w.forbidden.add('defense_platform_reinforced_plating'),w=>w.available=75,
 w=>w.policy='defense_platform_resilient_frames',w=>w.policy='defense_platform_synchronized_shielding',
 w=>w.policy='defense_platform_provocation_arrays',w=>w.policy='defense_platform_reinforced_plating',
 w=>w.us.stock.energy=250,w=>w.us.stock.alloys=75,w=>w.us.monthly.energy=5,w=>w.us.monthly.alloys=2,
 w=>w.ship.is_cloaked=true,w=>w.ship.is_disabled=true,w=>w.ship.is_in_sensor_range_of_country=null,
 w=>w.ship.is_within_borders_of=null,w=>w.ship.is_owned_by=null,w=>w.ship.fleet_power=500,
 w=>w.ship.is_ship_class='shipclass_constructor',w=>w.them.is_hostile=null,w=>w.us.has_communications=null,
 w=>w.them.is_country_type='awakened_marauders',w=>w.gone=true,w=>w.them.any_controlled_fleet=[],
 w=>w.bastion.is_owned_by=null,w=>w.bastion.is_controlled_by=null,w=>w.bastion.fleet.is_in_combat=true,
 w=>w.bastion.fleet.is_disabled=true,w=>w.bastion.has_starbase_size=1,w=>w.site.any_neighbor_system=[],
 w=>{w.us.any_owned_ship=[{is_defense_platform_ship:true}];w.us.ratio.energy=.3},
 w=>{w.us.any_owned_ship=[{is_defense_platform_ship:true}];w.us.ratio.alloys=.3},
 w=>{w.us.is_difficulty=5;mark(w,'sh_build_valid',55);mark(w,'sh_invested',95)},
 w=>{w.us.is_difficulty=5;w.us.monthly.minerals=-3},w=>{w.us.is_difficulty=5;mark(w,'sh_cg_cost',55)},
 w=>{w.us.is_difficulty=5;w.us.stock.energy=500}
];
for(const [i,f] of exits.entries())for(const d of [23,50])a.deepEqual(bare(scenario({[d]:f},105)),[],i+' @ '+d);
for(const level of [0,1,2,3,4,5,6]){
 const w=world(level);fire(w);advance(w,100);a.equal(w.decisions.length,level>=4?1:0);
 advance(w,241);fire(w);advance(w,323);a.equal(w.decisions.length,level>=3?1:0);
}
for(const d of [179,180,1079,1080,2520]){
 const w=world(3);fire(w);advance(w,d);fire(w);advance(w,d+99);
 a.equal(w.decisions.length,d>=180&&d<1080?1:0);
}
for(const d of [179,180,2519,2520]){
 const w=world(4);w.ship.fleet_power=400;fire(w);advance(w,d);fire(w);advance(w,d+99);
 a.equal(w.decisions.length,d>=180&&d<2520?1:0);
}
const peer=world();fire(peer);
const other={...peer.them};peer.us.has_communications=other;
fire(peer,102,other);a(!has(peer,'sh_line_sample'));a(!has(peer,'sh_line_window'));
// Exhaust callback ingress including known, hostile, local and identity boundaries.
let doors=0,breaches=0;
for(const kind of ['marauder_raiders','dormant_marauders','awakened_marauders','ruined_marauders','gray_goo','default','pirate','enclave_mercenary']){
 for(let i=0;i<2048;i++){
  const b=n=>(i&(1<<n))!==0;
  const w=world(b(0)?3:2,kind);
  if(!b(1))w.us.is_ai=false;if(!b(2))w.us.is_multiplayer=true;if(!b(3))w.post.is_controlled_by={};
  if(!b(4))w.us.has_communications=null;if(!b(5))w.them.is_hostile=null;
  if(!b(6))w.ship.is_in_sensor_range_of_country=null;if(!b(7))w.ship.is_cloaked=true;
  if(!b(8))w.ship.is_ship_class='shipclass_science_ship';if(!b(9))w.ship.solar_system=w.home;
  if(!b(10))mark(w,'sh_line_lock',33);
  const ok=group(triggers.sh_line_breach,ctx(w,100));
  a.equal(ok,i===2047&&['marauder_raiders','dormant_marauders'].includes(kind));
  doors++;if(ok)breaches++;
 }
}
// Synthetic identity transitions, not a model of which transitions are possible in vanilla.
const kinds=require('./types-462.json').types;
function scopeAudit(){
 const allowed=['marauder_raiders','dormant_marauders'];
 const compare={};
 for(const type of kinds){
   const normal=world(4,type);fire(normal);advance(normal,65);
   const actor=world();actor.us.is_country_type=type;fire(actor);advance(actor,65);
   const nameless=world(4,type);nameless.us.has_communications=null;fire(nameless);nameless.us.has_communications=nameless.them;advance(nameless,65);
   a.equal(normal.decisions.length,+allowed.includes(type));
   a.equal(actor.decisions.length,+(type==='default'));
   a.equal(nameless.decisions.length,0);a(!has(nameless,'sh_line_lesson'));
   const changed=[];
   for(const t of [18,48]){
     const w=world(4,'dormant_marauders');
     fire(w);advance(w,t);w.them.is_country_type=type;advance(w,65);
     a.equal(w.decisions.length,+allowed.includes(type));
     changed.push(w.decisions.length);
   }
   compare[type]={canRespond:!!actor.decisions.length,identified:!!normal.decisions.length,anonymous:!!nameless.decisions.length,afterChange:changed};
 }
 return compare;
}
// A dense synthetic sweep testing every decision boundary against an independent oracle.
// Two evaluations at each point share the public input but not the hidden employer.
const levels=[0,1,2,3,4,5,6],traits=['other','military','gestalt','closed'];
const energy=[25,250,251,400,401,500,501,750],power=[380,500,501,1250];
function cases(){
 const perLevel=levels.map(level=>({level,accepted:0,total:0}));
 let pairs=0;
 for(const lv of levels)for(const t of traits)for(const e of energy)for(const fp of power)for(const pattern of [true,false])
 for(const sight of ['unseen','near','same','far'])for(const platform of ['none','stretched','funded']){
  const w=world(lv);
  w.us.is_militarist=t==='military';w.us.is_gestalt=t==='gestalt';w.us.is_xenophobe=t==='closed';
  w.us.stock.energy=e;w.ship.fleet_power=fp;
  if(platform!=='none')w.us.any_owned_ship=[{is_defense_platform_ship:true}];
  if(platform==='stretched')w.us.ratio.alloys=.29;
  if(pattern)mark(w,'sh_line_pattern',150);
  if(sight==='same')w.ship.solar_system=w.home;
  if(sight==='far')w.site.any_neighbor_system=[];
  if(sight==='unseen')w.ship.is_in_sensor_range_of_country=null;
  for(const k of ['sh_line_case@A','sh_line_window','sh_line_lock'])mark(w,k,80);
  const expect=lv>=3&&e>250&&(lv<5||e>500)&&platform!=='stretched'&&['same','near'].includes(sight)
   &&(pattern||(lv>=4&&fp>500&&(t!=='other'||e>400)));
  for(const privateSponsor of ['A','B']){
    w.them.employer=privateSponsor;
    a.equal(group(triggers.sh_line_case,ctx(w)),expect,'point '+pairs);
  }
  perLevel[lv].total++;if(expect)perLevel[lv].accepted++;pairs++;
 }
 return {pairs,perLevel};
}
// Offline table consumed by the local reader. Changes at d+48 arrive after the first readout.
const alterations=[w=>{},w=>w.them.is_hostile=null,w=>w.us.stock.energy=25,
 w=>w.ship.is_in_sensor_range_of_country=null,w=>w.bastion.is_controlled_by=null,
 w=>mark(w,'sh_asking',45),w=>w.us.is_ai=false,w=>w.us.is_at_war=true,w=>w.us.ratio.alloys=.1];
function demo(){
 const grid=[];
 for(const lv of [4,3,5,6,2,1,0])for(const lesson of [0,300,1400,2600])
 for(const kind of [0,1,2,3])for(const profile of [0,1,2,3,4,5])for(const f of alterations){
   const w=world(lv,kind===2?'awakened_marauders':'marauder_raiders');
   w.us.any_owned_ship=[{is_defense_platform_ship:true}];
   if(lesson)mark(w,'sh_line_lesson',Math.max(0,(lv>3?2520:1080)-lesson));
   if(kind===1)w.us.has_communications=null;
   if(kind===3)w.ship.fleet_power=400;
   w.us.stock.energy=[700,350,350,350,350,150][profile];
   w.us.is_militarist=profile===2;w.us.is_gestalt=profile===3;w.us.is_xenophobe=profile===4;
   fire(w);
   const opened=has(w,'sh_line_window');
   advance(w,48);
   const assessed=has(w,'sh_line_sample');
   f(w);advance(w,65);
   grid.push(!opened?0:!assessed?1:!w.decisions.length?2:3);
 }
 a.equal(grid.length,7*4*4*6*9);return grid.join('');
}
function bills(){
 let decisions=0,points=0;
 for(const net of [5,5.01,6,10,12])for(const metal of [2,2.01,3,5,12])
 for(const raw of [0,0.01,1,2,4,10])for(const gear of [0,.01,1,2,5])
 for(const installed of [false,true])for(const when of [0,48])for(const fraction of [0.3,0.31,1.3]){
    const w=world();if(installed)w.us.any_owned_ship=[{is_defense_platform_ship:true}];
    if(when){fire(w);advance(w,when)}
    Object.assign(w.us,{monthly:{...w.us.monthly,energy:net,alloys:metal},parts:{energy:raw,alloys:gear},ratio:{energy:fraction,alloys:1.4}});
    if(!when)fire(w);
    advance(w,66);
    const ok=net>5&&metal>2&&(!installed||fraction>.3&&raw>0&&gear>0&&net>5+raw/2&&metal>2+gear/2);
    a.equal(w.decisions.length,+ok);points++;decisions+=+ok;
    a.equal(w.variables.size,0);a(!has(w,'sh_line_funded'));
 }
 return {points,decisions};
}
function summary(){
 return {
   scope:'Synthetic 4.6.2 scripted-scope interpreter. Finite native sensor inputs, mocked cooldown of 3600 days. Not measurements of combat, state recovery or game difficulty.',
   doors,breaches,bills:bills(),identityChecks:5*kinds.length,scopeAudit:scopeAudit(),exits:exits.length*2,...cases(),demoPoints:demo().length,
   synthetic:{ordinary:bare(echo),temporaryReset:bare(resets),repeatOnReview:bare(long),shortfallAfterRepeat:bare(stress),changedByOther:bare(switchAway)}
 };
}
module.exports={demo,summary,scopeAudit};
if(require.main===module)console.log(JSON.stringify(summary(),null,2));
