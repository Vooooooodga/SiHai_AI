'use strict';
// Exact distributions conditional on the scripted non-emergency annual lottery.
// Game state predicates are proxies. No game or engine RNG is run.
const {weights}=require('./phase.cjs');
const actions=['scout','home','bridge','guard','hold'];
const types=[
 ['民主 · 和平',['democratic_authority','pacifist']],
 ['寡头 · 亲外',['oligarchic_authority','xenophile']],
 ['独裁 · 军国',['dictatorial_authority','militarist']],
 ['帝制 · 唯物',['imperial_authority','materialist']],
 ['企业 · 亲外',['megacorp','xenophile']],
 ['帝制 · 排外',['imperial_authority','xenophobe']],
 ['蜂群',['hive_empire']],
 ['机械',['machine_empire']]
];
const environments=[
 ['开放边疆',{}],['边疆受阻',{room:false}],
 ['没有可用协议',{treaties:false}],['有盟友与三名宿敌',{cover:true,rivals:3}],
 ['边境反复遇袭',{history:['sh_raided_again','sh_border_risk']}],
 ['无边疆、无协议、无宿敌',{room:false,treaties:false,rivals:0}]
];
const eras=[2220,2315,2420];
const defaults={mid:2300,end:2400,room:true,energy:true,minerals:true,treaties:true,cover:false,
 rivals:1,level:4,nomad:false,open:true,history:[],civics:[]};
const sum=v=>v.reduce((x,y)=>x+y,0);
function distribution({year=2220,env=0,index=0,level=4}={}){
 const v={...defaults,...environments[env][1],level,year,character:types[index][1].map(t=>'is_'+t)};
 const w=weights(v);
 return actions.map(a=>w[a]);
}
function transform(p,power=1){
 if(power<0)throw Error('power');
 const mode=Math.max(...p);
 const v=p.map(x=>x===0?0:power===Infinity?Number(x===mode):Math.pow(x,power));
 const s=sum(v);
 return v.map(x=>x/s);
}
// At unchanged inputs only. If the eligible set or evidence changes, redraw.
function assess(P,carry=0){
 const mean=actions.map((_,j)=>sum(P.map(p=>p[j]))/P.length);
 const entropy=row=>-sum(row.map(p=>p>0?p*Math.log2(p):0));
 const between=entropy(mean)-sum(P.map(entropy))/P.length;
 const switches=(1-carry)*(1-sum(P.map(p=>sum(p.map(x=>x*x))))/P.length);
 return {mean,aggregate:entropy(mean),between:Math.max(0,between),switches};
}
module.exports={types,environments,eras,actions,distribution,transform,assess};
