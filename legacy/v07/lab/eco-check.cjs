'use strict';
const assert=require('node:assert/strict');
const {plan,accept,generator,actions}=require('./ecology.cjs');
const report=(ratio=1,day=0,visible=true)=>({ratio,day,visible,confidence:1});
function fixture(edit={}){
 return {controller:'ai',playerOwned:false,enrolled:true,single:true,type:'default',self:'A',peer:'B',issue:'border',day:0,
 year:2200,mid:2300,end:2400,level:6,government:'democracy',axes:{},reach:.9,fronts:.1,reliance:.62,
 uncertainty:.92,shortage:.2,escalation:.55,commonDanger:.14,terrain:.58,stakes:.83,detect:.15,attribute:.75,
 wealth:100,energy:65,influence:25,envoys:1,locked:0,burn:5,reserve:55,observations:[],
 communications:true,peerEligible:true,allowed:true,war:false,scout:true,lab:true,trade:true,pactAllowed:true,pact:false,
 publicSource:true,spyAllowed:true,signalAllowed:true,exitLegal:true,game:'mutual',fleet:report(),economy:report(),tech:report(),...edit};
}
const P=(edit={},draw=.45,m=null)=>plan(m,fixture(edit),draw);
const score=(p,a)=>p.rows.find(r=>r.action===a)?.score;
const checkNames=[];
const check=(name,b)=>{assert.ok(b,name);checkNames.push(name)};
const observable=(event,id='r1',day=0)=>({id,event,day,visible:true,owner:'A',peer:'B',issue:'border',quality:1,confirmed:true});
for(const ex of [{single:false},{playerOwned:true},{type:'gray_goo'},{type:'awakened_marauders'},{type:'enclave'},{type:'fallen_empire'},{controller:'human'}])assert.equal(P(ex).status,'excluded');
check('human, non-default, multiplayer excluded',true);
const small=P({wealth:18}),large=P({wealth:180});
check('absolute affordability',!score(small,'survey')&&score(large,'survey')!==undefined);
const strong=P({fleet:report(4)}),weak=P({fleet:report(.25)});
check('capability not intent',strong.trust===weak.trust&&strong.threat===weak.threat&&strong.disclosureCost>weak.disclosureCost);
check('front commitment limits projection',P({fleet:report(4),fronts:.9}).local<strong.local);
check('route blocked limits projection',P({fleet:report(4),reach:0}).local===0);
const ally={visible:true,applies:true,inTime:true,reliability:.85,share:.6};
check('credible local ally',P({ally}).local<P().local);
for(const key of ['visible','applies','inTime'])assert.equal(P({ally:{...ally,[key]:false}}).alliance,0);
check('unreachable, hidden or inapplicable ally carries no credit',true);
check('economic reliance',P({economy:report(3)}).commerce>P().commerce);
check('tech is separate',score(P({tech:report(3)}),'study')>score(P(),'study'));
const prev=P({fleet:report(.5)}).state;
check('dated trend',P({day:180,fleet:report(2,180)},.4,prev).trend>0);
check('no trend from one report',P({fleet:report(2)}).trend===0);
check('expired treated as unknown',P({day:720,fleet:report(4)}).confidence===0);
const known=(event,id,day)=>P({observations:[observable(event,id,day)],day:day??0});
check('strong fulfiller more trusted than weak defector',P({fleet:report(4),observations:[observable('kept')]}).trust>P({fleet:report(.25),observations:[observable('broke')]}).trust);
for(const ev of ['refused','silent','detected','failed'])assert.equal(known(ev).trust,P().trust);
check('silence, failure, detection and rejection never imply blame',true);
const blamed=known('attributed'),unproven=P({observations:[{...observable('attributed'),confirmed:false}]});
check('attribution needs confirmation',blamed.trust<unproven.trust&&unproven.trust===P().trust);
check('fallout and recovery',score(blamed,'pledge')===undefined&&score(P({day:721},.3,blamed.state),'pledge')!==undefined);
check('forgiveness by decay',P({day:721},.3,blamed.state).trust>blamed.trust);
assert.deepEqual(P({observations:[observable('aid'),observable('aid')]}),known('aid'));
check('same receipt not double counted',true);
check('scope and monotonic time',P({day:90,peer:'C'},.4,prev).status==='wrong_scope_or_time'&&P({},.4,prev).status==='wrong_scope_or_time');
const adopted=P({},.87), state=accept(adopted,'t1');
assert.notEqual(adopted.action,'hold');
const win={...observable('kept','r2',30),action:adopted.action,token:'t1',localReturn:5};
const update=P({day:30,observations:[win]},.5,state);
check('country action limit',update.rows.length===1&&update.action==='hold');
check('small visible update',update.state.scores[adopted.action]===.18);
for (const key of ['token','peer','owner','issue','action'])assert.equal(P({day:30,observations:[{...win,[key]:'Invalid'}]},.1,state).state.scores[adopted.action],0);
check('no credit for a foreign or invented receipt',true);
check('risk cannot outweigh all safeguards',score(P({publicSource:false,detect:1,attribute:1}),'spy')===undefined);
const possible={publicSource:false,detect:0,reach:.1,fronts:.2,stakes:.95,uncertainty:1,escalation:.45,commonDanger:0,burn:0};
const covert=P(possible);
check('nonempty covert alternative',score(covert,'spy')>0);
for(const change of [{spyAllowed:false},{envoys:0},{locked:1},{influence:19},{energy:47},{pact:true},{publicSource:true},{uncertainty:0}]){
 assert.equal(score(P({...possible,...change}),'spy'),undefined);
}
check('covert opportunity and hard limits',true);
const cases=['mutual','distribution','dilemma','commons','zero'];
const outcomes={};let comparisons=0;
for(const game of cases){
 let row=outcomes[game]={};
 const draw=generator(51017);
 for(let i=0;i<700;i++){
   const u=draw(),base={game,level:i%7,year:2200+[0,100,200][i%3],pact:i%5===1,commonDanger:game==='commons' ? .76 : .17,
     axes:i%2?{duty:.1,risk:.9,open:.35}:{duty:.88,risk:.24,open:.78},government:i%2?'dictatorship':'democracy'};
   const option=(hidden)=>P({...base,fleet:report(hidden,0,false),hostileStock:hidden*100,hiddenEmpire:hidden,observations:[{...observable('broke'),visible:false,quality:hidden/10}]},u);
   const a=option(.25),b=option(4);
   assert.deepEqual(a,b); comparisons++;
   row[a.action]=(row[a.action]||0)+1;
   if(base.pact)assert(!a.rows.some(z=>['spy','pledge'].includes(z.action)));
   else assert(!a.rows.some(z=>z.action==='renege'));
 }
}
check('fixed draw, hidden world invariance',comparisons===3500);
check('voluntary contributions only when relevant',outcomes.commons.contribute>0&&!outcomes.zero.contribute);
// Keep the 700-draw distribution even if no rare breach was drawn. Check reachability separately.
const emergency=P({game:'zero',pact:true,shortage:1,reserve:0,stakes:1,reach:.05,axes:{risk:.95,duty:.02},level:1},.9999);
check('misdirection and conditional exit are reachable',outcomes.zero.feint>0&&emergency.action==='renege'&&score(emergency,'renege')>score(emergency,'hold'));
const mistake=P({level:6,game:'zero',escalation:1,fleet:report(4),reach:1},0);
check('advanced deliberation can still err',mistake.action==='hold'&&score(mistake,'fortify')>score(mistake,'hold'));
const repeats=[];
for(const behavior of ['kept','broke','attributed']){
 let s=null;const steps=[];const draw=generator(177);
 for(let i=0;i<14;i++){
   const d=i*120,obs=i>=1&&i<=5?[observable(behavior,'r'+i,d)]:[];
   const p=P({day:d,level:6,observations:obs,game:'dilemma',year:2270+i*15,fleet:report(1,d)},draw(),s);
   steps.push({day:d,action:p.action,trust:p.trust,threat:p.threat,stage:p.stage});
   s=accept(p,'m'+i);
 }
 repeats.push({behavior,steps});
}
check('path dependence',repeats[0].steps[5].trust>repeats[1].steps[5].trust&&repeats[1].steps[13].trust>repeats[1].steps[5].trust);
console.log(JSON.stringify({offline:true,checks:checkNames.length,checkNames,comparisons,seed:51017,outcomes,emergency:emergency.rows,mistake:mistake.action,repeats},null,2));
