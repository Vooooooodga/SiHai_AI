'use strict';
const {setup}=require('./accord.cjs'),{parse,get}=require('./syntax.cjs'),a=require('node:assert/strict');
const {model}=require('./review-cycle.cjs');
const {maps,abundance}=require('../experiments/accord/native.json');
const budgets=parse('common/ai_budget/sihai_landscape.txt');
const events=parse('events/sihai_landscape.txt');
const done=get(events,'ship_event');a.equal(get(done,'id'),'sihaiwater.157');
a.equal(get(get(get(done,'immediate'),'owner'),'remove_country_flag'),'sh_near_ore');
a(get(get(parse('common/on_actions/sihai_projects.txt'),'on_building_mining_station'),'events').some(t=>t[0]==='sihaiwater.157'));
function planet(p={}){return {is_in_sensor_range_of_country:true,is_surveyed:true,has_orbital_station:false,has_deposit_for:'shipclass_mining_station',num_minerals:2,...p}}
function exit(p={}){return {is_in_sensor_range_of_country:true,is_surveyed:true,has_access_fleet:true,has_owner:false,...p}}
function contact(p={}){return {has_communications:true,is_country_type:'default',...p}}
function observe({ores=[],routes=[],peers=[],level=4,year=2325,extra={},system={},bio=false,short=false,plans=true}={}){
 const origin={is_within_borders_of:true,is_in_sensor_range_of_country:true,planets:ores,links:routes,...system};
 const s=setup({a:{is_difficulty:level,bases:[{solar_system:origin}],colonies:[{solar_system:origin}],neighbors:peers,
    sh_interdependent:true,has_ai_expansion_plan:plans,country_uses_bio_ships:bio,stock:{minerals:700},income:{minerals:short?-5:8},...extra}});
 s.fire(156);const first=s.checks();const before=new Map(s.A.flags);s.fire(156);a.deepEqual(s.A.flags,before);
 const flags=[...before.keys()].filter(k=>['sh_near_ore','sh_many_exits','sh_crowded'].includes(k));
 const prior=model({level,year,sh_interdependent:true,has_ai_expansion_plan:plans,flags,stock:{minerals:700},income:{minerals:short?-5:8}});
 const roll=prior.review(0,'hold');
 const weights=roll.dist??null;
 if(short){
  a.equal(roll.route,'home');s.add(s.A,'home',375);s.fire(125);
  a(s.yes(s.A,'make_minerals'))
 }
 const spending=()=>budgets.filter(([,,b])=>s.allowed(get(b,'potential'))).map(([,,b])=>get(b,'resource'));
 const atStart=spending();s.advance(65);a.deepEqual(spending(),[]);
 return {flags,weights,atStart,checks:first}
}
const crowd=[contact(),contact(),contact()];
const fixtures={baseline:{},rich:{ores:[planet()]},exits:{routes:[exit(),exit()]},known:{peers:crowd},
 combined:{ores:[planet()],routes:[exit(),exit()],peers:crowd},drawdown:{ores:[planet()],short:true},biological:{ores:[planet()],short:true,bio:true}};
const examples=Object.fromEntries(Object.entries(fixtures).map(([k,s])=>[k,observe(s)]));
const plain=examples.baseline.weights;
a(examples.rich.weights.scout>plain.scout);a(examples.exits.weights.scout>plain.scout);a(examples.known.weights.bridge>plain.bridge);
a(examples.combined.weights.scout>examples.known.weights.scout);
a.deepEqual(examples.drawdown.atStart,['minerals']);a.deepEqual(examples.biological.atStart,['food']);
for(const p of [{has_orbital_station:true},{is_surveyed:false},{is_in_sensor_range_of_country:false},{num_minerals:0},{has_deposit_for:'shipclass_research_station'}])
 a.deepEqual(observe({ores:[planet(p)],short:true}).atStart,[]);
for(const x of [{is_surveyed:false},{has_access_fleet:false},{has_owner:true},{is_in_sensor_range_of_country:false}])
 a.deepEqual(observe({routes:[exit(),exit(x)]}).flags,[]);
for(const p of [{has_communications:false},{is_country_type:'fallen_empire'}])a.deepEqual(observe({peers:[contact(),contact(),contact(p)]}).flags,[]);
for(const k of ['is_multiplayer','is_at_war','is_nomadic','sh_special_danger','sh_joint_alert'])a.deepEqual(observe({...fixtures.combined,extra:{[k]:true}}).flags,[]);
for(const p of [{is_ai:false},{marks:[]},{marks:['start','retired']},{is_country_type:'fallen_empire'}])a.deepEqual(observe({...fixtures.combined,extra:p}).flags,[]);
for(const p of [{stock:{minerals:550}},{income:{minerals:-12}},{income:{minerals:-5,energy:0}},{marks:['start','invested']},{marks:['start','asking']}])
 a.deepEqual(observe({...fixtures.drawdown,extra:p}).atStart,[]);
a.deepEqual(observe({...fixtures.biological,extra:{stock:{minerals:700,food:600}}}).atStart,[]);
a.deepEqual(observe({...fixtures.rich,plans:false}).flags,[]);
a.deepEqual(observe({...fixtures.drawdown,system:{is_within_borders_of:false}}).atStart,[]);
let hidden=0,visible=0;const local=[];
for(const {stars} of maps)for(let setting=abundance[0];setting<=abundance[2];setting++){
 // Each nominal size and resource label is tested with exactly the same contrasting local facts.
 // No inference about how likely those facts are on a real map.
 for(const year of [2225,2325,2450])for(let level=0;level<=6;level++){
  const sample=hiddenMinerals=>observe({year,level,extra:{unreadGlobalSettings:{stars,setting}},
   ores:[planet({is_surveyed:false,num_minerals:hiddenMinerals})],
   routes:[exit(),exit({is_surveyed:false,has_owner:!!hiddenMinerals})],
   peers:[contact(),contact(),contact({has_communications:false,is_country_type:hiddenMinerals?'fallen_empire':'default'})]});
  const unknown=sample(0);a.deepEqual(unknown,sample(1000));a.deepEqual(unknown.flags,[]);hidden++;
  const known=observe({...fixtures.combined,year,level});
  if(level===0)a.deepEqual(known.flags,[]);
  else{a.equal(known.flags.length,3);a(known.weights.scout>unknown.weights.scout);visible++}
  if(setting===abundance[1]&&year===2325&&level===4)local.push({stars,unknown:unknown.weights,known:known.weights});
 }
}
a.equal(hidden,630);a.equal(visible,540);
for(const x of local){a.deepEqual(x.known,local[0].known);a.deepEqual(x.unknown,local[0].unknown)}
// Synthetic upper-load check. Clone controlled systems without invoking a galaxy generator.
const synthetic=[];
for (const data of maps) {
 const n=data.stars,owned=Array.from({length:n},()=>({solar_system:{
    is_within_borders_of:true,is_in_sensor_range_of_country:true,
    links:[exit({has_owner:true}),exit({is_surveyed:false}),exit({has_access_fleet:false})],
    planets:[planet({num_minerals:0}),planet({has_orbital_station:true}),planet({is_surveyed:false})]
 }}));
 const blank=observe({extra:{bases:owned,colonies:owned}});
 a.deepEqual(blank.flags,[]);
 owned[n-1].solar_system.planets.push(planet());
 const last=observe({extra:{bases:owned,colonies:owned}});
 a.deepEqual(last.flags,['sh_near_ore']);a(last.weights.scout>blank.weights.scout);
 synthetic.push({syntheticSystems:n,emptyChecks:blank.checks,lastChecks:last.checks});
}
const step=synthetic[1].emptyChecks-synthetic[0].emptyChecks;
a(step>0);
for(let i=1;i<synthetic.length;i++)a.equal(synthetic[i].emptyChecks-synthetic[i-1].emptyChecks,step);
console.log(JSON.stringify({synthetic,scope:'Controlled local facts and hidden-input invariance only. No galaxy, slider effect, economy or game simulated.',hidden,visible,examples,local},null,2));
