'use strict';
// Interpreter tests of the production receipt logic. No policy prediction.
const a=require('node:assert/strict');
const {get,parse}=require('./syntax.cjs');
const {simulate,live,events,event,rows}=require('./followup.cjs');
const source=parse('common/scripted_effects/sihai_source.txt');
const effects=parse('common/scripted_effects/sihai.txt');
const actor=get(source,'sh_update_action');
a.equal(rows(actor,'sh_consider').length,1);
a.equal(rows(event(live,120),'country_event').length,0);
a.equal(rows(event(live,120),'sh_surplus').length,0);
a.equal(rows(event(live,120),'sh_credit').length,0);
a.equal(rows(event(live,120),'set_policy').length,0);
a.equal(rows(event(live,15),'sh_surplus').length,1);
for(const key of ['sh_rx_attempt','sh_deferred']){
 a(rows(get(effects,'sh_forget'),'remove_country_flag').includes(key));
 a(rows(get(effects,'sh_accept'),'remove_country_flag').includes(key));
}
const consider=x=>x.trace.filter(t=>t==='sh_consider').length;
const update=x=>x.trace.filter(t=>t==='"SIHAI FOLLOW UP"').length;
const available={reply:'echo',canCommit:true};
const held={...available,extra:{sh_pace:78}};
let cases=0;
function run(options){
 const x=simulate(live,options);cases++;
 a.equal(x.other,1);a(consider(x)<=1);a(update(x)<=1);
 a(!x.flags.sh_deferred);
 // Clearing a single source/report flag directly can skip the day 90 cleanup.
 // Surviving sentinels must be inert, bounded, and cleared on the next accept.
 if(x.flags.sh_report&&x.flags['sh_source@S']){
    a(!x.flags.sh_due);a(!x.flags.sh_rx_attempt);
 }else{
    if(x.flags.sh_rx_attempt)a.equal(x.flags.sh_rx_attempt,125);
    if(x.flags.sh_due)a.equal(x.flags.sh_due,110);
 }
 return x;
}
for(let level=0;level<=6;level++)for(const duplicate of [false,true]){
 const top={level,duplicate};
 const good=level>1?1:0;
 for(const channel of ['sh_pace','sh_watch']){
   const opts={...top,...available,extra:{[channel]:78}};
   const x=run(opts);
   a.deepEqual(x.pending,[85]);a.equal(consider(x),1);
   a.equal(x.score,good);a.equal(update(x),1);a.equal(x.open,false);
   const seen=x.timeline[0];
   a.equal(seen.flags[channel],78);a(!seen.flags.sh_commit);
   a.equal(seen.supplier.sh_pace,155);a(!seen.flags.sh_due);
   a.equal(x.flags.sh_pace,175);a.equal(x.flags.sh_commit,3685);
   a(!x.missed&&x.retry);
   const long=run({...opts,extra:{[channel]:112}});
   a.equal(long.flags[channel],112);a.equal(long.score,good);
   a.equal(consider(long),0);a(!long.flags.sh_commit);
   const correction=run({...opts,reply:'retract'});
   a.equal(correction.flags[channel],undefined);
   a.equal(correction.timeline[0].flags[channel],78);
   a.equal(correction.score,good);a.equal(correction.pending.length,0);
   a.equal(correction.flags.sh_retry_local,245);a(!correction.missed);
   const quiet=run({...opts,reply:'silent'});
   a(!quiet.missed&&!quiet.score&&!quiet.open);a.equal(consider(quiet),0);
 }
 const occupied={...top,...held};
 for(const change of [{war:true},{active:false},{need:false},{danger:true},{intel:true},
      {comm:false},{rival:true},{hostile:true},{speaker:false},{burned:true},
      ...['sh_asking','sh_reset','sh_former@S','sh_due','sh_commit'].map(k=>({set:{[k]:160}})),
      ...['sh_report','sh_source@S','sh_deferred@S','sh_deferred','sh_spare','sh_rx_attempt'].map(k=>({set:{[k]:0}}))]){
   const x=run({...occupied,reviewChange:change});
   a.equal(consider(x),0);a.equal(update(x),1);a(!x.missed);
 }
 for(const change of [{active:false},{speaker:false},{comm:false},{rival:true},{hostile:true},
      {war:true},{set:{sh_reset:140}}]){
   a.equal(consider(run({...occupied,sourceChange:change})),0);
 }
 for(const change of [{war:true},{active:false},{speaker:false},{need:false},{comm:false},
     {danger:true},{intel:true},{hostile:true},{rival:true},{burned:true}]){
   const x=run({...occupied,receiver:change});
   a(!x.score&&!x.missed&&!x.open&&!update(x)&&!consider(x));
 }
 for(const extra of [{sh_asking:80},{sh_reset:120},{'sh_source@S':0,'sh_source@Q':180},{sh_due:61},{sh_report:64}]){
   const x=run({...occupied,extra});
   a(!x.score&&!x.missed&&!x.open&&!update(x)&&!consider(x));
 }
 const hidden=run({...occupied,sourceChange:{set:{sh_pace:160,sh_watch:190}}});
 a.equal(consider(hidden),1);a.equal(hidden.score,good);
 const locked=run({...top,...available,canCommit:false});
 a.equal(consider(locked),1);a(!locked.flags.sh_pace&&!locked.flags.sh_commit);
 const committed=run({...top,...available,extra:{sh_commit:360}});
 a.equal(consider(committed),0);a.equal(committed.flags.sh_commit,360);a(!committed.flags.sh_pace);
 const now=run({...top,...available});
 a.equal(now.flags.sh_pace,155);a.equal(now.flags.sh_commit,3665);a.equal(now.score,good);
 const expiry=run({...occupied,lag:4});
 a.equal(consider(expiry),0);
 const cleared=run({...occupied,drop:true});
 a(!cleared.retry&&!cleared.missed&&!consider(cleared));
 const missed=run({...top,reply:'silent'});
 a.equal(missed.score,good?-1:0);
 const noSource=run({...top,...available,sender:{busy:true}});
 a.equal(noSource.score,missed.score);a(!update(noSource));
 const pending=run({...occupied,canCommit:false});
 a.equal(consider(pending),1);a(!pending.flags.sh_pace);
}
const previous=simulate(events,held);
a(!previous.open&&!previous.score&&!consider(previous)&&!update(previous));
console.log(JSON.stringify({scope:'Script subsets with proxy predicates and supplied policy outcome. No game execution.',
 cases,previous,short:simulate(live,held),long:simulate(live,{...held,extra:{sh_pace:112}}),
 interrupted:simulate(live,{...held,reviewChange:{war:true}})},null,2));
