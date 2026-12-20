'use strict';
// Narrow interpreter for the incident effects. Fail closed on any new condition.
const {parse,get}=require('./syntax.cjs'), a=require('node:assert/strict'),{weights}=require('./phase.cjs');
const source=parse('common/scripted_effects/sihai_incident.txt');
const trig=parse('common/scripted_triggers/sihai_security.txt');
const types=require('./types-462.json');
const base={active:true,peer:true,known:true,seen:true,source:'marauder_raiders',level:4,exposed:true,flags:{sh_watch:555,'sh_case@P':555}};
function perform(label,s){
  const flags={...s.flags}, messages=[];
  const check=([k,o,v])=>{
    if(k==='OR')return v.some(check);
    if(k==='AND')return v.every(check);
    if(k==='NOT')return !v.every(check);
    if(k==='is_difficulty'){a.equal(o,'>');return s.level>+v}
    a.equal(o,'=');
    switch(k){
      case 'from':return v.every(check);
      case 'is_country_type':return s.source===v;
      case 'has_country_flag':return !!flags[v.replace('$PEER$','P')];
      case 'sh_active':a.equal(v,'yes');return s.active;
      case 'exists':a.equal(v,'$PEER$');return s.seen;
      case '$PEER$':a.equal(get(v,'sh_active'),'yes');return s.peer;
      case 'has_communications':a.equal(v,'$PEER$');return s.known;
      case 'sh_own_exposure':a.equal(get(v,'PEER'),'$PEER$');return s.exposed;
      default:throw Error(k);
    }
  };
  function run(b){
    let passed;
    for(const [k,o,v] of b){
      if(k==='limit')continue;
      if(k==='if'){passed=get(v,'limit').every(check);if(passed)run(v)}
      else if(k==='else'){a.equal(typeof passed,'boolean');if(!passed)run(v)}
      else if(k==='log')messages.push(v);
      else if(k==='remove_country_flag')delete flags[v.replace('$PEER$','P')];
      else if(k==='set_timed_country_flag')flags[get(v,'flag').replace('$PEER$','P')]=+get(v,'days');
      else throw Error(k);
    }
  }
  run(get(source,label));
  return {flags,messages};
}
const raids=(s,flags={})=>perform('sh_record_raids',{...base,...s,flags});
let raidCases=0;
for(const source of types.types)for(let level=0;level<=6;level++){
 const eligible=level>=2&&['marauder_raiders','dormant_marauders'].includes(source);
 const r=raids({source,level});
 a.deepEqual(r.flags,eligible?{sh_raid_first:720}:{});
 const two=raids({source,level},{sh_raid_first:500});
 a.deepEqual(two.flags,eligible?{sh_raided_again:540}:{sh_raid_first:500});
 a.deepEqual(raids({source,level},{sh_raided_again:40}).flags,{sh_raided_again:40});
 raidCases+=3;
}
const loss=parse('events/sihai_external.txt').find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.31')[2];
const chain=get(loss,'immediate');
a.deepEqual(chain.map(([,,b])=>b.some(([k])=>k==='sh_record_raids')),[false,false,true,false]);
a.equal(get(get(get(chain[2][2],'limit'),'NOT'),'has_country_flag'),'sh_hit_raid');
a.equal(get(get(chain[2][2],'set_timed_country_flag'),'days'),'180');
a.equal(get(get(get(chain[0][2],'limit'),'NOT'),'has_communications'),'from');
const keys=['active','peer','known','seen','exposed','watching','paired','already'];
for(let i=0;i<256;i++){
 const state=Object.fromEntries(keys.map((k,j)=>[k,!!(i&(1<<j))]));
 const flags={'sh_case@Q':22,'sh_helped@Q':44,'sh_helped@P':33,'sh_two_prompt@P':77};
 if(state.watching)flags.sh_watch=555;
 if(state.paired)flags['sh_case@P']=555;
 if(state.already)flags['sh_burned@P']=42;
 const r=perform('sh_record_exposure',{...state,flags});
 const want={...flags};
 if(i===127){want['sh_burned@P']=1080;delete want['sh_helped@P'];delete want['sh_two_prompt@P']}
 a.deepEqual(r.flags,want);
}
for(let i=0;i<256;i++){
 const state=Object.fromEntries(keys.map((k,j)=>[k,!!(i&(1<<j))]));
 const flags={'sh_listener@Q':360,'sh_helped@Q':44,'sh_helped@P':33,'sh_two_prompt@P':77,'sh_case@P':2};
 if(state.watching)flags.sh_listening=356;
 if(state.paired)flags['sh_listener@P']=350;
 if(state.already)flags['sh_burned@P']=42;
 const r=perform('sh_record_exposure',{...state,flags}),want={...flags};
 if(i===127){want['sh_burned@P']=1080;delete want['sh_helped@P'];delete want['sh_two_prompt@P'];}
 a.deepEqual(r.flags,want);
}
a.equal(get(get(trig,'sh_no_reentry'),'OR').length,2);
a.equal(get(get(get(trig,'sh_sensitive_link'),'OR'),'sh_no_reentry')[0][2],'$PEER$');
const v={mid:2300,end:2400,room:true,energy:true,minerals:true,rivals:1,level:4,nomad:false,treaties:true,cover:false,open:true,civics:[],history:[]};
const outcomes=[];
for(const year of [2220,2315,2420])for(const culture of ['is_militarist','is_pacifist','is_hive_empire','is_machine_empire']){
 const f=history=>weights({...v,year,character:[culture],history});
 const before=f([]),after=f(['sh_raided_again']);
 a.deepEqual(before,f(['sh_raid_first']));
 a(after.scout<before.scout&&after.home>before.home&&after.hold>0);
 outcomes.push({year,culture,before,after});
}
console.log(JSON.stringify({scope:'Offline effects, assuming the .31 loss gate already passed. No simulated dispatch. Annual weights after danger clears.',raidCases,exposureCases:256,deferredExposureCases:256,outcomes},null,2));
