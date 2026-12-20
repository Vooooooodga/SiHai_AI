"use strict";
const {parse,get}=require('./syntax.cjs'), {step,state,offer}=require('./learning.cjs');
const assert=require('node:assert/strict');
let paths=0,transitions=0;
const walk=(level,day,flags={},expected=0,depth=0)=>{
 if(depth===7){paths++;return}
 for(const d of [-1,1]){
  const next=step(flags,day,level,'A',d), cap=level>=4?2:level>=2?1:0;
  const e=Math.max(-cap,Math.min(cap,expected+d))||0;
  assert.equal(state(next,'A'),e);
  assert.deepEqual(step(next,day+1,level,'A',-d),next);
  const other=step(next,day,level,'B',-d);
  assert.equal(state(other,'B'),cap?-d:0);
  assert.equal(state(other,'A'),e);
  transitions++;
  walk(level,day+360,next,e,depth+1);
 }
};
for(let level=0;level<=6;level++)walk(level,0);
const timeline=[];
for(const sign of [-1,1]){
 let a=step({},0,4,'X',sign);
 a=step(a,360,4,'X',sign);
 for(const [day,e] of [[360,2],[989,2],[990,1],[1439,1],[1440,0]]){
   const n=state(step(a,day,4,'X',0),'X');
   assert.equal(n,e*sign||0);
   timeline.push({sign,day,n});
 }
}
const probabilities=[-2,-1,0,1,2].map(n=>offer(n));
for(let i=0;i<5;i++){
 assert(probabilities[i].every(p=>p>0&&p<1));
 assert.equal(offer(i-2,false)[2],0);
 if(i)assert(probabilities[i][0]>probabilities[i-1][0]);
}
const rows=(tree,k)=>tree.flatMap(([key,,v])=>[...(key===k?[v]:[]),...(Array.isArray(v)?rows(v,k):[])]);
const mem=parse('common/scripted_effects/sihai_memory.txt');
const intro=get(mem,'sh_introduce');
assert.equal(rows(intro,'random_relation').length,1);
const draw=get(get(intro,'if'),'random_relation');
const filter=get(draw,'limit');
assert.equal(rows(filter,'from').length,0);
for(const k of ['has_resource','has_monthly_income','add_intel','set_policy','country_event','establish_communications','random_country'])assert.equal(rows(intro,k).length,0);
const history=rows(filter,'has_country_flag').sort();
assert.deepEqual(history,['sh_followed@prev','sh_prompt@prev','sh_corrected@prev'].sort());
const timer=Object.fromEntries(rows(intro,'set_timed_country_flag').map(r=>[get(r,'flag'),+get(r,'days')]));
assert.deepEqual(timer,{'sh_via@root':720,'sh_pick@prev':720,sh_hint:720,sh_tip_lock:745});
const scan=get(mem,'sh_screen_tip');
assert.equal(rows(scan,'any_relation').length,2);
assert.equal(rows(scan,'sh_valid_referrer').length,1);
assert.equal(rows(scan,'sh_valid_pick').length,1);
const seek=get(parse('common/scripted_effects/sihai.txt'),'sh_approach');
assert.equal(seek[0][0],'sh_screen_tip');
assert.deepEqual(seek.at(-1),['remove_country_flag','=','sh_tip_valid']);
const bonus=rows(seek,'modifier').filter(m=>rows(m,'has_country_flag').includes('sh_tip_valid'));
assert.equal(bonus.length,1);
assert.deepEqual(rows(bonus[0],'has_country_flag'),['sh_tip_valid','sh_pick@prev']);
const factor=Number(get(bonus[0],'factor'));
assert.equal(factor,1.45);
console.log(JSON.stringify({scope:'Offline interpretation of formal memory effects, selected reply weights and referral guards only',paths,transitions,timeline,probabilities,timer,factor},null,2));
