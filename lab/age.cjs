'use strict';
// Execute only Sihai's pair memory and .11 choice. Budget/staffing/visible
// contact permissions and native intel state are inputs, never foreign stocks.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const file=(kind,name)=>parse('common/scripted_'+kind+'/sihai'+(name?'_'+name:'')+'.txt');
const tests=file('triggers','age'),fx=['age','military','field'].flatMap(s=>file('effects',s));
const event=(name,id)=>parse('events/sihai_'+name+'.txt').find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+id)[2];
const pick=event('security',11),restart=event('age',121);
a.equal(get(get(file('effects',''),'sh_reopen'),'sh_forget_fleet_views'),'yes');
a.equal(get(get(parse('common/on_actions/sihai_age.txt'),'on_post_communications_established_always_fire'),'events')[0][0],'sihaiwater.121');
a.equal(get(get(file('effects','field'),'sh_closed_with_intel'),'sh_assess_visible'),'yes');
const defaultView={level:4,ethic:'none',authority:'none',has_rival:true,sh_pressure:true,sh_special_danger:false,
 sh_coverage:false,sh_cover:false,sh_attribution:false,sh_last_envoy:false,sh_assigned:false,
 sh_watch_budget:true,sh_active:true,sh_free:true,sh_staff_case:true,sh_deficit:false,is_at_war:false,
 has_research_agreement:false,sh_no_reentry:false,is_hostile:false,has_ai_expansion_plan:false,
 influence:160,status:'missing',from:'B',root:'A',relations:['B','C'],draw:0.99};
function memory(){
 const ledger=new Map();
 function bank(id){
  if(!ledger.has(id))ledger.set(id,new Map());
  return ledger.get(id);
 }
 function simulate(mode,input={}){
  const v={...defaultView,...input},now=v.day??0,peer=v.from,root=v.root;
  a(['missing','fresh','stale'].includes(v.status));
  let prob=null,reads=0,applied=null,decision='skip',timer=null;
  const active=id=>id===root?v.sh_active:v.peerActive!==false;
  const ref=(value,prev)=>({from:peer,root,prev})[value];
  const named=(key,prev)=>key.replace(/@(from|root|prev)$/,(all,token)=>{a(ref(token,prev));return '@'+ref(token,prev)});
  const has=(id,f)=>(bank(id).get(f)??-1)>now;
  if(mode==='decide'){
   bank(root).set('sh_observing',now+20);
   bank(root).set('sh_observe@'+peer,now+20);
  }
  for(const f of v.flags||[])bank(root).set(f,now+30);
  function condition([k,op,x],who=root,prev){
   const yes=t=>{a.equal(typeof t,'boolean',k);a(['yes','no'].includes(x),k);return t===(x==='yes')};
   const test=t=>condition(t,who,prev);
   if(['AND','NOT'].includes(k))return x.every(test)===(k==='AND');
   if(['OR','NOR'].includes(k))return x.some(test)===(k==='OR');
   if(k==='root'||k==='from')return x.every(t=>condition(t,ref(k,prev),who));
   if(k==='exists'){a.equal(x,'from');return !!peer}
   if(k==='has_country_flag')return has(who,named(x,prev));
   if(k==='sh_active')return yes(active(who));
   if(k==='sh_pressure'){a.equal(who,peer);return yes(v.sh_pressure)}
   a.equal(who,root,k);
   if(k==='has_intel'||k==='has_stale_intel'){
    a.equal(get(x,'who'),'from');a.equal(get(x,'intel'),'relative_fleet');
    return v.status===(k==='has_intel'?'fresh':'stale');
   }
   if(k==='relative_power'){
    a.equal(v.status,'fresh','unavailable fleet data read');
    a.deepEqual(x,[['who','=','from'],['category','=','fleet'],['value','<','equivalent']]);
    reads++;a.equal(typeof v.weaker,'boolean');return v.weaker;
   }
   if(k==='is_difficulty'){a(['<','>'].includes(op));return op==='>'?v.level>+x:v.level<+x}
   if(k==='has_resource'){a.equal(get(x,'type'),'influence');a.equal(x[1][1],'<');return v.influence<+get(x,'amount')}
   if(['has_rival','has_research_agreement','is_hostile'].includes(k)){a.equal(x,'from');return v[k]}
   if(['sh_no_reentry','sh_attribution'].includes(k)){a.equal(get(x,'PEER'),'from');return v[k]}
   if(['is_militarist','is_pacifist','is_xenophile'].includes(k))return yes(k==='is_'+v.ethic);
   if(['is_dictatorial_authority','is_democratic_authority'].includes(k))return yes(k==='is_'+v.authority+'_authority');
   if(tests.some(t=>t[0]===k))return yes(get(tests,k).every(test));
   a(Object.hasOwn(defaultView,k),k);
   return yes(v[k]);
  }
  function run(body,who=root,prev,party){
   let hit=false;
   const test=t=>condition(t,who,prev);
   const key=f=>named(f.replace('$PARTY$',party),prev);
   for(const [k,op,x] of body){
    a.equal(op,'=');
    if(k==='limit'||k==='modifier'||k==='log')continue;
    if(k==='if')hit=false;
    if(k==='if'||k==='else_if'||k==='else'){
     if(!hit&&(k==='else'||get(x,'limit').every(test))){run(x,who,prev,party);hit=true}
    }else if(k==='from'||k==='root')run(x,ref(k,prev),who,party);
    else if(k==='every_relation'){
     for(const rel of v.relations)if(get(x,'limit').every(t=>condition(t,rel,who)))run(x,rel,who,party);
    }else if(k==='remove_country_flag')bank(who).delete(key(x));
    else if(k==='set_timed_country_flag')bank(who).set(key(get(x,'flag')),now+Number(get(x,'days')));
    else if(k==='country_event'){
     a.equal(get(x,'id'),'sihaiwater.16');a.equal(get(get(x,'scopes'),'from'),'from');timer=now+Number(get(x,'days'));
    }else if(k==='sh_border_review'){
     // Visible local sampling is tested separately in patrol-check.
     if(v.patrol)bank(who).set('sh_edge_patrol',now+35);
     if(v.gap)bank(who).set('sh_edge_gap',now+35);
    }else if(k==='random_list'){
     let sum=0,watch=0;
     for(const [weight,,opts] of x){
      let score=+weight;
      for(const [name,,m] of opts)if(name==='modifier'&&m.filter(t=>t[0]!=='factor').every(test)){
       const f=Number(get(m,'factor'));score*=f;
       if(m.some(t=>['sh_use_fleet_prior','sh_check_instead','has_stale_intel'].includes(t[0]))){a.equal(applied,null);applied=f}
      }
      if(opts.some(t=>t[0]==='sh_begin_inquiry'))watch=score;
      sum+=score;
     }
     prob=watch/sum;a(prob>0&&prob<1);
     a.equal(get(x[0][2],'sh_begin_inquiry'),'yes');
     decision=v.draw<prob?'investigate':'wait';run(x[decision==='investigate'?0:1][2],who,prev,party);
    }else{
     const slot=k==='sh_erase_assessment'?get(x,'PARTY'):party;
     run(get(fx,k),who,prev,slot);
    }
   }
  }
  if(mode==='decide'||mode==='reconnect'){
   const evt=mode==='decide'?pick:restart;
   if(get(evt,'trigger').every(t=>condition(t)))run(get(evt,'immediate'));
  }else if(mode==='read')run(get(fx,'sh_assess_visible'));
  else if(mode==='reset')run(get(fx,'sh_forget_fleet_views'));
  else throw Error(mode);
  if(reads)decision=v.weaker?'defend':'hold';
  return {prob,applied,decision,reads,timer};
 }
 return {simulate,bank};
}
module.exports={memory};
