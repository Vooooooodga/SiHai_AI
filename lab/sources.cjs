'use strict';
const {parse,get}=require('./syntax.cjs'), a=require('node:assert/strict');
const source=get(parse('common/scripted_triggers/sihai_source.txt'),'sh_double_check');
let n=0;
for(let d=0;d<=6;d++)for(let mask=0;mask<32;mask++){
 // Bit 8 is a former local recovery association. It must be inert.
 const flag=['sh_missed@root','sh_followed@root','sh_corrected@root','sh_useful@root'].filter((v,i)=>mask&(1<<i));
 function test([k,op,v]){
   switch(k){
     case 'OR': return v.some(test);
     case 'NOR': return !v.some(test);
     case 'AND': return v.every(test);
     case 'has_country_flag': return flag.includes(v);
     case 'has_commercial_pact': a.equal(v,'root'); return !!(mask&16);
     case 'is_difficulty': a.equal(op,'>'); return d>(+v);
     default: throw Error(k);
   }
 }
 const cautious=source.every(test);
 a.equal(cautious,d>=2 && Boolean(mask&1)||d>=5 && !(mask&22));
 n++;
}
const topics=parse('common/scripted_triggers/sihai_external.txt');
const direct=parse('events/sihai_attack.txt'), loss=parse('events/sihai_external.txt');
const all=(t,k)=>t.flatMap(([i,,v])=>[...(k===i?[v]:[]),...(Array.isArray(v)?all(v,k):[])]);
const durations=Object.fromEntries(all(direct.concat(loss),'set_timed_country_flag').map(f=>[get(f,'flag'),+get(f,'days')]));
for(const [f,v] of Object.entries({alert_unknown:45,hit_unknown:90,hazard_contact:60,hazard:180,fire_raid:60,hit_raid:180,fire_crisis:120,hit_crisis:360}))a.equal(durations['sh_'+f],v);
a.equal(get(get(topics,'sh_raider'),'is_crisis_faction'),'no');
for(const id of [31,32]){
 const body=direct.concat(loss).find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.'+id)[2];
 a.equal(get(get(body,'trigger'),'sh_active'),'yes');
 const first=get(get(body,'immediate'),'if');
 a.equal(get(get(get(first,'limit'),'NOT'),'has_communications'),'from');
 a.equal(all(first,'from').length,0);
 a.equal(all(body,'has_global_flag').length,0);
}
console.log(JSON.stringify({scope:'script subset, no engine or combat replay',cautionCases:n,durations},null,2));
