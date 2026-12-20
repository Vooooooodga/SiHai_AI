"use strict";
// Restricted text parser for the EXACT declarative subset in this package.
// It rejects unhandled conditions. This is not the Stellaris game engine.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const base=path.resolve(__dirname,"..","mod","sihai_l4");
const read=file=>fs.readFileSync(path.join(base,file),"utf8");
const get=(a,k)=>{const r=a.filter(t=>t[0]===k);assert.equal(r.length,1,k);return r[0][2]};
function parse(file){
 const ts=read(file).replace(/#.*/g,"").match(/"[^"]*"|[{}=<>]|[^\s{}=<>]+/g);
 let n=0;
 function group(isBlock){
  const out=[];
  while(n<ts.length&&ts[n]!=="}"){
    const k=ts[n++];
    if(!["=","<",">"].includes(ts[n])){out.push([k,"literal",k]);continue}
    const op=ts[n++],v=ts[n++];
    assert.ok(v&&v!=="}");
    out.push([k,op,v==="{"?group(true):v]);
  }
  if(isBlock)assert.equal(ts[n++],"}");
  return out;
 }
 const tree=group(false);assert.equal(n,ts.length);return tree;
}
const outer=parse('../sihai_l4.mod');
assert.deepEqual(outer.slice(0,-1),parse('descriptor.mod'));
assert.equal(get(outer,'path'),'"mod/sihai_l4"')
const actions=parse('common/on_actions/sihai_l4_actions.txt');
const triggers=parse('common/scripted_triggers/sihai_l4_checks.txt');
const events=parse('events/sihai_l4_events.txt');
const budget=get(parse('common/ai_budget/sihai_l4_trade.txt'),'sihai_l4_trade_contingency');
const scripts=new Map(events.filter(t=>t[0]==='country_event').map(t=>[get(t[2],'id'),t[2]]))
const E=i=>scripts.get('sihaifour.'+i);
const rows=(tree,key)=>tree.flatMap(([k,o,v])=>[...(k===key?[v]:[]),...(Array.isArray(v)?rows(v,key):[])]);
assert.equal(scripts.size,4)
for(const [name,,v] of actions){
 assert(['on_game_start_country','on_commercial_pact_broken'].includes(name));
 for(const [e] of get(v,'events'))assert(scripts.has(e))
}
for(let i=1;i<=4;i++){
 const e=E(i)
 assert.equal(get(e,'is_triggered_only'),'yes')
 assert.equal(get(e,'hide_window'),'yes')
 for(const k of ['every_country','random_country','add_resource','add_intel','add_intel_report','declare_war','remove_envoys_to','add_opinion_modifier'])assert.equal(rows(e,k).length,0)
}
assert.deepEqual(rows(E(2),'country_event').map(t=>[get(t,'id'),+get(t,'days')]),[['sihaifour.3',1],['sihaifour.3',61]])
const d=rows(E(3),'country_event');assert.equal(d.length,1);assert.equal(get(d[0],'id'),'sihaifour.4');assert.equal(get(d[0],'days'),'30');assert.equal(get(get(d[0],'scopes'),'from'),'root')
const contact=get(triggers,'sihai_l4_contact')
for(const k of ['has_resource','has_monthly_income'])assert.equal(rows(contact,k).length+rows(get(E(3),'immediate'),k).length,0)
assert.equal(rows(contact,'has_intel').length,1)
for(const [k,days] of Object.entries({out:360,pace:90,pending:45,'wait@prev':45,'declined@root':720,tight:180,spare:180,loss:720,acute:360})){
 const found=rows(events,'set_timed_country_flag').filter(t=>get(t,'flag')==='sihai_l4_'+k)
 assert(found.length&&found.every(t=>+get(t,'days')===days),k)
}
assert.equal(get(get(budget,'potential'),'sihai_l4_trade_need'),'yes')
assert.equal(get(get(E(4),'trigger'),'sihai_l4_enrolled'),'yes')
assert.equal(get(get(get(E(4),'trigger'),'from'),'sihai_l4_window'),'yes')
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
console.log(JSON.stringify({mode:'Offline only. Native file structure, guard and timer assertions. No engine execution.',table},null,2))
