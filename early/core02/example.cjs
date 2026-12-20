"use strict";
// Fictional, observer-local inputs. No real save or installation is consulted.
function example(overrides={}) {
  const c={day:1440,controller:"ai",playerOwned:false,prior:0.5,signal:"none",
    age:0,current:"free",futureLoss:2.5,window:720,quality:0.8,
    allowed:true,canWithdraw:true,readyIn:0,relation:4,...overrides};
  const target={id:"B",prior:c.prior};
  if(c.signal!=="none") target.report={visible:true,day:c.day-c.age,alert:c.signal==="alert",accuracy:0.9};
  return {
    owner:"A",controller:c.controller,playerOwned:c.playerOwned,day:c.day,halfLife:360,reviewEvery:30,
    contacts:[target,{id:"C",prior:0.5}],
    envoy:{availableForReview:true,current:({free:null,relations:"improve_relations/C",network:"spy_network/B",other:"first_contact/D"})[c.current],
      canWithdraw:c.canWithdraw,readyDay:c.day+c.readyIn,cooldown:360,lossOnWithdrawal:c.futureLoss},
    missions:[
      {kind:"spy_network",target:"B",allowed:c.allowed,lead:90,window:c.window,delivery:1,cost:0,
       loss:40,precaution:20,accuracy:c.quality},
      {kind:"improve_relations",target:"C",allowed:true,lead:90,window:c.window,delivery:1,cost:0,
       calmValue:c.relation,alertValue:c.relation}
    ]
  };
}
if(typeof module!=="undefined" && module.exports) module.exports=example;
