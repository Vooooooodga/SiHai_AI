'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {base,parse,get}=require('./syntax.cjs');
const modules=p=>fs.readdirSync(path.join(base,p)).sort().filter(f=>f.endsWith('.txt')).flatMap(f=>parse(p+'/'+f));
const events=modules('events'),scripts=modules('common/scripted_triggers').concat(modules('common/scripted_effects')),hooks=modules('common/on_actions');
const table=new Map(scripts.map(([key,,value])=>[key,value]));
assert.equal(scripts.length,table.size);
const evt=n=>events.find(([key,,v])=>key.endsWith('_event')&&get(v,'id')==='sihaiwater.'+n)[2];
function walk(block,fn,trail=[],expand=false){
 for(const [k,,v] of block){
   fn(k,v);
   if(Array.isArray(v))walk(v,fn,trail,expand);
   if(expand&&table.has(k)){
     assert(!trail.includes(k),'cycle '+k);
     walk(table.get(k),fn,trail.concat(k),true);
   }
 }
}
const calls=[];
for(const [name,,v] of hooks) for(const [id] of get(v,'events')){
  const n=+id.split('.')[1],stats={source:name,id,iterations:[],deferred:[],nodes:0};
  walk(evt(n),(k,x)=>{
    stats.nodes++;
    if(/^(any|every|count|random)_/.test(k)&&k!=='random_list')stats.iterations.push(k);
    if(k.endsWith('_event'))stats.deferred.push(get(x,'id'));
    if(k==='while')throw Error('unbounded loop in '+id);
  },[],true);
  calls.push(stats);
}
for(const i of [14,70,71]){
 const r=calls.find(x=>x.id==='sihaiwater.'+i);
 assert(r&&r.iterations.length===0&&r.deferred.length===0);
}
for(const c of calls)assert(!c.iterations.some(k=>/^(any|every|count|random)_country$/.test(k)));
const gateDays={};
for(const k of ['sh_out','sh_spent','sh_inbox','sh_project_lock','sh_scan_lock','sh_assess_lock','sh_sos_lock','sh_ward_lock']){
  const durations=[],reads=[];
  walk([...events,...scripts],(op,v)=>{
    if(op==='has_country_flag'&&v===k)reads.push(true);
    if(op==='set_timed_country_flag'&&get(v,'flag')===k)durations.push(+get(v,'days'));
    if(op==='remove_country_flag'||op==='set_country_flag')assert.notEqual(v,k);
  });
  assert.deepEqual(durations,k==='sh_inbox'?[30,30]:[{sh_out:360,sh_spent:720,sh_project_lock:360,sh_scan_lock:60,sh_assess_lock:360,sh_sos_lock:360,sh_ward_lock:3600}[k]]);
  if(k==='sh_inbox'){
    for(const n of [33,83]){
      const p=evt(n);
      assert(get(p,'immediate').some(([name,,v])=>name==='set_timed_country_flag'&&get(v,'flag')===k&&get(v,'days')==='30'));
      const branch=n===33?get(table.get('sh_warnable'),'NOR'):get(get(p,'trigger'),'NOT');
      assert(branch.some(t=>t[0]==='has_country_flag'&&t[2]===k));
    }
  }
  assert(reads.length>0);
  gateDays[k]=durations[0];
}
// Feed storms of detections and losses to the actual per-observer lock tests.
// Other trigger clauses are held in the admissible case. Every permitted
// military assessment is assumed to pass once, to maximize subsequent work.
const plans=[{id:34,gate:'sh_scan_lock',chain:[35]},{id:36,gate:'sh_assess_lock',chain:[37,38]}];
for(const p of plans){
 const start=evt(p.id),block=p.id===34?table.get('sh_intrusion'):get(start,'trigger');
 if(p.id===34)assert.equal(get(get(start,'trigger'),'sh_intrusion'),'yes');
 assert(get(block,'NOR').some(([k,,v])=>k==='has_country_flag'&&v===p.gate));
 const main=get(start,'immediate');
 assert(main.some(([k,,v])=>k==='set_timed_country_flag'&&get(v,'flag')===p.gate));
 let t=0,steps=[];
 for(const id of [p.id,...p.chain]){
    const chain=[];
    walk(get(evt(id),'immediate'),(k,v)=>{if(k==='country_event')chain.push(v)},[],true);
    const next=p.chain[steps.length];
    if(next==null){assert(!chain.length);break}
    assert.equal(chain.length,1);assert.equal(get(chain[0],'id'),'sihaiwater.'+next);
    t+=Number(get(chain[0],'days'));steps.push(t);
 }
 assert(t<gateDays[p.gate]);p.steps=steps;
}
function stress(size,repeats,length=360){
 const results=[];
 for(const p of plans){
  let count=0,max=0;
  for(let i=0;i<size;i++){
   let due=-1,touched=0;
   for(let day=0;day<length;day++)for(let j=0;j<repeats;j++){
     if(day<due)continue;
     due=day+gateDays[p.gate];touched++;
   }
   count+=touched;max=Math.max(max,touched);
  }
  assert.equal(count,size*Math.ceil(length/gateDays[p.gate]));
  results.push({id:p.id,inputs:size*repeats*length,admitted:count,perActor:max,scheduled:count*p.steps.length});
 }
 return results;
}
const pressure=[6,30,100].map(size=>({size,one:stress(size,1),burst:stress(size,100),early:stress(size,100,361)}));
for(const run of pressure)for(let i=0;i<2;i++)assert.equal(run.one[i].admitted,run.burst[i].admitted);
console.log(JSON.stringify({scope:'Static expansion inventory, plus isolated lock model. Not engine timing or maximum AI load. Each gate processes every input.',gateDays,plans,pressure,calls},null,2));
