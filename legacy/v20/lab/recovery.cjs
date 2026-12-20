'use strict';
// Recover only actor-specific records. Do not join generic SIHAI entries to
// the closest country when several monthly checks fire on one day.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const days=s=>s.split('.').map(Number).reduce((a,b,i)=>a+[360,30,1][i]*b,0);
function timeline(name,txt=fs.readFileSync(path.resolve(__dirname,'../evidence',name,'events.txt'),'utf8')){
 const actors={},global=[];
 const get=id=>actors[id]??={id,events:[],pulses:[]};
 let p;
 txt.split(/\r?\n/).forEach((s,i)=>{
   const m=/\[(22\d\d\.\d+\.\d+)\].* (SIHAI|SHLAB|SHLIVE) (.*)$/.exec(s);
   if(!m)return;
   const [_,date,prefix,rest]=m, line=i+1;
   const match=/^(D\d+) (\d+) (.+)$/.exec(rest);
   if(prefix!=='SHLAB'||!match){global.push({line,date,label:prefix+' '+rest});return}
   assert.equal(match[1],name);
   const id=+match[2],a=get(id),label=match[3],entry={line,date,label};
   if(label.startsWith('pulse ')){
     assert(!p);
     const r=/^pulse cg ([-.\d]+) net ([-.\d]+) alloy ([-.\d]+) net ([-.\d]+)$/.exec(label);
     assert(r,label);const [cg,net,alloys,alnet]=r.slice(1).map(Number);assert([cg,net,alloys,alnet].every(Number.isFinite));
     p={id,line,date,cg,net,alloys,alnet,states:[]};
   }else if(p){
     assert.equal(id,p.id);assert.equal(p.date,date);
     if(label==='end pulse'){
       assert(p.states.includes('cooldown')!==p.states.includes('changeable'));
       a.pulses.push(p);p=null;
     }else p.states.push(label);
   }else a.events.push(entry);
 });
 assert(!p,'incomplete monthly receipt');
 for(const a of Object.values(actors)){
   const f=s=>a.events.find(q=>q.label===s);
   const start=f('native military change'),end=f('nonmilitary change');
   if(start)for(const t of a.pulses)t.elapsed=days(t.date)-days(start.date);
   a.interval=start&&end?days(end.date)-days(start.date):null;
   a.order=!!f('inside return order');
   a.loss=f('military lost')?.date??null;
 }
 return {name,actors,global};
}
module.exports={timeline,days};
