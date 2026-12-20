"use strict";
// Fictional observer snapshot. One visible, dated signal at most per contact per day.
function economy(edit={}) {
  const x={day:1440,stock:360,burn:30,trade:520,energy:60,minerBase:300,
    evidence:"none",age:0,prior:0.12,accuracy:0.96,discovery:0.65,
    offer:18,fragility:3,independence:0,horizon:24,
    mineGain:48,science:true,workers:true,market:true,treaty:true,survey:true,
    envoy:"free",delay:60,trust:0.92,terms:18,lead:6,...edit};
  const B={id:"B",prior:x.prior};
  if(x.evidence!=="none")B.report={day:x.day-x.age,alert:x.evidence==="break",
     accuracy:x.accuracy,visible:x.evidence!=="hidden"};
  return {owner:"A",day:x.day,controller:"ai",playerOwned:false,contacts:[B],
    halfLife:360,reviewEvery:30,partner:"B",horizon:x.horizon,
    domestic:{stock:x.stock,burn:x.burn,trade:x.trade,energy:x.energy},
    values:{unmet:x.fragility,dependence:x.independence,trade:0.32,energy:0.6,buffer:0.25,runway:6},
    market:{allowed:x.market,price:390,amount:300},
    imports:{allowed:x.treaty,fee:x.offer,amount:30,months:x.terms,lead:1},
    mine:{allowed:x.workers,lead:8,cost:300,gain:x.mineGain,upkeep:1,opportunity:24},
    study:{allowed:x.science,lead:x.lead,gain:x.minerBase*0.05,opportunity:45},
    explore:{allowed:x.survey,lead:4,build:3,chance:x.discovery,cost:100,gain:30,upkeep:1,opportunity:30},
    network:{allowed:x.envoy!=="other",accuracy:x.trust,lead:x.delay,opportunity:10},
    envoy:{availableForReview:x.envoy!=="other",canWithdraw:x.envoy!=="locked",
      current:({free:null,active:"spy_network/B",posted:"improve_relations/C",locked:"improve_relations/C",other:"first_contact/D"})[x.envoy],
      cooldown:360,readyDay:x.day,lossOnWithdrawal:12}};
}
if(typeof module!=="undefined" && module.exports) module.exports=economy;
