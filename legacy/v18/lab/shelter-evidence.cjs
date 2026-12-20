'use strict';
const {read,evidence,input,has,core,diffDays}=require('./shelter-reading.cjs');
const a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const count=(rec,label,id=null)=>rec.rows.filter(x=>x.label===label&&x.id===id).length;
const when=(rec,label,id=null)=>{const r=rec.rows.find(x=>x.label===label&&x.id===id);a(r,label);return r.date};
const age=(rec,label,id=null)=>diffDays(when(rec,'before',2),when(rec,label,id));
function only(one,two,convert){
 const d=id=>path.join(__dirname,'../evidence',id,'snapshot/mod');
 const files=id=>fs.readdirSync(d(id),{recursive:true}).filter(f=>fs.statSync(path.join(d(id),f)).isFile()).sort();
 a.deepEqual(files(one),files(two));
 const changed=files(one).filter(f=>!fs.readFileSync(path.join(d(one),f)).equals(fs.readFileSync(path.join(d(two),f))));
 a.deepEqual(changed,[input.slice('snapshot/mod/'.length)]);
 a.equal(convert(evidence(one,input)),evidence(two,input));
}
function compare(){
 const [c,d,g]=['G2','G3','G4'].map(read);
 const lines=r=>r.rows.filter(x=>x.type!=='SHLIVE').map(core);
 const delta=lines(c).flatMap((x,i)=>JSON.stringify(x)===JSON.stringify(lines(d)[i])?[]:[i+1]);
 a.deepEqual(delta,[180,204,217]);
 for(const n of delta)a(lines(c)[n-1][2].startsWith('ledger '));
 only('G3','G2',s=>s.replace(/^ +(?:# Two past interactions.*|set_timed_country_flag = .*?@from days = 350 \})\n/gm,''));
 for(const rec of [c,d]){
   for(const t of [1,2])a.equal(count(rec,'attempt',t),1);
   a.equal(count(rec,'addressed',1),0);a.equal(count(rec,'addressed',2),1);
   a.equal(age(rec,'SHELTER silent'),0);
   a.equal(age(rec,'SHELTER considering'),12);
   a.equal(age(rec,'SHELTER reserve'),32);
   a(has(rec.pairs[2].frames[2],'possible','ticket','sh_ward_pending'));
   a(!rec.rows.some(x=>x.label==='native open'||x.label==='open'));
   a(rec.pairs[2].frames.every(f=>has(f,'citizens','unlocked')));
 }
 const baseline=rec=>{
   for(const t of [1,2]){
     a.equal(count(rec,'addressed',t),1);
     a.equal(count(rec,'past',t),1);
     a(has(rec.pairs[t].frames[1],'possible','ticket','funded','space','citizens','unlocked'));
     a(has(rec.pairs[t].frames[2],'sh_ward_pending','sh_inbox','sh_pace'));
   }
   a.equal(age(rec,'SHELTER considering'),12);
 };
 const accepted=rec=>{
   baseline(rec);
   for(const term of ['native policy','native open'])a.equal(age(rec,term,2),32);
   a.equal(age(rec,'SHELTER opened'),32);
   a(!count(rec,'native open',1));
   const opened=rec.pairs[2].frames[3];
   a(has(opened,'open','sh_ward_lock','sh_ward_track'));
   a(!opened.flags.includes('unlocked'));
   a(has(rec.pairs[1].frames[3],'citizens','unlocked'));
 };
 accepted(g);
 a.equal(age(g,'SHELTER room remains'),152);
 a.equal(age(g,'SHELTER reserve'),32);
 a(!g.rows.some(x=>x.label==='sh_ward_load'));
 const late=read('G5');accepted(late);
 only('G4','G5',s=>s.replace('# baseline','country_event = { id = shlab.5 days = 60 scopes = { from = from } }'));
 a.deepEqual(lines(g).slice(0,116),lines(late).slice(0,116));
 a.equal(age(late,'shortage',2),60);
 a.equal(age(late,'SHELTER room remains'),152);
 for(const i of [5,6]){
   const f=late.pairs[2].frames[i];
   a(f.ledger[0]>300&&f.ledger[1]<0);
   a(!has(f,'stress'));a(has(f,'open','sh_ward_lock'));
 }
 a(!late.rows.some(t=>t.label==='sh_ward_load'));
 const early=read('G6');baseline(early);
 only('G5','G6',s=>s.replace('id = shlab.5 days = 60','id = shlab.5 days = 16'));
 const stop=early.rows.findIndex(t=>t.label==='shortage');
 a(stop>0);a.deepEqual(lines(late).slice(0,stop),lines(early).slice(0,stop));
 a.equal(age(early,'shortage',2),16);
 a.equal(age(early,'SHELTER reconsidered'),32);
 a(!early.rows.some(t=>['native open','open','SHELTER opened','SHELTER reserve'].includes(t.label)));
 for(const t of [1,2]){
   const f=early.pairs[t].frames[3];
   a(has(f,'citizens','stress','unlocked'));a(!has(f,'sh_ward_pending'));
   a(f.ledger[0]===0&&f.ledger[1]<0);
 }
 const excluded=read('G7');
 a.equal(count(excluded,'unidentified gray',2),1);
 a.equal(count(excluded,'recognized raiders',1),1);
 a(!excluded.rows.some(x=>x.label.startsWith('SHELTER ')||['attempt','addressed','ticket','native open','sh_ward_pending'].includes(x.label)));
 for(const id of [1,2]){
   a.equal(count(excluded,'free after',id),1);
   a.equal(excluded.pairs[id].frames.length,5);
   a(excluded.pairs[id].frames.every(f=>has(f,'citizens','unlocked')));
 }
 const pilot=evidence('G1');
 a(pilot.includes('SHELTER unavailable')&&!pilot.includes('native open'));
 a.equal((evidence('G1','engine.txt').match(/Failed to randomize ethics/g)||[]).length,24);
 a(evidence('G1','engine.txt').includes('Failed to find ethics/government configuration'));
 for(const id of ['G1','G2','G3','G4','G5','G6','G7','G8']){
   const src=evidence(id,input).replace(/#.*/g,'');
   a(!/option = refugees_allowed cooldown = |sh_choose_asylum|sh_send_sos|sihaiwater\.(?:82|83|84|85|86|87)\b|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_(?:ward|sos|inbox|pace)/.test(src),id);
 }
 const previous=path.join(__dirname,'../legacy/v15a/mod');
 const current=path.join(__dirname,'../legacy/v15/mod');
 const files=d=>fs.readdirSync(d,{recursive:true}).filter(f=>fs.statSync(path.join(d,f)).isFile()).sort();
 a.deepEqual(files(previous),files(current));
 const changed=files(previous).filter(f=>!fs.readFileSync(path.join(previous,f)).equals(fs.readFileSync(path.join(current,f))));
 a.deepEqual(changed,['sihai/common/scripted_triggers/sihai_context.txt']);
 const strain=read('G8');accepted(strain);
 a.equal(age(strain,'SHELTER first pressure'),152);
 a.equal(age(strain,'SHELTER lasting pressure'),272);
 for(const id of [1,2]){
   const d=strain.rows.filter(r=>r.id===id&&r.label.startsWith('draw '));
   a.deepEqual(d.map(r=>diffDays(when(strain,'before',id),r.date)),[149,269]);
   for(const f of d)a(/^draw 165 -[0-9.]+$/.test(f.label));
   const frames=strain.pairs[id].frames;
   for(const j of [5,6]){
      const f=frames[j];a(has(f,'stress'));a(f.ledger[0]<300&&f.ledger[1]<0);
      a.equal(has(f,'sh_ward_load'),id===2&&j===6);
      a.equal(has(f,'sh_ward_first'),id===2&&j===5);
   }
   if(id===2)for(const f of frames.slice(3))a(has(f,'open','sh_ward_lock')&&!has(f,'unlocked'));
 }
 for(const r of [g,late,early,strain]){
    for(const id of [1,2]){
      const p=r.pairs[id];a.equal(p.host,g.pairs[id].host);a.equal(p.sender,g.pairs[id].sender);
      a.deepEqual(p.frames.map(f=>diffDays(p.frames[0].date,f.date)),[0,1,14,34,56,155,275,346]);
    }
 }
 return {scope:'In-engine simulated notifications and controlled pressure. Not evidence for real migration or natural occurrence.',changed,earlierShockPrefix:stop,khanDifferentRows:delta,khan:[c,d],excluded,records:[g,late,early,strain]};
}
module.exports={compare};
if(require.main===module)console.log(JSON.stringify(compare(),null,2));
