'use strict';
// Only evaluate the day 65 and 90 script paths. State and choices are synthetic.
const a=require('node:assert/strict');
const {get,parse}=require('./syntax.cjs');
const {step,state}=require('./learning.cjs');
const live=parse('events/sihai.txt');
const rc5=parse('../../experiments/receipt/rc5.fixture');
const source=parse('common/scripted_effects/sihai_source.txt');
const receive=get(parse('common/scripted_triggers/sihai_source.txt'),'sh_update_channel');
const rc4=parse('../../experiments/attribution/rc4.fixture');
const effects=parse('common/scripted_effects/sihai.txt');
const echo=get(rc5,'sh_echo');
const free=get(parse('common/scripted_triggers/sihai.txt'),'sh_free');
const event=(tree,n)=>tree.find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+n)[2];
const rows=(tree,k)=>tree.flatMap(([key,,v])=>[...(key===k?[v]:[]),...(Array.isArray(v)?rows(v,k):[])]);
// Reconstruct the pre-receipt rules for historical tests. The new event
// is not scheduled by those rules. Use archived .5 for rc.4 and .15 for rc.5.
const events=live.map(t=>t[2]===event(live,15)?[t[0],t[1],event(rc5,15)]:t);
const prior5=event(events,5);
const historical=events.map(t=>t[2]===prior5?[t[0],t[1],event(rc4,5)]:t);
const accept=get(get(effects,'sh_accept'),'from');
a(rows(accept,'remove_country_flag').includes('sh_rx_open@root'));
const delay=(tree,n)=>+get(rows(tree,'country_event').find(v=>get(v,'id')==='sihaiwater.'+n),'days');
const revisit=delay(event(events,4),15), review=delay(accept,5);
a.deepEqual([revisit,review],[65,90]);
const defaults={active:true,speaker:true,busy:false,war:false,danger:false,alarm:false,
  need:true,comm:true,rival:false,hostile:false,burned:false,intel:false,eligible:true};
// R receives the advisory and S sends it. R can know the state of its own channel.
// Keep the sender's own alarm, budget, exposure and willingness off the receiver.
function simulate(tree,{level=4,receiver={},sender={},reply='silent',end={},extra={},drop=false,late=0,priorRelief=false,duplicate=false,canCommit=false,reviewChange={},sourceChange={},lag=0}={}){
 const r={id:'R',...defaults,...receiver,flags:{sh_report:180,sh_due:110,sh_recent:80,
   sh_spare:180,'sh_source@S':180,...(priorRelief?{'sh_useful@S':550}:{}),'sh_prompt@Q':900,...extra}};
 const s={id:'S',...defaults,...sender,flags:{}};
 const trace=[],timeline=[],pending=[];
 const current=tree===live;
 const snap=()=>timeline.push({day,flags:{...r.flags},supplier:{...s.flags},trace:[...trace]});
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
    case 'is_same_value':return resolve(who,v)===who;
    case 'sh_update_channel':a.equal(who,r);return receive.every(t=>cond(who,t));
    case 'sh_free':a.equal(v,'yes');return free.every(t=>cond(who,t));
    case 'sh_surplus':a.equal(who,s);a.equal(v,'yes');return reply==='echo';
    case 'sh_contact':a.equal(who,s);a.equal(v,'yes');return who.active&&who.speaker&&who.eligible;
    case 'sh_active':return who.active;
    case 'sh_speaker':return who.active&&who.speaker;
    case 'sh_wait_possible':a.equal(who,r);return who.active&&who.speaker&&who.need&&!who.war&&!who.danger&&!flag(who,'sh_reset');
    case 'sh_special_danger':return who.danger===(v==='yes');
    case 'is_at_war':return who.war===(v==='yes');
    default:throw Error('unknown guard '+k);
   }
 }
 function run(who,actions){
  let taken=false;
  for(const [k,op,v] of actions){
   a.equal(op,'=');
   if(k==='if'||k==='else'||k==='else_if'){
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
   else if(k==='sh_echo')run(who,current?get(source,k):echo);
   else if(k==='sh_update_action')run(who,get(source,k));
   else if(k==='country_event'){
     a.equal(who,s);a.equal(root,s);a.equal(from,r);
     a.equal(get(v,'id'),'sihaiwater.120');a.equal(get(get(v,'scopes'),'from'),'from');
     pending.push(day+Number(get(v,'days')));
   }else if(current&&k==='sh_consider'){
     a.equal(who,r);a.equal(root,s);
     trace.push(k);
     // Explicit boundary: the native policy and its other eligibility tests are
     // a supplied outcome here. Only the in-game paired tests can confirm them.
     if(canCommit)who.flags.sh_commit=day+3600;
   }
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
 if(duplicate)deliver(15,revisit+1,s,r);
 const open=flag(r,'sh_rx_open@S');
 if(current)snap();
 if(drop)run(r,get(effects,'sh_forget'));
 if(current){
   const apply=(who,{set={},...props})=>{Object.assign(who,props);Object.assign(who.flags,set)};
   apply(r,reviewChange);apply(s,sourceChange);
   a(pending.length<=1);
   for(const t of pending){
     deliver(120,t+lag,s,r);snap();
     if(duplicate){deliver(120,t+lag+1,s,r);snap()}
   }
 }
 Object.assign(r,defaults,end);
 Object.assign(s,defaults);
 deliver(5,review+late,r,s);
 return {open,missed:flag(r,'sh_missed@S'),unmet:flag(r,'sh_unmet@S'),useful:flag(r,'sh_useful@S'),
   retry:flag(r,'sh_retry_local'),score:state(r.flags,'S'),other:state(r.flags,'Q'),flags:r.flags,trace,...(current?{timeline,pending}:{})};
}
const sample=v=>Object.fromEntries(Object.entries(v).filter(([k])=>!['flags','trace'].includes(k)));
// Replay the next evaluation of the same supplier, assuming another legal SPARE
// report after a fresh shock to a different link. Publication of a policy is NOT simulated.
const caution=get(parse('common/scripted_triggers/sihai_source.txt'),'sh_double_check');
const cooperation=get(parse('common/scripted_triggers/sihai.txt'),'sh_cooperate');
function nextReport(result,{day=480,level=4,allowed=true,loss=true,late=false,
   commercial=false,defensive=false,shortRunway=false}={},rules=null){
 const hold=rules?get(rules,'sh_double_check'):caution;
 const stance=rules?get(rules,'sh_cooperate'):cooperation;
 const flags=step(result.flags,day,level,'S',0);
 flags.sh_spare=flags['sh_source@S']=day+180;
 if(loss)flags.sh_loss=day+720;
 const yes=new Set(['sh_wait_possible','is_xenophile','sh_early']);
 const no=new Set(['sh_runway_short','is_unfriendly','has_ai_expansion_plan','sh_late',
   'is_pacifist','is_megacorp','is_militarist','is_xenophobe']);
 if(late){no.delete('sh_late');yes.delete('sh_early');yes.add('sh_late');no.add('sh_early')}
 if(shortRunway){no.delete('sh_runway_short');yes.add('sh_runway_short')}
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
      case 'has_commercial_pact':a.equal(v,'root');return commercial;
      case 'has_defensive_pact':a.equal(v,'root');return defensive;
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
 const reserve=hold.every(check);
 if(reserve)flags.sh_caution=day+110;
 return {reserve,eligible:stance.every(check)};
}
module.exports={live,simulate,nextReport,events,historical,rc4,event,rows,sample,revisit,review};
