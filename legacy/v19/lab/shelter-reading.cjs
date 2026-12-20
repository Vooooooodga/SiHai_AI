'use strict';
// Source line numbers refer to the bundled text excerpts, not the unfiltered file.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const evidence=(id,file='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',id,file),'utf8');
const diffDays=require('./choice-reading.cjs').diffDays;
function read(id){
 const raw=evidence(id);
 const rows=raw.split('\n').flatMap((s,i)=>{
    const m=s.match(/\[(22[0-9.]+)\] Log effect.* (SHLAB G|SIHAI|SHLIVE) (.*)$/);
    if(!m)return [];
    const [,date,type,label]=m;const actor=type==='SHLAB G'&&label.match(/^([0-9]+) (.*)$/);
    return [{date,type,line:i+1,id:actor?+actor[1]:null,label:actor?actor[2]:label}];
 });
 const pairs={},times=[];
 let current;
 for(const r of rows){
    if(!r.id)continue;
    const p=pairs[r.id]??={id:r.id,frames:[]};
    if(r.label.startsWith('host '))p.host=r.label.slice(5);
    if(r.label.startsWith('sender ')&&r.label!=='sender free')p.sender=r.label.slice(7);
    if(r.label.startsWith('ledger ')){
       a(!current);const ledger=r.label.slice(7).split(' ').map(Number);
       a.equal(ledger.length,4);a(ledger.every(Number.isFinite));
       current={date:r.date,id:r.id,line:r.line,ledger,flags:[]};
       if(!times.includes(r.date))times.push(r.date);
    }else if(current){
       a.equal(current.id,r.id);a.equal(current.date,r.date);
       if(r.label==='end'){p.frames.push(current);current=null}
       else current.flags.push(r.label);
    }
 }
 a(!current);
 return {id,pairs,rows,times};
}
const input='snapshot/mod/sihai_qa/events/shelter.txt';
const has=(f,...k)=>k.every(x=>f.flags.includes(x));
const core=({type,date,label,id})=>[type,date,label,id];
module.exports={read,evidence,input,has,core,diffDays};
