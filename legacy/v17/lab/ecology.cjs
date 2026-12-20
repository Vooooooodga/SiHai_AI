'use strict';
// Independent, offline. All observations must be supplied by the observer, not a world model.
// Ratios in this file are PEER / SELF, as opposed to ROOT's ordinal comparison in Stellaris.
const {estimate}=require('./strength.cjs');
const {informationValue}=require('./policy.cjs');
const {phase}=require('./phase.cjs');
const bound=(v,l=0,h=1)=>Math.min(h,Math.max(l,v));
const day=n=>Number.isSafeInteger(n)&&n>=0;
const normalized=x=>Number.isFinite(x)&&x>=0&&x<=1;
const validId=x=>typeof x==='string'&&/^[A-Za-z][A-Za-z0-9]{0,22}$/.test(x);
const sum=a=>a.reduce((x,y)=>x+y,0);
const requireValid=(yes,msg)=>{if(!yes)throw Error(msg)};
const zeros=()=>({trust:0,last:-1,posterior:[.35,.4,.25],scores:{},prevFleet:null,until:0,noQuestions:0,
   noSpy:0,chargedUntil:0,recall:0,plan:null,history:[]});
function generator(seed){
 requireValid(Number.isSafeInteger(seed),'seed');
 let s=seed>>>0;
 return ()=>((s=(Math.imul(1664525,s)+1013904223)>>>0)/4294967296);
}
const actions=['hold','survey','study','repair','bargain','pledge','contribute','fortify','verify','spy','feint','renege'];
const likelihood={kept:[.82,.34,.09],broke:[.07,.29,.72],attributed:[.04,.21,.65],aid:[.78,.4,.13],
  refused:[.4,.4,.4],failed:[.4,.4,.4],detected:[.4,.4,.4],silent:[.35,.35,.35],ambiguous:[.33,.45,.35]};
const archetypes={
 // centralisation, veto, risk tolerance, openness, autonomy, commitment, expansion.
 democracy:[.25,.84,.38,.62,.45,.75,.45], oligarchy:[.56,.48,.52,.52,.52,.6,.52],
 dictatorship:[.86,.2,.62,.46,.6,.42,.59], imperial:[.83,.3,.55,.42,.65,.58,.65],
 corporate:[.55,.53,.55,.7,.34,.79,.62], hive:[.92,.1,.53,.36,.82,.58,.72], machine:[.71,.22,.38,.45,.72,.7,.48]};
function culture(type,axes={}){
 requireValid(Object.hasOwn(archetypes,type),'institution');
 const trait=['central','veto','risk','open','autonomy','duty','expand'];
 const out=Object.fromEntries(trait.map((name,i)=>[name,archetypes[type][i]]));
 for(const [k,v] of Object.entries(axes)){
   requireValid(trait.includes(k)&&normalized(v),'axis');
   out[k]=v;
 }
 return out;
}
// Per observer, peer and issue. Keep the accepted IDs until expiry. On overflow
// pause learning from this batch rather than evicting still-live receipts.
// Conflicting copies of a single ID are quarantined, regardless of input order.
function packets(m,v){
 const available=32-m.history.length;
 if(available<=0)return [];
 const group=new Map();
 const keys=['day','event','quality','confirmed','action','token','localReturn'];
 for(const x of v.observations){
   if(x?.visible!==true||x.owner!==v.self||x.peer!==v.peer||x.issue!==v.issue||
      !day(x.day)||x.day>v.day||x.day<=m.last||v.day-x.day>=360||!validId(x.id)||
      typeof x.event!=='string'||!Object.hasOwn(likelihood,x.event)||m.history.some(r=>r.id===x.id))continue;
   // Missing confidence has a neutral prior. Explicitly zero or malformed
   // confidence contributes no evidence, including to attribution timers.
   if(x.quality!==undefined&&(!normalized(x.quality)||x.quality===0))continue;
   const old=group.get(x.id);
   if(old){
     old.day=Math.max(old.day,x.day);
     if(keys.some(k=>!Object.is(old.first[k],x[k])))old.disputed=true;
   }else if(group.size===available)return [];
   else group.set(x.id,{id:x.id,day:x.day,first:x,disputed:false});
 }
 return [...group.values()].sort((a,b)=>a.day-b.day||(a.id<b.id?-1:a.id>b.id?1:0));
}
// Learn only from a visible, identified receipt.
function observe(m,v,level){
 const delta=m.last<0?0:v.day-m.last;
 const fade=2**(-delta/(level>=1?540:90));
 m.trust*=fade;
 for(const a of actions)m.scores[a]=(m.scores[a]||0)*fade;
 m.history=m.history.filter(e=>v.day-e.day<720);
 const prior=[.35,.4,.25];
 let p=m.posterior.map((x,i)=>x*fade+prior[i]*(1-fade));
 for(const packet of packets(m,v)){
   m.history.push({day:packet.day,id:packet.id});
   if(packet.disputed)continue;
   const r=packet.first;
   let ev=r.event;
   if(['kept','broke','aid'].includes(ev)&&r.confirmed!==true)continue;
   if(ev==='attributed'&&r.confirmed!==true)ev='detected';
   const strength=level>=2?(normalized(r.quality)?r.quality:.5):.6;
   if(level>=1){
     const transitioned=[.86*p[0]+.12*p[1]+.03*p[2],.11*p[0]+.76*p[1]+.15*p[2],.03*p[0]+.12*p[1]+.82*p[2]];
     const l=likelihood[ev];
     const weighted=transitioned.map((x,i)=>x*(l[i]*strength+(1-strength)/3));
     if(!['refused','failed','silent','detected'].includes(ev))p=weighted.map(x=>x/sum(weighted));
     const val=({kept:.25,aid:.19,broke:-.32,attributed:-.45})[ev]||0;
     m.trust=bound(m.trust+val*strength,-1,1);
     // Contextual multiplicative weights: only a completed own commitment earns credit.
     if(m.plan&&r.action===m.plan.action&&r.token===m.plan.token&&r.day>=m.plan.day&&r.confirmed===true&&
       Number.isFinite(r.localReturn)&&v.day<=m.plan.expires){
       m.scores[r.action]=bound(m.scores[r.action]+.18*bound(r.localReturn,-1,1),-.75,.75);
       m.plan=null;
     }
   }
   if(ev==='attributed')m.chargedUntil=Math.max(m.chargedUntil,r.day+720);
   if(ev==='detected')m.recall=Math.max(m.recall,r.day+180);
   if(ev==='refused')m.noQuestions=Math.max(m.noQuestions,r.day+720);
   if(ev==='failed')m.noSpy=Math.max(m.noSpy,r.day+360);
 }
 m.posterior=p;
 m.last=v.day;
}
function plan(previous,v,draw){
 const excluded=v?.controller!=='ai'||v.playerOwned!==false||v.enrolled!==true||v.single!==true||v.type!=='default';
 if(excluded)return {status:'excluded',state:null,action:null};
 const scope=[v.self,v.peer,v.issue].join('/');
 if(!validId(v.self)||!validId(v.peer)||v.self===v.peer||!validId(v.issue)||!day(v.day)||
    !Number.isInteger(v.level)||v.level<0||v.level>6||!normalized(draw)||draw===1||
    !Array.isArray(v.observations)||!['mutual','distribution','dilemma','commons','zero'].includes(v.game)||
    [v.reach,v.fronts,v.reliance,v.uncertainty,v.shortage,v.escalation,v.commonDanger,v.terrain,v.stakes,v.detect,v.attribute].some(x=>!normalized(x))||
    ![v.wealth,v.energy,v.influence,v.envoys,v.locked,v.burn,v.reserve].every(x=>Number.isFinite(x)&&x>=0))
   return {status:'invalid',state:previous,action:null};
 if(previous&&(previous.scope!==scope||previous.last>=v.day))return {status:'wrong_scope_or_time',state:previous,action:null};
 const m=previous?structuredClone(previous):{...zeros(),scope};
 const level=v.level,traits=culture(v.government,v.axes);
 const stage=phase(v.year,v.mid,v.end);
 observe(m,v,level);
 const fleet=estimate(v.fleet,v.day),economy=estimate(v.economy,v.day),tech=estimate(v.tech,v.day);
 let trend=0;
 if(fleet.confidence>0&&(!m.prevFleet||v.fleet.day>m.prevFleet.day)){
   if(level>=5&&m.prevFleet&&v.fleet.day-m.prevFleet.day<=720)
     trend=bound(Math.log(fleet.ratio/m.prevFleet.ratio),-.5,.5)*Math.min(fleet.confidence,m.prevFleet.confidence);
   m.prevFleet={...fleet,day:v.fleet.day};
 }
 // No credit for an inapplicable, late or speculative ally.
 const alliance=level>=4&&v.ally?.visible===true&&v.ally.applies===true&&v.ally.inTime===true&&
   normalized(v.ally.reliability)&&normalized(v.ally.share)?v.ally.reliability*v.ally.share:0;
 const local=fleet.ratio*v.reach*(1-v.fronts)*(1-alliance);
 const threat=bound(.12+.56*m.posterior[2]+.32*v.escalation-.12*m.trust);
 const forecast=Math.max(0,local+trend*v.reach);
 const commerce=economy.ratio*v.reliance;
 const burden=(v.burn+v.locked)/Math.max(1,v.wealth);
 const fragility=bound(1-v.reserve/Math.max(1,v.burn*6));
 const future=level>=6 ? .75 : level>=3 ? .46 : .18;
 const trust=bound(.26+.3*traits.open+.3*m.trust+.18*(m.posterior[0]-m.posterior[2]));
 const disclosureCost=v.detect*(.15+v.attribute*(traits.duty+.28*commerce+.45*forecast));
 const pressure=threat*forecast;
 const gap=1-fleet.confidence;
 const infoLoss=1.6*v.stakes*(.6+forecast+.4*gap);
 const precaution=.43+burden;
 const value=informationValue(threat,infoLoss,precaution,.86);
 const envoys=v.envoys>0&&v.locked===0;
 const diplomacy=v.communications===true&&v.peerEligible===true&&v.allowed===true&&v.war===false&&m.chargedUntil<=v.day;
 const demand=bound(v.shortage+.35*fragility+.1*burden);
 const payoffs={
   mutual:[1,.1,.15], distribution:[.48,.7,.2],dilemma:[.47,.22,.85],
   commons:[.65,.14,.42],zero:[.02,.9,1]};
 const [joint,contest,security]=payoffs[v.game];
 const stakes=v.stakes;
 const opCost=level>=3?burden*.6+v.commonDanger*.16:0;
 const covertNet=value*v.uncertainty-.13-disclosureCost-opCost;
 const candidates=[];
 const add=(action,ok,benefit,cost=0)=>{
   if(!ok)return;
   const exit=(m.plan&&m.plan.expires>v.day&&m.plan.action!==action) ? .15*(1+traits.duty) : 0;
   const score=benefit-cost-exit+(level>=1?m.scores[action]:0);
   candidates.push({action,score});
 };
 const open=stage==='sh_early',late=stage==='sh_late',means=v.wealth-v.locked;
 const recover=v.commonDanger+pressure;
 add('hold',true,.08);
 if(v.day>=m.until){
   add('repair',means>=12,demand*(1+traits.autonomy)+.28*recover,burden*.2);
   add('survey',v.scout&&means>=28&&v.terrain>0,v.terrain*(traits.expand+.52)*(open?1.36:.8),.16+opCost+.55*recover);
   add('study',v.lab&&means>=35,.4+.19*tech.ratio+future*.29+(late ? .14 : 0),.27+opCost+.38*demand);
   add('fortify',means>=24,pressure*(security+.55)+v.commonDanger*(late?1.45:1)+.28*gap,.22+burden*.33);
   add('bargain',diplomacy&&v.trade&&means>=10,(joint*trust+contest*.3)*(.8+commerce)+demand,.23+opCost);
   add('pledge',diplomacy&&v.pactAllowed&&!v.pact,joint*trust*(1+future)+.46*recover,.16+traits.autonomy*.36+opCost);
   add('contribute',diplomacy&&means>=45&&v.game==='commons',v.commonDanger*(.5+trust+traits.duty)+future*trust,.4+opCost);
   add('verify',diplomacy&&m.noQuestions<=v.day&&v.publicSource&&v.uncertainty>0&&value>0,value*trust*v.uncertainty,.045+opCost*.3);
   // Spy only after the cheap option failed or was unavailable. One global attention slot per round.
   const legal=envoys&&v.spyAllowed===true&&!v.pact&&diplomacy&&m.noSpy<=v.day&&m.recall<=v.day&&v.energy>=48&&v.influence>=20;
   add('spy',legal&&(!v.publicSource||m.noQuestions>v.day)&&covertNet>0,covertNet);
   add('feint',diplomacy&&v.signalAllowed&&contest>0,contest*stakes*(.7+traits.risk),.34*traits.duty+.23*traits.veto+future*trust);
   add('renege',diplomacy&&v.pact&&v.exitLegal,contest*(stakes+demand)*traits.risk,.25+traits.duty*.53+future*(trust+.35)+.3*pressure);
 }
 const top=Math.max(...candidates.map(z=>z.score));
 const temp=.14+.05*traits.central;
 const w=candidates.map(z=>Math.exp((z.score-top)/temp));
 // Two percent exploration. Never changes legality, resource balances or tempo.
 const rows=candidates.map((z,i)=>({...z,p:.98*w[i]/sum(w)+.02/w.length}));
 let choice=rows.at(-1),t=draw;
 for(const z of rows){t-=z.p;if(t<0){choice=z;break}}
 return {status:'ok',action:choice.action,rows,state:m,stage,trust,threat,local,forecast,burden,alliance,trend,
   confidence:fleet.confidence,commerce,disclosureCost,covertNet,value};
}
// Simulated executor acknowledgement, distinct from advice.
function accept(plan,token){
 requireValid(plan.status==='ok'&&validId(token),'receipt');
 const m=structuredClone(plan.state);
 if(plan.action==='hold')return m;
 m.until=m.last+90;
 if(plan.action==='verify')m.noQuestions=m.last+360;
 if(plan.action==='spy')m.noSpy=m.last+720;
 m.plan={action:plan.action,token,day:m.last,expires:m.last+360};
 return m;
}
module.exports={plan,accept,generator,culture,actions};
