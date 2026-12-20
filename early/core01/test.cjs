"use strict";
const {step,informationValue}=require("./policy.cjs");
const example=require("./example.cjs");
const checks=[];
function check(name,ok){if(!ok)throw Error(name);checks.push(name)}
const near=(a,b)=>Math.abs(a-b)<1e-9;
const calc=(options,prev=null)=>step(prev,example(options));
const start=calc({});
check("idle envoy, information can change a choice",start.advice.goal==="spy_network/B"&&near(start.advice.score,6));
const stay=calc({current:"relations"});
check("loss is prospective",stay.advice.action==="keep"&&near(stay.rows[0].score,3.5));
const recall=calc({current:"relations",futureLoss:0});
check("recall only, never assign simultaneously",recall.advice.action==="recall"&&recall.advice.earliest===1800&&recall.rows[0].time===450);
check("deadline respected",calc({current:"relations",futureLoss:0,window:449}).advice.action==="keep");
check("deadline equality",calc({current:"relations",futureLoss:0,window:450}).advice.action==="recall");
check("authority to withdraw",calc({current:"relations",futureLoss:0,canWithdraw:false}).advice.action==="keep");
check("locked assignment outside model",calc({current:"other"}).advice===null);
check("cannot initiate forbidden mission",calc({allowed:false}).advice.goal==="improve_relations/C");
check("cooldown in progress",calc({day:1470,readyIn:330},recall.state).advice.action==="wait");
check("new evidence changes goal after cooldown",calc({day:1800,signal:"alert"},recall.state).advice.goal==="improve_relations/C");
check("eligibility unknown",step(null,{...example(),controller:null}).status==="excluded");
check("human has no state or advice",["human","shared","unknown"].every(controller=>{
 const r=calc({controller},start.state);return r.status==="excluded"&&r.state===null&&r.advice===null
}));
check("player empire under AI substitution bypassed",calc({playerOwned:true},start.state).state===null);
const gate=example();delete gate.playerOwned;
check("missing ownership bypassed",step(null,gate).status==="excluded");
check("separate observers",step(start.state,{...example(),owner:"D",day:1550}).status==="wrong_owner");
const ignored=example({signal:"alert"});ignored.contacts[0].report.visible=false;
check("not observed",JSON.stringify(step(null,ignored))===JSON.stringify(start));
const alarm=calc({signal:"alert"});
check("alert changes belief",near(alarm.beliefs.B,0.9)&&near(alarm.beliefs.C,0.5));
check("already actionable, no extra value",near(alarm.rows[0].score,0));
check("a reassuring report differs from no report",near(calc({signal:"clear"}).beliefs.B,0.1));
const aged=calc({day:1800},alarm.state);
check("only half the excess remains",near(aged.beliefs.B,0.7));
const dup=calc({day:1800,signal:"alert",age:360},alarm.state);
check("do not count a report again",near(dup.beliefs.B,0.7)&&dup.ignored[0]==="B");
check("older report discarded",near(calc({day:1800,signal:"clear",age:361},alarm.state).beliefs.B,0.7));
check("no reporting does not mean safety",near(calc({day:2520},alarm.state).beliefs.B,0.55));
const waiting=calc({day:1450,signal:"alert"},start.state);
check("accept visible evidence between reviews",waiting.status==="waiting"&&!waiting.advice&&near(waiting.beliefs.B,0.9));
check("review not postponed by fresh data",calc({day:1470},waiting.state).advice.goal==="improve_relations/C");
check("do not rerun a frame",calc({},start.state).status==="old_frame");
check("future information rejected",calc({signal:"alert",age:-1}).status==="invalid");
check("no benefit from uninformative data",calc({quality:0.5}).rows[0].score===0);
check("no timely mission means keep free",calc({window:1}).advice.action==="idle");
check("switching on a tie suppressed",calc({current:"relations",futureLoss:2}).advice.action==="keep");
const sunk=example({current:"relations"});sunk.envoy.spentInThePast=999999;
check("sunk expense has no effect",JSON.stringify(step(null,sunk))===JSON.stringify(stay));
const swap=example();swap.missions.reverse();
check("order of candidates does not affect outcome",JSON.stringify(step(null,swap).advice)===JSON.stringify(start.advice));
const frozen=example();const before=JSON.stringify(frozen),old=JSON.stringify(alarm.state);
step(null,frozen);calc({day:1500,signal:"clear"},alarm.state);
check("inputs unchanged",before===JSON.stringify(frozen)&&old===JSON.stringify(alarm.state));
const missing=example();missing.envoy.availableForReview=false;
check("unavailable envoy",step(null,missing).advice===null);
const one=example();one.missions=one.missions.slice(0,1);one.envoy.current="spy_network/B";one.missions[0].cost=11;one.envoy.lossOnWithdrawal=0;
check("withdraw if an operation has negative net value",step(null,one).advice.goal===null&&step(null,one).advice.action==="recall");
const tie=example();tie.missions[0].delivery=0.5;
check("uncertain delivery reduces value",step(null,tie).advice.goal==="improve_relations/C");
const trajectories=[];
let memory=null;
for (const [day,signal] of [[0,"none"],[30,"alert"],[390,"none"],[1110,"none"]]){
 const v=calc({day,signal},memory);memory=v.state;
 trajectories.push({day,p:v.beliefs.B,information:v.rows[0].score,goal:v.advice.goal});
}
check("one continuing memory, normalized free-envoy snapshots",trajectories.map(x=>x.goal).join(",")==="spy_network/B,improve_relations/C,improve_relations/C,spy_network/B");
let sweep=0;
for(let i=0;i<=100;i++)for(let j=0;j<=50;j++)for(const loss of [0,10,40])for(const precaution of [0,3,10,20,40]){
 const p=i/100,r=(50+j)/100;
 const v=informationValue(p,loss,precaution,r);
 // Independent reference: enumerate both reports and compute their posteriors.
 let expected=Math.min(p*loss,precaution);
 for(const t of [r,1-r]){
  const w=p*t+(1-p)*(1-t);
  if(w>0)expected-=w*Math.min(precaution,loss*p*t/w);
 }
 if(!near(v,expected)||v<0||v>Math.min(p*loss,precaution)+1e-8||
    (j>0&&v+1e-8<informationValue(p,loss,precaution,(49+j)/100)))throw Error("VOI sweep failed");
 sweep++;
}
const scenarios=[
 ["free",{}],["existing relationship",{current:"relations"}],
 ["no future loss",{current:"relations",futureLoss:0}],
 ["short window",{current:"relations",futureLoss:0,window:270}],
 ["visible warning",{signal:"alert"}],["human",{controller:"human",playerOwned:true}]
].map(([label,opts])=>{const r=calc(opts);return {label,status:r.status,advice:r.advice,rows:r.rows}});
console.log(JSON.stringify({passed:checks.length,sweep,checks,trajectories,scenarios},null,2));
