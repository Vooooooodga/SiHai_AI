'use strict';
// Historical rc.3 vs rc.4 replay. Current script comparisons are in attribution-check.cjs.
const a=require('node:assert/strict');
const {get,parse}=require('./syntax.cjs');
const {simulate:run,nextReport:evaluate,historical:events,rc4,event,rows,sample,revisit,review}=require('./followup.cjs');
const simulate=(tree,opts)=>run(tree,{...opts,priorRelief:true});
const nextReport=(result,opts)=>evaluate(result,opts,rc4);
const old=parse('../../experiments/followup/rc3.fixture');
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
const example={receiver:{busy:true}};
const prior=simulate(old,example),after=simulate(events,example);
a(prior.missed&&prior.unmet&&prior.retry&&!prior.useful&&prior.score===-1);
a(!after.open&&!after.missed&&!after.unmet&&after.retry&&after.useful&&after.score===0);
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
