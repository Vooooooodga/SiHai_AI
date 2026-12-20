"use strict";
// Observer-only model. It returns advice and an immutable-by-convention successor state.
// It has no game, disk, clock, random-number or network dependencies.
const EnvoyPolicy = (() => {
  const EPS = 1e-9;
  const id = x => typeof x === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(x);
  const day = x => Number.isSafeInteger(x) && x >= 0;
  const nonnegative = x => Number.isFinite(x) && x >= 0;
  const probability = x => nonnegative(x) && x <= 1;
  const quality = x => probability(x) && x >= 0.5;
  const kinds = new Set(["spy_network", "improve_relations"]);
  const key = m => m.kind + "/" + m.target;
  function requireThat(condition, field) {
    if (!condition) throw new Error("invalid " + field);
  }
  // Symmetric two-state model, with the observer's prior as stationary probability.
  function predict(cell, now, prior, halfLife) {
    if (!cell) return prior;
    return prior + (cell.p - prior) * Math.pow(0.5,(now - cell.day)/halfLife);
  }
  function observe(p, report) {
    const r = report.accuracy;
    const positive = report.alert ? r : 1-r;
    const w = p*positive + (1-p)*(1-positive);
    requireThat(w > 0, "impossible evidence");
    return p*positive/w;
  }
  // Reduction in expected loss for a hypothetical binary precaution.
  // A positive or negative report is observable only if it actually arrives.
  function informationValue(p, loss, precaution, r) {
    requireThat(probability(p) && nonnegative(loss) && nonnegative(precaution) && quality(r), "belief parameters");
    const pos = p*r+(1-p)*(1-r);
    const before = Math.min(p*loss, precaution);
    const after = Math.min(p*r*loss,pos*precaution)
                + Math.min(p*(1-r)*loss,(1-pos)*precaution);
    return Math.max(0,before-after);
  }
  // Shared feasibility calculation for both kinds of decision.
  function timetable(m,dayNow,envoy,incumbent) {
    const active = m.id === incumbent;
    if (!active && m.allowed !== true) return {id:m.id, feasible:false, reason:"not_allowed"};
    if (!active && incumbent && !envoy.canWithdraw)
      return {id:m.id, feasible:false, reason:"locked"};
    const delay = active ? 0 : incumbent ? envoy.cooldown : Math.max(0,envoy.readyDay-dayNow);
    const time = delay + m.lead;
    if (!active && time > m.window)
      return {id:m.id, feasible:false, reason:"too_late", time};
    return {active,feasible:true,time};
  }
  function assess(m,p,dayNow,envoy,incumbent) {
    const timing=timetable(m,dayNow,envoy,incumbent);
    if(!timing.feasible) return timing;
    const {active,time}=timing;
    const value = m.kind==="spy_network"
      ? informationValue(p,m.loss,m.precaution,m.accuracy)
      : (1-p)*m.calmValue + p*m.alertValue;
    const delivered = time <= m.window ? m.delivery : 0;
    const exitCost = !active && incumbent ? envoy.lossOnWithdrawal : 0;
    return {id:m.id, active, feasible:true, p, time, value, delivered,
      score:delivered*value-m.cost-exitCost, cost:m.cost, exitCost};
  }
  // Input is a projection of ONE observer's legitimately visible data.
  // One fused, time-ordered, independent evidence packet per target per observation day.
  function evaluate(previous, f, observeOnly) {
    const skip = (status,state=null,detail="") => ({status,state,detail,advice:null,rows:[]});
    if (!f || f.controller!=="ai" || f.playerOwned!==false) return skip("excluded");
    if (!id(f.owner) || (previous && previous.owner!==f.owner)) return skip("wrong_owner");
    try {
      requireThat(day(f.day) && day(f.reviewEvery) && f.reviewEvery>0 &&
                  nonnegative(f.halfLife) && f.halfLife>0, "clock");
      const prev = previous || {owner:f.owner, day:-1, lastReview:null, cells:[]};
      requireThat(Number.isSafeInteger(prev.day) && prev.day>=-1 &&
        (prev.lastReview===null || (day(prev.lastReview) && prev.lastReview<=prev.day)), "state");
      if (prev.day>=f.day) return skip("old_frame", previous);
      const cells=new Map();
      for (const c of prev.cells) {
        requireThat(id(c.target) && c.target!==f.owner && day(c.day) && c.day<=prev.day &&
                    probability(c.p) && !cells.has(c.target),"stored evidence");
        cells.set(c.target,c);
      }
      const beliefs=new Map(), ignored=[];
      for (const c of f.contacts) {
        requireThat(id(c.id) && c.id!==f.owner && !beliefs.has(c.id) &&
                    probability(c.prior) && c.prior>0 && c.prior<1,"contact");
        let old=cells.get(c.id);
        const report=c.report;
        if(report && report.visible===true){
          requireThat(day(report.day) && report.day<=f.day &&
                     typeof report.alert==="boolean" && quality(report.accuracy),"report");
          if(!old || report.day>old.day){
            const p=observe(predict(old,report.day,c.prior,f.halfLife),report);
            old={target:c.id,day:report.day,p};
            cells.set(c.id,old);
          } else ignored.push(c.id);
        }
        beliefs.set(c.id,predict(old,f.day,c.prior,f.halfLife));
      }
      const state={owner:f.owner,day:f.day,lastReview:prev.lastReview,cells:[...cells.values()]};
      const view={beliefs:Object.fromEntries(beliefs),ignored};
      if(prev.lastReview!==null && f.day-prev.lastReview<f.reviewEvery)
        return {...skip("waiting",state),...view};
      if(observeOnly) return {status:"ready",state,...view};
      const e=f.envoy;
      if(!e || e.availableForReview!==true)
        return {...skip("unavailable",state),...view};
      requireThat((e.current===null || typeof e.current==="string") &&
                  typeof e.canWithdraw==="boolean" && day(e.readyDay) && day(e.cooldown) &&
                  nonnegative(e.lossOnWithdrawal),"envoy");
      const seen=new Set(), rows=[];
      for(const m of f.missions){
        requireThat(kinds.has(m.kind) && beliefs.has(m.target) && !seen.has(key(m)), "mission");
        seen.add(key(m));
        requireThat(day(m.lead) && day(m.window) && probability(m.delivery) && nonnegative(m.cost),"estimate");
        if(m.kind==="spy_network"){
          requireThat(nonnegative(m.loss) && nonnegative(m.precaution) && quality(m.accuracy),"network");
        } else {
          requireThat(Number.isFinite(m.calmValue) && Number.isFinite(m.alertValue),"diplomacy");
        }
        rows.push(assess({...m,id:key(m)},beliefs.get(m.target),f.day,e,e.current));
      }
      // Do not withdraw from an assignment not represented by this model.
      if(e.current!==null && !seen.has(e.current)) return {...skip("unsupported_assignment",state),...view};
      const fixed = e.current!==null && !e.canWithdraw;
      const idle={id:null,score:e.current===null?0:-e.lossOnWithdrawal,feasible:!fixed};
      const eligible=rows.filter(r=>r.feasible);
      let winner=e.current===null?idle:eligible.find(r=>r.active);
      // Ties preserve the status quo, then prefer no new order, then stable ids.
      eligible.sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
      for(const option of [idle,...eligible]){
        if(option.feasible && option.score>winner.score+EPS) winner=option;
      }
      const action=winner.id===e.current?(e.current?"keep":"idle"):
        e.current?"recall":e.readyDay>f.day?"wait":"assign";
      // A recall never assigns a second mission. The next review needs a fresh snapshot.
      const advice={action,goal:winner.id,score:winner.score,
        earliest:action==="recall"?f.day+e.cooldown:action==="wait"?e.readyDay:f.day};
      state.lastReview=f.day;
      return {status:"ok",state,...view,rows,idle,advice};
    } catch(err) {
      return skip("invalid",previous,err.message);
    }
  }
  const step=(prev,f)=>evaluate(prev,f,false);
  const observer=(prev,f)=>evaluate(prev,f,true);
  return Object.freeze({step,informationValue,observer,timetable});
})();
if(typeof module!=="undefined" && module.exports) module.exports=EnvoyPolicy;
