"use strict";
function settings(edit={}) {
 const fresh=()=>({eligible:true,pending:false,nativeUntil:0,lastTarget:null,lastSame:null,rejections:0,rejectedAt:null});
 return {nextActionDay:0,offer:fresh(),inquiry:fresh(),covert:fresh(),changed:false,
   publicQuality:0.82,reply:0.90,disguise:0.05,independent:true,requestCost:2,
   detect:0.25,attribute:0.75,breach:60,suspicion:8,delivery:0.95,norm:2,authorised:true,...edit};
}
if(typeof module!=="undefined"&&module.exports)module.exports=settings;
