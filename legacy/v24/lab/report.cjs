'use strict';
// Offline HTML builder. Precompute a small grid from the same annual script parser as the tests.
const fs=require('node:fs'),path=require('node:path'),{weights}=require('./phase.cjs');
const put=path.resolve(process.argv[2]||'sihai.html');
const rows={};
for(const [i,a] of ['democratic_authority','oligarchic_authority','dictatorial_authority','imperial_authority','megacorp','hive_empire','machine_empire'].entries())
 for(const [j,t] of ['xenophile','xenophobe','pacifist','militarist','materialist','spiritualist','neutral'].entries())
 for(const [k,changes] of [{},{room:false},{rivals:0,treaties:false},{rivals:3,cover:true},{history:['sh_hazard']},{history:['sh_knowledge']},{history:['sh_supply_shift']},{history:['sh_border_risk'],rivals:0},{history:['sh_raided_again']},{history:['sh_self_supply']},{history:['sh_open_trade']}].entries())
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
const pair=require('./choice-evidence.cjs').compare().records.slice(0,2);
const times=['答复前','答复后','次日','第 47 天','第 68 天','第 107 天','第 128 天','第 342 天'];
const names={gray_goo:'灰蛊风暴',dormant_marauders:'掠夺者氏族',marauder_raiders:'劫掠舰队',awakened_marauders:'大可汗',gate_builders:'德萨努',ldragon_country:'L 星龙',gray:'灰风',fallen_empire:'失落帝国',awakened_fallen_empire:'觉醒帝国',enclave:'城邦',enclave_mercenary:'佣兵城邦',caravaneer_fleet:'行商舰队',guardian_dragon:'守护者巨龙',amoeba:'太空变形虫',tiyanki:'缇扬奇',pirate:'海盗',extradimensional:'异次元入侵者',ai_empire:'肃正协议',swarm:'虫群',primitive:'前超光速文明',default:'普通帝国',synth_queen:'合成女王',awakened_synth_queen:'觉醒的合成女王',synth_queen_storm:'合成女王风暴',voidworms_crisis:'虚空虫危机',voidworms:'虚空虫群',frenzied_voidworms:'狂乱虚空虫',ruined_marauders:'掠夺者残部',caravaneer_home:'行商基地',drone:'采矿无人机',crystal:'晶态实体',cloud:'虚空之云',extradimensional_2:'异次元势力二',extradimensional_3:'异次元势力三',guardian_fortress:'守护者要塞'};
const {groups:lookup,comparisons}=JSON.parse(fs.readFileSync(path.join(__dirname,'../evidence/external-check.json'),'utf8'));
const cases=comparisons.map(x=>({...x,a:x.known?names[x.source]:'未认出的舰队',b:x.seen?names[x.second]:'未认出的舰队'}));
const reviewByType=require("./port-check.cjs").scopeAudit();
const actors=[...new Set([...Object.keys(names),...Object.values(lookup).flat()])].map(id=>({id,port:reviewByType[id],group:Object.keys(lookup).find(k=>lookup[k].includes(id))}));
if(actors.length!==101||actors.some(a=>!a.group||!/^[a-z0-9_]+$/.test(a.id)))throw Error('type index');
const haven=require('./shelter-evidence.cjs').compare().records.map(({id,pairs})=>({id,pairs}));
const port=require('./port-evidence.cjs').current(),daysP=[84,...port.bands.filter(d=>d!==84)];
const dateP=d=>'2200.'+(1+Math.floor(d/30))+'.'+(1+d%30);
const waveDays=[322,54,84,230,235,260,279,294,317,367];
const waves=Object.fromEntries(['N7','N8'].map(n=>[n,[1,2,3].map(i=>Object.fromEntries(waveDays.map(d=>[d,port.trials[n].actors[i].frames[d]])))]));
const ticks=[2554,54,84,184,728,2524,3674,3684,3694,3734,3774,3794,3864,4214];
const long=[1,2,3].map(i=>Object.fromEntries(ticks.map(d=>[d,port.trials.N5.actors[i].frames[d]])));
const label=d=>(2200+Math.floor(d/360))+'.'+(1+Math.floor(d%360/30))+'.'+(1+d%30);
const logP=Object.fromEntries(['N2','N3','N4'].map(n=>[n,Object.fromEntries([1,2,3].map(i=>[i,port.trials[n].actors[i].frames]))]));
const siegeData=require('./siege-evidence.cjs').verify();
const optDay=s=>'<option>第 '+s.day+' 天</option>';
const template=fs.readFileSync(path.join(__dirname,'report.html'),'utf8')
 .replace('/*YARD24*/[]',JSON.stringify(require('./yard-evidence.cjs').verify()).replaceAll('<','\\u003c'))
 .replace('/*SIEGE23*/{}',JSON.stringify(siegeData).replaceAll('<','\\u003c'))
 .replace('@@SIEGE_TIME@@',siegeData.pairs[0][0].series.map(optDay).join(''))
 .replace('@@RELIEF_TIME@@',siegeData.rows.Q4.map(optDay).join(''))
 .replace('/*LEDGER22*/{}',JSON.stringify(require('./ledger-evidence.cjs').cards()).replaceAll('<','\\u003c'))
 .replace('/*PORT_GRID*/""',JSON.stringify(require('./port-check.cjs').demo()))
 .replace('/*PORT_LOG*/{}',JSON.stringify({days:daysP,logs:logP,ticks,long,waveDays,waves}).replaceAll('<','\\u003c'))
 .replace('@@PORT-WAVE@@',waveDays.map(d=>'<option>'+label(d)+' · 第 '+d+' 天</option>').join(''))
 .replace('@@PORT-LONG@@',ticks.map(d=>'<option>'+label(d)+' · 第 '+d+' 天</option>').join(''))
 .replace('@@PORT-TIME@@',daysP.map(d=>'<option>'+dateP(d)+' · 第 '+d+' 天</option>').join(''))
 .replace('/*REACH*/{}',JSON.stringify(require('./reach-evidence.cjs').compare().row).replaceAll('<','\\u003c'))
 .replace('/*ORBIT*/{}',JSON.stringify(require('./orbit-evidence.cjs')().observations))
 .replace('/*SHELTER*/[]',JSON.stringify(haven)).replace('@@SHELTER-TIMES@@',[0,1,14,34,56,155,275,346].map(t=>'<option>'+(t?'第 '+t+' 天':'当天 · 通知前')+'</option>').join(''))
 .replace('/*RELAY*/[]',JSON.stringify(cases)).replace('@@RELAY@@',cases.map(x=>'<option>'+x.a+' → '+x.b+' · 间隔 '+x.gap+' 天</option>').join(''))
 .replace('/*ACTORS*/[]',JSON.stringify(actors)).replace('@@TYPES@@',actors.map(({id})=>'<option>'+(names[id]?names[id]+' · ':'')+id+'</option>').join(''))
 .replace('/*CHOICES*/[]',JSON.stringify(pair)).replace('@@FORK-TIMES@@',times.map(t=>'<option>'+t+'</option>').join(''))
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
const passage=require('./passage-evidence.cjs').compare().arms;
const proof=require('./funding-evidence.cjs'),finance=proof.compare().lookup;
const snapshot=['K5','K7'].map(k=>proof.parse(k).actors[21].frames);
const days=[347,367,427,587,607,627,647,667,767,947,967];
const self=days.map(day=>snapshot.map(frames=>frames.find(x=>x.day===day)));
const dispatch=require('./assignment-evidence.cjs').compare().arms;
fs.writeFileSync(put,template.replace('/*GATE*/{}',JSON.stringify(passage).replaceAll('<','\\u003c')).replace('/*SELF*/[]',JSON.stringify(self)).replace('@@DATES18@@',days.map(day=>'<option>第 '+day+' 天</option>').join('')).replace('/*FUND*/{}',JSON.stringify(finance)).replace('/*DISPATCH*/{}',JSON.stringify(dispatch).replaceAll('<','\\u003c')).replace('/*COMMONS*/[]',JSON.stringify(collective)).replace('/*COMBAT*/{}',JSON.stringify(battle)).replace('/*LEDGER*/[]',JSON.stringify(ledger)).replace('/*PRICES*/[]',JSON.stringify(prices)).replace('/*ALERTS*/[]',JSON.stringify(alerts)).replace('/*PROJECTS*/[]',JSON.stringify(observed)).replace('/*PATROL*/[]',JSON.stringify(powers)).replace('/*LEARNING*/{}',JSON.stringify(learning)).replace('/*DATA*/{}',JSON.stringify(rows)).replace('/*DURATIONS*/{}',JSON.stringify(timers)));
console.log('Published offline annual samples: '+Object.keys(rows).length);
