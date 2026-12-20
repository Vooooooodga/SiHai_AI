'use strict';
const assert=require('node:assert/strict');
const {types,environments,eras,actions,distribution,transform,assess}=require('./diversity.cjs');
const near=(a,b)=>assert(Math.abs(a-b)<1e-10);
const scenarios=[];
let pairs=0;
for(const year of eras)for(const [env,[name]] of environments.entries()){
  const input=types.map(([label],index)=>distribution({index,year,env}));
  const rows={};
  for(const [label,power] of Object.entries({flat:0,soft:.5,script:1,sharp:2,top:Infinity})){
    const actual=input.map(p=>transform(p,power));
    for(const [i,p] of actual.entries()){
      near(p.reduce((x,y)=>x+y),1);
      p.forEach((x,j)=>{assert(x>=0&&x<=1);if(!input[i][j])assert.equal(x,0)});
      if(power===1)p.forEach((x,j)=>near(x,input[i][j]));
      pairs++;
    }
    const r=assess(actual), sticky=assess(actual,.6);
    near(r.between,sticky.between);near(sticky.switches,.4*r.switches);
    assert(r.between<=r.aggregate+1e-12);
    if(!power)near(r.between,0);
    rows[label]=r;
  }
  scenarios.push({year,env,name,input,rows});
}
const base=scenarios[0].rows;
near(base.flat.switches,.8);
near(base.top.mean[0],1);
assert(base.script.between>0&&base.sharp.between>base.script.between);
assert(scenarios[6].rows.top.between>0);
console.log(JSON.stringify({scope:'Offline annual distribution, conditional on no emergencies. Synthetic states.',pairs,actions,
 types:types.map(t=>t[0]),eras,environments:environments.map(e=>e[0]),scenarios},null,2));
