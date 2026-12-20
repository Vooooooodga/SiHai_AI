'use strict';
// Run the small booking subset of the shipped scripts with fake owners and a monotone day.
// The engine supplies the callbacks, last changed types, owner and diplomatic status in actual play.
const assert=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const groups=['district','building'],events=parse('events/sihai_orders.txt').concat(parse('events/sihai_projects.txt'));
const tr=parse('common/scripted_triggers/sihai_orders.txt').concat(parse('common/scripted_triggers/sihai_projects.txt'));
const ef=parse('common/scripted_effects/sihai_orders.txt').concat(parse('common/scripted_effects/sihai_projects.txt'));
const hook=parse('common/on_actions/sihai_orders.txt').concat(parse('common/on_actions/sihai_projects.txt'));
const kinds=groups.flatMap(kind=>get(ef,'sh_note_'+kind).map(([,,b])=>get(get(b,'limit'),'last_'+kind+'_changed')));
assert.equal(kinds.length,new Set(kinds).size);
assert.equal(kinds.length,36);
const sub=(v,a)=>typeof v==='string'?v.replace(/\$(\w+)\$/g,(_,key)=>{assert(key in a,key);return a[key]}):v.map(t=>sub(t,a));
const setup=()=>{
 const flags={},receipts=[],due=[];
 let day=0,owner='a',fromfrom='b',type='',site='one';
 const name=(k,r)=>r+':'+k.replace('@owner','@'+owner).replace('@fromfrom','@'+fromfrom);
 const add=(k,r='a',d=10000)=>flags[name(k,r)]=day+d;
 const has=(k,r='a')=>flags[name(k,r)]>day;
 const del=(k,r='a')=>delete flags[name(k,r)];
 const ok=(b,r)=>b.every(t=>test(t,r));
 const test=([k,o,v],r)=>{
  if(k==='exists')return true;
  if(k==='owner'||k==='fromfrom')return ok(v,k==='owner'?owner:fromfrom);
  if(k==='NOT')return !ok(v,r);
  if(k==='OR'||k==='NOR')return v.some(t=>test(t,r))===(k==='OR');
  if(k==='AND')return ok(v,r);
  if(k==='has_carrier_flag'||k==='has_country_flag')return has(v,r);
  if(k==='is_difficulty')return o==='>'&&4>+v;
  if(k.startsWith('last_'))return type===v;
  assert(['yes','no'].includes(v));
  let flag;
  if(k==='sh_active')flag=r!=='player';
  else if(['sh_special_danger','is_at_war','is_nomadic','sh_local_work'].includes(k))flag=has(k,r);
  else flag=ok(get(tr,k),r);
  return flag===(v==='yes');
 };
 function effects(block,r){
   let taken=false;
   for(const [k,,v] of block){
    if(k==='limit')continue;
    if(k==='if'||k==='else_if'){
     if(k==='if')taken=false;
     if(!taken&&ok(get(v,'limit'),r)){effects(v,r);taken=true}
    }else if(k==='else'){if(!taken)effects(v,r)}
    else if(k==='log')receipts.push(v);
    else if(k==='country_event'){due.push([r,get(v,'id'),day+Number(get(v,'days'))])}
    else if(k==='owner'||k==='fromfrom')effects(v,k==='owner'?owner:fromfrom);
    else if(k.startsWith('remove_'))del(v,r);
    else if(k.startsWith('set_timed_'))add(get(v,'flag'),r,+get(v,'days'));
    else effects(sub(get(ef,k),Array.isArray(v)?Object.fromEntries(v.map(([a,,b])=>[a,b])):{}),r);
   }
 }
 function send(cmd,item,when=0,locus='one',p='a',old='b'){
   assert(when>=day);day=when;type=item;site=locus;owner=p;fromfrom=old;
   const action=cmd.startsWith('colony')?cmd:item.split('_')[0]+'_'+cmd;
   const id=get(get(hook,'on_'+action),'events')[0][0];
   const b=events.find(([k,,v])=>k==='carrier_event'&&get(v,'id')===id)[2];
   if(ok(get(b,'trigger'),site))effects(get(b,'immediate'),site);
 }
 add('sh_local_work');add('sh_local_work','b');
 return {send,del,has,add,due,receipts};
};
let pairs=0,stops=0;
for(const a of kinds){
 for(const b of kinds){
   const x=setup();x.send('queued',a);
   assert(x.has('sh_invested'),a);
   x.del('sh_local_work');x.send('complete',b,480);
   assert.equal(x.has('sh_invested'),false);
   assert.equal(x.due.length,+(a===b),a+' '+b);
   if(a===b){
     assert.deepEqual(x.due[0],['a','sihaiwater.44',525]);
     assert(x.has('sh_home_test')&&x.has('sh_project_lock'));
   }
   pairs++;
 }
 for(const scenario of ['duplicate','cancel','transfer','invalid','late','danger','ownerless','destroy','ambiguous','later eligible','same type elsewhere','human','late claim','preexisting','cross order']){
   const x=setup();
   if(scenario==='later eligible')x.del('sh_local_work');
   if(scenario==='preexisting')x.add('sh_project_lock');
   x.send('queued',a,0,'one',scenario==='human'?'player':'a');
   if(scenario==='duplicate'||scenario==='ambiguous')x.send('queued',scenario==='duplicate'?a:kinds.at(-1),1);
   if(scenario==='cancel')x.send('unqueued',a,1);
   if(scenario==='transfer'||scenario==='ownerless')x.send(scenario==='transfer'?'colony_transfer':'colony_ownerless',a,1,'one','b','a');
   if(scenario==='destroy')x.send('colony_destroyed',a,1);
   if(scenario==='invalid')x.del('sh_build_valid');
   if(scenario==='danger')x.add('sh_special_danger');
   if(scenario==='later eligible')x.add('sh_local_work');
   if(scenario==='late claim')x.send('queued',a,902,'two');
   if(scenario==='cross order')x.send('queued',a,2,'two');
   const other=scenario==='same type elsewhere'||scenario==='cross order';
   x.send('complete',a,scenario==='late'||scenario==='late claim'?910:460,other?'two':'one');
   assert(!x.has('sh_home_test')&&!x.due.length,scenario+' '+a);
   if(other||scenario==='late claim')assert(x.has('sh_invested'));
   else assert(!x.has('sh_invested'),scenario);
   stops++;
 }
}
console.log(JSON.stringify({scope:'Offline replay of parsed booking actions. No engine IDs, actual timers or money. Native owner and callback inputs supplied.',kinds:kinds.length,pairs,stops},null,2));
