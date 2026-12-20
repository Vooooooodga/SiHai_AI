"use strict";
const info=require("./information.cjs"),eco=require("./economy.cjs"),settings=require("./settings.cjs");
const run=(options={},scenario={})=>info.compare(null,eco(scenario),settings(options));
const checks=[];
function expect(name,test){if(!test)throw Error(name);checks.push(name)}
const same=(x,y)=>Math.abs(x-y)<1e-7;
const r=run(),ask=r.rows[1],spy=r.rows[2];
expect("independent confirmation",r.choice.id==="ask");
expect("separate detection and attribution",same(spy.blamed,.1875));
expect("expected deterioration and lost option",same(spy.consequence,spy.lostOption+spy.fallout)&&spy.lostOption>0);
expect("attribution cannot exceed exposure",spy.blamed<=.25);
expect("no attribution, no lost supplier",run({attribute:0}).rows[2].lostOption===0);
expect("low diplomatic risk",run({detect:.05}).choice.id==="covert");
expect("value constraint varies with no change to facts",run({detect:.05,norm:15}).choice.id==="ask"&&run({norm:17}).p===r.p);
expect("culture affects imports without changing the source",run({}, {independence:.2}).choice.id==="act");
expect("echo is not a second observation",run({independent:false}).choice.id==="act"&&run({independent:false}).rows[1].reason==="echo");
expect("unreliable guarantee",run({disguise:1}).choice.id==="act");
expect("silence unrelated to risk in this scenario",ask.cases.find(s=>s.event==="silence").post===r.p);
expect("public inquiry can change plans",ask.cases[0].plan!==ask.cases[1].plan);
expect("ban outranks payoff",run({authorised:false,detect:0}).rows[2].reason==="policy");
expect("a locked envoy stays",run({detect:0},{envoy:"locked"}).rows[2].reason==="locked");
expect("no permitted trade",run({}, {treaty:false}).skipped);
expect("do not act for player",info.compare(null,{...eco(),playerOwned:true},settings()).status==="excluded");
expect("no unknown target authorisation",run({inquiry:{}}).rows[1].reason==="not_eligible");
expect("no rapid repeats",info.compare(r.state,eco({day:1469}),settings()).status==="waiting");
expect("budget clock",run({nextActionDay:1442}).status==="busy");
const h=settings().inquiry, g=(log,k="inquiry",change=false)=>info.gate(1440,{...h,...log},k,change);
expect("native timer wins",g({nativeUntil:1500},"inquiry",true).remaining===60);
expect("pending never duplicated",g({pending:true},"inquiry",true).reason==="pending");
expect("ordinary contact 89/90 days",g({lastTarget:1351}).remaining===1&&!g({lastTarget:1350}));
expect("rephrase insufficient",g({lastTarget:1200,lastSame:1200}).remaining===120);
expect("change can shorten soft interval only",!g({lastTarget:1200,lastSame:1200},"inquiry",true)&&g({lastTarget:1410,lastSame:1410},"inquiry",true).remaining===60);
expect("rejection backoff",g({rejectedAt:1440,rejections:1}).remaining===360&&g({rejectedAt:1440,rejections:2}).remaining===720&&g({rejectedAt:1440,rejections:5}).remaining===1440);
expect("covert operations rest separately",g({lastSame:1100},"covert",true).remaining===380);
expect("independent retargeting",run({inquiry:{...h,pending:true}}).rows[1].reason==="pending");
expect("no risky research for unavailable deal",run({offer:{...h,pending:true}}).skipped);
expect("unknown contact history fails closed",run({inquiry:{eligible:true,pending:false}}).status==="invalid");
expect("no invented hostile intent",run({}, {evidence:"hidden"}).p===r.p);
let count=0;
for(const stock of [90,300,360,540])for(const detect of [0,.05,.25,.8,1])
for(const attribute of [0,.5,1])for(const disguise of [0,.5,1])
for(const norm of [0,15])for(const reply of [0,.9,1])for(const delivery of [0,.95,1]){
 const a=run({detect,attribute,disguise,norm,reply,delivery},{stock});
 if(a.status!=="ok"||a.choice.net < -1e-8)throw Error("invalid recommendation");
 for (const channel of a.rows.slice(1)){
  const bn=channel.cases;
  if(!same(bn.reduce((s,c)=>s+c.w,0),1)||!same(bn.reduce((s,c)=>s+c.w*c.post,0),a.p))throw Error("belief accounting");
  if(!same(channel.gross-channel.timeCost-channel.mission-channel.consequence,channel.net))throw Error("risk accounting");
  if(channel.gross< -1e-8 ||channel.consequence< -1e-8)throw Error("option value");
 }
 count++;
}
console.log(JSON.stringify({passed:checks.length,count,checks,base:r,lowRisk:run({detect:.05}).choice,
 noIndependentSource:run({independent:false}).choice},null,2));
