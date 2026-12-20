"use strict";
const Needs = ((L1) => {
  // A candidate consists of at most one supply action and one structural project.
  // It proposes only the first action. Follow-ups are estimates, not queued orders.
  const eps=1e-8;
  const ok=(v,s)=>{if(!v) throw Error(s)};
  const finite=v=>Number.isFinite(v)&&v>=0&&v<=1e7;
  const integer=v=>Number.isSafeInteger(v)&&v>=0;
  const share=v=>finite(v)&&v<=1;
  const bridges=["hold","market","imports"],projects=["hold","mine","study","explore"];
  function validate(f) {
    ok(integer(f.horizon)&&f.horizon>=2&&f.horizon<=120,"horizon");
    ok(integer(f.reviewEvery)&&f.reviewEvery>=30,"review clock");
    ok(Array.isArray(f.contacts),"contacts");
    ok(f.partner===null || f.contacts.some(x=>x.id===f.partner),"unobserved target");
    const fields={domestic:["stock","burn","trade","energy"],
      values:["unmet","dependence","trade","energy","buffer","runway"],
      market:["price","amount"],imports:["fee","amount"],
      mine:["cost","gain","upkeep","opportunity"],study:["gain","opportunity"],
      explore:["cost","gain","upkeep","opportunity"],network:["opportunity"]};
    for(const [name,keys] of Object.entries(fields))
      ok(keys.every(k=>finite(f[name][k])),name);
    for(const v of [f.imports.lead,f.imports.months,f.mine.lead,f.study.lead,f.explore.lead,f.explore.build,f.network.lead])
      ok(integer(v)&&v>=1&&v<=36000,"timing");
    ok(share(f.explore.chance)&&share(f.network.accuracy)&&f.network.accuracy>=.5,"probability");
    ok(f.domestic.committed===undefined||
       (integer(f.domestic.committed.after)&&finite(f.domestic.committed.gain)),"existing project");
  }
  function timeline(f,b,k,offset,broken,found){
    const d=f.domestic,v=f.values,h=f.horizon;
    const B=f[b],P=f[k];
    const start=offset+(b==="hold"?0:1);
    let stock=d.stock,spent=0,energy=0,foreign=0,missing=0,first=0,invested=0;
    let continued=0,exposure=0;
    const levels=[stock],gaps=[];
    // Payment, work and production are ordered explicitly. No retroactive repairs.
    for(let m=0;m<h;m++){
      let gain=0;
      if(d.committed&&m>=d.committed.after)gain+=d.committed.gain;
      if(b==="market"&&m===offset){spent+=B.price;stock+=B.amount}
      if(b==="imports"&&!broken&&m>=offset+B.lead&&m<offset+B.lead+B.months){
        foreign+=B.amount;stock+=B.amount;spent+=B.fee;
      }
      if(k!=="hold"){
        const site=k==="explore";
        const due=start+(site?P.lead:0);
        if(!site||found){
          if(k!=="study"&&m===due){
            if(stock+eps<P.cost)return {blocked:"minerals"};
            stock-=P.cost;invested+=P.cost;
          }
          if(m>=due+(site?P.build:P.lead)){gain+=P.gain;energy+=P.upkeep||0}
        }
      }
      if(spent>d.trade+eps)return {blocked:"trade"};
      if(energy>d.energy+eps)return {blocked:"energy"};
      stock+=gain-d.burn;
      const gap=Math.max(0,-stock);
      if(gap>eps&&!first)first=m+1;
      gaps.push(gap);missing+=gap;stock=Math.max(0,stock);levels.push(stock);
      continued=gain;
      exposure+=Math.max(0,3*d.burn-stock)/h;
    }
    const drain=Math.max(0,d.burn-continued);
    const parts={
      unmet:v.unmet*missing,
      reserve:exposure*v.buffer,
      residual:Math.max(0,v.runway*drain-stock)*v.buffer,
      cost:spent*v.trade+(energy>0?12*P.upkeep*v.energy:0)+(k==="hold"?0:P.opportunity),
      reliance:foreign*v.dependence
    };

    const loss=Object.values(parts).reduce((x,y)=>x+y,0);
    return {loss,levels,gaps,missing,first,foreign,spent,energy,invested,drain,parts};
  }
  function evaluate(f,b,k,offset=0){
    const id=[b,k].filter(k=>k!=="hold").join("+")||"hold";
    const actions=id==="hold"?[]:id.split("+");
    const base={id,actions};
    const block=reason=>({...base,blocked:reason});
    if((b==="imports"&&f.partner===null)||actions.some(name=>f[name].allowed!==true))return block("unavailable");
    if(b==="imports"&&offset+f.imports.lead>=f.horizon)return block("late");
    if(k!=="hold"&&offset+Number(b!=="hold")+f[k].lead+(k==="explore"?f[k].build:0)>=f.horizon)return block("late");
    const branches=[];
    // The same branch outcomes are evaluated before observing either hidden state.
    for(const broken of (b==="imports"?[false,true]:[false])){
      const prob=k==="explore"?f.explore.chance:0;
      for(const [found,weight] of [[true,prob],[false,1-prob]]){
        if(!weight)continue;
        const t=timeline(f,b,k,offset,broken,found);
        // An upfront action must be affordable in every possible outcome.
        if(t.blocked)return block(t.blocked);
        branches.push({...t,broken,found,weight});
      }
    }
    return {...base,branches};
  }
  function rank(f,p,offset=0){
    const plans=[],excluded=[];
    for(const b of bridges)for(const k of projects){
      const r=evaluate(f,b,k,offset);
      if(r.blocked){excluded.push(r);continue}
      let loss=0,risk=0,missing=0,trade=0,energy=0,invested=0;
      const mean=Array(f.horizon+1).fill(0),parts={};
      for(const t of r.branches){
        const w=t.weight*(b==="imports"?(t.broken?p:1-p):1);
        t.prob=w;
        loss+=w*t.loss;missing+=w*t.missing;risk+=w*Number(t.first!==0);
        trade+=w*t.spent;energy+=w*t.energy;invested+=w*t.invested;
        t.levels.forEach((n,i)=>mean[i]+=w*n);
        for(const [key,n] of Object.entries(t.parts))parts[key]=(parts[key]||0)+w*n;
      }
      plans.push({...r,loss,missing,risk,trade,energy,invested,mean,parts});
    }
    plans.sort((a,b)=>Math.abs(a.loss-b.loss)>eps?a.loss-b.loss:
      a.actions.length-b.actions.length||(a.id<b.id?-1:a.id>b.id?1:0));
    return {plans,excluded,best:plans[0]};
  }
  // A costly, dated signal about delivery. Optimise only after seeing the report,
  // not after seeing whether the agreement actually succeeded.
  function enquiry(f,p,now){
    const e=f.envoy, n=f.network;
    if(f.partner===null || f.imports.allowed!==true)return {blocked:"no_trade"};
    if(!e||e.availableForReview!==true||!(e.current===null || e.current==="spy_network/"+f.partner ||
       (typeof e.current==="string" && /^improve_relations\/[A-Za-z0-9_-]+$/.test(e.current))))return {blocked:"other"};
    ok(integer(e.cooldown)&&integer(e.readyDay)&&finite(e.lossOnWithdrawal)&&typeof e.canWithdraw==="boolean","envoy");
    const mission={id:"spy_network/"+f.partner,allowed:n.allowed,lead:n.lead,window:(f.horizon-1)*30};
    const timing=L1.timetable(mission,f.day,e,e.current);
    if(!timing.feasible)return {blocked:timing.reason};
    const offset=Math.ceil(timing.time/30);
    if(offset>=f.horizon)return {blocked:"too_late"};
    const exit=e.current&&!timing.active?e.lossOnWithdrawal:0;
    const wait=rank(f,p,offset).best.loss;
    let expected=0;
    const branches=[];
    for(const alert of [false,true]){
      const q=alert?n.accuracy:1-n.accuracy;
      const weight=p*q+(1-p)*(1-q);
      if(!weight)continue;
      const post=p*q/weight;
      const best=rank(f,post,offset).best;
      expected+=weight*best.loss;
      branches.push({alert,weight,post,id:best.id,loss:best.loss,risk:best.risk});
    }
    const loss=expected+n.opportunity+exit;
    const first=timing.active?"await_report":e.current?"recall":e.readyDay>f.day?"cooldown":"network";
    return {first,offset,branches,wait,expected,exit,loss,net:now-loss,
      value:Math.max(0,wait-expected),delayCost:wait-now,cost:n.opportunity};
  }
  function step(prev,f){
    const obs=L1.observer(prev,f);
    if(obs.status!=="ready") return obs;
    try{
      validate(f);
      const p=f.partner===null?null:obs.beliefs[f.partner];
      const direct=rank(f,p);
      const report=enquiry(f,p,direct.best.loss);
      // A delay alone must never justify spending an envoy.
      const ask=!report.blocked && report.net>eps && report.value>report.cost+report.exit+eps;
      const best=direct.best;
      const first=ask?report.first:(best.actions[0]||"hold");
      const d=f.domestic,base=direct.plans.find(x=>x.id==="hold");
      return {status:"ok",state:{...obs.state,lastReview:f.day},ignored:obs.ignored,p,
        runway:d.burn>0?d.stock/d.burn:null,direct,report,
        advice:{first,plan:ask?"information":best.id,loss:ask?report.loss:best.loss,
          saved:base.loss-(ask?report.loss:best.loss)}};
    }catch(e){return {status:"invalid",detail:e.message,advice:null,state:prev||null}}
  }
  return Object.freeze({step,rank});
})(typeof module!=="undefined" && module.exports ? require("./policy.cjs") : EnvoyPolicy);
if(typeof module!=="undefined" && module.exports)module.exports=Needs;
