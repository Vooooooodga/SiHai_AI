'use strict';
// Read only Sihai's own gameplay scripts. Native predicates are supplied as proxies.
// A reference is not proof of reachability or a count of unique decisions.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {base,read,parse,get}=require('../../lab/syntax.cjs');
const {weights}=require('../../lab/phase.cjs');
const authority='is_democratic_authority is_oligarchic_authority is_dictatorial_authority is_imperial_authority is_megacorp is_hive_empire is_machine_empire'.split(' ');
const ethics='is_pacifist is_militarist is_xenophile is_xenophobe is_authoritarian is_egalitarian is_materialist is_spiritualist'.split(' ');
const selected=new Set([...authority,...ethics,...'is_gestalt is_homicidal is_unfriendly is_genocidal_infernal is_worker_coop_empire is_nomadic country_uses_bio_ships is_robotic has_encountered_other_species has_citizenship_type has_trait has_civic has_valid_civic has_active_tradition has_tradition has_ethic has_authority has_origin has_ascension_perk has_menace_perk has_advanced_authority on_post_government_changed on_country_ethos_changed on_tradition_picked on_election_started on_election_ended has_election_type'.split(' ')]);
function files(d){
 return fs.readdirSync(path.join(base,d),{withFileTypes:true}).flatMap(e=>{
   const p=d+'/'+e.name;
   return e.isDirectory()?files(p):e.isFile()&&p.endsWith('.txt')?[p]:[];
 });
}
const inputs=[...files('common'),...files('events')].sort();
const refs={};
for (const file of inputs){
 const lines=read(file).split(/\r?\n/);
 lines.forEach((line,i)=>{
   const clean=line.replace(/"[^"]*"/g,'').replace(/#.*/,'');
   for(const [,key,value] of clean.matchAll(/\b(\w+)\s*=\s*([\w.]+|\{)/g)){
     if(!selected.has(key)&&!/^is_fanatic_|^is_absolute_/.test(key))continue;
     (refs[key]??=[]).push({file,line:i+1,value});
   }
 });
}
assert(authority.concat(ethics).every(k=>refs[k]?.length));
const distinct=k=>[...new Set((refs[k]||[]).map(v=>v.value))].sort();
assert.deepEqual(distinct('has_trait'),['trait_agrarian','trait_hive_mind','trait_industrious','trait_ingenious']);
assert.deepEqual(distinct('has_valid_civic'),['civic_fanatic_purifiers','civic_hive_devouring_swarm','civic_inwards_perfection','civic_machine_assimilator','civic_machine_servitor','civic_parliamentary_system','civic_private_prospectors','civic_shadow_council']);
assert.deepEqual(distinct('has_civic'),['civic_machine_terminator']);
assert.deepEqual(distinct('has_tradition'),['tr_mercantile_adaptive_economic_policies','tr_mercantile_adopt']);
assert.deepEqual(distinct('has_active_tradition'),['tr_cloning_adopt','tr_cloning_finish','tr_cybernetics_adopt','tr_cybernetics_assimilator_adopt','tr_cybernetics_assimilator_finish','tr_cybernetics_finish','tr_genetics_adopt','tr_genetics_finish','tr_modularity_adopt','tr_modularity_finish','tr_mutation_adopt','tr_mutation_finish','tr_nanotech_1','tr_nanotech_adopt','tr_nanotech_finish','tr_psionics_adopt','tr_psionics_finish','tr_psionics_shroud_adopt','tr_psionics_shroud_finish','tr_purity_adopt','tr_purity_finish','tr_synthetics_adopt','tr_synthetics_finish','tr_virtuality_adopt','tr_virtuality_finish']);
assert(ethics.every(k=>refs[k.replace(/^is_/,'is_fanatic_')]?.length));
assert(!Object.keys(refs).some(k=>/^is_absolute_/.test(k)));
const absent=['has_ascension_perk','has_menace_perk','has_advanced_authority','has_origin','has_authority','has_ethic'];
assert(absent.every(k=>!refs[k]));
// Evaluate exactly the local speaker guard. Only the native flags are stubbed.
const gate=get(parse('common/scripted_triggers/sihai.txt'),'sh_speaker');
function speaker(p={}){
 const flags={sh_active:true,is_subject:false,is_homicidal:false,is_nomadic:false,...p};
 function test([k,op,v]){
   assert.equal(op,'=');
   if(k==='NOT')return !v.every(test);
   if(k==='has_valid_civic')return (flags.civics||[]).includes(v);
   assert(typeof flags[k]==='boolean'&&['yes','no'].includes(v));
   return flags[k]===(v==='yes');
 }
 return gate.every(test);
}
const eligibility={};
for(const flag of ['sh_active','is_subject','is_homicidal','is_nomadic','inward']){
 const patch=flag==='inward'?{civics:['civic_inwards_perfection']}:{[flag]:flag!=='sh_active'};
 eligibility[flag]=speaker(patch);assert.equal(eligibility[flag],false);
}
assert(speaker());
const defaults={mid:2300,end:2400,room:true,energy:true,minerals:true,treaties:true,cover:false,
 rivals:1,level:4,nomad:false,open:true,history:[],civics:[]};
function annual(year,character,opts={}){
 const open=speaker(opts);
 return weights({...defaults,year,character,...opts,open});
}
const comparisons=[];
for(const year of [2220,2315,2420]){
 // The two pairs have the same broad flags under 4.6.2 native predicates.
 // Pass narrow inputs and infer the broad predicate. No full empire generation.
 // Proxy for common/scripted_triggers/00_scripted_triggers.txt:1681-1792.
 const oligarchy=(...traits)=>annual(year,['is_oligarchic_authority',...traits.map(t=>{
   const key='is_'+t.replace(/^(fanatic|absolute)_/,'');
   assert(ethics.includes(key));return "is_"+t;
 })]);
 const x=oligarchy('fanatic_materialist','xenophile'),y=oligarchy('materialist','fanatic_xenophile');
 assert(x.scout>y.scout&&x.bridge<y.bridge);
 assert.deepEqual(x,oligarchy('absolute_materialist','xenophile'));
 assert.deepEqual(y,oligarchy('materialist','absolute_xenophile'));
 const other=oligarchy('fanatic_materialist','xenophobe');
 assert(other.bridge<x.bridge);
 const closed=['is_oligarchic_authority','is_pacifist','is_xenophobe'];
 const baseline=annual(year,closed,{treaties:false});
 const inward=annual(year,closed,{treaties:false,civics:['civic_inwards_perfection']});
 assert(inward.home>baseline.home&&inward.bridge===0&&baseline.bridge===0);
 const blocked=annual(year,['is_hive_empire'],{is_homicidal:true});
 assert(blocked.bridge===0);
 comparisons.push({year,fanatic_materialist_xenophile:x,materialist_fanatic_xenophile:y,fanatic_materialist_xenophobe:other,
   pacifist_xenophobe_no_pacts:baseline,inward_no_pacts:inward,homicidal_hive_gate_probe:blocked});
}
console.log(JSON.stringify({scope:'Static direct references and offline proxy cases only',
 files:inputs.length,authority,ethics,absent,speaker_default:speaker(),speaker_exclusions:eligibility,
 comparisons,refs},null,2));
