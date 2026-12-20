'use strict';
// Executes the plan files, with explicit stand-ins for the engine and previously tested modules.
// This checks conditional paths, not Stellaris execution, economic effects, or real probabilities.
const {parse,get}=require('./syntax.cjs'),a=require('node:assert/strict');
const read=p=>parse('common/'+p+'/sihai_plan.txt');
const tr=read('scripted_triggers'),fx=read('scripted_effects').concat(parse('common/scripted_effects/sihai_accord.txt')),events=parse('events/sihai_plan.txt');
const budget=read('ai_budget'),tiers=parse('common/economic_plans/sihai.txt');
const prior=parse('common/scripted_triggers/sihai.txt');
for(const name of ['sh_machine','sh_active','sh_speaker','sh_deficit'])tr.push([name,'=',get(prior,name)]);
const on=parse('common/on_actions/sihai.txt');
a.deepEqual(get(get(on,'on_yearly_pulse_country'),'events').map(r=>r[0]),[30,156,20,125,10].map(n=>'sihaiwater.'+n));
for(const [f,k] of [['sihai','sh_reopen'],['sihai_interrupt','sh_displace']])a.equal(get(get(parse('common/scripted_effects/'+f+'.txt'),k),'sh_cancel_session'),'yes');
const at=n=>{const r=events.filter(([k,,b])=>k.endsWith('_event')&&get(b,'id')==='sihaiwater.'+n);a.equal(r.length,1);return r[0]};
for(const [h,,b] of read('on_actions')){const n=+get(b,'events')[0][0].split('.')[1];a.equal(at(n)[0],({129:'carrier_event',130:'carrier_event',133:'leader_event',137:'carrier_event',138:'agreement_event'})[n]||'country_event',h)}
a.equal(tiers.length,6);a.equal(budget.length,12);
const names=new Set();
for(const [tier,,subs] of tiers){
 a.equal(subs.length,16);
 for(const [k,,b] of subs){
  a.equal(k,'subplan');a.deepEqual(b.map(t=>t[0]),['set_name','potential','focus']);
  names.add(get(b,'set_name'));
  for(const [,o,v] of get(b,'focus'))a(o==='='&&+v>0);
 }
}
a.equal(names.size,96);
const yes='is_ai is_ruler is_democratic_authority is_researching_any_technology country_uses_food country_uses_consumer_goods has_agenda_selected has_communications has_rival is_controlled_by is_owned_by is_unemployed can_work_specific_job'.split(' ');
const no='is_at_war is_multiplayer is_subject is_homicidal is_nomadic is_gestalt is_megacorp is_oligarchic_authority is_overlord is_pacifist is_materialist is_spiritualist is_militarist is_egalitarian is_authoritarian is_xenophile is_xenophobe is_galactic_community_member is_proposing_resolution ai_wants_to_negotiate_agreement has_federation has_unlocked_all_traditions has_potential_claims has_crisis_level has_commercial_pact has_non_aggression_pact has_defensive_pact is_in_federation_with country_uses_bio_ships is_lithoid_empire is_infernal_empire is_guided_sapience_empire has_technology can_build_megastructures sh_sensitive_link sh_disputed is_hostile is_same_value is_disabled is_cloaked is_in_combat sh_frontier sh_special_danger sh_joint_alert sh_early sh_interdependent is_under_colonization has_orbital_bombardment has_building_construction'.split(' ');
const defaults=Object.fromEntries([...yes.map(k=>[k,true]),...no.map(k=>[k,false])]);
function run(change={}){
 const c={...defaults,is_country_type:'default',has_election_type:'democratic',is_difficulty:4,
  ai_colonize_plans:0,num_research_agreements:0,num_commercial_pacts:0,num_rivals:0,used_naval_capacity_percent:0.7,
  off_war_exhaustion_sum:0,def_war_exhaustion_sum:0,ruler:'A',bloc:'a',civics:[],trad:[],marks:['home'],
  neighbor:false,intel:false,superior:false,worlds:[],...change};
 const flags=new Map([...(c.unregistered?[]:['start']),...c.marks].map(k=>['sh_'+k,Infinity]));
 const jobs=[],draws=[],logs=[],tickets=[];
 let day=0,reads=0;
 const has=s=>flags.has('sh_'+s);
 const ref=s=>s.replace('@ruler.pop_faction','@'+c.bloc).replace('@ruler','@'+c.ruler);
 function cmp(x,o,v){
  a(Number.isFinite(x)&&Number.isFinite(+v),[x,o,v].join(' '));
  return ({'=':x===+v,'>':x>+v,'<':x<+v,'>=':x>=+v,'<=':x<=+v})[o];
 }
 const all=(b,obj=c)=>b.every(t=>test(t,obj));
 function test([k,o,v],obj=c){
  if(k==='OR'||k==='NOR')return v.some(t=>test(t,obj))===(k==='OR');
  if(k==='NOT'||k==='AND')return all(v,obj)===(k==='AND');
  if(k==='has_country_flag')return flags.has(ref(v));
  if(k==='has_resource'||k==='has_monthly_income'){
    const stock=k==='has_resource',type=get(v,stock?'type':'resource');
    return cmp(c[stock?'stock':'income']?.[type]??(stock?1000:10),v[1][1],get(v,stock?'amount':'value'));
  }
  if(k==='exists')return !!({ruler:c.ruler,'ruler.pop_faction':c.ruler&&c.bloc,planet:obj.planet,from:true,owner:true,solar_system:true})[v];
  if(['root','ruler','from','owner'].includes(k))return all(v);
  if(k==='any_relation')return c.num_commercial_pacts>0&&all(v,{...c,has_commercial_pact:true,has_rival:false});
  if(k==='solar_system')return all(v);
  if(['sh_sensitive_link','sh_disputed','is_hostile','is_same_value','is_in_sensor_range_of_country','is_within_borders_of'].includes(k)){a.equal(typeof obj[k],'boolean',k);return obj[k]}
  if(k==='any_owned_colony')return c.worlds.some(w=>all(v,w));
  if(k==='planet')return all(v,obj.planet);
  if(k==='any_owned_pop_group')return obj.pops.some(g=>all(v,g));
  if(k==='num_free_districts')return cmp(obj[get(v,'type')]??0,v[1][1],get(v,'value'));
  if(k==='has_trait')return obj.trait===v;
  if(k==='can_work_specific_job')return obj.job===v;
  if(k==='any_neighbor_country')return c.neighbor&&all(v);
  if(k==='has_intel'){a.equal(get(v,'intel'),'relative_fleet');return c.intel}
  if(k==='relative_power'){a(c.intel);reads++;a.equal(get(v,'category'),'fleet');a.equal(v[2][1],'>');return c.superior}
  if(k==='has_valid_civic')return c.civics.includes(v);
  if(k==='has_active_tradition')return c.trad.includes(v);
  if(k==='always')return v==='yes';
  if(['has_crisis_level','has_technology','is_proposing_resolution','has_communications','has_rival','has_non_aggression_pact','has_commercial_pact','has_defensive_pact','is_in_federation_with','is_owned_by','is_controlled_by'].includes(k))return obj[k]??c[k];
  let val=obj[k]??c[k];
  if(val===undefined)val=all(get(tr,k),obj);
  if(typeof val==='number')return cmp(val,o,v);
  if(typeof val==='boolean'){a(['yes','no'].includes(v),k);return val===(v==='yes')}
  a.equal(typeof val,'string');return val===v;
 }
 function apply(b){
  let done=false;
  for(const [k,,v] of b){
   if(k==='limit'||k==='modifier')continue;
   if(k==='if')done=false;
   if(['if','else_if','else'].includes(k)){if(!done&&(k==='else'||all(get(v,'limit')))){done=true;apply(v)}continue}
   if(k==='set_timed_country_flag'){flags.set(ref(get(v,'flag')),day+Number(get(v,'days')));continue}
   if(k==='remove_country_flag'){flags.delete(ref(v));continue}
   if(k==='country_event'){jobs.push([day+Number(get(v,'days')),+get(v,'id').split('.')[1]]);continue}
   if(k==='log'){logs.push([day,v.replaceAll('"','').replace('SIHAI PLAN ','')]);continue}
   if(k==='from'||k==='owner'){apply(v);continue}
   if(k==='random_list'){
    const weights=v.map(([n,,b])=>b.filter(t=>t[0]==='modifier').reduce((s,[,,m])=>s*(all(m.filter(t=>t[0]!=='factor'))?Number(get(m,'factor')):1),Number(n)));
    const total=weights.reduce((a,b)=>a+b,0);a(total>0);
    const u=tickets.shift()??0;a(u>=0&&u<1);
    let p=u*total;const idx=weights.findIndex(w=>(p-=w)<0);
    a(idx>=0&&weights[idx]>0);draws.push({weights,idx});apply(v[idx][2]);continue
   }
   a.equal(v,'yes',k);apply(get(fx,k));
  }
 }
 function fire(n,...u){tickets.push(...u);const body=at(n)[2];if(all(get(body,'trigger')))apply(get(body,'immediate'));tickets.length=0}
 function advance(delta){
  const to=day+delta;
  const step=d=>{day=d;for(const [f,t] of flags)if(t<=day)flags.delete(f)};
  while(jobs.length&&jobs.sort(([a],[b])=>a-b)[0][0]<=to){const [d,n]=jobs.shift();step(d);fire(n)}
  step(to);
 }
 function summary(){
  const views=tiers.map(([, ,subs])=>subs.filter(([,,s])=>all(get(s,'potential'))).map(([,,s])=>get(s,'focus').map(t=>t[0]).join('+')));
  for(const v of views){a(v.length<=1);a.deepEqual(v,views[0])}
  return {focus:views[0][0]||null,budgets:budget.filter(([,,s])=>all(get(s,'potential'))).map(([k])=>k.slice('sihai_plan_'.length))};
 }
 return {c,fire,advance,summary,draws,logs,has,jobs,flags,reads:()=>reads,interrupt:()=>apply(get(fx,'sh_cancel_session'))}
}

const blank={focus:null,budgets:[]},examples={},elect=[],outcomes=[];
const pick=(s,u=0,r=0)=>{const m=run(s);m.fire(125,u,r);return m};
const labs='physics_research+society_research+engineering_research';
function election(extra={},leader='B',bloc='b',ticket=.5){
 const m=run(extra);m.fire(122);m.advance(40);m.fire(123);m.fire(123);
 m.c.ruler=leader;m.c.bloc=bloc;m.advance(2);m.fire(125,0,ticket);
 elect.push({leader,bloc,system:extra.has_election_type||'democratic',civics:extra.civics||[],ticket,signals:m.logs.slice(),focus:m.summary().focus});
 return m;
}
const parl={civics:['civic_parliamentary_system']},corp={is_democratic_authority:false,is_megacorp:true,has_election_type:'oligarchic'};
a.equal(election(parl,'A','b').summary().focus,labs);
a.equal(election({},'B','a').summary().focus,labs);
a.equal(election({},'B',null).summary().focus,labs);
a.equal(election({},'B','b').has('debate'),true);
a.equal(election({},'B','b',.1).summary().focus,labs);
a.equal(election({is_egalitarian:true}).summary().focus,null);
a.equal(election(parl).has('bill_lab'),false);
a.equal(election({...corp,stock:{energy:600}}).has('bill_lab'),false);
a.equal(election(corp).summary().focus,labs);
a.equal(election({civics:['civic_shadow_council']},'B','b',.99).summary().focus,labs);
for(const reason of ['clear','deficit','war','no_quorum','reform','player','no_leader','replaced']){
 const m=election({...parl,num_research_agreements:1});
 a(m.has('debate'));a.deepEqual(m.summary(),blank);m.advance(44);
 if(reason==='war')m.c.is_at_war=true;
 if(reason==='reform')m.interrupt();
 if(reason==='player')m.c.is_ai=false;
 if(reason==='deficit')m.c.income={energy:-1};
 if(reason==='no_quorum')m.c.num_research_agreements=0;
 if(reason==='replaced')m.c.ruler='C';
 if(reason==='no_leader')m.c.ruler=null;
 m.advance(1);a.equal(m.summary().focus,reason==='clear'?labs:null);
 a.equal(m.draws.length,1);const n=m.logs.length;m.fire(126);a.equal(m.logs.length,n);
 outcomes.push({reason,logs:m.logs,focus:m.summary().focus});
}
for(const p of [{is_ai:false},{is_multiplayer:true},{unregistered:true},{is_country_type:'fallen_empire'},{marks:['home','retired']},{is_nomadic:true}]){
 const m=run(p);m.fire(122);m.fire(123);m.advance(2);m.fire(125);a.deepEqual(m.summary(),blank);a.equal(m.jobs.length,0);a(!m.has('cycle_lock'));
}
for(const change of [{ruler:null},{is_gestalt:true},{is_at_war:true},{is_democratic_authority:false},{has_election_type:'oligarchic'}]){
 const m=run(change);m.fire(122);a(!m.has('vote_open'));m.fire(123);a(!m.jobs.length);
}
{
 const m=run();m.fire(122);m.advance(302);m.c.ruler='C';m.fire(123);a(!m.jobs.length);m.fire(122);a(!m.has('vote_open'));
 m.advance(29);m.fire(122);a(m.has('vote_open'));m.interrupt();m.fire(123);a(!m.jobs.length)
}
const specs={
 lab:[{},0,labs,[],132],
 civic:[{is_researching_any_technology:false,has_agenda_selected:false},0,'unity',['customs','staff'],133],
 firm:[{...corp,marks:['bridge'],has_rival:false,num_commercial_pacts:2,stock:{trade:3000},civics:['civic_private_prospectors'],ai_colonize_plans:1},0,'trade',['commercial','sponsor'],129],
 pact:[{marks:['bridge'],is_overlord:true,ai_wants_to_negotiate_agreement:true,is_galactic_community_member:true},0,'unity',['council','negotiation'],138],
 site:[{marks:['scout'],ai_colonize_plans:1,sh_frontier:true,is_researching_any_technology:false,has_technology:true,can_build_megastructures:true,stock:{alloys:5000},income:{alloys:45}},0,'alloys',['mega','settle'],137],
 claim:[{marks:['guard'],num_rivals:1,neighbor:true,has_potential_claims:true,intel:true,superior:true},0,null,['claims'],135]
};
for(const [topic,[s,u,focus,budgets,id]] of Object.entries(specs)){
 const m=pick(s,u);a(m.has('bill_'+topic),topic);a.deepEqual(m.summary(),{focus,budgets},topic);
 m.fire(125,.999);a.equal(m.draws.length,1);
 m.advance(30);m.fire(id);m.advance(120);a(m.has('learned_'+topic),topic);
 examples[topic]={...m.summary(),logs:m.logs};m.advance(230);a.deepEqual(m.summary(),blank);
 m.advance(400);a(!m.has('learned_'+topic));
 const miss=pick(s);miss.advance(150);a(!miss.has('learned_'+topic));
 const weak=pick(s);weak.c.stock={energy:50};weak.c.income={energy:-4};a.deepEqual(weak.summary(),blank);
 weak.advance(150);a(weak.has('strain_'+topic));a(!weak.has('plan_live'));
 const low=pick({...s,is_difficulty:2});low.fire(id);low.advance(150);a(!low.has('learned_'+topic));
 const stop=pick(s);stop.interrupt();stop.advance(150);a.deepEqual(stop.summary(),blank);
 const hold=pick({...s,marks:['hold']});a.deepEqual(hold.summary(),blank)
}
for(const [p,k] of [[{intel:false},'hidden'],[{superior:false},'equal'],[{is_pacifist:true},'peace'],[{has_defensive_pact:true},'ally'],[{is_homicidal:true},'homicidal'],[{has_communications:false},'contact']]){
 const m=pick({...specs.claim[0],...p});a.deepEqual(m.summary(),blank,k);if(!m.c.intel)a.equal(m.reads(),0);
}
const faded=pick(specs.claim[0]);faded.c.intel=false;a.deepEqual(faded.summary(),blank);
for(const k of ['cybernetics','cybernetics_assimilator','synthetics','modularity','virtuality','nanotech','genetics','cloning','purity','mutation','psionics','psionics_shroud']){
 const base='tr_'+k+'_',m=pick({trad:[base+'adopt']});
 a.equal(m.summary().focus,['cybernetics','cybernetics_assimilator','synthetics','modularity','virtuality','nanotech'].includes(k)?'engineering_research':'society_research');
 m.c.trad.push(base+'finish');a.equal(m.summary().focus,labs)
}
for(const [name,s,focus,budgets] of [
 ['tired',{is_at_war:true,off_war_exhaustion_sum:.7},'energy',[]],
 ['defensive',{is_at_war:true,def_war_exhaustion_sum:.9},'energy',[]],
 ['federal',{is_at_war:true,has_federation:true},'alloys',['aid_alloys']],
 ['organic',{sh_joint_alert:true,has_federation:true,country_uses_bio_ships:true},'food',['aid_food']],
 ['crisis',{sh_special_danger:true},'alloys',[]],
 ['rebuild',{marks:['after_war']},'energy+minerals',['restore']],
 ['construction',{marks:['home','invested']},null,[]],
 ['warning',{marks:['home','worsening']},'alloys',[]]
]){const m=pick(s);a.deepEqual(m.summary(),{focus,budgets},name);examples[name]={...m.summary(),logs:m.logs}}
for(const k of ['energy','minerals','consumer_goods','food']){
 const m=pick({is_at_war:true,stock:{[k]:70},income:{[k]:-10}});a.equal(m.summary().focus,k);m.c.income[k]=0;a.deepEqual(m.summary(),blank)
}
const worker={trait:'trait_industrious',job:'miner',is_unemployed:true};
const planet={free_housing:3,free_jobs:0,free_district_slots:2,district_mining:1,pops:[worker]};
const short={stock:{energy:250,minerals:280},income:{energy:-3,minerals:-5}};
const labor=[[],[{planet}],[{planet:{...planet,pops:[]}},{planet:{...planet,district_mining:0}}],[{planet:{...planet,pops:[{...worker,job:'farmer'}]}}],[{planet:{...planet,has_orbital_bombardment:true}}]].map(worlds=>{
 const m=pick({...short,worlds},.49);return {weights:m.draws[0].weights,focus:m.summary().focus}
});
a.deepEqual(labor.map(x=>x.focus),['energy','minerals','energy','energy','energy']);
for (const k of ['firm','claim','pact'])for(const flag of ['watch','report','listening','asking','field','gathering','deferred']){
 const s=specs[k][0], m=pick({...s,marks:[...s.marks,flag]});a(!m.has('bill_'+k));
}
for (const key of ['sh_sensitive_link','sh_disputed','is_hostile'])a(!pick({...specs.firm[0],[key]:true}).has('bill_firm'));
const failed=pick(specs.firm[0]);failed.fire(140);a(!failed.has('bill_firm'));a(failed.has('pact_shock'));
const defense={marks:['bridge'],is_at_war:true,has_federation:true,is_in_federation_with:true,is_in_combat:true,is_ship_class:'shipclass_military',is_in_sensor_range_of_country:true,is_within_borders_of:true};
function observe(p){const m=run({...defense,...p});m.fire(139);return m}
for(const wrong of [{is_at_war:false},{is_ship_class:'shipclass_constructor'},{is_cloaked:true},{is_in_sensor_range_of_country:false},{is_within_borders_of:false},{is_in_federation_with:false},{is_same_value:true},{is_disabled:true},{is_hostile:true}])a(!observe(wrong).has('ally_seen'));
const battle=[true,false].map(is_in_combat=>{
 const m=observe({is_in_combat});a(m.has('ally_seen'));a.equal(m.has('ally_fighting'),is_in_combat);
 m.c.is_at_war=false;m.fire(128);m.advance(720);m.fire(125,.7);return {is_in_combat,draw:m.draws[0],logs:m.logs}
});
a(battle[0].draw.weights[3]>battle[1].draw.weights[3]);
const law=pick({...specs.firm[0]});law.fire(130);a.deepEqual(law.summary(),blank);
const cooldown=pick({});cooldown.fire(128);a(!cooldown.has('plan_live'));cooldown.advance(360);cooldown.fire(125);a(cooldown.has('civilian_rebuild'));
const env= [[],['open_trade'],['open_trade','notice']].map(x=>{
 const m=pick({...specs.firm[0],is_galactic_community_member:true,sh_interdependent:true,marks:['bridge',...x]},.8);
 return {evidence:x,draw:m.draws[0],choice:m.logs[0][1]}
});
a(env[1].draw.weights[2]>env[0].draw.weights[2]&&env[2].draw.weights[2]<env[0].draw.weights[2]);
const matrix={};let total=0;
for(let d=0;d<7;d++)for(const s of Object.values(specs).map(x=>x[0]))for(const gate of [{},{is_subject:true},{is_homicidal:true},{marks:['hold']},{is_multiplayer:true},{is_ai:false},{is_nomadic:true},{sh_special_danger:true}]){
 for(let i=0;i<20;i++){
  const m=pick({...s,...gate,is_difficulty:d},(i+.5)/20);
  const result=m.summary();const topic=Object.keys(specs).filter(k=>m.has('bill_'+k));a(topic.length<=1);
  if(gate.is_homicidal||gate.is_subject)a(!topic.some(k=>['pact','firm','claim'].includes(k)));
  if(gate.is_multiplayer||gate.is_ai===false||gate.is_nomadic||gate.marks)a.deepEqual(result,blank);
  const label=m.logs[0]?.[1]||'INACTIVE';matrix[label]=(matrix[label]||0)+1;total++;
 }
}
// Feed the selected .20 flags to .125. A stratified draw is an input, not a seeded galaxy.
const {model}=require('./review-cycle.cjs');
const systems=['is_democratic_authority','is_oligarchic_authority','is_dictatorial_authority','is_imperial_authority','is_megacorp','is_hive_empire','is_machine_empire'];
const joint={count:0,byYear:{},paths:{}};
for(const year of [2225,2325,2450])for(const auth of systems)for(let level=0;level<7;level++){
 const options={year,level,character:[auth],sh_interdependent:true};
 const dist=model(options).review(0,'hold').dist;
 for(let draw=0;draw<5;draw++){
  let p=(draw+.5)/5;const choose=Object.keys(dist).find(k=>(p-=dist[k])<0);
  const prior=model(options),out=prior.review(0,choose);a.equal(out.route,choose);
  const marks=Array.from(prior.flags.keys()).filter(k=>k!=='sh_start').map(k=>k.slice(3));
  const m=pick({marks,is_democratic_authority:false,[auth]:true,is_gestalt:systems.indexOf(auth)>4,
    sh_interdependent:true,has_federation:true,sh_frontier:true,ai_colonize_plans:1,sh_early:year<2300,
    num_commercial_pacts:auth==='is_megacorp'?1:0,has_rival:false, is_difficulty:level},((draw*3+level)%7+.5)/7);
  if(choose==='hold')a.deepEqual(m.summary(),blank);
  if(m.has('bill_site'))a.equal(choose,'scout');
  if(m.has('bill_firm'))a.equal(auth,'is_megacorp');
  if(m.has('bill_claim'))a.fail('no known rival in this test');
  const key=choose+' / '+(m.logs[0]?.[1]||'NONE');joint.paths[key]=(joint.paths[key]||0)+1;
  joint.count++;joint.byYear[year]=(joint.byYear[year]||0)+1;
  m.advance(380);a.deepEqual(m.summary(),blank);
 }
}
a.equal(joint.count,735);
// Reuse a single .125 state for ten annual cycles. Inputs are prescribed, not an engine simulation.
{
 const m=run(parl);m.fire(122);m.fire(123);m.c.ruler='B';m.advance(2);a(m.has('new_mandate'));
 m.fire(141);a(!m.has('new_mandate'));m.c.ruler='C';m.fire(125,0);a(m.has('plan_live'));
 const r=election({...parl,num_research_agreements:1});a(r.has('debate'));r.fire(141);r.advance(45);
 a(!r.has('debate')&&!r.has('plan_live'));a.deepEqual(r.summary(),blank);
}
const serial={years:0,paths:0,states:{},one:[]};
function stream(seed,auth,d){
 let z=seed;
 const draw=()=>{z=(z*16807)%2147483647;return z/2147483647};
 const m=run({is_democratic_authority:false,[auth]:true,is_gestalt:systems.indexOf(auth)>4,
   has_election_type:auth==='is_democratic_authority'?'democratic':'oligarchic',
   marks:[],is_difficulty:d,has_federation:true,is_galactic_community_member:true,sh_interdependent:true,
   num_commercial_pacts:auth==='is_megacorp'?1:0,has_rival:false,num_research_agreements:1,
   ai_colonize_plans:1,sh_frontier:true,is_at_war:false});
 const out=[];
 for(let i=0;i<10;i++){
  const change=i===1||i===8;
  if(change){
    m.fire(122);m.advance(35);m.fire(123);m.c.ruler='leader'+i;m.c.bloc='bloc'+i;m.advance(2)
  }else m.advance(37);
  if(i===4){m.interrupt();m.c.is_at_war=true}
  if(i===6){m.c.is_at_war=false;m.fire(128)}
  const war=m.c.is_at_war,short=i===3;
  Object.assign(m.c,{income:{energy:short?-5:8},stock:{energy:short?100:1000},def_war_exhaustion_sum:i===5?.8:0});
  const prior=model({year:2295+i,level:d,character:[auth],sh_interdependent:true,is_at_war:war});
  let pickRoute='hold';
  if(!war){
   const dist=model({year:2295+i,level:d,character:[auth],sh_interdependent:true}).review(0,'hold').dist;
   let p=draw();pickRoute=Object.keys(dist).find(k=>(p-=dist[k])<0);
  }
  const route=prior.review(0,pickRoute).route;
  for(const r of ['home','scout','guard','bridge','hold'])m.flags.delete('sh_'+r);
  m.flags.set('sh_'+route,i*360+37+375);
  m.fire(125,draw(),draw());m.advance(48);
  const choice=Object.keys(specs).filter(k=>m.has('bill_'+k));a(choice.length<=1);
  if(choice.length)a(m.has('plan_live'));
  const snap=m.summary(),extra=snap.focus;
  if(i===3)a.equal(extra,'energy');
  if(i===4)a.equal(extra,'alloys');
  if(i===5)a.equal(extra,'energy');
  if(i===6||i===7)a.equal(extra,'energy+minerals');
  if(i===8)a(!m.has('after_war'));
  const observed=choice.length&&draw()<.5;
  if(observed)m.fire(specs[choice[0]][4]);
  out.push({year:i,route,program:choice[0]||null,...snap,fixtureObservation:!!observed});
  m.advance(275);a(!m.jobs.length);a(!m.has('debate'));a(!m.has('plan_midpoint'));
 }
 return out;
}
for(const seed of [17,83,3217])for(const auth of systems)for(let d=0;d<=6;d++){
 const trial=stream(seed,auth,d);serial.paths++;serial.years+=trial.length;
 for(const r of trial){const k=r.program||r.focus||'none';serial.states[k]=(serial.states[k]||0)+1}
 if(seed===83&&auth===systems[0]&&d===4){serial.one=trial;a.deepEqual(stream(seed,auth,d),trial)}
}
a.equal(serial.paths,147);a.equal(serial.years,1470);
console.log(JSON.stringify({serial,joint,scope:'Offline. Script subset with synthetic observations and fixed draws. No game or measured effects.',tiers:tiers.length,subplans:names.size,budgets:budget.length,total,matrix,examples,elect:elect.slice(0,10),outcomes,labor,env,battle},null,2));
