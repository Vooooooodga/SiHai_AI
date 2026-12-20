'use strict';
// Join only actor-tagged observations, not generic engine-wide log counts.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
function records(n){
 const raw=fs.readFileSync(path.join(__dirname,'..','evidence',n,'events.txt'),'utf8').split(/\r?\n/);
 const events=[],balances=[];
 let current={};
 for(const [i,l] of raw.entries()){
   const m=l.match(/\[(22\d+\.\d+\.\d+)\].* SHLAB (B\d+) (\d+) (.+)$/);if(!m||m[2]!==n)continue;
   const [,date,,id,t]=m;
   if(t.startsWith('balance ')){
    const [,minerals,trade,,dm,dt]=t.split(' ');
    balances.push({date,id,line:i+1,minerals:+minerals,trade:+trade,dm:+dm,dt:+dt});continue;
   }
   if(/^(reference|repriced|normal|costly|selected|day [0-9]+)$/.test(t)){
    current[id]={date,id,line:i+1,step:t,items:[]};events.push(current[id]);continue;
   }
   if(t==='supplier eligible')continue;
   const e=current[id];a(e&&e.date===date);
   if(t.startsWith('stock ')){
     const [,m,,net,,trade]=t.split(' ');Object.assign(e,{minerals:+m,net:+net,trade:+trade});continue;
   }
   e.items.push(t);
 }
 return {n,events,balances};
}
module.exports=records;
if(require.main===module) console.log(JSON.stringify({scope:'Observation times and account deltas. Not transaction receipts or a vanilla control.',runs:['B4','B5'].map(records)},null,2));
