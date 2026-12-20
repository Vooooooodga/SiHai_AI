'use strict';
// Independent experiment only. Simultaneous moves, partial local observations,
// costly local defense with spillovers and delayed first-hand reports.
// No game API, hidden labels, training on world totals or predetermined diplomacy.
const {culture,generator}=require('./ecology.cjs'),a=require('node:assert/strict');
const clamp=(v,lo=0,hi=1)=>Math.min(hi,Math.max(lo,v));
const types=['democracy','oligarchy','dictatorship','imperial','corporate','hive','machine'];
const neighbors=i=>[(i+6)%7,(i+1)%7];
const choices=['wait','fortify','share'];
const seedState=()=>({bank:70,experience:[0,0,0],memory:{},next:0});
function propose(state,view,draw){
 a(view.day>=state.next&&draw>=0&&draw<1);
 const t=culture(view.gov,view.axes),m=structuredClone(state);
 // Only personal observations and one-hop, identified attack reports from the previous round.
 // Repeated packets do not compound; no use of a neighbour's private stock.
 const valid=new Map;
 for(const q of view.messages){
   if(q.receiver!==view.id||!neighbors(view.id).includes(q.origin)||q.sender!==q.origin||
      !q.direct||q.day!==view.day-90||q.day<0||q.day<m.next-90||q.visible!==true)continue;
   valid.set(q.sender,q);
 }
 for(const partner of neighbors(view.id)){
   const prev=m.memory[partner]??={aid:0,report:0};
   prev.aid*=.84;prev.report*=.73;
   if(view.level>=2&&view.seenAid.includes(partner))prev.aid=clamp(prev.aid+.32);
   if(view.level>=1&&valid.has(partner))prev.report=1;
 }
 const peers=Object.values(m.memory);
 const first=peers.filter(x=>x.report>0);
 const warning=Math.max(0,...peers.map(x=>x.report*(.28+.16*t.open+(view.level>=2?.22*x.aid:0))));
 const corroboration=view.level>=4&&first.length>1?.18*Math.min(...first.map(x=>x.report)):0;
 const danger=clamp((view.local??.16)+warning+corroboration);
 const future=view.level>=5?.32:view.level>=3?.18:0;
 const burden=view.level>=3?45/Math.max(12,state.bank):0;
 const goodwill=peers.reduce((s,x)=>s+x.aid,0)/2;
 const shareCost=18+view.price,privateCost=11;
 // Expected value of self-protection falls when reliable neighbours can carry it.
 const cover=view.level>=4&&view.inTime?goodwill*.48:0;
 const stake=24*(1-cover)*danger*(.82+.4*t.risk);
 const leverage=view.inTime?(.16+.42*t.duty+.22*t.open+future*(goodwill+.25)):0;
 const scores=[0,stake*.92-privateCost*(1+burden*.32),
   stake*.78+24*danger*leverage-shareCost*(1+burden*.25)];
 const costs=[0,privateCost,shareCost];
 const values=scores.map((v,j)=>state.bank>=costs[j]?v+(view.level>=1?m.experience[j]:0):-Infinity);
 const peak=Math.max(...values);
 const weights=values.map(v=>Number.isFinite(v)?Math.exp((v-peak)/(1.9+t.central))+.008:0);
 const total=weights.reduce((s,x)=>s+x,0);
 const probs=weights.map(x=>x/total);
 let k=0,r=draw;
 while(k<2&&r>=probs[k])r-=probs[k++];
 a(costs[k]<=state.bank&&probs[k]>0);
 m.next=view.day+90;
 return {id:view.id,actor:m,act:choices[k],k,cost:costs[k],danger,probs,cover};
}
function simulate(seed,level,price=1,rounds=24,rotation=0,inTime=true){
 const rand=generator(seed),world=generator(seed+9731);
 let agents=types.map(seedState),reports=types.map(()=>[]),assistance=types.map(()=>[]);
 const totals={wait:0,share:0,fortify:0,reached:0,benefitedWhileWaiting:0,loss:0,spending:0,alarms:0};
 const history=[];
 let sector=Math.floor(world()*7);
 for(let r=0;r<rounds;r++){
   if(world()<.35)sector=(sector+1)%7;
   // The same environment and random draws are used in both distance treatments.
   const attacks=types.map((_,id)=>world()<(id===sector?.86:neighbors(sector).includes(id)?.54:.1));
   const clues=attacks.map(hit=>world()<.19?null:world()<(hit?.83:.16)?.86:.06);
   const proposals=agents.map((m,id)=>propose(m,{day:r*90,id,gov:types[(id+rotation)%7],axes:{},
     level,price,inTime,local:clues[id],messages:reports[id],seenAid:assistance[id]},rand()));
   reports=types.map(()=>[]);assistance=types.map(()=>[]);
   const results=[];
   agents=proposals.map(z=>{
     const {id,act,actor:m,k,cost}=z;
     const localAid=inTime?neighbors(id).filter(j=>proposals[j].act==='share'):[];
     if(localAid.length)assistance[id]=localAid;
     const hit=attacks[id],shield=act==='fortify'?.92:act==='share'?.78:0;
     const harm=hit?24*(1-Math.min(.96,shield+localAid.length*.55)):0;
     // The actor observes its own realised loss and bill, never counterfactual returns.
     m.experience=m.experience.map(x=>x*.90);
     if(level>=1)m.experience[k]=clamp(m.experience[k]+.14*(9-cost-harm),-7,7);
     m.bank=clamp(m.bank+13-cost-harm,0,120);
     if(hit&&level>=2){
       const dest=neighbors(id)[r%2];
       reports[dest].push({sender:id,receiver:dest,origin:id,direct:true,day:r*90,visible:true});
       totals.alarms++;
     }
     totals[act]++;totals.spending+=cost;totals.loss+=harm;
     if(localAid.length&&hit){totals.reached++;if(act==='wait')totals.benefitedWhileWaiting++}
     results.push({id,act,cost,danger:+z.danger.toFixed(3),local:clues[id],bank:+m.bank.toFixed(2),harm:+harm.toFixed(2),helpFrom:localAid});
     return m;
   });
   history.push(results);
 }
 return {totals,history};
}
module.exports={simulate,propose,types,seedState};
