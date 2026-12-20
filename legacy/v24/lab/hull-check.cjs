'use strict';
const {observe}=require('./hull-evidence.cjs'),a=require('node:assert/strict'),p=require('node:path'),fs=require('node:fs');
const base=p.resolve(__dirname,'../evidence'),path=(n,f)=>p.join(base,n,f),txt=(n,f)=>fs.readFileSync(path(n,f),'utf8');
const names=['R1','R2','R3'],all=names.map(n=>observe(n)),[r1,r2,r3]=all;
const files=n=>fs.readdirSync(path(n,'snapshot/mod'),{recursive:true}).filter(s=>fs.statSync(path(n,'snapshot/mod/'+s)).isFile()).sort();
const on='sihai/common/on_actions/sihai.txt';
for(const n of names){
 a.deepEqual(files(n),files('R2'));
 a(txt(n,'engine.txt').includes('Other nonempty lines = 0'));
 a(txt(n,'events.txt').includes('[2201.10.26] Log effect'));
 for(const f of files('R2')){
  if(n==='R1'&&f==='sihai_qa/events/assign.txt')continue;
  const b=txt('R2','snapshot/mod/'+f);
  if(f===on)a(b.includes(' sihaiwater.107 '));
  a.equal(txt(n,'snapshot/mod/'+f),n==='R3'&&f===on?b.replace(' sihaiwater.107 ',' '):b,f);
 }
}

const qa='snapshot/mod/sihai_qa/events/assign.txt';
a.equal(txt('R1',qa),txt('R2',qa).replace(/  if = \{\n   limit = \{ check_variable = \{ which = r_day value = 158 \} \}\n   set_variable = \{ which = r_cap value = 95 \}\n   set_resource = \{ resource = alloys value = r_cap \}\n   log = "SHLAB R 3 shortage"\n  \}\n/,''));
a.deepEqual(r2.days.filter(d=>d.day<=230),r3.days.filter(d=>d.day<=230));
a.deepEqual(r1.days.filter(d=>d.day<158),r2.days.filter(d=>d.day<158));
a.deepEqual(all.map(r=>r.shifts),[[],[230],[]]);
a.deepEqual(r1.built,[150,210,330,390,450]);
for (const d of [210,330,390,450]){
 a(r1.actions.some(([t,k])=>t===d&&k==='disabled system'));
 a.equal(r1.days[d-100].mil,1);
 const loss=r1.lost.find(t=>t>d);
 a(loss-d<=3&&r1.tagged.includes(loss));
 a.equal(r1.days[loss+1-100].mil,0);
}
for (const r of all) {
 a.equal(r.days.at(-1).mil,0);
 a(r.days.slice(58).every(d=>d.open===0&&d.yard===1));
 console.log(JSON.stringify({id:r.id, shifts:r.shifts, military:r.built, constructors:r.constructors, minus80:r.changes.filter(x=>x[1]===-80).map(x=>x[0]),final:r.days.at(-1)}));
}

for(const [r,costs,hulls] of [[r2,[354,564],[413,623]],[r3,[354,624],[413]]]){
 a.deepEqual(r.changes.filter(x=>x[1]===-80).map(x=>x[0]),costs);
 a.deepEqual(r.constructors,hulls);
 a.deepEqual(r.built,[150,210]);
 a(r.days.filter(x=>x.day>=230).every(x=>!x.mil));
 a.equal(r.days[58].stock,95);
 a.equal(r.days.at(-1).build,hulls.length);
}
a.equal(r2.days[145].net,12.85075);
a.equal(r3.days[145].net,11.107);
for(const [id,val] of [['R2',20.7245],['R3',28.862]])a(txt(id,'events.txt').split('\n').some(s=>s.includes('[2200.9.6]')&&s.includes('SHLAB Q 3 consumer '+val+' ')));
