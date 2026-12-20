'use strict';
const {parse,readSet,diffDays}=require('./choice-reading.cjs'),a=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const evidence=(id,file='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',id,file),'utf8');
function prefix(id){
 const rows=evidence(id).split('\n').map(s=>s.match(/\[(22[0-9.]+)\] Log effect.* (SHLAB F|SIHAI) (.*)$/)).filter(Boolean).map(x=>x.slice(1));
 const i=rows.findIndex(([,,x])=>x==='single answer');
 a(i>0);return rows.slice(0,i);
}
const has=(s,...keys)=>keys.every(k=>s.flags.includes(k));
function assertCase(r,spare){
 const input=r.samples[1],result=r.samples[2],next=r.samples[3];
 a.equal(input.kind,'before');a.equal(result.kind,'after');
 a.equal(input.date,result.date);
 a.deepEqual(input.ledger,result.ledger);
 a(has(input,'expansion','unlocked','permitted','stress','deficit','active'));
 a(has(result,...(spare?['sh_spare','cooperation','locked','sh_commit','sh_diplomatic_review']:['sh_tight','expansion','unlocked'])));
 a(!result.flags.includes(spare?'expansion':'cooperation'));
 a.equal(next.kind,'follow');a.equal(diffDays(input.date,next.date),1);
 a(has(next,...(spare?['cooperation','locked']:['expansion','unlocked'])));
 for(const label of ['single answer','eligible',spare?'SPARE':'TIGHT'])a.equal(r.log.filter(x=>x.label===label).length,1);
 a(!r.log.some(e=>e.label.includes('visible ')));
 const native=r.log.filter(t=>t.label==='native stance changed'&&t.date===input.date);
 a.equal(native.length,Number(spare));
 if(spare){
   const receipt=r.log.find(t=>t.label==='native cooperative'&&t.date===input.date);
   a(receipt&&receipt.line>input.line&&receipt.line<result.line);
   a(!r.log.some(e=>e.label==='NO UPDATE'));
 }
 return result;
}
function compare(){
 const [s,t]=readSet(['F2','F3']);
 const p=prefix(s.id);
 a.deepEqual(p,prefix(t.id));
 a.deepEqual(s.samples.slice(0,2),t.samples.slice(0,2));
 const probe='snapshot/mod/sihai_qa/common/scripted_effects/variant.txt';
 a.equal(evidence(s.id,probe).replace('KIND = sh_spare','KIND = sh_tight'),evidence(t.id,probe));
 const dir=id=>path.join(__dirname,'../evidence',id,'snapshot/mod');
 const list=id=>fs.readdirSync(dir(id),{recursive:true}).filter(f=>fs.statSync(path.join(dir(id),f)).isFile()).sort();
 a.deepEqual(list(s.id),list(t.id));
 for(const f of list(s.id))if(!probe.endsWith('/'+f))a(fs.readFileSync(path.join(dir(s.id),f)).equals(fs.readFileSync(path.join(dir(t.id),f))),f);
 assertCase(s,true);assertCase(t,false);
 for(const [label,age] of [['STANCE first strain',45],['FOLLOW UP',65],['STANCE lasting strain',105]]){
    const e=s.log.find(r=>r.label===label);
    a(e,label);a.equal(diffDays(s.samples[1].date,e.date),age);
 }
 a(!t.log.some(e=>e.label.includes('STANCE ')));
 const flags=r=>r.samples.find(x=>diffDays(r.samples[1].date,x.date)===107);
 a(has(flags(s),'sh_self_supply'));
 a(!has(flags(t),'sh_self_supply'));
 const [base,hidden,short]=readSet(['F2','F4','F5']);
 assertCase(hidden,true);assertCase(short,true);
 a.deepEqual(prefix('F2'),prefix('F5'));
 const expected=base.samples[0].ledger,changed=hidden.samples[0].ledger;
 a(changed[0]>expected[0]&&changed[4]>expected[4]);
 a.deepEqual(changed.slice(1,4),expected.slice(1,4));
 a.equal(hidden.samples.length,8);
 const view=({date,kind,ledger,flags})=>({date,kind,ledger,flags});
 a.deepEqual(hidden.samples.slice(1).map(view),base.samples.slice(1,8).map(view));
 a.equal(evidence('F2','snapshot/mod/sihai_qa/events/contrast.txt').replace('shlab_shortage days = 245','shlab_shortage days = 69'),evidence('F5','snapshot/mod/sihai_qa/events/contrast.txt'));

 const fixed=readSet(['F5','F6'])[1];assertCase(fixed,true);
 a.deepEqual(prefix('F5'),prefix('F6'));
 a.deepEqual(list('F5'),list('F6'));
 const changedFiles=list('F5').filter(f=>!fs.readFileSync(path.join(dir('F5'),f)).equals(fs.readFileSync(path.join(dir('F6'),f))));
 a.deepEqual(changedFiles,['sihai/common/scripted_triggers/sihai_choice.txt']);
 a.deepEqual(short.samples.map(s=>s.ledger),fixed.samples.map(s=>s.ledger));
 for(const [r,term,end] of [[short,'strain','mixed final'],[fixed,'calm','lasting relief']]){
    for(const [age,label] of [[45,'STANCE first '+term],[105,'STANCE '+end]]){
       a.equal(diffDays(r.samples[1].date,r.log.find(t=>t.label===label).date),age);
    }
 }
 a(has(flags(fixed),'sh_open_trade'));a(!has(flags(short),'sh_open_trade'));
 a(has(fixed.samples[4],'secure','monthly'));a(fixed.samples[4].ledger[1]>0);
 const free=readSet(['F6','F7'])[1],first=free.samples[1];
 a(!free.log.some(x=>x.label==='single answer'||x.label==='ineligible'));
 a.equal(free.samples.length,11);
 a(has(first,'expansion','unlocked','permitted'));
 const moments=[['simulated break',0],['LOSS ',0],['ASK ',1],['expected recipient',2],['native stance changed',31],['native cooperative',31],['STANCE review opened',31],['SPARE',31],['expected source',33],['STANCE first strain',76],['FOLLOW UP',96],['expected update',100],['UNRESOLVED ',121],['STANCE lasting strain',136]];
 let line=0;
 for(const [label,age] of moments){
   const e=free.log.find(e=>e.label.startsWith(label));a(e,label);
   a.equal(diffDays(first.date,e.date),age);a(e.line>line);line=e.line;
 }
 a(has(free.samples[4],'cooperation','locked','sh_spare'));
 a(has(free.samples[8],'sh_self_supply','sh_retry_local'));
 a(has(free.samples[10],'cooperation','locked','sh_self_supply','sh_home','sh_retry_local'));
 const data=evidence('F7','snapshot/mod/sihai_qa/events/contrast.txt').replace(/#.*/g,'');
 a(!/sh_accept|sihaiwater\.(?:3|4|15)\b|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_(?:asking|wait|loss|spare|source|self_supply|open_trade)/.test(data));
 a.equal(evidence('F7',probe).trim(),'# No scripted answer. Only a simulated shock.');
 return {scope:'Controlled single-message change in a live engine. Pre-reply observations match, not a proof of equality of all game state.',matched:p.length,records:[s,t,hidden,short,fixed,free],changedFiles};
}
module.exports={compare,assertCase};
if(require.main===module)console.log(JSON.stringify(compare(),null,2));
