'use strict';
// Actor receipts and scope checks, never touch installation or saves.
const {timeline,days}=require('./recovery.cjs'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {parse,get}=require('./syntax.cjs');
const file=(n,p)=>path.resolve(__dirname,'../evidence',n,p);
const read=(n,p)=>fs.readFileSync(file(n,p),'utf8');
const find=(a,s)=>a.events.find(e=>e.label===s);
const byDay=(a,d)=>{const item=a.pulses.find(p=>p.date===d);assert(item,d);return item};
const has=(a,d,s)=>byDay(a,d).states.includes(s);
const rows=(arr,k)=>arr.flatMap(([key,op,v])=>[...(key===k?[v]:[]),...(Array.isArray(v)?rows(v,k):[])]);
function order(a,...events){
 let prev=0;
 for(const key of events){
   const r=a.events.find(q=>q.label===key&&q.line>prev);
   assert(r,'missing '+key+' for '+a.id);prev=r.line;
 }
}
for(const n of ['D1','D2']){
 const q='../../evidence/'+n+'/snapshot/mod/sihai_qa/', events=parse(q+'events/combat.txt');
 const ids=events.filter(([k])=>k.endsWith('_event')).map(([,,v])=>get(v,'id'));
 assert.equal(new Set(ids).size,ids.length);
 for(const key of rows(events,'id'))assert(ids.includes(key));
 for(const [,,cb] of parse(q+'common/on_actions/combat.txt')){
   for(const [id] of get(cb,'events'))assert(ids.includes(id));
 }
 const text=read(n,'snapshot/mod/sihai_qa/events/combat.txt');
 assert(!/sihaiwater\.|\bset_policy\b|\breset_policy_cooldowns\b|\bset_policy_cooldown\b|\b(?:remove|set|set_timed)_country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_/.test(text));
 const deletions=rows(events,'delete_fleet');
 assert.deepEqual(deletions,['this','this']);
 for(const id of [60,61]){
   const body=events.find(([k,,v])=>k==='country_event'&&get(v,'id')==='shlab.'+id)[2],trig=get(body,'trigger');
   assert.equal(get(trig,'is_country_type'),'gray_goo');
   assert.equal(get(trig,'is_multiplayer'),'no');
   assert.equal(get(trig,'has_country_flag'),'qa_foe');
   const loop=get(get(body,'immediate'),'every_controlled_fleet'),limit=get(loop,'limit');
   assert.equal(get(loop,'delete_fleet'),'this');
   assert.equal(get(limit,'is_owned_by'),'root');
   assert.equal(get(limit,'has_fleet_flag'),'qa_visitor');
 }
 const a=timeline(n);
 for(const p of Object.values(a.actors)){
   order(p,'assigned gray_goo','deployed','military lost','first withdrawn','annual survival');
   assert(!find(p,'destroyed')&&!find(p,'player takeover')&&!find(p,'type changed'));
   assert(p.pulses.length>15&&p.pulses.every(s=>s.states.includes('registered')));
   assert(new Set(p.pulses.map(t=>t.date)).size===p.pulses.length);
   for(let i=1;i<p.pulses.length;i++)assert(days(p.pulses[i].date)>days(p.pulses[i-1].date));
 }
 assert(a.global.some(e=>e.label==='SHLIVE '+n+' no foes or visitors'));
 assert(a.global.some(e=>e.label==='SHLIVE '+n+' player_out ai_in specials_out'));
}
const a1=timeline('D1'),a2=timeline('D2');
assert.equal(Object.values(a1.actors).length,4);
assert(!a1.global.some(e=>e.label.includes('INDUSTRY SHIFT')));
for(const a of Object.values(a1.actors)){
 assert.equal(a.pulses.length,18);assert(!find(a,'native military change')&&!find(a,'fixture new outpost'));
 assert(a.pulses.every(p=>!p.states.includes('conversion')&&!p.states.includes('military read')));
}
assert.equal(Object.values(a2.actors).length,2);
for(const a of Object.values(a2.actors)){
  order(a,'military lost','fixture new outpost','lossday 45','fixture new outpost','native economic change','native military change','lossday 107','first withdrawn','lossday 146','foe destroyed',a.id===1?'test drain':'test normal','test relief');
  assert.equal(a.loss,'2200.1.13');
  assert.equal(days(find(a,'native military change').date)-days(a.loss),a.id===1?105:104);
  for(const d of ['2200.5.1','2200.9.1','2201.2.1','2201.6.1']){
    for(const v of ['own lock','military read','conversion','cooldown'])assert(has(a,d,v));
  }
}
assert(a2.global.some(e=>e.label==='SHLAB D2 observer no foe')&&a2.global.some(e=>e.label==='SHLAB D2 observer clear'));
assert(!a2.global.some(e=>e.label==='SHLAB D2 observer visitor remains'));
const [one,two]=[a2.actors[1],a2.actors[2]];
for(const d of ['2200.9.1','2200.10.1','2200.11.1','2200.12.1']){
 assert(byDay(one,d).cg<600 && byDay(one,d).net<0);
 assert(byDay(two,d).cg<600 && byDay(two,d).net>0);
}
assert(has(one,'2200.11.1','down')&&has(one,'2200.12.1','strain'));
assert(!two.pulses.some(q=>q.states.includes('strain')));
assert(find(one,'annual cost')&&!find(two,'annual cost'));
assert(has(one,'2201.5.1','up')&&has(one,'2201.5.1','strain')&&!has(one,'2201.6.1','strain'));
assert(a2.global.some(e=>e.label==='SIHAI CIVIL STRAIN'&&e.date==='2200.11.1'));
assert(a2.global.some(e=>e.label==='SIHAI CIVIL RECOVERY'&&e.date==='2201.5.1'));

const samples=read('D2','events.txt').split('\n').flatMap(s=>{
 const m=/^\[(\d+):(\d+):(\d+)\].*\[(22\d\d)\.1\.1\].*SHLAB D2 1 annual survival$/.exec(s);
 return m?[{year:+m[4],second:+m[1]*3600 + +m[2]*60 + +m[3]}]:[];
});
const years=samples.slice(1).map((s,i)=>({year:s.year,seconds:s.second-samples[i].second}));
assert.equal(samples.length,11);
for(const a of [one,two]){
 assert.equal(a.events.filter(e=>e.label==='annual survival').length,11);
 assert.equal(a.interval,a.id===1?3602:3601);
 assert(!a.order);
 order(a,'test relief','late followup','test reserves','native economic change','nonmilitary change','annual survival');
 const out=find(a,'nonmilitary change');
 assert(a2.global.some(e=>e.date===out.date&&e.label==='SIHAI RETURN EXTERNAL'));
 for(const s of ['military read','conversion','cooldown','reserve ok','own lock'])assert(has(a,'2210.4.1',s));
 for(const p of a.pulses.filter(p=>days(p.date)>days(out.date))){
   assert(p.states.includes('cooldown'));
   for(const claim of ['conversion','own lock','military read','strain','first calm','first urgent'])
    assert(!p.states.includes(claim));
 }
 assert(has(a,'2210.5.1','cooldown'));
 assert(has(a,'2211.3.1','registered'));
}
assert(!a2.global.some(e=>e.label.includes('SIHAI REBALANCE')));
assert(a2.global.some(e=>e.label==='SHLIVE D2 end'&&e.date==='2211.3.21'));
assert(a2.global.some(e=>e.label==='SHLIVE D2 released'&&e.date==='2211.3.21'));
assert.deepEqual(years.slice(1,8).map(x=>x.seconds),[65,64,63,62,63,67,67]);
console.log(JSON.stringify({scope:'Extracted monthly and annual receipts. Real elapsed seconds include game, optimization, QA and local machine load.',years,D1:a1,D2:a2},null,2));
