'use strict';
// Parse the actual fleet predicates. Inputs represent the scope at one instant.
// No attempts to emulate sensors, hidden navigation or pathfinding.
const {get,parse}=require('./syntax.cjs'),a=require('node:assert/strict');
const local=parse('common/scripted_triggers/sihai_local.txt');
const target=get(local,'sh_local_contact'),patrol=get(local,'sh_ready_patrol');
const filter=get(get(get(get(get(parse('common/scripted_effects/sihai_local.txt'),'sh_sample_edge'),'if'),'from'),'random_controlled_fleet'),'limit');
a.deepEqual(filter,[['sh_local_contact','=','yes']]);
a.deepEqual(target.slice(0,2),[['is_in_sensor_range_of_country','=','root'],['is_cloaked','=','no']]);
const truth=(xs,s)=>xs.every(function check([k,o,v]){
 const b=t=>{a.ok(Object.hasOwn(s,t),t);return s[t]};
 if(k==='is_in_sensor_range_of_country'){a.equal(v,'root');return b('visible')}
 if(k==='is_cloaked'){a.equal(v,'no');return !b('cloaked')}
 if(k==='is_ship_class'){a.equal(v,'shipclass_military');return b('military')}
 if(k==='is_owned_by'){a.equal(v,'root');return b('own')}
 if(k==='is_disabled'||k==='is_in_combat'||k==='is_fleet_idle')return b(k)===(v==='yes');
 if(k==='exists')return b(v);
 if(k==='fleet_power'){a.equal(o,'>');return b('power')>+v}
 if(k==='solar_system')return v.every(check);
 if(k==='OR')return v.some(check);
 if(k==='is_within_borders_of'){a.equal(v,'root');return b('inside')}
 if(k==='any_neighbor_system'){a.deepEqual(v,[['is_within_borders_of','=','root']]);return b('next')}
 if(k==='is_same_value'||k==='has_hyperlane_to'){a.equal(v,'event_target:sh_edge');return b(k)}
 throw Error(k);
});
const make=(m,keys)=>Object.fromEntries(keys.map((k,i)=>[k,Boolean((m>>i)&1)]));
let contacts=0,ownCases=0,pairs=0;
for(let m=0;m<64;m++){
 const view=make(m,['visible','cloaked','military','solar_system','inside','next']);
 const probe=truth(target,view);
 a.equal(probe,view.visible&&!view.cloaked&&view.military&&view.solar_system&&(view.inside||view.next));
 contacts++;
 if(!view.visible||view.cloaked)for(let j=0;j<16;j++){
   const hidden={...view,...make(j,['military','solar_system','inside','next']),orders:j,power:999999*j,stock:123*j};
   a.equal(truth(target,hidden),probe);pairs++;
 }
}
for(let m=0;m<1024;m++)for(const power of [0,50,50.01,800]){
 const view={...make(m,['own','military','solar_system','is_disabled','is_in_combat','is_fleet_idle','event_target:sh_edge','inside','is_same_value','has_hyperlane_to']),power};
 a.equal(truth(patrol,view),view.own&&view.military&&view.solar_system&&!view.is_disabled&&!view.is_in_combat&&view.is_fleet_idle&&power>50&&view['event_target:sh_edge']&&view.inside&&(view.is_same_value||view.has_hyperlane_to));
 ownCases++;
}
const scheduled=get(get(get(parse('common/scripted_effects/sihai_local.txt'),'sh_border_review'),'if'),'country_event');
a.equal(get(scheduled,'id'),'sihaiwater.50');a.equal(+get(scheduled,'days'),30);
const ev=get(parse('events/sihai_local.txt'),'country_event');
a.equal(get(get(ev,'immediate'),'sh_sample_edge'),'yes');
a(!JSON.stringify(ev).includes('sh_border_review'));
console.log(JSON.stringify({scope:'Offline predicate subset; observer and target legal qualification assumed',contacts,ownCases,pairs},null,2));
