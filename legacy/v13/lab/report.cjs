'use strict';
// Offline HTML builder. Precompute a small grid from the same annual script parser as the tests.
const fs=require('node:fs'),path=require('node:path'),{weights}=require('./phase.cjs');
const put=path.resolve(process.argv[2]||'sihai.html');
const rows={};
for(const [i,a] of ['democratic_authority','oligarchic_authority','dictatorial_authority','imperial_authority','megacorp','hive_empire','machine_empire'].entries())
 for(const [j,t] of ['xenophile','xenophobe','pacifist','militarist','materialist','spiritualist','neutral'].entries())
 for(const [k,changes] of [{},{room:false},{rivals:0,treaties:false},{rivals:3,cover:true},{history:['sh_hazard']},{history:['sh_knowledge']},{history:['sh_supply_shift']},{history:['sh_border_risk'],rivals:0},{history:['sh_raided_again']}].entries())
 for(const level of [0,2,4,6]){
   if(i>4&&j!==6)continue;
   const probs=[2220,2315,2420].map(year=>weights({year,mid:2300,end:2400,level,room:true,energy:true,minerals:true,rivals:1,
     nomad:false,treaties:true,cover:false,open:true,civics:[],character:['is_'+a,'is_'+t],history:['sh_frontier_fit'],...changes}));
   rows[[i,j,k,level]]=probs.map(r=>Object.values(r).map(x=>Math.round(1000*x)/10));
 }
const trial=require('./recovery.cjs').timeline('D2');
const policy=Object.fromEntries(Object.values(trial.actors).map(a=>{
 const find=s=>a.events.find(x=>x.label===s)?.date;
 return [a.id,{id:a.id,start:find('native military change'),end:find('nonmilitary change'),pulses:a.pulses,interval:a.interval,order:a.order}];
}));
const monthOptions=policy[1].pulses.map(p=>'<option>'+p.date+' · '+(p.elapsed<0?'转产前':('转产后 '+p.elapsed+' 天'))+'</option>').join('');
const odds=JSON.parse(fs.readFileSync(path.join(__dirname,'../evidence/aftermath-check.json'),'utf8')).choices;
const incidents=require('./incident-evidence.cjs')();
const template=fs.readFileSync(path.join(__dirname,'report.html'),'utf8')
 .replace('/*INCIDENTS*/{}',JSON.stringify(incidents)).replace('@@INC-DAYS@@',incidents.days.map(d=>'<option>第 '+d+' 天</option>').join(''))
 .replace('/*RETURN-DATA*/{}',JSON.stringify(policy)).replace('@@MONTHS@@',monthOptions).replace('/*RETURN-ODDS*/[]',JSON.stringify(odds));
const {parse,get}=require('./syntax.cjs');
function collect(tree){
 return tree.flatMap(([k,,v])=>k==='set_timed_country_flag'?[[get(v,'flag'),Number(get(v,'days'))]]:Array.isArray(v)?collect(v):[]);
}
const timers=Object.fromEntries(collect(parse('events/sihai_external.txt').concat(parse('events/sihai_attack.txt'))));
const {step,state,offer}=require('./learning.cjs');
const learning={};
for(const [p,h] of [[-1,-1],[1,-1],[1,1]].entries())
 for(const [n,delta] of [1,1,-1,0].entries())
 for(const [d,level] of [0,2,4].entries())
 for(const [e,wait] of [0,630,1080].entries()){
   const a=step(step({},0,level,'P',h[0]),360,level,'P',h[1]);
   const b=step(a,720,level,'P',delta);
   const now=state(step(b,720+wait,level,'P',0),'P');
   learning[[p,n,d,e]]=[state(a,'P'),state(b,'P'),now,...offer(now).map(v=>(100*v).toFixed(1))];
 }
const observed=require('./observations.cjs'), exp=fs.readFileSync(path.join(__dirname,'../evidence/X/events.txt'),'utf8');
const powers=[1,2,3].map(i=>{
 const rows=exp.split(/\r?\n/).filter(r=>r.includes('SHLAB X '+i+' power ')).map(r=>r.split(' power ')[1]);
 if(rows.length!==3||new Set(rows).size!==1)throw Error('position control changed');
 return rows[0].split(' other ').map(n=>Number(n).toFixed(2))
});
const a1=fs.readFileSync(path.join(__dirname,'../evidence/A1/events.txt'),'utf8').trim().split(/\r?\n/);
const alerts=['unknown only','link quiet','under fire','loss classified','checked 63','checked 124','checked 185','checked 365'].map(k=>['raid','crisis'].map(id=>{
 const lines=a1.flatMap((line,i)=>line.trim().endsWith('SHLAB A1 '+id+' '+k)?[i]:[]);
 if(lines.length!==1)throw Error('A1 snapshot '+id+' '+k);
 return [a1[lines[0]].match(/\[(22\d+\.\d+\.\d+)\]/)[1],lines[0]+1];
}));
const ledger=require('./receipts.cjs')('B2').queue;
const prices=require('./prices.cjs')('B5').events;
const battle=Object.fromEntries(['C2','C5','C6'].map(k=>[k,require('./combat.cjs')(k).actors.map(({id,type,checks})=>({id,type,checks:checks.filter(v=>k==='C2'||v.since==='loss')}))]));
const collective=JSON.parse(fs.readFileSync(path.join(__dirname,'../evidence/collective-check.json'),'utf8')).aggregate;
fs.writeFileSync(put,template.replace('/*COMMONS*/[]',JSON.stringify(collective)).replace('/*COMBAT*/{}',JSON.stringify(battle)).replace('/*LEDGER*/[]',JSON.stringify(ledger)).replace('/*PRICES*/[]',JSON.stringify(prices)).replace('/*ALERTS*/[]',JSON.stringify(alerts)).replace('/*PROJECTS*/[]',JSON.stringify(observed)).replace('/*PATROL*/[]',JSON.stringify(powers)).replace('/*LEARNING*/{}',JSON.stringify(learning)).replace('/*DATA*/{}',JSON.stringify(rows)).replace('/*DURATIONS*/{}',JSON.stringify(timers)));
console.log('Published offline annual samples: '+Object.keys(rows).length);
