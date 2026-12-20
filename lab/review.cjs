'use strict';
const {parse,base,get,read}=require('./syntax.cjs');
const fs=require('node:fs'),assert=require('node:assert/strict');
const outer=parse('../sihai.mod');
assert.deepEqual(outer.slice(0,-1),parse('descriptor.mod'));
assert.equal(get(outer,'path'),'"mod/sihai"');
const files=fs.readdirSync(base,{recursive:true}).filter(f=>f.endsWith('.txt')).sort();
const rows=(tree,key)=>tree.flatMap(([k,o,v])=>[...(k===key?[v]:[]),...(Array.isArray(v)?rows(v,key):[])]);
const tree=files.flatMap(parse);
const combined=files.map(read).join('\n');
assert(!/shlab|qa_|replace_path/i.test(combined));
const blocked=['every_country','random_country','add_resource','set_resource','add_modifier','add_intel','add_intel_report','set_policy_cooldown','reset_policy_cooldowns','declare_war','remove_envoys_to','add_opinion_modifier','transfer_resources_to_empire','add_spy_network_level','create_espionage_asset','establish_communications','establish_communications_no_message'];
for(const x of blocked)assert.equal(rows(tree,x).length,0,x);
const ev=tree.filter(([k])=>k.endsWith('_event'));
const ids=new Set(ev.map(([,,v])=>get(v,'id')));
assert.equal(ids.size,ev.length);
for (const [,,v] of ev) {
 assert.equal(get(v,'hide_window'),'yes');
 assert.equal(get(v,'is_triggered_only'),'yes');
 get(v,'trigger');
}
for(const id of rows(tree,'id'))assert(ids.has(id));
for (const lst of rows(tree,'events')) for(const [id] of lst)assert(ids.has(id));
const policies=rows(tree,'set_policy');
for (const change of policies)assert.equal(get(change,'cooldown'),'yes');
const stanceCalls=rows(tree,'sh_execute_stance').filter(v=>v!==get(tree,'sh_execute_stance'));
assert.deepEqual(stanceCalls.map(x=>get(x,'STANCE')).sort(),['diplo_stance_cooperative','diplo_stance_expansionist','diplo_stance_mercantile']);
const dynamic=policies.filter(x=>get(x,'option')==='$STANCE$');
assert.equal(dynamic.length,1);assert.equal(get(dynamic[0],'policy'),'diplomatic_stance');
assert.equal(get(get(tree,'sh_execute_stance'),'set_policy'),dynamic[0]);
assert.deepEqual(policies.filter(x=>!dynamic.includes(x)).map(x=>get(x,'option')).sort(),['defense_platform_reinforced_plating','defense_platform_standard','diplo_stance_cooperative','economic_policy_balanced','economic_policy_military','refugees_allowed','strike_wing_fleet_doctrine','trade_policy_consumer_goods']);
assert.equal(get(get(tree,'sh_machine'),'is_ai'),'yes');
assert.equal(get(get(tree,'sh_machine'),'is_multiplayer'),'no');
assert.equal(get(get(tree,'sh_machine'),'is_country_type'),'default');
for(const key of ['sh_contact','sh_approach','sh_link'])for(const t of ['has_resource','has_monthly_income','fleet_power','export_trigger_value_to_variable'])assert.equal(rows(get(tree,key),t).length,0,key);
for(const [flag,n] of Object.entries({sh_out:360,sh_asking:45,sh_watch:555,sh_pace:90,sh_spent:720,'sh_decline@root':720})){
 const items=rows(tree,'set_timed_country_flag').filter(x=>get(x,'flag')===flag);
 assert(items.length&&items.every(x=>+get(x,'days')===n),flag);
}
const details={files,ids:[...ids],blocked,policies};
const s=require('./strength.cjs'), eco=require('./economy.cjs'), cfg=require('./settings.cjs');
const v=(ratio,reach=1)=>({owner:'A',other:'B',fleet:{ratio,day:0,visible:true,confidence:1},reach,dependence:.5,support:0})
const probe=(view,conf={},edit={})=>s.step(null,{...eco({day:0,prior:.06}),...edit},cfg({independent:false,...conf}),view)
const table=[]
for(let ratio of [.25,1,4])for(let reach of [.1,1]){
 const out=probe(v(ratio,reach));assert.equal(out.status,'ok')
 assert(Math.abs(out.p-.06)<1e-9)
 table.push({ratio,reach,p:out.p,advice:out.choice.first,covertNet:out.rows.at(-1).net})
}
assert.equal(probe(v(.25)).choice.first,'network')
assert.equal(probe(v(4)).choice.first,'market')
assert.equal(probe(v(4,.1)).choice.first,'network')
assert.equal(probe({...v(4),support:1}).choice.first,'network')
assert.equal(probe(v(.25),{authorised:false}).choice.first,'market')
assert.equal(probe(v(1),{},{playerOwned:true}).status,'excluded')
assert.equal(probe({...v(1),owner:'C'}).status,'invalid_view')
assert.equal(probe(v(.25),{independent:true}).choice.first,'ask')
assert.deepEqual(probe({...v(1),fleet:{visible:false,ratio:4}}),probe({...v(1),fleet:{visible:false,ratio:.25}}))
assert.deepEqual(s.estimate(v(4).fleet,720),s.estimate(null,720))
assert.equal(s.estimate(v(4).fleet,180).ratio,2)
console.log(JSON.stringify({mode:'Offline only. Native file structure, guard and timer assertions. No engine execution.',details,table},null,2))
