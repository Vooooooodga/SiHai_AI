'use strict';
// The observer sees dated ratios, not actual opponent totals. A scenario
// adapter is responsible for permission checks and identifying the observer.
const S=require('./signals.cjs');
const bound=(a,x,b)=>Math.min(b,Math.max(a,x));
const valid=x=>Number.isSafeInteger(x)&&x>=0;
function estimate(report,day){
  if(!report||report.visible!==true||!valid(report.day)||report.day>day||
     day-report.day>=720||!(report.ratio>0)||!Number.isFinite(report.ratio)||
     !Number.isFinite(report.confidence)||report.confidence<0||report.confidence>1)
    return {ratio:1,confidence:0};
  const confidence=report.confidence*2**(-(day-report.day)/180);
  return {ratio:Math.exp(confidence*Math.log(bound(.25,report.ratio,4))),confidence};
}
function step(previous,frame,policy,view,batch={},third='C'){
  if(frame?.controller!=='ai'||frame.playerOwned!==false)return {status:'excluded',state:null};
  if(!view||view.owner!==frame.owner||view.other!==frame.partner||!valid(frame.day)||
    ![view.reach,view.dependence,view.support].every(x=>Number.isFinite(x)&&x>=0&&x<=1))
    return {status:'invalid_view',state:previous};
  const fleet=estimate(view.fleet,frame.day),economy=estimate(view.economy,frame.day);
  // Consequences if a clandestine act is attributed: reach constrains a
  // military response. Credible defensive support only covers that component.
  // Excludes the interrupted contract, which the L3 planner already accounts for.
  const military=view.reach*(1-view.support)*(fleet.ratio+.5*(1-fleet.confidence));
  const commercial=view.dependence*(economy.ratio+.5*(1-economy.confidence));
  const breach=policy.breach*(.5+.35*military+.35*commercial);
  const out=S.step(previous,frame,{...policy,breach},batch,third);
  return {...out,exposure:{fleet,economy,breach}};
}
module.exports={step,estimate};
