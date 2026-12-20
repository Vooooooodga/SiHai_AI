'use strict';
// Only evaluate the day 65 and 90 script paths. State and choices are synthetic.
const a=require('node:assert/strict');
const {get,parse}=require('./syntax.cjs');
const {step,state}=require('./learning.cjs');
const events=parse('events/sihai.txt');
const old=parse('../../experiments/followup/rc3.fixture');
const effects=parse('common/scripted_effects/sihai.txt');
const echo=get(parse('common/scripted_effects/sihai_source.txt'),'sh_echo');
const free=get(parse('common/scripted_triggers/sihai.txt'),'sh_free');
const event=(tree,n)=>tree.find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+n)[2];
const rows=(tree,k)=>tree.flatMap(([key,,v])=>[...(key===k?[v]:[]),...(Array.isArray(v)?rows(v,k):[])]);
const previous=event(old,15), current=event(events,15);
const body=get(current,'immediate');
const branch=get(body,'if');
a.deepEqual(branch.slice(1),get(previous,'immediate'));
a.deepEqual(get(branch,'limit'),get(previous,'trigger').filter(([k])=>!['exists','from'].includes(k)));
a.deepEqual(get(current,'trigger'),[['sh_active','=','yes'],['exists','=','from'],['from','=',get(get(previous,'trigger'),'from')]]);
a.deepEqual(body[0],['from','=',[['set_timed_country_flag','=',[['flag','=','sh_rx_open@root'],['days','=','40']]]]]);
a.equal(body.length,2);
function withoutWindow(tree){
 return tree.filter(([k,,v])=>!(k==='has_country_flag'&&v==='sh_rx_open@from'))
            .map(([k,o,v])=>[k,o,Array.isArray(v)?withoutWindow(v):v]);
}
a.deepEqual(withoutWindow(event(events,5)),event(old,5));
a.equal(rows(event(events,5),'has_country_flag').filter(v=>v==='sh_rx_open@from').length,1);
const accept=get(get(effects,'sh_accept'),'from');
a(rows(accept,'remove_country_flag').includes('sh_rx_open@root'));
const delay=(tree,n)=>+get(rows(tree,'country_event').find(v=>get(v,'id')==='sihaiwater.'+n),'days');
const revisit=delay(event(events,4),15), review=delay(accept,5);
a.deepEqual([revisit,review],[65,90]);
const defaults={active:true,speaker:true,busy:false,war:false,danger:false,alarm:false,
  need:true,comm:true,rival:false,hostile:false,burned:false,intel:false,eligible:true};
// R receives the advisory and S sends it. R can know the state of its own channel.
// Keep the sender's own alarm, budget, exposure and willingness off the receiver.
function simulate(tree,{level=4,receiver={},sender={},reply='silent',end={},extra={},drop=false,late=0}={}){
 const r={id:'R',...defaults,...receiver,flags:{sh_report:180,sh_due:110,sh_recent:80,
   sh_spare:180,'sh_source@S':180,'sh_useful@S':550,'sh_prompt@Q':900,...extra}};
 const s={id:'S',...defaults,...sender,flags:{}};
 const trace=[];
 let day,root,from;
 const key=v=>v.replace('@root','@'+root.id).replace('@from','@'+from.id);
 const flag=(who,f)=>who.flags[key(f)]>day;
 const resolve=(who,v)=>{
   if(v==='root')return root;
   if(v==='from')return from;
   throw Error('scope '+v);
 };
 function cond(who,[k,op,v]){
   if(k==='is_difficulty'){a.equal(op,'>');return level>+v}
   a.equal(op,'=');
   switch(k){
    case 'exists':return !!resolve(who,v);
    case 'from':return v.every(t=>cond(from,t));
    case 'NOT':return !v.every(t=>cond(who,t));
    case 'NOR':return !v.some(t=>cond(who,t));
    case 'has_country_flag':return flag(who,v);
    case 'has_communications':case 'is_at_war_with':case 'is_hostile':case 'has_rival':
      a.notEqual(resolve(who,v),who);
      return {has_communications:who.comm,is_at_war_with:who.war,is_hostile:who.hostile,has_rival:who.rival}[k];
    case 'sh_sensitive_link':a.notEqual(resolve(who,get(v,'PEER')),who);return who.burned;
    case 'has_intel':a.equal(get(v,'intel'),'resource_production');a.equal(resolve(who,get(v,'who')),s);return who.intel;
    case 'sh_free':a.equal(v,'yes');return free.every(t=>cond(who,t));
    case 'sh_surplus':a.equal(who,s);a.equal(v,'yes');return reply==='echo';
    case 'sh_contact':a.equal(who,s);a.equal(v,'yes');return who.active&&who.speaker&&who.eligible;
    case 'sh_active':return who.active;
    case 'sh_speaker':return who.active&&who.speaker;
    case 'sh_wait_possible':a.equal(who,r);return who.active&&who.speaker&&who.need&&!who.war&&!who.danger;
    case 'sh_special_danger':return who.danger===(v==='yes');
    case 'is_at_war':return who.war===(v==='yes');
    default:throw Error('unknown guard '+k);
   }
 }
 function run(who,actions){
  let taken=false;
  for(const [k,op,v] of actions){
   a.equal(op,'=');
   if(k==='if'||k==='else'){
     if(k==='if')taken=false;
     if(!taken&&(k==='else'||get(v,'limit').every(t=>cond(who,t)))){
       taken=true;run(who,v.filter(([name])=>name!=='limit'));
     }
   }else if(k==='from')run(from,v);
   else if(k==='set_timed_country_flag')who.flags[key(get(v,'flag'))]=day+Number(get(v,'days'));
   else if(k==='remove_country_flag')delete who.flags[key(v)];
   else if(k==='random_list'){
     // Condition on the realized draw. No model of random numbers or probabilities.
     a.equal(who,s);a(['silent','retract'].includes(reply));
     run(who,get(v,reply==='silent'?'20':'80').filter(([name])=>name!=='modifier'));
   }else if(k==='sh_credit'||k==='sh_debit'){
     a.equal(who,r);a.equal(resolve(who,get(v,'PEER')),s);
     who.flags=step(who.flags,day,level,'S',k==='sh_credit'?1:-1);
   }else if(k==='sh_forget')run(who,get(effects,k));
   else if(k==='sh_echo')run(who,echo);
   else if(k==='log')trace.push(v);
   else if(['sh_consider','sh_close_partnership'].includes(k))trace.push(k);
   else throw Error('unknown action '+k);
  }
 }
 function deliver(num,t,owner,peer){
   day=t;root=owner;from=peer;
   for(const w of [s,r])w.flags=step(w.flags,t,level,w.id,0);
   const ev=event(tree,num);
   if(get(ev,'trigger').every(t=>cond(owner,t)))run(owner,get(ev,'immediate'));
 }
 for(const w of [s,r]){
   if(w.busy)w.flags.sh_pace=151; // e.g., a 90-day reservation starting on day 61
   if(w.alarm)w.flags.sh_alarm=180;
 }
 deliver(15,revisit,s,r);
 const open=flag(r,'sh_rx_open@S');
 if(drop)run(r,get(effects,'sh_forget'));
 Object.assign(r,defaults,end);
 Object.assign(s,defaults);
 deliver(5,review+late,r,s);
 return {open,missed:flag(r,'sh_missed@S'),unmet:flag(r,'sh_unmet@S'),useful:flag(r,'sh_useful@S'),
   retry:flag(r,'sh_retry_local'),score:state(r.flags,'S'),other:state(r.flags,'Q'),flags:r.flags,trace};
}
const sample=v=>Object.fromEntries(Object.entries(v).filter(([k])=>!['flags','trace'].includes(k)));
const example={receiver:{busy:true}};
const prior=simulate(old,example),after=simulate(events,example);
a(prior.missed&&prior.unmet&&prior.retry&&!prior.useful&&prior.score===-1);
a(!after.open&&!after.missed&&!after.unmet&&after.retry&&after.useful&&after.score===0);
// Replay the next evaluation of the same supplier, assuming another legal SPARE
// report after a fresh shock to a different link. Publication of a policy is NOT simulated.
const caution=get(parse('common/scripted_triggers/sihai_source.txt'),'sh_double_check');
const cooperation=get(parse('common/scripted_triggers/sihai.txt'),'sh_cooperate');
function nextReport(result,{day=480,level=4,allowed=true,loss=true}={}){
 const flags=step(result.flags,day,level,'S',0);
 flags.sh_spare=flags['sh_source@S']=day+180;
 if(loss)flags.sh_loss=day+720;
 const yes=new Set(['sh_wait_possible','is_xenophile','sh_early']);
 const no=new Set(['sh_runway_short','is_unfriendly','has_ai_expansion_plan','sh_late',
   'is_pacifist','is_megacorp','is_militarist','is_xenophobe']);
 function check([k,op,v]){
    if(k==='is_difficulty'){
       a(['<','>'].includes(op));return op==='<'?level<+v:level>+v;
    }
    a.equal(op,'=');
    if(yes.has(k)||no.has(k)){a(['yes','no'].includes(v));return yes.has(k)===(v==='yes')}
    switch(k){
      case 'OR':return v.some(check);
      case 'AND':return v.every(check);
      case 'NOR':return !v.some(check);
      case 'NOT':return !v.every(check);
      case 'has_country_flag':return !!flags[v.replace('@root','@S')];
      case 'is_neighbor_of':a.equal(v,'root');return true;
      case 'has_commercial_pact':case 'has_defensive_pact':a.equal(v,'root');return false;
      case 'sh_disputed':a.equal(get(v,'PEER'),'root');return false;
      case 'opinion':a.deepEqual(v,[['who','=','root'],['value','<','-25']]);return false;
      case 'has_policy_flag':return v==='diplo_stance_expansionist';
      case 'can_change_policy':a.equal(v,'diplomatic_stance');return allowed;
      case 'can_set_policy':a.equal(get(v,'option'),'diplo_stance_cooperative');return true;
      case 'has_resource':{
        a.equal(v[1][1],'>');
        const holdings={alloys:150,minerals:365};
        a(get(v,'type') in holdings);return holdings[get(v,'type')]>+get(v,'amount');
      }
      default:throw Error('unknown cooperation guard '+k);
    }
 }
 const reserve=caution.every(check);
 if(reserve)flags.sh_caution=day+110;
 return {reserve,eligible:cooperation.every(check)};
}
const next={rc3:nextReport(prior),candidate:nextReport(after)};
a.deepEqual(next,{rc3:{reserve:true,eligible:false},candidate:{reserve:false,eligible:true}});
a.equal(nextReport(after,{allowed:false}).eligible,false);
a.equal(nextReport(after,{loss:false}).eligible,false);
a.deepEqual(nextReport(prior,{day:1500}),nextReport(after,{day:1500}));
a.deepEqual(nextReport(simulate(events,{sender:{alarm:true}})),nextReport(simulate(events,{})));
a.equal(nextReport(simulate(events,{reply:'echo'})).eligible,false);
// Occupied on day 65 but free again on day 90 still means we missed the window.
// Neither a private decision nor lack of surplus can be inferred from a missed report.
a.deepEqual(simulate(events,{extra:{sh_pace:88}}).score,0);
a.equal(simulate(events,{extra:{sh_pace:60}}).score,-1);
a.equal(simulate(events,{extra:{sh_pace:61}}).open,true);
a.equal(simulate(events,{receiver:{busy:true},extra:{'sh_followed@S':500}}).flags['sh_followed@S'],500);
a.equal(simulate(events,{receiver:{busy:true},extra:{'sh_corrected@S':500}}).flags['sh_corrected@S'],500);
a.equal(simulate(events,{sender:{busy:true},extra:{'sh_followed@S':500}}).flags['sh_followed@S'],undefined);
const exclusions=[{busy:true},{war:true},{danger:true},{need:false},{comm:false},{rival:true},
  {hostile:true},{burned:true},{intel:true},{speaker:false},{active:false}];
const silence=[{busy:true},{alarm:true},{burned:true},{danger:true},{war:true},{speaker:false},
  {comm:false},{rival:true},{hostile:true}];
let cases=0;
for(let level=0;level<=6;level++){
 const ordinary=simulate(events,{level});
 a(ordinary.open&&ordinary.retry);
 a.equal(ordinary.score,level>=2?-1:0);
 a.equal(ordinary.missed,level>=2);
 a.equal(ordinary.unmet,level>=1);
 for(const sender of silence){
   const x=simulate(events,{level,sender,reply:'echo'});
   a.deepEqual(x,ordinary);cases++;
 }
 for(const reply of ['silent','echo','retract']){
   const visible=simulate(events,{level,reply});
   const baseline=simulate(old,{level,reply});
   delete visible.flags['sh_rx_open@S'];
   a.deepEqual({...visible,open:false},baseline);
   if(reply!=='silent'){
      a(!visible.missed);a.equal(visible.score,level>=2?1:0);
      a.equal(visible.retry,true);
      a.equal(visible.unmet,reply==='echo'&&level>=1);
   }
   cases++;
   for(const receiver of exclusions){
     const x=simulate(events,{level,reply,receiver,extra:{'sh_rx_open@Q':100}});
     a(!x.open&&!x.missed&&!x.unmet&&x.useful&&x.retry&&x.score===0&&x.other===1);
     a(!x.trace.includes('sh_consider'));cases++;
   }
 }
 const stale=simulate(events,{level,late:16});
 a(stale.open&&!stale.unmet&&!stale.missed&&stale.score===0);
 const forgotten=simulate(events,{level,drop:true});
 a(!forgotten.missed&&!forgotten.retry&&!forgotten.unmet);
 for(const end of [{active:false},{need:false},{war:true}]){
    const x=simulate(events,{level,end});a(!x.missed&&!x.unmet&&!x.retry);cases++;
 }
 const wrong=simulate(events,{level,extra:{'sh_source@S':0,'sh_source@Q':180}});
 a(!wrong.open&&!wrong.missed&&!wrong.retry);
 const protectedSender=simulate(events,{level,sender:{active:false}});
 a(!protectedSender.open&&!protectedSender.missed);
 cases+=4;
}
console.log(JSON.stringify({mode:'Script subset, synthetic inputs and reply branches. No engine execution.',
  cases,days:[revisit,review],nextReportDay480:next,couldNotListen:{rc3:sample(prior),candidate:sample(after)},
  openButSilent:sample(simulate(events,{})),echo:sample(simulate(events,{reply:'echo'})),
  retracted:sample(simulate(events,{reply:'retract'}))},null,2));
