'use strict';
// Optional. Only game labels, ranges and validation counts are included in the result.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {parse,get,read}=require('../../lab/syntax.cjs');
const game=process.argv[2],docs=process.argv[3];a(game&&docs);
function take(...args){const f=path.join(...args);a(fs.lstatSync(f).isFile());return fs.readFileSync(f,'utf8').replace(/^\uFEFF/,'').replaceAll('\r','')}
const defs=take(game,'common/defines/00_defines.txt');
const rules=take(game,'common/gamesetup_settings/gamesetup_settings.txt');
const defsRange=id=>['MIN','DEFAULT','MAX'].map(k=>Number(defs.match(new RegExp('\\b'+id+'_'+k+'\\s*=\\s*(\\d+)'))[1]));
const abundance=defsRange('RESOURCE_ABUNDANCE'),guaranteed=defsRange('GUARANTEED_COLONIES');
a.deepEqual(abundance,[0,2,5]);a.deepEqual(guaranteed,[0,2,2]);
const settings='galaxy_size galaxy_shape num_hyperlanes num_empires num_guaranteed_colonies colonizable_planet_odds resource_abundance num_advanced_empires num_fallen_empires num_marauder_empires num_nomad_empires difficulty scaling crises'.split(' ');
for(const k of settings)a(new RegExp('setting\\s*=\\s*'+k+'\\b').test(rules),k);
const maps=['tiny','small','medium','large','huge'].map((key,i)=>{
 const source=take(game,'map/setup_scenarios/'+key+'.txt').replace(/#.*/g,'');
 const value=s=>Number(source.match(new RegExp('\\b'+s+'\\s*=\\s*([\\d.]+)'))[1]);
 const range=s=>source.match(new RegExp('\\b'+s+'\\s*=\\s*\\{\\s*min\\s*=\\s*([\\d.]+)\\s*max\\s*=\\s*([\\d.]+)')).slice(1).map(Number);
 const shapes=Array.from(source.matchAll(/supports_shape\s*=\s*(\w+)/g),m=>m[1]);
 const data={key,stars:value('num_stars'),normal:value('num_empire_default'),ai:range('num_empires'),lanes:range('num_hyperlanes'),laneDefault:value('num_hyperlanes_default'),worlds:value('colonizable_planet_odds'),crisis:value('crisis_strength'),shapes};
 a.equal(data.stars,(i+1)*200);a.deepEqual(data.lanes,[.5,3]);a(data.shapes.includes('elliptical'));a.equal(data.worlds,1);
 return data
});
const docsOf=k=>take(docs,k+'.log');
const trig=docsOf('triggers'),effects=docsOf('effects'),scope=docsOf('scopes');
const official=take(game,'common/on_actions/00_on_actions.txt').split('\n');
const callbacks={};
for(const k of 'on_yearly_pulse_country on_monthly_pulse_country on_building_mining_station on_ruler_removed on_commercial_pact_broken on_fleet_detected on_branch_office_established on_branch_office_closed'.split(' ')){
 const n=official.findIndex(s=>s.startsWith(k+' ='));a(n>=0,k);callbacks[k]=n+1;
}
a(/construction ship/i.test(official.slice(callbacks.on_building_mining_station-6,callbacks.on_building_mining_station-1).join(' ')));
const expects={
 country:'has_communications has_closed_borders can_control_access_for has_research_agreement has_commercial_pact has_non_aggression_pact can_set_policy can_change_policy has_policy_flag any_owned_starbase any_owned_colony count_neighbor_country any_relation is_harming_relations_with',
 galactic_object:'count_neighbor_system has_access_fleet has_owner is_in_sensor_range_of_country is_surveyed is_within_borders_of any_system_planet',
 planet:'is_in_sensor_range_of_country is_surveyed has_orbital_station has_deposit_for num_minerals',
 fleet:'is_in_sensor_range_of_country is_cloaked is_disabled is_ship_class'
};
function supports(text,k,where){
 const block=text.split('\n\n').find(x=>x.startsWith(k+' - '));a(block&&block.split('\n').some(s=>s.startsWith('Supported Scopes:')&&s.split(' ').includes(where)),k+' / '+where)
}
for(const [where,list] of Object.entries(expects))for(const k of list.split(' '))supports(trig,k,where);
for(const k of ['set_policy','set_closed_borders','random_relation','country_event'])supports(effects,k,'country');
for(const s of ['starbase','colony','fleet'])supports(scope,'solar_system',s);
const settingsBlock=trig.split('\n\n').find(x=>x.startsWith('check_galaxy_setup_value -'));
a(!settingsBlock.includes('resource_abundance'));
const policies=take(game,'common/policies/00_policies.txt');
const stances=['cooperative','expansionist','mercantile'].map(x=>'diplo_stance_'+x);
for(const k of stances)a(policies.includes('name = "'+k+'"'));
const border=take(game,'common/diplomatic_actions/00_actions.txt').split('action_open_borders = {')[1].split('action_close_borders = {')[0];
a(border.includes('auto_accepted = yes'));a(border.includes('has_borders_trigger'));
const bases=fs.readdirSync(path.join(game,'common/ai_budget')).filter(n=>n.endsWith('.txt')).map(n=>take(game,'common/ai_budget',n)).join('\n').replace(/#.*/g,'');
for(const [, ,b] of parse('common/ai_budget/sihai_landscape.txt'))a(new RegExp('resource\\s*=\\s*'+get(b,'resource')+'\\s+type\\s*=\\s*expenditure\\s+category\\s*=\\s*stations').test(bases));
const source=['common/scripted_triggers/sihai_landscape.txt','events/sihai_landscape.txt','common/ai_budget/sihai_landscape.txt','events/sihai_accord.txt','common/scripted_effects/sihai_accord.txt','common/scripted_triggers/sihai_accord.txt'].map(read).join('\n');
a(!/\b(check_galaxy_setup_value|resource_abundance|galaxy_size|every_system|every_country|every_neighbor_system)\b/.test(source));
const years=Number(defs.match(/\bPOLICY_YEARS\s*=\s*(\d+)/)[1]);a.equal(years,10);
for(const [key,from] of Object.entries({on_fleet_detected:'Fleet',on_branch_office_established:'Country',on_branch_office_closed:'Country'})){
 const n=callbacks[key],description=official.slice(n-4,n-1).join(' ');
 a(new RegExp('from\\s*=\\s*'+from,'i').test(description),key);
 if(key==='on_fleet_detected')a(/This\s*=\s*Country/i.test(description))
}
const accord=get(parse('common/scripted_triggers/sihai_accord.txt'),'sh_market_stance');
a.equal(get(accord,'has_policy_flag'),'diplo_stance_expansionist');
a.equal(get(accord,'can_change_policy'),'diplomatic_stance');
a.equal(get(get(accord,'can_set_policy'),'option'),'diplo_stance_mercantile');
a.equal(get(get(parse('common/scripted_triggers/sihai_choice.txt'),'sh_partnership_live'),'has_policy_flag'),'diplo_stance_cooperative');
const memory={};
for(const [path,flags] of Object.entries({'events/sihai_choice.txt':['open_trade'],'events/sihai_plan.txt':['office_added','office_lost'],'events/sihai_accord.txt':['science_twice@from'],'common/scripted_effects/sihai_accord.txt':['study_rest@prev','study_pending']})){
 for(const flag of flags)memory[flag]=Number(read(path).match(new RegExp('flag = sh_'+flag+' days = (\\d+)'))[1]);
}
a.deepEqual(Object.values(memory),[720,540,540,450,540,125]);
console.log(JSON.stringify({scope:'Static declarations and scope comments for 4.6.2. No runtime claim about cooldown, visibility or event delivery.',years,memory,abundance,maps,callbacks,expects,stances},null,2));
