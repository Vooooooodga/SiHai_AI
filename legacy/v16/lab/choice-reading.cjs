'use strict';
// Input files are the original filtered event excerpts. Preserve source line numbers.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const evidence=(id,file='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',id,file),'utf8');
function parse(id){
 const txt=evidence(id), log=[], samples=[],register=[];
 const seeds=[+txt.match(/random=(\d+)/)[1],+txt.match(/Specified Seed: (\d+)/)[1]];
 let s,customer,partner;
 for(const [i,raw] of txt.split('\n').entries()){
   const m=raw.match(/\[(22[0-9.]+)\] Log effect.* (SHLAB F|SIHAI|SHLIVE) (.*)$/);
   if(!m)continue;
   const [_,date,type,label]=m, line=i+1;
   if(type==='SHLAB F'){
     if(label.startsWith('register ')){register.push(label.slice(9));continue}
     if(label.startsWith('customer '))customer=label.slice(9);
     if(label.startsWith('partner '))partner=label.slice(8);
     if(['supplier','before','after','follow'].includes(label)){
       a(!s);s={date,line,kind:label,flags:[]};continue;
     }
     if(s){
       a.equal(date,s.date);
       if(label==='end'){
          a.equal(s.ledger.length,5);a(s.ledger.every(Number.isFinite));
          samples.push(s);s=null;
       }else if(label.startsWith('ledger ')){
          a(!s.ledger);s.ledger=label.slice(7).split(' ').map(Number);
       }else s.flags.push(label);
       continue;
     }
   }
   log.push({date,line,type,label});
 }
 a(!s);
 return {id,seeds,register,customer,partner,samples,log};
}
const diffDays=(from,to)=>[to,from].map(d=>d.split('.').reduce((n,t,i)=>n+Number(t)*[360,30,1][i],0)).reduce((n,t)=>n-t);
function readSet(names){
 const records=names.map(parse);
 for(const r of records){
  a.deepEqual(r.seeds,records[0].seeds);
  a.deepEqual(r.register,records[0].register);
  a.equal(r.customer,records[0].customer);
  a.equal(r.partner,records[0].partner);
  a(r.register.includes(r.customer)&&r.register.includes(r.partner));
  a.notEqual(r.customer,r.partner);
 }
 return records;
}
module.exports={parse,readSet,diffDays};
