'use strict';
// Evaluate just the clock and condition subset present in the two formal memory effects.
// No approximation for unsupported commands. Times are game days, not calendar days.
const {parse,get}=require('./syntax.cjs');
const tree=parse('common/scripted_effects/sihai_memory.txt');
function step(before,day,level,peer,delta){
 if(![1,-1,0].includes(delta))throw Error('unsupported change');
 const flags=Object.fromEntries(Object.entries(before).filter(([k,v])=>v>day));
 const key=v=>v.replace('$PEER$',peer);
 function match([k,op,v]){
  if(k==='is_difficulty'&&op==='>')return level> +v;
  if(k==='NOT')return !v.every(match);
  if(k==='has_country_flag')return !!flags[key(v)];
  throw Error('condition '+k);
 }
 function run(actions){
  let chose=false;
  for(const [k,,v] of actions){
   if(k==='if'||k==='else_if'||k==='else'){
     if(k==='if')chose=false;
     if(!chose&&(k==='else'||get(v,'limit').every(match))){
       chose=true;run(v.filter(([k])=>k!=='limit'));
     }
   }else if(k==='set_timed_country_flag')flags[key(get(v,'flag'))]=day+Number(get(v,'days'));
   else if(k==='remove_country_flag')delete flags[key(v)];
   else throw Error('action '+k);
  }
 }
 if(delta)run(get(tree,delta>0?'sh_credit':'sh_debit'));
 return flags;
}
const names=['prompt','two_prompt','late_peer','two_late'];
function state(flags,peer){
 const [p,pp,n,nn]=names.map((name)=>+!!flags['sh_'+name+'@'+peer]);
 if(p&&n||pp&&!p||nn&&!n)throw Error('inconsistent memory');
 return p+pp-n-nn;
}
const ans=parse('events/sihai.txt').find(([k,,v])=>k==='country_event'&&get(v,'id')==='sihaiwater.4')[2];
const draw=get(get(ans,'immediate'),'random_list');
function offer(score,canUnderstate=true){
 const table=Object.fromEntries(draw.map(([w,,tree])=>{
   let weight=+w;
   // Single neutral baseline for the UI. Only modifiers driven by the four memory bits vary.
   for(const [k,,v] of tree)if(k==='modifier'){
     const flag=v.find(([k])=>k==='has_country_flag')?.[2];
     if(flag&&names.some(name=>'sh_'+name+'@from'===flag)){
       const i=names.findIndex(name=>'sh_'+name+'@from'===flag);
       if([score>0,score>1,score<0,score< -1][i])weight*=Number(get(v,'factor'));
     }
   }
   return [w,w==='5'&&!canUnderstate?0:weight];
 }));
 const total=Object.values(table).reduce((a,b)=>a+b,0);
 return ['55','40','5'].map(k=>table[k]/total);
}
module.exports={step,state,offer};
