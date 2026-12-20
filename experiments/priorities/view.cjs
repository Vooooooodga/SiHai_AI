'use strict';
const {model,world}=require('../../lab/review-cycle.cjs'),a=require('node:assert/strict');
const fs=require('node:fs'),p=require('node:path');
const machine={character:['is_machine_empire']};
const left={character:['is_oligarchic_authority','is_fanatic_materialist','is_xenophile']};
const right={character:['is_oligarchic_authority','is_materialist','is_fanatic_xenophile']};
const trophy={category:'bio_trophy_unemployment'};
const aid={...machine,civics:['civic_machine_servitor'],worlds:[world({groups:[trophy]})]};
const absorb={...machine,civics:['civic_machine_assimilator']},newcomer={assimilating:true};
const harvest={...machine,traditions:['tr_nanotech_1'],worlds:[world({num_unemployed:2,districts:{district_mining:1}})]};
const jobs={...machine,traditions:['tr_virtuality_finish']};
const cases=[
 ['思潮强度','极端唯物＋亲外','唯物＋极端亲外','两个寡头文明拥有相同合作机会。互换强度后，开拓和合作的相对吸引力发生变化。',left,right],
 ['合作不可行','极端唯物＋亲外','唯物＋极端亲外','没有联邦、商业或科研协议时，四海的年度合作方向保持关闭。亲外程度不能替代现有联系。',{...left,sh_interdependent:false},{...right,sh_interdependent:false}],
 ['失控机仆','有机人口已安置','有待安置人口','同一颗安全星球有建筑空位，且出现待安置有机人口。', {...aid,worlds:[world()]},aid],
 ['同化与住房','两项压力分属两星','两项压力同在一星','两边各有一颗住房短缺的星球。只有右侧的同化人口在缺住房的那颗星球上。',
 {...absorb,worlds:[world({free_housing:-1}),world({groups:[newcomer]})]},
 {...absorb,worlds:[world({free_housing:-1,groups:[newcomer]}),world()]}],
 ['虚拟经济','尚有空岗','空岗用尽','虚拟传统完成，现有星球住房足够且可以新增区划。没有把建空间站等同于殖民。',{...jobs,worlds:[world({free_jobs:1})]},{...jobs,worlds:[world()]}],
 ['纳米供给','纳米净收入为零','纳米净收入为负','已具备相关传统，本国同一颗星球有失业者、空余矿区且无空岗。',harvest,{...harvest,net:{nanites:-1}}],
 ['延续上一年','仅保留经验','再考虑刚完成的项目','以同样的本土投入经验为基础。第 3 档起，若当年自主选择、本土项目完成且两次检查稳定，下一年可以获得一次延续。',{remember:'home',prior:false},{remember:'home',prior:true}],
 ['压力改变战略','仅有开拓经验','开拓曾成功','两边都有相同的新增安置压力。原有经验仍保留，但新增压力撤回上次开拓的额外延续。',{remember:'scout',prior:false,redirect:true},{remember:'scout',prior:true,redirect:true}],
 ['战争打断计划','和平时期','进入战争','同一失控机仆国家面对相同的安置需求。战争使年度事件直接选择防务，跳过常规抽选。',aid,{...aid,is_at_war:true}]
];
const keys=['scout','home','bridge','guard','hold'];
function values(test,year,level){
 const {remember,prior,redirect,...settings}=test;
 const s=model({...settings,year,level,...(redirect?{...aid,worlds:[]}:{})});
 if(remember){
   s.review(0,remember);
   if(level>0)s.complete(20,remember);
   s.advance(359);
   if(!prior)s.flags.delete('sh_review_earned');
   if(redirect)s.s.worlds=aid.worlds;
 }
 const result=s.review(remember?360:0);
 const ps=keys.map(k=>result.dist?result.dist[k]:Number(k===result.route));
 a(Math.abs(ps.reduce((x,y)=>x+y)-1)<1e-10);
 return ps;
}
const data=cases.map(([title,x,y,note,u,v])=>({title,x,y,note,
 values:[2220,2315,2420].map(year=>Array.from({length:7},(_,level)=>[values(u,year,level),values(v,year,level)]))}));
for(let i=0;i<3;i++)for(let l=0;l<=6;l++){
 const pair=n=>data[n].values[i][l];
 a(pair(0)[0][2]<pair(0)[1][2]);a(pair(1).every(x=>x[2]===0));
 for(let k=2;k<=5;k++)a(pair(k)[0][1]<pair(k)[1][1]);
 a.equal(pair(6)[0][1]<pair(6)[1][1],l>=3);
 a.deepEqual(...pair(7));a.deepEqual(pair(8)[1],[0,0,0,1,0]);
}
const tpl=fs.readFileSync(p.join(__dirname,'template.html'),'utf8');
process.stdout.write(tpl.replace('/*DATA*/',()=>JSON.stringify(data)));
