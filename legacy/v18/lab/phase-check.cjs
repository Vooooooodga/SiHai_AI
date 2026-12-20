'use strict';
const {phase,weights}=require('./phase.cjs'), assert=require('node:assert/strict');
const authorities=['democratic_authority','oligarchic_authority','dictatorial_authority','imperial_authority','megacorp','hive_empire','machine_empire'];
const cultures=['xenophile','xenophobe','militarist','pacifist','materialist','spiritualist','neutral'];
const initial={year:2220,mid:2300,end:2400,room:true,energy:true,minerals:true,treaties:true,cover:false,rivals:1,level:2,
  nomad:false,open:true,history:[],character:[],civics:[]};
assert.equal(phase(2299,2300,2400),'sh_early');
assert.equal(phase(2300,2300,2400),'sh_middle');
assert.equal(phase(2450,2410,2450),'sh_late');
assert.equal(phase(2250,2250,2250),'sh_late');
assert.equal(phase(2300,2320,2450),'sh_early');
let cases=0;
const samples={};
const environments={open:{},blocked:{room:false},alone:{treaties:false,rivals:0},allied:{cover:true,rivals:3},restricted:{open:false},nomad:{nomad:true},scarce:{minerals:false,energy:false},prior:{history:['sh_frontier_fit']}};
for(const a of authorities) for(const culture of (a.endsWith('empire')?['neutral']:cultures))for(let level=0;level<=6;level++)for(const [e,env] of Object.entries(environments))for(const year of [2220,2315,2420]){
 const v={...initial,character:['is_'+a,'is_'+culture],...env,level,year};
 const w=weights(v);
 assert(Math.abs(1-Object.values(w).reduce((x,y)=>x+y,0))<1e-9&&w.hold>0);
 if(!v.room||!v.energy||!v.minerals)assert.equal(w.scout,0);
 if(!v.treaties||!v.open)assert.equal(w.bridge,0);
 if(!v.rivals)assert.equal(w.guard,0);
 if(v.nomad){assert.equal(w.home,0);assert.equal(w.scout,0)}
 if(culture==='xenophile'&&level===2&&['open','blocked','alone'].includes(e)&&['democratic_authority','megacorp'].includes(a))samples[[a,e,year]]=w;
 cases++;
}
const row=(delta={})=>weights({...initial,...delta});
assert(row().scout>row({year:2420}).scout);
assert(row({year:2315}).bridge>row().bridge);
assert(row({character:['is_megacorp']}).bridge>row({character:['is_hive_empire']}).bridge);
assert(row({character:['is_xenophile']}).bridge>row({character:['is_xenophobe']}).bridge);
assert(row({rivals:2,cover:true,level:4}).guard<row({rivals:2,cover:false,level:4}).guard);
assert(row({history:['sh_frontier_fit']}).scout>row().scout);
assert.deepEqual(row({history:['sh_frontier_fit'],level:0}),row({level:0}));
assert(row({history:['sh_hazard']}).home>row().home);
assert.equal(row({history:['sh_hazard']}).scout,0);
assert.equal(row({history:['sh_edge_gap']}).scout,0);
assert.equal(row({history:['sh_edge_patrol']}).scout,row().scout);
for(const [key,name,pending] of [['home','home','home'],['frontier','scout','site']]){
 const x=(level,...mem)=>row({level,history:mem.map(m=>'sh_'+m)})[name];
 assert(x(5,key+'_fit',key+'_again')>x(5,key+'_fit'));
 assert(x(5,key+'_fit')>x(5));
 assert(x(5)>x(5,key+'_poor'));
 assert(x(5,key+'_poor')>0);
 assert(x(3,pending+'_queue')>x(3));
 assert.equal(x(2,pending+'_queue'),x(2));
 assert.equal(x(0,key+'_fit'),x(0));
}
assert.equal(row({history:['sh_notice']}).scout,row().scout);
assert.equal(row({history:['sh_notice','sh_extra'],level:4}).scout,0);
assert(row({history:['sh_knowledge']}).scout>row().scout);
assert(row({rivals:0,history:['sh_border_risk']}).guard>0);
assert(row({history:['sh_supply_shift']}).home>row().home);
console.log(JSON.stringify({scope:'Offline script subset. Annual peacetime probabilities only. Abstract environments, no engine RNG.',cases,samples},null,2));
