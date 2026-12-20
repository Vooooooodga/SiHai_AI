'use strict';
// Walk the shipped scope tree. These are controlled inputs, not a visibility model.
const a=require('node:assert/strict'),{get,parse}=require('./syntax.cjs');
const triggers=parse('common/scripted_triggers/sihai_warning.txt');
const offer=get(parse('common/scripted_effects/sihai_warning.txt'),'sh_offer_warning');
const route=get(get(offer,'if'),'random_relation');
a.deepEqual(get(route,'limit'),[['sh_warning_link','=','yes']]);
const changes=get(route,'weights').filter(([k,,v])=>k==='modifier'&&JSON.stringify(v).includes('sh_gate_at_risk'));
a.equal(changes.length,1);
const added=changes[0][2];
a.equal(get(added,'factor'),'2');
a.deepEqual(get(added,'root'),[['is_difficulty','>','3']]);
a.deepEqual(get(added,'OR'),[['sh_gate_at_risk','=','yes'],['sh_near_clash','=','yes']]);
const gate=get(triggers,'sh_gate_at_risk'),clash=get(triggers,'sh_near_clash');
const local=get(clash,'any_controlled_fleet');
const foreign=get(get(local,'solar_system'),'any_fleet_in_system');
for(const f of [local,foreign])a.deepEqual(f.slice(0,2),[['is_in_sensor_range_of_country','=','root'],['is_cloaked','=','no']]);
a.deepEqual(get(gate,'any_owned_megastructure').map(x=>x[0]),['exists','solar_system','is_megastructure_type']);
const and=(xs,state)=>xs.every(x=>test(x,state));
function test([k,op,v],s){
 a.equal(op,'=');
 switch(k){
 case 'exists':a(['from','solar_system'].includes(v));return s[v]!=null;
 case 'from':case 'solar_system':return and(v,s[k]);
 case 'any_controlled_fleet':case 'any_fleet_in_system':case 'any_owned_megastructure':return s[k].some(x=>and(v,x));
 case 'is_country_type':case 'is_megastructure_type':case 'is_within_borders_of':case 'is_owned_by':
 case 'is_ship_class':case 'is_cloaked':case 'is_in_sensor_range_of_country':
  a(Object.hasOwn(s,k),k);return s[k]===v;
 default:throw Error(k);
 }
}
let eligible=0,muted=0,double=0;
const records=1<<16;
for(let i=0;i<records;i++){
 const b=n=>Boolean(i&(1<<n)),seen=n=>b(n)?'root':'outside',ship=n=>b(n)?'shipclass_military':'civilian';
 const attack={is_in_sensor_range_of_country:seen(11),is_cloaked:b(12)?'no':'yes',is_owned_by:b(13)?'from':'other',is_ship_class:ship(14)};
 const partner={is_in_sensor_range_of_country:seen(5),is_cloaked:b(6)?'no':'yes',is_owned_by:b(7)?'prev':'other',
  is_within_borders_of:b(8)?'root':'elsewhere',is_ship_class:ship(9),solar_system:{any_fleet_in_system:b(10)?[attack]:[]}};
 const mega={solar_system:{is_in_sensor_range_of_country:seen(2),is_within_borders_of:b(3)?'prevprev':'elsewhere'},
  is_megastructure_type:b(4)?'lgate_base':'another'};
 const env={from:b(0)?{is_country_type:b(1)?'gray_goo':'awakened_marauders'}:null,
  any_owned_megastructure:[mega],any_controlled_fleet:[partner]};
 const g=and(gate,env),c=and(clash,env);
 a.equal(g,(i&31)===31);
 a.equal(c,(i&0x7fe1)===0x7fe1);
 if(b(15)&&(g||c))eligible++;
 else muted++;
 if(b(15)&&g&&c)double++;
}
console.log(JSON.stringify({records,eligible,muted,double,scope:'One conditional weight factor only. Hostile type already identified. Synthetic trigger cases, not simulation days or battle results.'},null,2));
