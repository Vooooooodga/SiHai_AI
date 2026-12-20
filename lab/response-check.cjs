'use strict';
// Test parsed policy and visibility gates with stubbed current observations.
// No simulated diplomatic engine, script cache or probability forecast.
const {parse,get}=require('./syntax.cjs'),a=require('node:assert/strict');
const tree=parse('common/scripted_triggers/sihai_response.txt').concat(parse('common/scripted_triggers/sihai_security.txt'),parse('common/scripted_triggers/sihai_local.txt'));
const cond=(k,s)=>get(tree,k).every(x=>test(x,s));
const compare=(x,op,y)=>{a.equal(typeof x,'number');return op==='>'?x>+y:op==='<'?x<+y:x===+y};
const test=([k,op,v],s)=>{
 const match=t=>test(t,s);
 if(k==='OR')return v.some(match);
 if(k==='AND'||k==='from'||k==='from.owner'||k==='solar_system')return v.every(match);
 if(k==='NOR')return !v.some(match);
 if(k==='NOT')return !v.every(match);
 if(k==='has_country_flag')return s.flags.includes(v);
 if(k==='has_policy_flag'){a.equal(v,'economic_policy_military');return s.military}
 if(k==='is_active_resolution'){a(v.includes('demobilization_initiative'));return s.law}
 if(k==='exists')return s.objects.includes(v);
 if(k==='has_communications'){a(['from','from.owner'].includes(v));return s.link}
 if(k==='is_same_value'){a(['root','from'].includes(v));return s.self}
 if(k==='is_ship_class'){a.equal(v,'shipclass_military');return s.warship}
 if(k==='is_in_sensor_range_of_country'){a.equal(v,'root');return s.visible}
 if(k==='is_within_borders_of'){a.equal(v,'root');return s.local}
 if(k==='any_neighbor_system'){a.equal(get(v,'is_within_borders_of'),'root');return s.near}
 if(k==='is_hostile'){a.equal(v,'root');return s.hostile}
 if(k==='is_owned_by'){a.equal(v,'prev');return s.owner}
 if(k==='any_controlled_fleet')return s.fleets&&v.every(match);
 if(k==='can_change_policy'){a.equal(v,'economic_policy');return s.change}
 if(k==='can_set_policy'){a.equal(get(v,'policy'),'economic_policy');return s.allowed}
 if(k==='resource_expenses_compare'){
   a.equal(get(v,'resource'),'consumer_goods');a.equal(get(v,'value'),'0');return s.consumerExpense>0;
 }
 if(k==='has_resource'||k==='has_monthly_income'||k==='resource_income_compare'||k==='resource_income_to_expenditure_balance_ratio'){
  const key=k==='has_resource'?'amount':'value',r=get(v,k==='has_resource'?'type':'resource');
  const [,c,n]=v.find(z=>z[0]===key);
  return compare((k==='has_resource'?s.stocks:['has_monthly_income','resource_income_compare'].includes(k)?s.income:s.ratios)[r],c,n);
 }
 if(['sh_inside','sh_present','sh_local_contact','sh_return_ready','sh_civil_urgent','sh_industry_room'].includes(k))return cond(k,s)===(v==='yes');
 a(Object.hasOwn(s,k),'missing '+k);
 if(typeof s[k]==='number')return compare(s[k],op,v);
 a(['yes','no'].includes(v));return s[k]===(v==='yes')
};

const base={
 flags:['sh_assess@from','sh_hit_crisis'], change:true,allowed:true,link:true,owner:true,objects:['from','owner','solar_system'],
 self:false,warship:true,visible:true,local:true,near:false,hostile:true,fleets:true,military:false,law:false,sh_active:true,
 sh_free:true,sh_special_danger:false,sh_committed_build:false,sh_raider:false,is_cloaked:false,is_crisis_faction:true,is_at_war:false,
 is_difficulty:4,is_subject:false,is_nomadic:false,is_gestalt:false,is_homicidal:false,country_uses_bio_ships:false,
 is_democratic_authority:false,is_pacifist:false,used_naval_capacity_percent:0.5,
 stocks:{consumer_goods:1500,energy:550,minerals:600,alloys:210},
 consumerExpense:30,income:{energy:10,minerals:10,alloys:20,consumer_goods:9},ratios:{consumer_goods:2.2}
};
const at=(k,edit={})=>cond(k,{...base,...edit});
a(at('sh_intrusion')&&at('sh_war_test'));
a(!at('sh_industry_room',{consumerExpense:0,ratios:{consumer_goods:2814749767}}));
let senses=0,survivors=0;
for(let i=0;i<4096;i++){
 const [visible,link,near,local,warship,is_cloaked,hostile,is_crisis_faction,sh_raider,owner,self,sh_active]=Array.from({length:12},(_,k)=>!!(i&(1<<k)));
 const edit={visible,link,near,local,warship,is_cloaked,hostile,is_crisis_faction,sh_raider,owner,self,sh_active};
 const seen=visible&&link&&warship&&!is_cloaked&&hostile&&sh_active;
 a.equal(at('sh_intrusion',edit),seen&&(near||local)&&!self&&(is_crisis_faction||sh_raider));
 // The follow-up also has a source-specific receipt. A self-receipt cannot be issued by .36.
 if(!self){
  a.equal(at('sh_war_test',edit),seen&&local&&owner&&is_crisis_faction);
  survivors+=Number(at('sh_war_test',edit));
 }
 senses++;
}
let reserves=0;
for(const is_difficulty of [0,1,2,3,4,5,6])for(const g of [0,1,2,3])
for(const cg of [150,500,501,900,901])for(const ratio of [0,.59,.6,.61,1,1.01,1.6,1.61,2,2.01])
for(const net of [5,6])for(const alloys of [210,600])for(const annual of [29,30])for(const sh_committed_build of [false,true]){
 const ctx={is_difficulty,is_democratic_authority:!!(g&1),is_pacifist:!!(g&2),sh_committed_build,
 stocks:{...base.stocks,consumer_goods:cg,alloys},ratios:{consumer_goods:ratio},income:{...base.income,consumer_goods:net,alloys:annual}};
 const want=is_difficulty>2&&alloys<600&&net>5&&cg>(g?900:500)&&ratio>(g?1:.6)&&(is_difficulty<5||(!sh_committed_build&&annual<30));
 a.equal(at('sh_war_test',ctx),want);
 reserves++;
}

const cases=[{sh_active:false},{flags:['sh_hit_crisis','sh_assess@someone_else']},{flags:['sh_assess@from']},{objects:[]},{is_subject:true},{is_homicidal:true},{is_nomadic:true},{is_gestalt:true},{country_uses_bio_ships:true},{law:true},{change:false},{allowed:false},{fleets:false},{used_naval_capacity_percent:0.85},{stocks:{...base.stocks,energy:300}},{stocks:{...base.stocks,minerals:400}},{income:{...base.income,energy:0}},{income:{...base.income,minerals:0}},{military:true},...['sh_loss','sh_reset','sh_watch','sh_asking','sh_commit_econ','sh_observing'].map(k=>({flags:[...base.flags,k]}))];
for(const x of cases)a(!at('sh_war_test',x),JSON.stringify(x));
const home={military:true,flags:['sh_conversion'],stocks:{...base.stocks,alloys:640}};
a(at('sh_demobilize',home));
for(const x of [{change:false},{is_at_war:true},{flags:[]},{flags:['sh_conversion','sh_screen']},{flags:['sh_conversion','sh_commit_econ']},{sh_special_danger:true},{sh_free:false}])a(!at('sh_demobilize',{...home,...x}));
// Exercise actual event bodies, not a second policy table. The world only
// supplies dates, external shocks, current observations and native permissions.
const src=parse('events/sihai_response.txt').concat(parse('events/sihai_security.txt'));
const lookup=i=>src.find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+i)[2];
const all=(v,k)=>v.flatMap(([key,,b])=>[...(key===k?[b]:[]),...(Array.isArray(b)?all(b,k):[])]);
const callbacks=parse('common/on_actions/sihai.txt');
a.deepEqual(get(get(callbacks,'on_fleet_destroyed_victim'),'events').map(t=>t[0]),['sihaiwater.31','sihaiwater.36','sihaiwater.107']);
a.equal(get(get(callbacks,'on_fleet_detected'),'events')[0][0],'sihaiwater.34');
const original=parse('common/scripted_triggers/sihai.txt');
function play({initial={},before={},after={},failed=false,later=true,nativeLock=3600,reform=false}={}){
 const env={...base,objects:['owner','from','fromfrom','solar_system'],...initial};
 let flags=new Map([['sh_hit_crisis',360]]),now=0,unblock=-1;
 let queue=[],changes=[],lines=[];
 const scope=()=>{const flagsNow=[...flags].filter(([_,end])=>end>now).map(([k])=>k);
   const s={...env,flags:flagsNow,change:env.change&&now>=unblock};
   s.sh_free=get(original,'sh_free').every(x=>test(x,s));
   s.sh_special_danger=flagsNow.includes('sh_hit_crisis');
   return s;
 };
 function gate([k,op,v]){
    if(k==='fromfrom')return v.every(gate);
    if(k==='sh_demobilize'||k==='sh_intrusion'||k==='sh_war_test')return cond(k,scope())===(v==='yes');
    return test([k,op,v],scope());
 }
 function apply(block){
   let matched=false;
   for(const [k,,v] of block){
    if(k==='limit')continue;
    if(k==='if'||k==='else_if'){if(k==='if')matched=false;
     if(!matched&&get(v,'limit').every(gate)){matched=true;apply(v)}
    }else if(k==='else'){if(!matched)apply(v)}
    else if(k==='set_timed_country_flag')flags.set(get(v,'flag').replace('@from.owner','@from'),now+ +get(v,'days'));
    else if(k==='remove_country_flag')flags.delete(v);
    else if(k==='sh_shift_industry'){a.equal(v,'yes');apply(get(parse('common/scripted_effects/sihai_industry.txt'),'sh_shift_industry'))}
    else if(k==='sh_end_conversion'){a.equal(v,'yes');apply(get(parse('common/scripted_effects/sihai.txt'),'sh_end_conversion'))}
    else if(k==='log')lines.push([now,v]);
    else if(k==='country_event'){
      a.equal(get(get(v,'scopes'),'from'),'from');
      queue.push([now+ +get(v,'days'),Number(get(v,'id').split('.')[1])]);
    }else if(k==='set_policy'){
      a.equal(get(v,'cooldown'),'yes');a(scope().change&&scope().allowed);
      const id=get(v,'option');a(['economic_policy_military','economic_policy_balanced'].includes(id));
      if(!failed){env.military=id==='economic_policy_military';unblock=now+nativeLock;changes.push([now,id])}
    }else throw Error('unsupported policy operation '+k);
   }
 }
 function run(id){
   const e=lookup(id);
   if(get(e,'trigger').every(gate))apply(get(e,'immediate'));
 }
 run(36);run(36);
 a(queue.length<=1);
 let reviews=0;
 while(queue.length){
   const [t,i]=queue.shift();a(++reviews<=2);
   now=t;
   if(i===37){a.equal(now,45);Object.assign(env,before)}
   else {a.equal(i,38);a.equal(now,105);Object.assign(env,after)}
   if(i===38&&reform)for(const k of all(get(parse('common/scripted_effects/sihai.txt'),'sh_reopen'),'remove_country_flag'))flags.delete(k);
   run(i);
 }
 const committed=scope().flags.includes('sh_conversion');
 if(later&&changes.length){
   env.stocks={...base.stocks,alloys:650};
   for(now=120;now<=4560;now+=30)run(14);
 }
 return {changes,lines,committed};
}
const baseline=play();
a.deepEqual(baseline.changes,[[105,'economic_policy_military'],[3750,'economic_policy_balanced']]);
a.deepEqual(play({nativeLock:3900}).changes.map(t=>t[0]),[105,4050]);
a.deepEqual(play({nativeLock:600}).changes.map(t=>t[0]),[105,3750]);
for(const deny of [{warship:false},{link:false},{self:true},{is_crisis_faction:false},{is_difficulty:2},{sh_active:false}])a.deepEqual(play({initial:deny}).changes,[]);
for(const deny of [{visible:false},{local:false},{link:false},{owner:false},{is_crisis_faction:false},{is_cloaked:true},{allowed:false},{change:false},{law:true},{stocks:{...base.stocks,consumer_goods:150}}]){
 for(const t of ['before','after'])a.deepEqual(play({[t]:deny}).changes,[]);
}
a.deepEqual(play({reform:true}).changes,[]);
const rejected=play({failed:true});
a(!rejected.committed&&rejected.changes.length===0);
a(!rejected.lines.some(([,s])=>s.includes('SHIFT')));
let paths=0;
for(let i=0;i<256;i++){
 const atMonth=j=>({visible:!!(i&(1<<j)),local:!!(i&(2<<j)),allowed:!!(i&(4<<j)),stocks:{...base.stocks,consumer_goods:(i&(8<<j))?1500:150}});
 const r=play({before:atMonth(0),after:atMonth(4),later:false});
 a.equal(r.changes.length,i===255?1:0);paths++;
}
console.log(JSON.stringify({paths,syntheticTimeline:baseline,scope:'Offline branch checks with synthetic observations. No engine events or economy forecast.',senses,survivors,reserves,blockers:cases.length,recovery:8},null,2));
