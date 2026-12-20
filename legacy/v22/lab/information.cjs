"use strict";
// Supply enquiry. A separate offline comparison built on the 0.2 loss function.
// The historical entries are observed outcomes, never a log of recommendations.
const Information=((Plan)=>{
  const eps=1e-8;
  const date=x=>Number.isSafeInteger(x)&&x>=0;
  const prob=x=>Number.isFinite(x)&&x>=0&&x<=1;
  const cost=x=>Number.isFinite(x)&&x>=0&&x<=1e5;
  function check(b){if(!b)throw Error("incomplete or invalid input")}
  function gate(today,log,kind,changed=false){
    if(!log||log.eligible!==true)return {reason:"not_eligible"};
    if(log.pending!==false)return {reason:"pending"};
    check(date(log.nativeUntil)&&date(log.rejections));
    const covert=kind==="covert";
    let until=log.nativeUntil;
    if(log.lastTarget!==null){
      check(date(log.lastTarget)&&log.lastTarget<=today);
      until=Math.max(until,log.lastTarget+(covert?360:90));
    }
    if(log.lastSame!==null){
      check(date(log.lastSame)&&log.lastSame<=today);
      const gap=covert?720:changed?90:360;
      until=Math.max(until,log.lastSame+gap);
    }
    if(log.rejections>0){
      check(date(log.rejectedAt)&&log.rejectedAt<=today);
      until=Math.max(until,log.rejectedAt+360*2**Math.min(2,log.rejections-1));
    }
    return until>today?{reason:"cooldown",remaining:until-today}:null
  }
  function value(f,p,answer,delay,tpr,fpr){
    const no=Plan.rank(f,p,delay).best;
    const cases=[];
    let expected=0;
    // Warning, reassurance and no new evidence are distinct observations.
    for(const [event,ifBreak,ifSafe] of [
       ["bad",tpr*answer,fpr*answer],
       ["good",(1-tpr)*answer,(1-fpr)*answer],
       ["silence",1-answer,1-answer]]){
      const w=p*ifBreak+(1-p)*ifSafe;
      if(w<=0)continue;
      const post=event==="silence"?p:p*ifBreak/w;
      const best=Plan.rank(f,post,delay).best;
      cases.push({event,w,post,plan:best.id,loss:best.loss});
      expected+=best.loss*w
    }
    return {no:no.loss,expected,cases,gross:no.loss-expected}
  }
  function compare(prev,frame,c){
    const stop=(status,state=null)=>({status,state,choice:null});
    if(frame?.controller!=="ai"||frame?.playerOwned!==false)return stop("excluded");
    try{
      const now=frame.day;
      check(date(now)&&date(c.nextActionDay)&&typeof c.changed==="boolean");
      const offer=gate(now,c.offer,"trade",false);
      const f={...frame,imports:{...frame.imports,allowed:frame.imports.allowed===true&&!offer}};
      const base=Plan.step(prev,f);
      if(base.status!=="ok")return stop(base.status,base.state);
      if(now<c.nextActionDay)return stop("busy",{...base.state,lastReview:prev?.lastReview??null});
      const p=base.p,best=base.direct.best;
      const direct={id:"act",first:best.actions[0]||"hold",plan:best.id,loss:best.loss,net:0};
      const rows=[direct];
      if(f.partner!==null&&f.imports.allowed){
        check([c.publicQuality,c.disguise,c.reply,c.detect,c.attribute,c.delivery].every(prob));
        check([c.breach,c.norm,c.requestCost,c.suspicion].every(cost));
        check(c.publicQuality>=0.5&&typeof c.independent==="boolean"&&typeof c.authorised==="boolean");
        let blocked=gate(now,c.inquiry,"inquiry",c.changed);
        if(!c.independent)blocked={reason:"echo"};
        if(blocked)rows.push({id:"ask",...blocked});
        else{
          // A source may repeat a favourable claim regardless of the real outcome.
          const v=value(f,p,c.reply,1,(1-c.disguise)*c.publicQuality,(1-c.disguise)*(1-c.publicQuality));
          const loss=v.expected+c.requestCost;
          rows.push({id:"ask",first:"ask",...v,loss,net:best.loss-loss,delay:1,
            timeCost:v.no-best.loss,mission:c.requestCost,consequence:0});
        }
        const report=base.report;
        blocked=!c.authorised?{reason:"policy"}:gate(now,c.covert,"covert");
        if(!blocked&&report.blocked)blocked={reason:report.blocked};
        if(blocked)rows.push({id:"covert",...blocked});
        else{
          const v=value(f,p,c.delivery,report.offset,f.network.accuracy,1-f.network.accuracy);
          const blamed=c.detect*c.attribute;
          // In this illustrative crisis, proven involvement closes just this supplier.
          // Never double count the closed route as both lost supply and a flat fine.
          const closed=Plan.rank({...f,imports:{...f.imports,allowed:false}},p,report.offset).best;
          const lostOption=blamed*(closed.loss-v.expected);
          const fallout=c.detect*c.suspicion+blamed*c.breach;
          const mission=report.cost+report.exit+c.norm;
          const loss=v.expected+lostOption+fallout+mission;
          rows.push({id:"covert",first:report.first,...v,loss,net:best.loss-loss,
            delay:report.offset,timeCost:v.no-best.loss,mission,blamed,lostOption,fallout,
            closePlan:closed.id,consequence:lostOption+fallout});
        }
      }
      let choice=direct;
      for(const r of rows.slice(1)){
        if(!r.reason&&r.net>choice.net+eps&&r.gross>r.mission+r.consequence+eps)choice=r;
      }
      return {status:"ok",p,rows,choice,state:base.state,offer,skipped:!f.imports.allowed||f.partner===null};
    }catch(_){return stop("invalid",prev||null)}
  }
  return Object.freeze({compare,gate});
})(typeof module!=="undefined"&&module.exports?require("./needs.cjs"):Needs);
if(typeof module!=="undefined"&&module.exports)module.exports=Information;
