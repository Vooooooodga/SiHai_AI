'use strict';
// Optional local index. Only names, line numbers and counts leave the game directory.
const a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {parse,get,read}=require('../../lab/syntax.cjs');
a(process.argv[2]&&process.argv[3],'Use node experiments/mandate/native.cjs GAME SCRIPT_DOCUMENTATION');
const root=path.join(process.argv[2],'common'),docs=process.argv[3];
const take=f=>{a(fs.lstatSync(f).isFile());return fs.readFileSync(f,'utf8').replace(/^\uFEFF/,'').replaceAll('\r','')};
const dir=d=>fs.readdirSync(path.join(root,d),{recursive:true}).sort().filter(n=>n.endsWith('.txt')).map(n=>[d+'/'+n,take(path.join(root,d,n))]);
const names=(d)=>new Set(dir(d).flatMap(([,src])=>[...src.matchAll(/^\s*([a-zA-Z_][\w.]*)\s*=\s*\{/gm)].map(m=>m[1])));
const items=(t,k)=>t.flatMap(([n,,v])=>[...(n===k?[v]:[]),...(Array.isArray(v)?items(v,k):[])]);
const has=(set,k)=>a(set.has(k),k);
const plan=parse('common/scripted_triggers/sihai_plan.txt'),ef=parse('common/scripted_effects/sihai_plan.txt'),ev=parse('events/sihai_plan.txt');
const on=parse('common/on_actions/sihai_plan.txt'),budget=parse('common/ai_budget/sihai_plan.txt'),economic=parse('common/economic_plans/sihai.txt');
const onText=take(path.join(root,'on_actions/00_on_actions.txt')).split('\n');
const hooks={};
for(const [k] of [...on,['on_yearly_pulse_country']]){
 const n=onText.findIndex(s=>s.startsWith(k+' ='));a(n>=0,k);hooks[k]=n+1;
}
const econ=dir('economic_plans'),tiers=[];
for(const [k,,body] of economic){
 const match=econ.filter(([,s])=>new RegExp('^'+k+'\\s*=','m').test(s));a.equal(match.length,1,k);tiers.push(k);
 for(const [,,sub] of body)for(const [,s] of econ)a(!s.includes(get(sub,'set_name')));
}
const doc=econ.find(([f])=>f.endsWith('00_example.txt'))[1];
for(const t of ['additive','focus','set_name'])a(doc.includes(t));
const combos=new Set();
for(const [,raw] of dir('ai_budget')){
 const s=raw.replace(/#.*/g,'');
 for(const m of s.matchAll(/\bresource\s*=\s*(\w+)\s+type\s*=\s*expenditure\s+category\s*=\s*(\w+)/g))combos.add(m[1]+'/'+m[2]);
}
const spending=budget.map(([,,v])=>get(v,'resource')+'/'+get(v,'category'));
for(const key of spending)has(combos,key);
const ids={};
for(const [k,d] of Object.entries({has_trait:'traits',has_valid_civic:'governments/civics',has_active_tradition:'traditions',has_technology:'technology',can_work_specific_job:'pop_jobs',num_free_districts:'districts'})){
 const list=names(d);ids[k]=[...new Set(items([...plan,...ev,...ef],k).map(v=>typeof v==='string'?v:get(v,'type')))].sort();
 for(const n of ids[k])has(list,n)
}
const triggers=take(path.join(docs,'triggers.log')),scope=take(path.join(docs,'scopes.log'));
const documented=new Set([...triggers.matchAll(/^(\w+) - /gm)].map(m=>m[1]));
const script=names('scripted_triggers');
const entries=(tree)=>tree.flatMap(([k,,v])=>[k,...(Array.isArray(v)?entries(v):[])]);
const native=new Set(),scripted=new Set();
const skip=new Set('AND OR NOT NOR limit always root owner ruler planet from solar_system type amount resource value who intel category PEER'.split(' '));
for(const k of new Set(entries(plan).concat(entries(items(ev,'trigger').flat()),entries(items(ef,'limit').flat()),entries(items(ev,'limit').flat()),entries(items(budget,'potential').flat())))){
 if(skip.has(k)||k.startsWith('sh_'))continue;
 if(documented.has(k))native.add(k);
 else{has(script,k);scripted.add(k)}
}
for(const [k,from,to] of [['ruler','country','leader'],['pop_faction','leader','pop_faction'],['owner','agreement','country'],['owner','leader','country'],['owner','colony','country'],['solar_system','fleet','galactic_object']]){
 const block=scope.split('\n\n').find(x=>x.startsWith(k+' - '));
 a(block&&block.includes(from)&&block.includes('Output Scope: '+to),k);
}
for(const k of ['has_intel','relative_power','is_at_war','has_election_type','has_country_flag','has_technology','num_commercial_pacts','num_research_agreements','has_agenda_selected','has_potential_claims','has_federation','off_war_exhaustion_sum','def_war_exhaustion_sum']){
 const block=triggers.split('\n\n').find(x=>x.startsWith(k+' - '));
 a(block&&block.includes('country'),k);
}
const mods=fs.readdirSync(path.join(__dirname,'../../mod/sihai/common'),{recursive:true}).filter(s=>s.endsWith('.txt'));
const all=mods.map(s=>read('common/'+s)).join('\n');
for(const n of new Set(entries([...plan,...ev,...ef,...budget,...economic]).filter(k=>k.startsWith('sh_')))){
 a.equal([...all.matchAll(new RegExp('^'+n+'\\s*=\\s*\\{','gm'))].length,1,n)
}
console.log(JSON.stringify({scope:'Local 4.6.2 name and reference audit. Does not prove scheduling, scopes at runtime or effect.',tiers,hooks,spending,ids,native:[...native].sort(),scripted:[...scripted].sort()},null,2));
