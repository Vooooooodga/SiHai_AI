'use strict';
const a=require('node:assert/strict'),{simulate,propose,types,seedState}=require('./collective.cjs');
const view={day:90,id:0,gov:types[0],axes:{},level:4,price:1,inTime:true,local:null,messages:[],seenAid:[]};
const packet={sender:1,receiver:0,origin:1,direct:true,visible:true,day:0};
const scene=(msg,other={})=>propose(seedState(),{...view,messages:msg,...other},.75);
const single=scene([packet]),plain=scene([]),dual=scene([packet,{...packet,sender:6,origin:6}]);
a(dual.danger>single.danger&&single.danger>plain.danger);
a.deepEqual(scene([packet,packet]),single);
for(const invalid of [{receiver:3},{day:-90},{day:180},{origin:6},{sender:3,origin:3},{direct:false},{visible:false}])a.deepEqual(scene([{...packet,...invalid}]),plain);
a.deepEqual(scene([],{secretThreat:1,neighborBank:800}),plain);
a.deepEqual(scene([packet],{level:0}),scene([],{level:0}));
a.throws(()=>propose(dual.actor,view,.15));
a.equal(propose({...seedState(),bank:0},view,.95).act,'wait');
const aggregate=[];
for(const level of [0,2,4,6])for(const price of [1,10])for(const inTime of [true,false]){
 const totals={};
 for(let seed=721;seed<728;seed++)for(let rotation=0;rotation<7;rotation++){
  const {history,totals:s}=simulate(seed,level,price,24,rotation,inTime);
  for(const [k,v] of Object.entries(s))totals[k]=(totals[k]||0)+v;
  a.equal(history.length,24);
  for(const row of history){
   a.equal(row.length,7);
   for(const z of row){
    a(z.bank>=0&&z.bank<=120);
    for(const j of z.helpFrom){a.equal(row[j].act,'share');a([1,6].includes(Math.abs(z.id-j)))}
   }
  }
 }
 a.equal(totals.wait+totals.share+totals.fortify,7*7*24*7);
 if(!inTime)a.equal(totals.reached,0);
 else a(totals.benefitedWhileWaiting>0);
 aggregate.push({level,price,inTime,...totals,loss:+totals.loss.toFixed(2)});
}
a.deepEqual(simulate(721,4),simulate(721,4));
console.log(JSON.stringify({scope:'Synthetic public goods experiment. Seven seat rotations per seed. Independent comparisons of price and whether reinforcements are timely. No live gameplay or estimated win rates.',seeds:[721,722,723,724,725,726,727],rounds:24,types,aggregate,example:simulate(721,4)},null,2));
