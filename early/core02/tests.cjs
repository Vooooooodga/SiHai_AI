"use strict";
const Needs=require("./needs.cjs"), economy=require("./economy.cjs");
const checks=[], near=(x,y)=>Math.abs(x-y)<1e-7;
function check(name,b){if(!b)throw Error(name);checks.push(name)}
function run(x={},previous=null){return Needs.step(previous,economy(x))}
const pick=(r,id)=>r.direct.plans.find(x=>x.id===id);
const t=run(), adverse=run({evidence:"break"}), good=run({evidence:"clear"});
check("base signal is worth buying",t.advice.first==="network"&&near(t.report.value,34.312272)&&near(t.report.net,22.624772));
check("no fictitious confirmation of future trade",t.report.branches.some(x=>x.id==="imports"&&x.post>0&&x.risk>0));
check("delivery preconditions change route",adverse.advice.plan==="market+mine"&&good.advice.plan==="imports");
check("one action, never two orders",adverse.advice.first==="market"&&adverse.advice.plan==="market+mine");
check("no new order during 30 day interval",run({day:1469},adverse.state).status==="waiting");
check("duplicate frame skipped",run({},adverse.state).status==="old_frame");
check("duplicate report never counted twice",run({day:1470,evidence:"break",age:30},adverse.state).ignored[0]==="B");
check("time decay",near(run({day:1800},adverse.state).p,.12+(adverse.p-.12)/2));
check("unseen signal ignored",JSON.stringify(run({evidence:"hidden"}))===JSON.stringify(t));
check("invisible fields have no impact",JSON.stringify(Needs.step(null,{...economy(),otherRealInventory:900,enemyIntent:true}))===JSON.stringify(t));
check("owner isolation",Needs.step(t.state,{...economy(),owner:"Q",day:1470}).status==="wrong_owner");
for(const [controller,playerOwned] of [["human",true],["ai",true],["ai",null],["unknown",false]]){
 const r=Needs.step(t.state,{...economy(),controller,playerOwned});
 check("no state or action for "+controller+" ownership "+playerOwned,r.status==="excluded"&&!r.state&&!r.advice);
}
check("a recently occupied envoy changes the first step",run({envoy:"posted"}).advice.first==="market"&&run({envoy:"posted"}).report.offset===14);
check("locked role protected",run({envoy:"locked"}).report.blocked==="locked");
check("another assignment protected",run({envoy:"other"}).report.blocked==="other");
check("existing network is not reassigned",run({envoy:"active"}).advice.first==="await_report");
check("uninformative report not purchased",run({trust:.5}).advice.plan!=="information"&&near(run({trust:.5}).report.value,0));
check("no free access to future events",run({evidence:"break",age:-1}).status==="invalid");
check("unknown target",Needs.step(null,{...economy(),contacts:[]}).status==="invalid");
const alone=Needs.step(null,{...economy(),contacts:[],partner:null});
check("no neighbor permits domestic choices only in addition to local market",alone.status==="ok"&&!alone.direct.plans.some(x=>x.id.includes("imports"))&&alone.report.blocked==="no_trade");
check("forbidden trade ruled out",!run({treaty:false}).direct.plans.some(x=>x.id.includes("imports")));
check("mining requires jobs",!run({workers:false}).direct.plans.some(x=>x.id.includes("mine")));
check("no hypothetical workers for science",near(pick(run({minerBase:0}),"study").loss,pick(t,"hold").loss+45));
check("cash threshold 300",!pick(run({stock:299}),"mine")&&!!pick(run({stock:300}),"mine"));
check("spot funds threshold",!pick(run({trade:389}),"market")&&!!pick(run({trade:390}),"market"));
check("upkeep affordable",!pick(run({energy:15}),"mine")&&!!pick(run({energy:16}),"mine"));
check("do not spend hoped-for imports",!pick(run({stock:300}),"imports+mine"));
check("domestic start consumes minerals before workers produce",pick(t,"mine").branches[0].first===3&&near(pick(t,"mine").missing,180));
check("bridge before investment",pick(t,"market+mine").risk===0&&pick(t,"market+mine").mean[1]===630&&pick(t,"market+mine").mean[2]===300);
check("early gaps count even if later recovered",pick(t,"mine").mean.at(-1)>0&&pick(t,"mine").risk===1);
check("no future deficit",run({burn:0}).advice.plan==="hold");
const committed=economy(); committed.domestic.committed={after:3,gain:36};
check("previously ordered investment respected",Needs.step(null,committed).advice.plan==="hold");
check("survey contingent on discovery",pick(t,"explore").branches.length===2&&near(pick(t,"explore").invested,65));
check("research pays when appropriate",run({stock:480}).advice.plan==="study");
check("survey may win",run({stock:450,trade:0,minerBase:200,discovery:.95}).advice.plan==="explore");
check("mining may win",run({stock:540}).advice.plan==="mine");
check("preference can change a decision without new resources",run({evidence:"clear",independence:.2}).advice.plan==="market+mine");
check("bounded horizon",run({horizon:121}).status==="invalid");
const frame=economy();const original=JSON.stringify(frame);Needs.step(null,frame);
check("snapshot immutable",JSON.stringify(frame)===original);
check("rollout results repeatable",JSON.stringify(run())===JSON.stringify(t));
const csv=["stock,burn,trade,signal,envoy,independence,fail_prob,plan,first,loss,immediate,immediate_loss,report_net"];
const frequencies={};let paths=0,branches=0;
for(const stock of [0,90,180,270,300,360,420,480,540,600,810,900])
for(const burn of [0,15,30,45])for(const trade of [0,350,520])
for(const evidence of ["none","clear","break"])for(const envoy of ["free","posted","locked"])
for(const independence of [0,.2]){
 const f=economy({stock,burn,trade,evidence,envoy,independence}),r=Needs.step(null,f);
 if(r.status!=="ok"||r.advice.saved< -1e-6 || !Number.isFinite(r.advice.loss))throw Error("objective");
 if(r.advice.plan==="information" && (r.report.net<0||r.report.value<=0))throw Error("info");
 if(!r.report.blocked){
   if(!near(r.report.value-r.report.delayCost-r.report.cost-r.report.exit,r.report.net))throw Error("VOI decomposition");
   if(!near(r.report.branches.reduce((n,b)=>n+b.weight*b.post,0),r.p))throw Error("prior");
 }
 for(const a of r.direct.plans){
  if(!near(a.branches.reduce((n,b)=>n+b.prob,0),1)||a.loss<r.direct.best.loss-1e-7||!near(Object.values(a.parts).reduce((n,v)=>n+v,0),a.loss))throw Error("prob or cost");
  paths++;
  for(const b of a.branches){
   if(b.levels.some(x=>x<0)||b.spent>trade||b.energy>f.domestic.energy||b.prob<0||b.prob>1)throw Error("budget");
   if(b.broken&&(b.foreign||b.spent))throw Error("phantom exchange");
   // Independent accounting over the entire direct path.
   const k=a.actions.at(-1),dur=f.horizon-Number(a.actions.length===2);
   const gain=k==="study"?f.study.gain*(dur-f.study.lead):k==="mine"?f.mine.gain*(dur-f.mine.lead):k==="explore"&&b.found?f.explore.gain*(dur-f.explore.lead-f.explore.build):0;
   const amount=stock-burn*f.horizon+b.missing+gain+b.foreign-b.invested+(a.actions[0]==="market"?f.market.amount:0);
   if(!near(amount,b.levels.at(-1)))throw Error("mass balance");
   branches++;
  }
 }
 frequencies[r.advice.plan]=(frequencies[r.advice.plan]||0)+1;
 csv.push([stock,burn,trade,evidence,envoy,independence,r.p,r.advice.plan,r.advice.first,r.advice.loss,r.direct.best.id,r.direct.best.loss,r.report.net??""].join(","));
}
if(process.argv.includes("--csv"))console.log(csv.join("\n"));
else console.log(JSON.stringify({passed:checks.length,checks,cases:csv.length-1,paths,branches,frequencies,base:{advice:t.advice,report:t.report}},null,2));
