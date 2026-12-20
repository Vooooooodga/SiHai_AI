'use strict';
const a=require('node:assert/strict'),{model,world}=require('./review-cycle.cjs');
const {weights}=require('./phase.cjs');
const near=(x,y)=>a(Math.abs(x-y)<1e-10,x+' vs '+y);
const years=[2220,2315,2420],levels=[0,1,2,3,4,5,6];
const m={character:['is_machine_empire']},civic=name=>({...m,civics:['civic_machine_'+name]});
const sev=civic('servitor'),assim=civic('assimilator'),virt={...m,traditions:['tr_virtuality_finish']};
const nano={...m,traditions:['tr_nanotech_1'],net:{nanites:-2}};
const trophy={category:'bio_trophy_unemployment'},assimilating={assimilating:true};
const roles=[
 ['servitor',sev,{groups:[trophy]},[{groups:[]},{free_building_slots:0},{groups:[assimilating]}]],
 ['assimilator',assim,{groups:[assimilating],free_housing:-1},[{free_housing:0},{groups:[]},{free_district_slots:0}]],
 ['virtual',virt,{},[{free_jobs:1},{free_district_slots:0},{free_housing:-1}]],
 ['nanites',nano,{num_unemployed:1,districts:{district_mining:1}},[{num_unemployed:0},{free_jobs:1},{districts:{}},{free_district_slots:0}]]
];
const common=[{owned:false},{controlled:false},{has_orbital_bombardment:true},
 {has_building_construction:true},{is_under_colonization:true},{noPlanet:true}];
const homeRatio=x=>x.home/x.hold;
const societies=[],strength=[],continuity=[];
let checks=0;
function comparePressure(v,expect){
 const actual=model(v).review(0);
 const plain=model({...v,civics:[],traditions:[]}).review(0);
 a.equal(plain.scans,0);
 a(actual.scans<=1);
 if(expect){
   a.equal(actual.scans,1);
   a(actual.dist.home>plain.dist.home);
   near(homeRatio(actual.dist)/homeRatio(plain.dist),1.6);
   a(model(v).review(0,'home').budgetOpen);
   for(const key of ['guard','bridge','scout'])near(actual.dist[key]/actual.dist.hold,plain.dist[key]/plain.dist.hold);
 }else a.deepEqual(actual.dist,plain.dist);
 checks++;return {base:plain.dist.home,home:actual.dist.home};
}
for(const [society,identity,local,exclusions] of roles){
 for(const year of years)for(const level of levels){
  const v={...identity,year,level,worlds:[world(local)]};
  const pair=comparePressure(v,true);
  if(level===4)societies.push({society,year,...pair});
  for(const change of [...common,...exclusions])comparePressure({...v,worlds:[world({...local,...change})]},false);
  for(const change of [{stock:{minerals:200}},{income:{energy:0}},{net:{...v.net,energy:0}},{net:{...v.net,minerals:0}},{flags:['sh_reset']},{is_nomadic:true}])comparePressure({...v,...change},false);
  for(const change of [{is_ai:false},{is_multiplayer:true},{flags:['sh_retired']},{type:'fallen_empire'}]){
    const t=model({...v,...change}).review(0);a.equal(t.route,null);a.equal(t.scans,0);
  }
  for(const [extra,expected] of [[{is_at_war:true},'guard'],[{sh_crisis_here:true},'guard'],[{flags:['sh_hit_raid']},'guard'],
    [{flags:['sh_retry_local']},'home'],[{income:{minerals:-2}},'home'],[{is_at_war:true,income:{minerals:-2}},'guard']]){
    const t=model({...v,...extra}).review(0);a.equal(t.route,expected);a.equal(t.scans,0);a(!t.dist);
  }
 }
}
// The limiting factor and space to address it must occur on the same world.
comparePressure({...assim,worlds:[world({free_housing:-1}),world({groups:[assimilating]})]},false);
comparePressure({...sev,worlds:[world({groups:[trophy],free_building_slots:0}),world()]},false);
comparePressure({...nano,worlds:[world({num_unemployed:3}),world({districts:{district_mining:1}})]},false);
comparePressure({...virt,worlds:[world({free_jobs:1}),world({free_district_slots:0})]},false);
comparePressure({...sev,...virt,worlds:[world({groups:[trophy]}),world({groups:[trophy]})]},true);
comparePressure({...nano,worlds:[world({num_unemployed:3,districts:{district_farming:1}})]},true);
comparePressure({...nano,net:{nanites:0},worlds:[world(roles[3][2])]},false);
comparePressure({...virt,traditions:['tr_virtuality_adopt'],worlds:[world()]},false);
comparePressure({...nano,...sev,net:{nanites:0},worlds:[world(roles[3][2])]},false);
for(const year of years)for(const [ethic,key,sign] of [
 ['xenophile','bridge',1],['xenophobe','bridge',-1],['materialist','scout',1],['militarist','guard',1],
 ['pacifist','home',1],['spiritualist','home',1]
]){
 const choice=(prefix,change={})=>model({year,character:['is_'+prefix+ethic],...change}).review(0).dist;
 const weak=choice(''),strong=choice('fanatic_');
 a((strong[key]-weak[key])*sign>0);a.deepEqual(choice('absolute_'),strong);
 for(const k of Object.keys(weak))if(k!==key)near(weak[k]/weak.hold,strong[k]/strong.hold);
 for(const [attr,suffix] of [['is_subject','bridge'],['is_homicidal','bridge'],['is_nomadic','home']])a.equal(choice('fanatic_',{[attr]:true})[suffix],0);
 a.equal(choice('fanatic_',{rivals:0}).guard,0);
 a.equal(choice('fanatic_',{has_ai_expansion_plan:false}).scout,0);
 strength.push({year,ethic,key,usual:weak[key],strong:strong[key]});
}
// Compare annual table and the narrower phase evaluator on their common subset.
for(const level of levels)for(const year of years)for(const character of [[],['is_machine_empire'],['is_pacifist'],['is_fanatic_materialist','is_xenophile'],['is_absolute_xenophobe']]){
 const v={year,level,character};
 const r=model(v).review(0).dist;
 a.deepEqual(r,weights({...v,mid:2300,end:2400,room:true,energy:true,minerals:true,treaties:true,open:true,nomad:false,rivals:1,history:[],cover:false,civics:[]}));
}
function stable(route,extra={},day=20){
 const sim=model(extra);
 const chosen=sim.review(0,route);a.equal(chosen.route,route);
 sim.complete(day,route);
 sim.advance(day+104);a(!sim.flags.has('sh_review_earned'));
 sim.advance(day+105);return sim;
}
for(const year of years)for(const level of levels)for(const route of ['home','scout']){
 if(level===0){a(!model({year,level}).review(0,route).carry.length);continue}
 const sim=stable(route,{year,level});
 const marker=route==='home'?'sh_home_fit':'sh_frontier_fit';
 a(sim.flags.has(marker));
 a.equal(sim.flags.has('sh_review_earned'),level>=3);
 const before=model({year,level,flags:[marker]}).review(0).dist;
 const after=sim.review(360,route);
 a.equal(sim.flags.has('sh_review_earned'),false);
 if(level<3){a.deepEqual(after.dist,before);continue}
 a.deepEqual(after.carry,['sh_carry_'+route]);
 near((after.dist[route]/after.dist.hold)/(before[route]/before.hold),1.25);
 a(after.dist[route]>before[route]&&after.dist[route]<1);
 if(level===4)continuity.push({year,route,without:before[route],withReview:after.dist[route]});
 a.deepEqual(sim.review(720).dist,before);
 const queued=route==='home'?{worlds:[world({has_building_construction:true})]}:{constructor:'mining_station'};
 const concurrent=stable(route,{year,level});Object.assign(concurrent.s,queued);
 a.deepEqual(concurrent.review(360).dist,model({year,level,flags:[marker],...queued}).review(0).dist);
}
for(const route of ['home','scout']){
 const prior=route==='home'?'sh_home_':'sh_frontier_';
 for(const flag of ['sh_cg_cost','sh_border_risk','sh_hazard','sh_hit_unknown','sh_screen','sh_raided_again','sh_reset',prior+'poor']){
   const sim=stable(route);sim.flags.set(flag,Infinity);a.deepEqual(sim.review(360).carry,[]);
 }
 for(const [p,forced] of [[{is_at_war:true},'guard'],[{sh_crisis_here:true},'guard'],[{income:{minerals:-2}},'home']]){
   const sim=stable(route);if(p.income)Object.assign(sim.s.income,p.income);else Object.assign(sim.s,p);a.equal(sim.review(360).route,forced);a(!sim.flags.has('sh_review_earned'));
 }
 const reset=stable(route);reset.reset();a.deepEqual(reset.review(360).carry,[]);
 const stale=stable(route);a.deepEqual(stale.review(500).carry,[]);
 const neg=stable(route);neg.s.net.energy=0;a.deepEqual(neg.review(360).carry,[]);
 const changed=stable(route);changed.s.net.minerals=0;a.deepEqual(changed.review(360).carry,[]);
 const once=stable(route,{flags:[prior+'poor']});a.deepEqual(once.review(360).carry,[]);
 const shock=model();shock.review(0,route);shock.complete(15,route);shock.advance(65);
 shock.s.income.energy=-2;shock.advance(125);shock.s.income.energy=5;a.deepEqual(shock.review(360).carry,[]);
}
// Matching a new plan after its adoption cannot reassign a previous completion.
const crossover=model();crossover.review(0,'home');crossover.complete(290,'home');
crossover.review(360,'home');crossover.advance(399);a(!crossover.flags.has('sh_review_earned'));
a.deepEqual(crossover.review(720).carry,[]);
const different=model();different.review(0,'scout');different.complete(15,'home');different.advance(121);
a(!different.flags.has('sh_review_earned'));
const emergency=model({flags:['sh_retry_local']});a.equal(emergency.review(0).route,'home');
emergency.complete(20,'home');emergency.flags.delete('sh_retry_local');a.deepEqual(emergency.review(360).carry,[]);
const lost=stable('scout');lost.s.has_ai_expansion_plan=false;
const closed=lost.review(360);a.equal(closed.dist.scout,0);a.deepEqual(closed.carry,[]);
const bio=stable('scout',{country_uses_bio_ships:true});bio.s.net.food=0;a.deepEqual(bio.review(360).carry,[]);
// Fresh local evidence suspends a prior orbital preference, not a real build.
const change=stable('scout',sev);change.s.worlds=[world({groups:[trophy]})];
const redirect=change.review(360);
a.deepEqual(redirect.carry,[]);
a.deepEqual(redirect.dist,model({...sev,worlds:change.s.worlds,flags:['sh_frontier_fit']}).review(0).dist);
const keepOrder=stable('scout',sev);keepOrder.s.worlds=change.s.worlds;keepOrder.s.constructor='mining_station';
const pending=keepOrder.review(360);
near((pending.dist.scout/pending.dist.hold)/(redirect.dist.scout/redirect.dist.hold),1.25);
const staleFrame=model({flags:['sh_home_opportunity','sh_carry_scout','sh_carry_home']}).review(0);
a.deepEqual(staleFrame,model().review(0));
console.log(JSON.stringify({scope:'Restricted .20, .44 and .45 interpreter with supplied completion and native condition proxies. No game actions or realized spending.',pressureComparisons:checks,societies,strength,continuity},null,2));
