'use strict';
// Apply the parsed event bodies with controlled inputs. External policy
// notification order and cooldown are deliberately configurable.
const assert=require('node:assert/strict');
const {parse,get}=require('./syntax.cjs');
const tree=['sihai','sihai_response','sihai_security','sihai_external'].flatMap(f=>parse('common/scripted_triggers/'+f+'.txt'));
const effects=parse('common/scripted_effects/sihai.txt');
const events=['sihai_response','sihai_security'].flatMap(f=>parse('events/'+f+'.txt'));
const callbacks=parse('common/on_actions/sihai.txt');
const triggers=name=>get(get(callbacks,name),'events').map(x=>x[0]);
assert.deepEqual(triggers('on_monthly_pulse_country'),['sihaiwater.6','sihaiwater.70','sihaiwater.14','sihaiwater.116','sihaiwater.142']);
assert.deepEqual(triggers('on_policy_changed'),['sihaiwater.71','sihaiwater.72','sihaiwater.87','sihaiwater.106']);
function observer(initial={}){
  let now=0,v={military:true,ai:true,level:4,privileged:false,gestalt:false,war:false,subject:false,
  cg:800,net:2,alloys:750,alnet:3,allowed:true,unlock:3600,last:'economic_policy',control:'default',
  mode:'immediate',...initial};
  const flags=new Map([['sh_start',Infinity],['sh_conversion',4680],['sh_commit_econ',3600]]);
  const trace=[],set=(k,n)=>flags.set(k,now+n),has=k=>flags.get(k)>now;
  const eq=(x,op,y)=>op==='>'?x>+y:op==='<'?x<+y:(assert.equal(op,'='),x===+y);
  function test([k,op,x]){
    const yes=b=>{assert(['yes','no'].includes(x));return !!b===(x==='yes')};
    if(k==='OR')return x.some(test);
    if(k==='NOT')return !x.every(test);
    if(k==='NOR')return !x.some(test);
    if(k==='AND')return x.every(test);
    if(k==='has_country_flag')return has(x);
    if(k==='is_difficulty')return eq(v.level,op,x);
    if(k==='has_policy_flag'){assert.equal(x,'economic_policy_military');return v.military}
    if(k==='last_changed_policy')return x===v.last;
    if(k==='can_change_policy'){assert.equal(x,'economic_policy');return now>=v.unlock}
    if(k==='can_set_policy'){assert.equal(get(x,'policy'),'economic_policy');assert.equal(get(x,'option'),'economic_policy_balanced');return v.allowed}
    if(k==='has_resource'||k==='has_monthly_income'){
      const isStock=k==='has_resource',asset=get(x,isStock?'type':'resource');
      const [,cmp,n]=x.find(t=>t[0]===(isStock?'amount':'value'));
      assert(['alloys','consumer_goods'].includes(asset));
      return eq(asset==='alloys'?(isStock?v.alloys:v.alnet):(isStock?v.cg:v.net),cmp,n);
    }
    if(k==='is_country_type')return v.control===x;
    if(k==='is_ai')return yes(v.ai);
    if(k==='is_multiplayer')return yes(v.multiplayer);
    if(k==='is_gestalt')return yes(v.gestalt);
    if(k==='is_at_war')return yes(v.war);
    if(k==='is_subject')return yes(v.subject);
    if(k.startsWith('sh_'))return yes(get(tree,k).every(test));
    throw Error('Unsupported trigger '+k);
  }
  function run(num){
    const e=events.find(([k,,x])=>k==='country_event'&&get(x,'id')==='sihaiwater.'+num)[2];
    if(get(e,'trigger').every(test)) apply(get(e,'immediate'));
  }
  function apply(block){
    let matched=false;
    for(const [k,,x] of block){
      if(k==='limit')continue;
      if(k==='if'||k==='else_if'){
        if(k==='if')matched=false;
        if(!matched&&get(x,'limit').every(test)){matched=true;apply(x)}
      }else if(k==='else'){if(!matched)apply(x)}
      else if(k==='remove_country_flag')flags.delete(x);
      else if(k==='set_timed_country_flag')set(get(x,'flag'),+get(x,'days'));
      else if(k==='log')trace.push([now,JSON.parse(x)]);
      else if(k==='sh_end_conversion'){assert.equal(x,'yes');apply(get(effects,k))}
      else if(k==='set_policy'){
        assert.equal(get(x,'policy'),'economic_policy');
        assert.equal(get(x,'option'),'economic_policy_balanced');
        assert.equal(get(x,'cooldown'),'yes');
        assert(now>=v.unlock&&v.allowed&&has('sh_return_order')&&v.military);
        trace.push([now,'attempt']);
        if(v.mode!=='refuse'){
          v.military=false;v.last='economic_policy';v.unlock=now+3600;
          if(v.mode==='immediate')run(71);
        }
      }else throw Error('Unsupported effect '+k);
    }
  }
  return {trace,has,set,v,step(t,seen={},kind='month'){
    assert(t>=now);now=t;Object.assign(v,seen);
    if(kind==='callback')run(71);
    if(kind==='month'){run(70);run(14)}
    return [...flags.keys()].filter(has).sort();
  }};
}
const counting=(o,s)=>o.trace.filter(([d,t])=>t===s).length;
const low={cg:380,net:-8},ok={cg:920,net:8},neutral={cg:745,net:1};
const cases=[low,ok,neutral,{cg:600,net:-1},{cg:590,net:0},{cg:905,net:5},{cg:900,net:6}];
let paths=0;
for(const level of [3,4,6])for(let path=0;path<7**5;path++){
  const s=observer({level});
  let prev=-1,cost=false;
  for(let step=0;step<5;step++){
    const c=Math.floor(path/7**step)%7;
    if(level>=4&&prev===c){if(c===0)cost=true;if(c===1)cost=false}
    s.step((step+1)*30,cases[c]);
    assert.equal(s.has('sh_cg_cost'),cost);
    assert(!s.has('sh_verify_calm')&&!s.has('sh_verify_civilian'));
    assert(s.v.military);
    prev=c;
  }
  paths++;
}
let forgotten=observer();
forgotten.step(30,low);forgotten.step(60,low);
assert(forgotten.has('sh_cg_cost'));
forgotten.step(750,neutral);assert(forgotten.has('sh_cg_cost'));
forgotten.step(780,neutral);assert(!forgotten.has('sh_cg_cost'));
let delayed=observer();delayed.step(30,low);delayed.step(90,low);
assert(!delayed.has('sh_cg_cost'));
for(const mod of [{ai:false},{multiplayer:true},{control:'gray_goo'},{gestalt:true}]){
 const s=observer(mod);
 for(const n of [30,60,3600,3630])s.step(n,low);
 assert(!s.has('sh_cg_cost')&&!s.trace.length);
}
const actions={};
for(const mode of ['immediate','later','refuse']){
 const s=observer({mode});
 s.step(3570);assert(!s.has('sh_verify_calm'));
 s.step(3600);assert(s.has('sh_verify_calm'));
 s.step(3630);
 if(mode==='later')s.step(3631,{},'callback');
 assert(!s.has('sh_return_order')&&!s.has('sh_verify_calm'));
 assert.equal(counting(s,'SIHAI RETURN EXTERNAL'),0);
 assert.equal(counting(s,'SIHAI REBALANCE'),mode==='refuse'?0:1);
 assert.equal(s.has('sh_conversion'),mode==='refuse');
 assert.equal(s.has('sh_commit_econ'),mode!=='refuse');
 actions[mode]=s.trace;
}
for(const kind of ['month','callback']){
 const s=observer();
 s.step(30,low);s.step(60,low);
 s.step(65,{last:'diplo_stance'},'callback');assert(s.has('sh_conversion'));
 s.step(90,{last:'economic_policy',military:false},kind);
 assert(!s.has('sh_conversion')&&!s.has('sh_cg_cost')&&s.has('sh_commit_econ'));
 assert.equal(counting(s,'SIHAI REBALANCE'),0);
 assert.equal(counting(s,kind==='callback'?'SIHAI RETURN EXTERNAL':'SIHAI RETURN OBSERVED'),1);
 s.step(3600,{military:true,...neutral});s.step(3630);
 assert.equal(counting(s,'attempt'),0);
 actions[kind]=s.trace;
}
const urgent={cg:140,net:-9,alnet:-1},calm={...ok,alnet:2};
for(const pair of [[urgent,calm],[calm,urgent]]){
 let s=observer();
 s.step(3600,pair[0]);s.step(3630,pair[1]);assert(!s.trace.length);
 s.step(3660);assert.equal(counting(s,'SIHAI REBALANCE'),1);
}
let stops=0;
for(const mod of [{war:true},{subject:true},{ai:false},{multiplayer:true},{gestalt:true},{control:'gray_goo'},{unlock:3645},{allowed:false},{military:false},{alloys:500},{alnet:0},
 ...['sh_defend','sh_reset','sh_edge_gap','sh_screen','sh_pace','sh_observing','sh_asking','sh_hit_crisis','sh_watch','sh_notice','sh_many_fronts','sh_border_risk','sh_hit_unknown'].map(flag=>({flag}))]){
 const s=observer();s.step(3600);assert(s.has('sh_verify_calm'));
 if(mod.flag)s.set(mod.flag,41);
 s.step(3630,mod);
 assert.equal(counting(s,'attempt'),0,JSON.stringify(mod));stops++;
}
const {weights}=require('./phase.cjs');
let comparisons=0;
const choices=[];
for (const year of [2220,2310,2420])for(const level of [3,4,5,6])for(const [government,ethic] of [
 ['democratic_authority','pacifist'],['oligarchic_authority','materialist'],['dictatorial_authority','militarist'],
 ['imperial_authority','spiritualist'],['megacorp','xenophile']]){
 const x={year,mid:2300,end:2400,room:true,energy:true,minerals:true,treaties:true,cover:false,rivals:1,level,
  nomad:false,open:true,character:['is_'+government,'is_'+ethic],civics:[]};
 const read=(m,h)=>weights({...x,military:m,history:h});
 const flags=['sh_cg_cost','sh_conversion'],pa=read(true,['sh_conversion']),pb=read(true,flags);
 assert.deepEqual(pa,read(false,flags));
 assert.deepEqual(pa,read(true,['sh_cg_cost']));
 if(level<4)assert.deepEqual(pa,pb);
 else {
   assert(pb.home>pa.home&&pb.scout<pa.scout);
   assert(Math.abs((pb.home/pb.scout)/(pa.home/pa.scout)-1.6/.60)<1e-9);
 }
 choices.push({year,level,government,ethic,normal:pa,pressure:pb});
 comparisons++;
}
console.log(JSON.stringify({scope:'Offline interpreter for .70 .71 .14 only, regular pulse dates. Annual choices are conditional weights, not empirical probabilities.',paths,stops,actions,comparisons,choices},null,2));
