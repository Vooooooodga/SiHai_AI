'use strict';
// Interpret a restricted subset of the actual mod, separate from the engine's budget allocator.
const assert=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const load=k=>parse('common/scripted_triggers/sihai_'+k+'.txt');
const trg=['projects','context','security','local'].flatMap(load);
const orb=parse('common/ai_budget/sihai_context.txt'), ship=parse('common/ai_budget/sihai_defense.txt');
function match([key,op,v],s){
 const ev=t=>match(t,s);
 if(key==='OR')return v.some(ev);
 if(key==='NOR')return !v.some(ev);
 if(key==='AND')return v.every(ev);
 if(key==='NOT')return !v.every(ev);
 if(key==='has_country_flag')return s.tags.includes(v);
 const cmp=(a,o,x)=>{
    if(typeof a!=='number')throw Error('not a scalar: '+key);
    if(o==='>')return a>+x;if(o==='<')return a<+x;
    if(o==='>=')return a>=+x;
    if(o==='=')return a===+x;throw Error(o);
 };
 if(key==='has_resource'||key==='has_monthly_income'){
    const stock=key==='has_resource',name=get(v,stock?'type':'resource');
    const [,o,x]=v.find(([t])=>t===(stock?'amount':'value'));
    return cmp(s[stock?'amount':'income'][name],o,x);
 }
 if(op!=='=')return cmp(s[key],op,v);
 assert(['yes','no'].includes(v),key);
 if(Object.hasOwn(s,key)){assert.equal(typeof s[key],'boolean',key);return s[key]===(v==='yes')}
 return get(trg,key).every(ev)===(v==='yes');
}
const defaults={tags:[],is_difficulty:4,is_nomadic:false,sh_active:true,sh_special_danger:false,sh_joint_alert:false,is_at_war:false,sh_deficit:false,
   country_uses_bio_ships:false,has_ai_expansion_plan:true,used_naval_capacity_percent:.4,
   amount:{food:600,minerals:600,energy:600,alloys:130},income:{food:5,minerals:5,energy:4}};
const test=(k,s)=>get(trg,k).every(t=>match(t,s));
const eligible=(a,k,s)=>get(get(a,k),'potential').every(t=>match(t,s));
const snapshots=[];
let n=0;
for(const bio of [false,true])for(const f of [300,301,400,401])for(const m of [200,300,301,500])for(const e of [-2,0,1])for(const cap of [.7,1])for(const food of [-2,0,3])for(const mineral of [-2,0,3])for(const danger of [false,true])for(const enrolled of [false,true]){
 const s={...defaults,sh_active:enrolled,country_uses_bio_ships:bio,used_naval_capacity_percent:cap,amount:{...defaults.amount,food:f,minerals:m},income:{food,minerals:mineral,energy:e},
 tags:['sh_scout',...(danger?['sh_edge_gap']:[])]};
 const orbital=enrolled&&e>0&&!danger;
 assert.equal(eligible(orb,'sihai_bio_station',s),orbital&&bio&&f>300&&food>0);
 assert.equal(eligible(orb,'sihai_station',s),orbital&&!bio&&m>300&&mineral>0);
 const defend=enrolled&&e>0&&cap<1&&danger;
 assert.equal(eligible(ship,'sihai_ready',s),defend&&!bio);
 assert.equal(eligible(ship,'sihai_bio_ready',s),defend&&bio&&f>400&&food>0);
 for(const tag of ['sh_site_test','sh_home_test']){
    const x={...s,tags:[tag]};
    const station=tag==='sh_site_test';
    const ok=test('sh_project_solvent',x),bad=test('sh_project_stress',x);
    const green=e>0&&(bio&&station?f>300&&food>0:m>(station?300:200)&&mineral>0);
    const red=bio&&station?f<400&&food< -1:m<400&&mineral< -1;
    assert.equal(ok,green);assert.equal(bad,red);assert(!(ok&&bad));
 }
 n++;
}
const effects=parse('common/scripted_effects/sihai_projects.txt');
const events=parse('events/sihai_projects.txt');
const body=id=>events.find(([k,,v])=>k.endsWith('_event')&&get(v,'id')==='sihaiwater.'+id)[2];
const r=(t,k)=>t.flatMap(([i,,v])=>[...(k===i?[v]:[]),...(Array.isArray(v)?r(v,k):[])]);
const init=get(effects,'sh_start_project');
const times=Object.fromEntries(r(init,'set_timed_country_flag').map(v=>[get(v,'flag'),+get(v,'days')]));
assert.equal(+get(get(init,'country_event'),'days'),45);assert.equal(+get(r(body(44),'country_event')[0],'days'),60);
assert(times.sh_project_lock>times['$CASE$']&&times['$CASE$']>105);
for(const i of [40,41]){
 assert.equal(+get(r(body(i),'planet_event')[0],'days'),1);
 const target=get(get(body(i+2),'trigger'),'orbital_station');
 assert.equal(get(target,'is_owned_by'),'from');assert.equal(get(target,'is_controlled_by'),'from');
}
function reinforce(seq,level=6){
 const flags=new Set();
 const score=()=>Number(flags.has('$FIT$'))+Number(flags.has('$AGAIN$'))-Number(flags.has('$POOR$'));
 const states=[0];
 for(const q of seq){
    const rule=get(effects,q==='+'?'sh_fit_step':'sh_cost_step');
    function run(ops){let hit=false;
      for(const [k,,v] of ops){
        if(k==='limit')continue;
        if(['if','else_if','else'].includes(k)){
          if(k==='if')hit=false;
          if(!hit&&(k==='else'||get(v,'limit').every(a=>match(a,{tags:[...flags],is_difficulty:level})))){
            run(v); hit=true;
          }
        }else if(k==='remove_country_flag')flags.delete(v);
        else if(k==='set_timed_country_flag')flags.add(get(v,'flag'));
        else throw Error(k);
      }
    }
    run(rule);
    const next=score(),prev=states.at(-1);
    assert.equal(next,Math.min(level>=5?2:1,Math.max(-1,prev+(q==='+'?1:-1))));
    assert(!flags.has('$AGAIN$')||flags.has('$FIT$'));
    assert(!(flags.has('$FIT$')&&flags.has('$POOR$')));
    states.push(next);
 }
 return states;
}
for(const level of [3,4,5,6])for(let mask=0;mask<64;mask++){
 const seq=Array.from({length:6},(_,i)=>mask&(1<<i)?'+':'-').join('');
 const series=reinforce(seq,level);
 if(mask===19||mask===60)snapshots.push({level,seq,series});
}
console.log(JSON.stringify({scope:'Offline eligibility combinations, thresholds and step operators. Direct transitions before expiry; not payment, ship orders or engine timing.',n,times,sequences:256,snapshots},null,2));
