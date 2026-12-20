'use strict';
// Script subset only. Supply a realized reply, and evaluate later eligibility,
// without simulating the engine's AI, monthly scheduling, trade, or RNG.
const a=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {base,get,parse}=require('./syntax.cjs');
const {events,rc4,historical,simulate,nextReport,rows,event}=require('./followup.cjs');

function clean(dir){
 for(const f of fs.readdirSync(dir,{withFileTypes:true})){
   const p=path.join(dir,f.name);
   if(f.isDirectory())clean(p);
   else a.doesNotMatch(fs.readFileSync(p,'utf8'),/\bsh_(useful|unmet)\b/,f.name);
 }
}
clean(base);
const effects=parse('common/scripted_effects/sihai.txt');
const weights=t=>get(get(get(t,'sh_approach'),'random_relation'),'weights');
const oldWeights=weights(rc4);
const incomeFactors=oldWeights.filter(row=>/sh_(useful|unmet)@prev/.test(JSON.stringify(row)));
a.deepEqual(incomeFactors.map(x=>get(x[2],'factor')),['0.7','1.25']);
a.deepEqual(weights(effects),oldWeights.filter(x=>!incomeFactors.includes(x)));
const direct=get(parse('common/scripted_triggers/sihai.txt'),'sh_can_ask');
a(rows(direct,'NOT').some(x=>JSON.stringify(x)==='[["has_country_flag","=","sh_retry_local"]]'));
const spending=get(parse('common/ai_budget/sihai_context.txt'),'sihai_local');
a.equal(get(spending,'resource'),'minerals');
a.equal(get(get(spending,'potential'),'sh_local_work'),'yes');
const local=get(parse('common/scripted_triggers/sihai_context.txt'),'sh_local_work');
a(rows(get(local,'OR'),'has_country_flag').includes('sh_retry_local'));
a.equal(get(rows(spending,'modifier').find(x=>rows(x,'has_country_flag').includes('sh_retry_local')),'factor'),'1.3');

// Replay the income recovery branch only. The outer monthly screen is assumed
// to have reached its else_if, with one current report and one possible source.
const recovery=t=>get(get(get(event(t,6),'immediate'),'else_if'),'if');
const archived=recovery(rc4);
// Regression guard for the entire monthly event (including report expiry).
const oldMonthly=event(rc4,6);
const stripped=JSON.parse(JSON.stringify(oldMonthly));
const monthlyIf=get(get(get(stripped,'immediate'),'else_if'),'if');
a.equal(monthlyIf.length,3);
a.equal(monthlyIf[1][0],'if');
monthlyIf.splice(1,1);
a.deepEqual(event(events,6),stripped);
a.deepEqual(recovery(events),archived.filter(([k])=>k!=='if'));
const limits=get(archived,'limit');
a.deepEqual(limits,[['has_country_flag','=','sh_report'],['has_monthly_income','=',[
 ['resource','=','minerals'],['value','>','-1']]]]);
const oldEffect=get(archived,'if');
a.deepEqual(get(oldEffect,'limit'),[['is_difficulty','>','0'],['has_country_flag','=','sh_spare']]);
const pick=get(oldEffect,'random_relation');
a.deepEqual(get(pick,'limit'),[['has_source_for_sihai','=','yes']]);
a.deepEqual(get(pick,'root').map(x=>x[0]),['remove_country_flag','remove_country_flag','set_timed_country_flag']);
const credit=get(get(pick,'root'),'set_timed_country_flag');
a.equal(get(credit,'flag'),'sh_useful@prev');
a.equal(get(credit,'days'),'720');
a.equal(rows(event(events,6),'random_relation').length,0);
function recovered(tree,level,linked=true,spare=true){
 const flags={};
 if(recovery(tree).some(([k])=>k==='if')&&level>0&&linked&&spare){
    flags[get(credit,'flag').replace('@prev','@S')]=30+(+get(credit,'days'));
 }
 return {flags};
}
const next=(t,result,opts)=>nextReport(result,opts,t===historical?rc4:null);
const nextDay=(tree,opts)=>next(tree,simulate(tree,opts),{level:opts.level});
let trials=0,decisions=0,lateCases=0;
const omitOld=flags=>Object.fromEntries(Object.entries(flags).filter(([f])=>!/^sh_(unmet|useful)@/.test(f)));
const replies=['echo','silent','retract'];
const blockedReceiver=['busy','war','danger','!need','!comm','rival','hostile','burned','intel','!speaker','!active'];
const blockedSupplier=['busy','war','danger','alarm','!comm','rival','hostile','burned','!speaker'];
function patch(key){return {[key.replace(/^!/,'')]:!key.startsWith('!')}}
for(let level=0;level<7;level++){
 for(const linked of [false,true])for(const spare of [false,true]){
   const old=next(historical,recovered(rc4,level,linked,spare),{level});
   const now=next(events,recovered(events,level,linked,spare),{level});
   a.equal(old.reserve,level>=5&&!(linked&&spare));
   a.equal(now.reserve,level>=5);
   a.equal(now.eligible,level<5);
   trials++;
 }
 for(const reply of replies){
   const options={level,reply};
   const baseline=simulate(historical,options),run=simulate(events,options);
   a.deepEqual(run.flags,omitOld(baseline.flags));
   a.deepEqual(run.trace,baseline.trace);
   a(!run.unmet&&!run.useful&&run.retry);
   a.equal(run.score,level<2?0:reply==='silent'?-1:1);
   a.equal(run.missed,level>=2&&reply==='silent');
   a.equal(run.flags.sh_retry_local,reply==='retract'?245:450);
   a.equal(run.other,1);
   for(const reason of blockedReceiver){
     const denied=simulate(events,{...options,receiver:patch(reason)});
     a(!denied.open&&!denied.missed&&denied.retry&&!denied.unmet&&denied.score===0);
     trials++;
   }
   const silent=simulate(events,{level,reply:'silent'});
   for(const reason of blockedSupplier){
     a.deepEqual(simulate(events,{...options,sender:patch(reason)}),silent);trials++;
   }
   for(const end of [{active:false},{war:true},{need:false}]){
     const closed=simulate(events,{...options,end});
     // Retraction has already scheduled a local retry at day 65. Day 90
     // must not extend it or record another missing message.
     a.equal(closed.flags.sh_retry_local,reply==='retract'?245:undefined);
     a(!closed.missed&&!closed.unmet);trials++;
   }
   for(const opts of [{drop:true},{extra:{'sh_source@S':0,'sh_source@Q':180}}]){
     const closed=simulate(events,{...options,...opts});
     a.equal(closed.flags.sh_retry_local,reply==='retract'&&opts.drop?245:undefined);
     a(!closed.missed&&!closed.unmet);trials++;
   }
   const expired=simulate(events,{...options,late:16});
   a(!expired.missed&&!expired.unmet);
   const skipped=simulate(events,{...options,extra:{sh_pace:88}});
   a(!skipped.open&&!skipped.missed&&skipped.retry);
   a.equal(nextReport(run,{level,day:run.flags.sh_retry_local-1}).eligible,false);
   a.equal(nextReport(run,{level,allowed:false}).eligible,false);
   a.equal(nextReport(run,{level,shortRunway:true}).eligible,false);
   if(reply==='echo'){
      a.equal(nextReport(run,{level}).eligible,level<6);
      a.equal(nextReport(baseline,{level},rc4).eligible,level===0);
   }
   trials++;
 }
 // Hold the visible input fixed. Inject either stale flag from rc.4 and
 // independently vary policy permission, phase, pacts and the two message types.
 for(let mask=0;mask<1024;mask++){
   const bit=i=>!!(mask&(1<<i));
   const [late,commercial,defensive,loss,helped,checked,twice,missed,retry,allowed]=Array.from({length:10},(_,i)=>bit(i));
   if(missed&&(twice||checked))continue;
   if(twice&&level<4||checked&&level<2||missed&&level<2)continue;
   const flags={sh_confirmed_short:540};
   if(helped)flags['sh_helped@S']=720;
   if(checked)flags['sh_followed@S']=720;
   if(twice){flags['sh_two_prompt@S']=700;flags['sh_prompt@S']=1080}
   if(missed)flags['sh_missed@S']=900;
   if(retry)flags.sh_retry_local=512;
   const opts={level,late,commercial,defensive,loss,allowed};
   const decision=nextReport({flags},opts);
   const reserve=missed||level>=5&&!commercial&&!checked;
   const eligible=allowed&&!reserve&&!retry&&
       (loss||helped&&commercial&&checked)&&
       (!late||commercial||defensive||twice&&checked)&&
       (level<6||commercial||helped||twice&&checked);
   a.deepEqual(decision,{reserve,eligible},'level='+level+' mask='+mask);
   for(const old of ['sh_unmet@S','sh_useful@S','sh_unmet@Q','sh_useful@Q']){
      a.deepEqual(nextReport({flags:{...flags,[old]:920}},opts),decision);
      decisions++;
   }
   if(late)lateCases++;
 }
}
const decisionsAt480={};
for(const [k,opts] of Object.entries({timely:{reply:'echo'},noResponse:{reply:'silent'},
    unavailable:{receiver:{busy:true}},correction:{reply:'retract'}})){
  decisionsAt480[k]={rc4:nextDay(historical,opts),study:nextDay(events,opts)};
}
decisionsAt480.recoveryBy30={rc4:next(historical,recovered(rc4,5),{level:5}),
   study:next(events,recovered(events,5),{level:5})};
// Check expiration and re-learning from independent appointments. In the first
// round emergency liquidity is adequate but a switch is assumed unavailable.
const first=simulate(events,{reply:'echo'});
a.equal(first.score,1);
const shift=Object.fromEntries(Object.entries(first.flags)
   .filter(([f,d])=>f.endsWith('@S')&&d>480).map(([f,d])=>[f,d-480]));
const second=simulate(events,{reply:'echo',extra:shift});
a.equal(second.score,2);
a.equal(nextReport(first,{late:true}).eligible,false);
a.equal(nextReport(second,{late:true}).eligible,true);
a.equal(nextReport(second,{day:694,late:true}).eligible,true);
a.equal(nextReport(second,{day:695,late:true}).eligible,false);
a.equal(nextReport(second,{day:696,late:true}).eligible,false);
a.equal(nextReport(second,{day:1600,late:true}).eligible,false);
a.equal(nextReport(second,{late:true,allowed:false}).eligible,false);
const timely=decisionsAt480.timely, recoveryCase=decisionsAt480.recoveryBy30;
a(!timely.rc4.eligible&&timely.study.eligible);
a(recoveryCase.rc4.eligible&&recoveryCase.study.reserve&&!recoveryCase.study.eligible);
for(const key of ['noResponse','correction','unavailable']){
  a.deepEqual(decisionsAt480[key].study,decisionsAt480[key].rc4);
}
console.log(JSON.stringify({scope:'Offline subset, fixed schedule and outcomes. No actual transactions or policy changes.',
   trials,pairedEligibilityChecks:decisions,lateBaseCases:lateCases,
   decisionsAt480,lateUnallied:{afterOne:false,afterTwo:true,afterExpiry:false}},null,2));
