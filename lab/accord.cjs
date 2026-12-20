'use strict';
// Restricted interpreter for the shipped M1 approval, M2 bilateral protocol and M3 review.
// Country facts and engine acceptance are inputs. No claim about engine scheduling.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const definitions=(kind,...files)=>files.flatMap(n=>parse('common/'+kind+'/sihai'+(n?'_'+n:'')+'.txt'));
const tr=definitions('scripted_triggers','','plan','accord','passage','warning','projects','landscape','context');
const fx=definitions('scripted_effects','accord','plan');
const ev=['plan','accord','landscape'].flatMap(n=>parse('events/sihai_'+n+'.txt')).filter(x=>['country_event','carrier_event'].includes(x[0]));
const active='is_ai has_borders_trigger is_neighbor_of has_communications has_commercial_pact can_control_access_for has_closed_borders is_megacorp can_change_policy can_set_policy is_researching_any_technology country_uses_food country_uses_consumer_goods'.split(' ');
const inactive='is_nomadic is_multiplayer is_subject is_at_war_with is_homicidal is_genocidal_infernal is_unfriendly is_at_war is_hostile has_rival has_truce is_in_federation_with has_federation is_harming_relations_with has_defensive_pact has_non_aggression_pact has_research_agreement sh_sensitive_link sh_disputed sh_special_danger sh_joint_alert is_gestalt is_wilderness_empire is_pacifist is_xenophile is_xenophobe sh_early is_overlord is_galactic_community_member can_build_megastructures has_ai_expansion_plan'.split(' ');
const mk=(id,opt={})=>({
 id,is_country_type:'default',opinion:45,is_difficulty:4,num_commercial_pacts:1,num_research_agreements:0,
 num_rivals:0,ai_colonize_plans:0,stance:'diplo_stance_expansionist',civics:[],hits:[],income:{},stock:{},
 ...Object.fromEntries([...active.map(k=>[k,true]),...inactive.map(k=>[k,false])]),
 ...opt,flags:new Map((opt.marks||['start']).map(f=>['sh_'+f,Infinity]))
});
const events=new Map(ev.map(([,,v])=>[+get(v,'id').split('.')[1],v]));
function setup(options={}){
 const A=mk('A',options.a),B=mk('B',options.b),C=mk('C',options.c);
 const relations=new Map([[A,options.third?[B,C]:[B]],[B,[A]],[C,[A]]]);
 let day=0,checks=0;
 const trace=[],queue=[],orders=[],draws=[],choices=[...(options.draws||[])],packets=[];
 const yes=(s,key)=>s.flags.has('sh_'+key);
 const add=(s,key,n=Infinity)=>s.flags.set('sh_'+key,day+n);
 const at=(k,o)=>{a(o,k);return o};
 const ctx=(root,from=null)=>({root,from,who:root,prev:null});
 const scope=(c,to)=>({...c,who:at('scope',to),prev:c.who});
 const resolve=(c,s)=>at(s,s==='this'?c.who:c[s]);
 const subst=(c,s)=>s.replace(/@(prev|root|from|owner)$/g,(_,k)=>'@'+resolve(c,k).id);
 const all=(b,c)=>b.every(t=>test(t,c));
 const cmp=(v,o,n)=>{a(Number.isFinite(v)&&Number.isFinite(+n),v+o+n);return ({'=':v===+n,'<':v<+n,'>':v>+n,'>=':v>=+n,'<=':v<=+n})[o]};
 function test([k,o,x],c){
  const s=c.who;checks++;
  if(['AND','NOT'].includes(k))return all(x,c)===(k==='AND');
  if(['OR','NOR'].includes(k))return x.some(t=>test(t,c))===(k==='OR');
  if(k==='exists')return !!(c[x]||s[x]);
  if(k==='any_owned_starbase'||k==='any_owned_colony'||k==='any_system_planet'){
   const items=s[({any_owned_starbase:'bases',any_owned_colony:'colonies',any_system_planet:'planets'})[k]];
   a(Array.isArray(items),k);return items.some(t=>all(x,scope(c,t)))
  }
  if(k==='count_neighbor_country'||k==='count_neighbor_system'){
   const items=s[k==='count_neighbor_country'?'neighbors':'links'];a(Array.isArray(items));
   const n=items.filter(t=>all(get(x,'limit'),scope(c,t))).length;
   return cmp(n,x.find(t=>t[0]==='count')[1],get(x,'count'))
  }
  if(k==='is_surveyed'){
    a.equal(get(x,'who'),'root');a.equal(get(x,'status'),'yes');a(s.is_in_sensor_range_of_country);return s.is_surveyed
  }
  if(k==='num_minerals'||k==='has_deposit_for'||k==='has_orbital_station'||k==='has_access_fleet'||k==='has_owner')a(s.is_in_sensor_range_of_country&&s.is_surveyed,k)
  if(k==='is_country_type'&&s!==c.root)a(s.has_communications,'no classification before contact');
  if(['root','prev','from'].includes(k))return all(x,scope(c,c[k]));
  if(['solar_system','owner'].includes(k))return all(x,scope(c,s[k]));
  if(k==='is_same_value')return s===resolve(c,x);
  if(k==='any_relation')return relations.get(s).some(t=>all(x,scope(c,t)));
  if(k==='has_country_flag')return s.flags.has(subst(c,x));
  if(k==='has_valid_civic'||k==='has_civic')return s.civics.includes(x);
  if(k==='has_active_tradition')return false;
  if(k==='has_policy_flag')return s.stance===x;
  if(k==='can_change_policy'){a.equal(x,'diplomatic_stance');return s.can_change_policy}
  if(k==='can_set_policy'){a.equal(get(x,'policy'),'diplomatic_stance');return s.can_set_policy&&s.forbidden!==get(x,'option')}
  if(k==='opinion'){a.equal(s,c.root);return cmp(s.opinion,x[1][1],get(x,'value'))}
  if(k==='sh_sensitive_link'||k==='sh_disputed'){a.equal(s,c.root);resolve(c,get(x,'PEER'));return s[k]}
  if(k==='has_resource'||k==='has_monthly_income'){
   a.equal(s,c.root,'foreign economy');
   const stock=k==='has_resource',res=get(x,stock?'type':'resource');
   return cmp((stock?s.stock:s.income)[res]??(stock?1000:10),x[1][1],get(x,stock?'amount':'value'))
  }
  if(k==='always')return x==='yes';
  let v=s[k];
  if(v===undefined)v=all(get(tr,k),c);
  if(typeof v==='number')return cmp(v,o,x);
  if(typeof v==='string')return v===x;
  a.equal(typeof v,'boolean',k);
  if(['yes','no'].includes(x))return v===(x==='yes');
  if(['from','root','prev'].includes(x)){resolve(c,x);return v}
  a.fail(k+' '+x)
 }
 const choose=(pool,weights)=>{
  const sum=weights.reduce((a,b)=>a+b,0);a(sum>0);
  const u=choices.shift()??0;let p=u*sum;a(u>=0&&u<1);
  const index=weights.findIndex(w=>(p-=w)<0);a(weights[index]>0);
  draws.push({day,weights,index});return pool[index]
 };
 const weight=(b,c,n)=>b.filter(([k])=>k==='modifier').reduce((w,[,,m])=>all(m.filter(t=>t[0]!=='factor'),c)?w*Number(get(m,'factor')):w,n);
 function run(b,c,vars=[]){
  let done=false;
  const s=c.who;
  const replace=x=>x.replace(/\$([A-Z_]+)\$/g,(_,k)=>get(vars,k));
  const replaceTree=tree=>tree.map(([k,o,v])=>[k,o,Array.isArray(v)?replaceTree(v):replace(v)]);
  for(const [k,,v] of b){
   if(['limit','weights','modifier'].includes(k))continue;
   if(k==='if')done=false;
   if(['if','else_if','else'].includes(k)){
    if(!done&&(k==='else'||all(replaceTree(get(v,'limit')),c))){done=true;run(v,c,vars)}
   }else if(k==='random_list'){
    run(choose(v,v.map(([n,,b])=>weight(b,c,+n)))[2],c,vars)
   }else if(k==='random_relation'){
    const pool=relations.get(s).filter(t=>all(get(v,'limit'),scope(c,t)));
    if(pool.length){const w=get(v,'weights');run(v,scope(c,choose(pool,pool.map(t=>weight(w,scope(c,t),+get(w,'base'))))))}
   }else if(['root','prev','from'].includes(k))run(v,scope(c,c[k]),vars);
   else if(k==='set_timed_country_flag'){
    const key=subst(c,replace(get(v,'flag'))),days=+get(v,'days');
    if(key==='sh_pace'){a(!s.flags.has(key),'action during cooldown');a.equal(days,90);s.hits.push(day)}
    s.flags.set(key,day+days)
   }else if(k==='remove_country_flag')s.flags.delete(subst(c,v));
   else if(k==='log')trace.push([day,s.id,replace(v).replaceAll('"','').replace('SIHAI ACCORD ','')]);
   else if(k==='country_event'){
    const who=v.some(t=>t[0]==='scopes')?resolve(c,get(get(v,'scopes'),'from')):s;
    const id=+get(v,'id').split('.')[1];a(events.has(id),id);
    const due=day+Number(get(v,'days'));a(due>day);queue.push([due,id,s,who]);
    packets.push([day,due,id,s.id,who.id]);
   }else if(k==='set_closed_borders'){
    a.equal(s,c.root);a.equal(get(v,'who'),'from');a.equal(get(v,'status'),'no');
    a(s.is_ai&&s.can_control_access_for&&s.has_closed_borders&&!s.is_at_war&&!s.is_subject&&s!==c.from);
    orders.push([day,s.id,'open',c.from.id]);if(!s.ignore)s.has_closed_borders=false;
   }else if(k==='set_policy'){
    const target=replace(get(v,'option'));
    a.equal(s,c.root);a(s.is_ai&&s.can_change_policy&&s.can_set_policy&&s.forbidden!==target&&!s.is_at_war);
    a.equal(get(v,'cooldown'),'yes');a.equal(get(v,'policy'),'diplomatic_stance');
    orders.push([day,s.id,'stance',target]);if(!s.ignore){s.stance=target;s.can_change_policy=false}
   }else run(get(fx,k),c,Array.isArray(v)?v:[])
  }
 }
 function fire(id,s=A,from=null){
  const e=events.get(id),c=ctx(s,from);
  if(all(get(e,'trigger'),c))run(get(e,'immediate'),c);
 }
 function advance(to){
  const step=n=>{a(n>=day);day=n;for(const s of [A,B,C])for(const [f,d] of s.flags)if(d<=day)s.flags.delete(f)};
  while(queue.length&&queue.sort(([a],[b])=>a-b)[0][0]<=to){
   const [d,id,s,from]=queue.shift();step(d);fire(id,s,from);a(packets.length<60,'unbounded')
  }
  step(to);
 }
 function begin(bill='firm'){
  add(A,'bill_'+bill,375);run(get(fx,'sh_enact'),ctx(A));advance(day+12);fire(142)
 }
 function detected(p={},owner=B){
  const fleet={owner,is_in_sensor_range_of_country:true,is_cloaked:false,is_disabled:false,is_ship_class:'shipclass_science_ship',
   solar_system:{is_within_borders_of:true},...p};
  fire(150,A,fleet);fire(158,A,fleet)
 }
 return {A,B,C,yes,add,advance,allowed:b=>all(b,ctx(A)),begin,fire,detected,trace,orders,packets,draws,queue,checks:()=>checks,
  cancel:s=>run(get(fx,'sh_cancel_session'),ctx(s)),test:(k,s=A,from=B)=>all(get(tr,k),ctx(s,from))}
}
module.exports={setup};
