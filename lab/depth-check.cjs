'use strict';
const a=require('node:assert/strict');
const {profile,specialize}=require('./depth.cjs');
const {parseText,read,get}=require('./syntax.cjs');
const {weights,annualChoices}=require('./phase.cjs');
const levels=[0,1,2,3,4,5,6];
for(const n of [-1,7,2.5,null,false,'2',NaN])a.throws(()=>specialize('is_difficulty > 1',n));
for(const s of ['is_difficulty >= 2','is_difficulty = 2','is_difficulty < 10','is_difficulty < @x','is_difficulty < 2.5'])a.throws(()=>specialize(s,3));
const note='log = "is_difficulty > 3" # is_difficulty < 2';
a.equal(specialize(note,0).rendered,note);
const view={year:2315,mid:2300,end:2400,room:true,energy:true,minerals:true,treaties:true,
 cover:false,rivals:1,nomad:false,open:true,history:['sh_home_fit','sh_home_again','sh_home_queue'],character:[],civics:[]};
function predicates(tree,world){
 const out=[];
 for(const [k,o,v] of tree){
   if(k==='is_difficulty'){
     a(['<','>'].includes(o));
     out.push(o==='<'?world<+v:world>+v);
   }else if(k==='always'){a(o==='='&&['yes','no'].includes(v));out.push(v==='yes')}
   else if(Array.isArray(v))out.push(...predicates(v,world));
 }
 return out;
}
// Probes for actual trigger clauses, distinct from whole actions. Other conditions
// (including eligibility and economic safety) are not presumed to be satisfied.
function probes(files){
 const tree=part=>parseText(files.get('sihai/common/'+part+'.txt'));
 const at=body=>get(body,'always')==='yes';
 const credit=get(get(tree('scripted_effects/sihai_memory'),'sh_credit'),'if');
 const second=get(get(credit,'else'),'if');
 const orders=get(tree('scripted_triggers/sihai_orders'),'sh_committed_build');
 const asylum=get(tree('scripted_triggers/sihai_shelter'),'sh_asylum_possible');
 const or=asylum.filter(([k])=>k==='OR').map(r=>r[2]);
 a.equal(or.length,2);
 a(get(or[0],'AND').some(([k])=>k==='sh_committed_build'));
 a(or[1].some(([k,,v])=>k==='has_country_flag'&&v==='sh_helped@from'));
 return {trackReply:at(get(credit,'limit')),weighCommittedBuild:at(orders),
  distinguishRepeat:at(get(second,'limit')),requireSpareCapacity:!at(or[0]),requirePriorLink:!at(or[1])};
}
const summary=[],worlds=[];
let checks=0,counts;
for(const depth of levels){
 const pack=profile(depth);
 if(counts)a.deepEqual(counts,pack.counts);else counts=pack.counts;
 const gates=probes(pack.files);
 a.deepEqual(Object.values(gates),[2,3,4,5,6].map(n=>depth>=n));
 const full=[],fixed=[];
 for(const [file,text] of pack.files){
   if(!file.endsWith('.txt'))continue;
   a(!/\bis_difficulty\b/.test(text.replace(/#.*/g,'')),file);
   full.push(...parseText(read(file.slice('sihai/'.length))));
   fixed.push(...parseText(text));
 }
 const count=Object.values(counts).reduce((x,y)=>x+y,0);
 a.equal(count,fullPredicateCount(full));
 const table=annualChoices(parseText(pack.files.get('sihai/events/sihai_context.txt')));
 const coverEnabled=get(get(parseText(pack.files.get('sihai/common/scripted_triggers/sihai_security.txt')),'sh_cover'),'always')==='yes';
 a.equal(coverEnabled,depth>=4);
 const home=weights({...view,level:depth}).home;
 summary.push({depth,...gates,home});
 for(const world of levels){
   a.deepEqual(predicates(fixed,world),predicates(full,depth));
   for(const year of [2220,2315,2420])for(const extra of [{},{room:false},{rivals:2,cover:true},{nomad:true,open:false}]){
     // The chosen profile drives all Sihai gates. Derive native proxy inputs
     // from this same profile, never infer extra resources from world difficulty.
     const input={...view,year,...extra};
     a.deepEqual(weights({...input,level:world},table,coverEnabled),weights({...input,level:depth}));
     checks++;
   }
   const actual=weights({...view,level:world},table,coverEnabled).home;
   a.equal(actual,home);
   worlds.push({world,depth,fixedHome:actual,linkedHome:weights({...view,level:world}).home});
 }
}
function fullPredicateCount(tree){return tree.reduce((n,[k,,v])=>n+(k==='is_difficulty'?1:Array.isArray(v)?fullPredicateCount(v):0),0)}
const ensign=worlds.find(w=>w.world===2&&w.depth===6);
a(ensign.fixedHome>ensign.linkedHome);
console.log(JSON.stringify({scope:'Offline script predicate equivalence and annual proxy weights. No game, production or difficulty modifiers simulated.',
 fileCount:Object.keys(counts).length,predicateCount:Object.values(counts).reduce((x,y)=>x+y,0),
 checks,ensign,summary,worlds,counts},null,2));
