'use strict';
// Restricted interpreter for .20 / .44 / .45. Completion is supplied by the
// fixture at sh_start_project; neither build orders nor income are simulated.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const defs=(kind,names)=>names.flatMap(x=>parse('common/scripted_'+kind+'/sihai'+(x?'_'+x:'')+'.txt'));
const tr=defs('triggers',['','projects','context','orders','external','warning']);
const fx=defs('effects',['projects','context']);
const events=['context','projects'].flatMap(s=>parse('events/sihai_'+s+'.txt')).filter(t=>t[0]==='country_event');
const budget=parse('common/ai_budget/sihai_context.txt');
const on=get(parse('common/on_actions/sihai.txt'),'on_yearly_pulse_country');
a.equal(get(on,'events').filter(t=>t[0]==='sihaiwater.20').length,1);
for(const [file,k] of [['','sh_reopen'],['interrupt','sh_displace']])a.equal(get(get(defs('effects',[file]),k),'sh_drop_review'),'yes');
const world=(change={})=>({controlled:true,owned:true,is_under_colonization:false,
 has_orbital_bombardment:false,has_building_construction:false,
 free_building_slots:1,free_district_slots:1,free_jobs:0,free_housing:10,
 num_unemployed:0,groups:[],districts:{},...change});
const actions=['home','scout','bridge','guard','hold'];
const bool=(value,expect,k)=>{
 a.equal(typeof value,'boolean',k);a(['yes','no'].includes(expect),k);return value===(expect==='yes');
};
function compare(actual,op,value){
 a(Number.isFinite(actual)&&Number.isFinite(+value));
 const tests={'=':actual===+value,'>':actual>+value,'<':actual<+value,'>=':actual>=+value,'<=':actual<=+value};
 a(Object.hasOwn(tests,op));return tests[op];
}
function model(options={}){
 const s={year:2315,level:4,is_ai:true,is_multiplayer:false,is_at_war:false,
 is_nomadic:false,is_subject:false,is_homicidal:false,country_uses_bio_ships:false,
 has_ai_expansion_plan:true,type:'default',civics:[],traditions:[],character:[],worlds:[],
 rivals:1,sh_war_load:false,sh_crisis_here:false,sh_interdependent:true,sh_cover:false,
 constructor:false,policy:'',...options,
 stock:{energy:500,minerals:600,food:500,...options.stock},
 income:{energy:5,minerals:5,food:5,nanites:0,...options.income},
 net:{energy:5,minerals:5,food:5,nanites:0,...options.net}};
 const flags=new Map([['sh_start',Infinity],...(s.flags||[]).map(f=>[f,Infinity])]);
 const due=[];
 let day=0,last=null,pick='hold',scans=0;
 function match([k,op,v],obj=s,kind='country'){
  const test=term=>match(term,obj,kind);
  if(['AND','NOT'].includes(k))return v.every(test)===(k==='AND');
  if(['OR','NOR'].includes(k))return v.some(test)===(k==='OR');
  if(k==='root'){a.equal(kind,'planet');return v.every(t=>match(t))}
  if(k==='has_building_construction'){
    a(['colony','planet'].includes(kind));return bool(obj.has_building_construction,v,k);
  }
  if(kind==='colony'){
    if(k==='exists'){a.equal(v,'planet');return !obj.noPlanet}
    a.equal(k,'planet');a(!obj.noPlanet);return v.every(t=>match(t,obj,'planet'));
  }
  if(kind==='planet'){
    if(k==='is_controlled_by'||k==='is_owned_by'){a.equal(v,'root');return k==='is_controlled_by'?obj.controlled:obj.owned}
    if(['has_orbital_bombardment','is_under_colonization'].includes(k))return bool(obj[k],v,k);
    if(k==='any_owned_pop_group')return obj.groups.some(g=>v.every(t=>match(t,g,'population')));
    if(k==='num_free_districts')return compare(obj.districts[get(v,'type')]??0,v[1][1],get(v,'value'));
    a(['free_building_slots','free_district_slots','free_jobs','free_housing','num_unemployed'].includes(k),k);
    return compare(obj[k],op,v);
  }
  if(kind==='population'){
    if(k==='is_pop_category')return obj.category===v;
    a.equal(k,'is_being_assimilated');return bool(!!obj.assimilating,v,k);
  }
  if(kind==='ship'){
    if(k==='is_ship_class')return v==='shipclass_constructor';
    a.equal(k,'is_constructing');return obj===v;
  }
  a.equal(kind,'country');
  if(k==='any_owned_colony'){
   if(v.some(t=>t[0]==='planet'))scans++;
   return s.worlds.some(w=>v.every(t=>match(t,w,'colony')));
  }
  if(k==='any_owned_fleet')return !!s.constructor&&typeof s.constructor==='string'&&v.every(t=>match(t,s.constructor,'ship'));
  if(k==='is_country_type')return s.type===v;
  if(k==='has_country_flag')return flags.has(v);
  if(k==='has_valid_civic')return s.civics.includes(v);
  if(k==='has_active_tradition')return s.traditions.includes(v);
  if(k==='has_policy_flag')return s.policy===v;
  if(['has_resource','has_monthly_income','resource_income_compare'].includes(k)){
   const stock=k==='has_resource',val=get(v,stock?'amount':'value');
   return compare(s[stock?'stock':k==='has_monthly_income'?'income':'net'][get(v,stock?'type':'resource')],v[1][1],val);
  }
  if(k==='is_difficulty')return compare(s.level,op,v);
  if(k==='num_rivals')return compare(s.rivals,op,v);
  if(k==='mid_game_years_passed'||k==='end_game_years_passed')return compare(s.year-(k.startsWith('mid')?2300:2400),op,v);
  if(Object.hasOwn(s,k))return bool(s[k],v,k);
  if(/^is_(fanatic_)?(pacifist|xenophile|xenophobe|spiritualist|materialist|militarist)$/.test(k)){
   const traits=s.character.map(x=>x.replace(/^is_absolute_/,'is_fanatic_'));
   return bool(traits.includes(k)||traits.includes(k.replace(/^is_(?!fanatic_)/,'is_fanatic_')),v,k);
  }
  if(/^is_(democratic_authority|oligarchic_authority|dictatorial_authority|imperial_authority|machine_empire|hive_empire|megacorp)$/.test(k))return bool(s.character.includes(k),v,k);
  a.equal(op,'=');return bool(get(tr,k).every(test),v,k);
 }
 function run(body,vars={}){
  let hit=false;
  const resolve=x=>typeof x==='string'&&x.startsWith('$')?get(vars,x.slice(1,-1)):x;
  for(const [k,op,v] of body){
   a.equal(op,'=');
   if(k==='limit'||k==='log')continue;
   if(k==='if')hit=false;
   if(['if','else_if','else'].includes(k)){
    if(!hit&&(k==='else'||get(v,'limit').every(([k,o,x])=>match([k,o,resolve(x)])))){
     run(v,vars);hit=true;
    }
   }else if(k==='set_timed_country_flag')flags.set(resolve(get(v,'flag')),day+Number(get(v,'days')));
   else if(k==='remove_country_flag')flags.delete(resolve(v));
   else if(k==='country_event')due.push({date:day+Number(get(v,'days')),id:get(v,'id')});
   else if(k==='random_list'){
    const dist={};let total=0,chosen;
    for(const [base,,b] of v){
      const key=get(get(b,'set_timed_country_flag'),'flag').slice(3);
      let score=+base;
      for(const [modifier,,t] of b)if(modifier==='modifier'){
       if(t.filter(t=>t[0]!=='factor').every(x=>match(x)))score*=Number(get(t,'factor'));
      }
      a(Number.isFinite(score)&&score>=0);dist[key]=score;total+=score;
      if(key===pick)chosen=b.filter(t=>t[0]!=='modifier');
    }
    a(total>0&&dist[pick]>0,pick);
    last={dist:Object.fromEntries(Object.entries(dist).map(([k,w])=>[k,w/total])),carry:[...flags.keys()].filter(k=>k.startsWith('sh_carry_'))};
    run(chosen);
   }else if(k==='sh_displace'){
    // Only the project hooks of this external interruption enter this model.
    run(get(fx,'sh_drop_review'));run(get(fx,'sh_drop_project'));
   }else run(get(fx,k),v);
  }
 }
 function dispatch(id){
  const event=events.find(([,,ev])=>get(ev,'id')===id);a(event,id);
  if(get(event[2],'trigger').every(t=>match(t)))run(get(event[2],'immediate'));
 }
 function advance(to){
  a(to>=day);
  const expire=at=>{day=at;for(const [f,t] of flags)if(t<=day)flags.delete(f)};
  while(due.length&&due[0].date<=to){const task=due.shift();expire(task.date);dispatch(task.id)}
  expire(to);
 }
 function review(date,choice='hold'){
  advance(date);last=null;scans=0;pick=choice;
  dispatch('sihaiwater.20');
  const active=actions.filter(x=>flags.has('sh_'+x));a(active.length<=1);
  a(!flags.has('sh_carry_home')&&!flags.has('sh_carry_scout')&&!flags.has('sh_home_opportunity'));
  const budgetOpen=get(get(budget,'sihai_local'),'potential').every(t=>match(t));
  return {...last,route:active[0]??null,scans,budgetOpen};
 }
 function complete(date,route){
  // Observed completion supplied explicitly, never inferred from the route.
  advance(date);a(['home','scout'].includes(route));
  a(match(['sh_project_open','=','yes']));
  run(get(fx,'sh_start_project'),[['CASE','=',route==='home'?'sh_home_test':'sh_site_test']]);
 }
 return {review,complete,advance,s,flags,reset:()=>run(get(fx,'sh_drop_review'))};
}
module.exports={model,world};
