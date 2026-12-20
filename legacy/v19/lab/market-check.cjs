'use strict';
// Boolean native prerequisites are independent inputs. Read actual triggers for quotes and risk.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const src=['market','orders'].flatMap(k=>parse('common/scripted_triggers/sihai_'+k+'.txt'));
const ef=parse('common/scripted_effects/sihai_market.txt');
function judge(which,view){
 const cmp=(l,op,r)=>({'>':l>r,'<':l<r,'=':l===r})[op];
 function part([k,o,v]){
  if(k==='OR')return v.some(part);
  if(k==='NOR')return !v.some(part);
  if(k==='AND')return v.every(part);
  if(k==='NOT')return !v.every(part);
  if(k==='has_country_flag')return view.tags.includes(v);
  if(k==='is_difficulty')return cmp(view.level,o,+v);
  if(k==='has_resource'||k==='has_monthly_income'){
    const stock=k==='has_resource';
    const type=get(v,stock?'type':'resource'),row=v.find(([key])=>key===(stock?'amount':'value'));
    return cmp(view[stock?'stock':'net'][type],row[1],+row[2]);
  }
  if(k==='can_buy_on_market'){a.equal(v,'minerals');return view.legal}
  if(k==='market_resource_price'){
    a.equal(get(v,'resource'),'minerals');a.equal(get(v,'trade_type'),'market_buy');a.equal(+get(v,'amount'),100);
    return cmp(view.quote,v.find(([k])=>k==='value')[1],+get(v,'value'));
  }
  a(['yes','no'].includes(v));
  return (Object.hasOwn(view,k)?view[k]:get(src,k).every(part))===(v==='yes');
 }
 return get(src,which).every(part);
}
let cases=0,choose=0;
for(let level=0;level<=6;level++)for(const price of [0,1,130,159.9,160,220])
for(const trade of [260,261,450,451])for(const mineral of [250,251])for(const loss of [-35,-34])for(const surplus of [0,1])
for(let i=0;i<32;i++){
 const locked=!!(i&1),busy=!!(i&2),legal=!!(i&4),active=!!(i&8),atRisk=!!(i&16);
 const tags=['sh_quote_case','sh_quote_wait',...(locked?['sh_quote_lock']:[]),...(busy?['sh_invested','sh_build_valid']:[]),...(atRisk?['sh_edge_gap']:[])];
 const state={quote:price,stock:{trade,minerals:mineral,energy:250},net:{trade:surplus,minerals:loss,energy:0},level,tags,sh_speaker:active,sh_need:true,sh_special_danger:false,is_at_war:false,legal};
 const right=active&&level>=3&&legal&&!atRisk&&price>0&&price<160&&trade>260&&mineral>250&&loss>-35&&(level<5||surplus>0&&(!busy||trade>450));
 a.equal(judge('sh_spot_open',state),right);
 const old=tags.slice(2);state.tags=old;
 a.equal(judge('sh_spot_first',state),right&&!locked);
 a.equal(judge('sh_runway_short',state),level>=3&&busy);
 if(right&&!locked)choose++;
 cases++;
}
const branch=get(ef,'sh_consider_supply');
const times=Object.fromEntries(get(branch,'if').filter(([k])=>k==='set_timed_country_flag').map(([,,b])=>[get(b,'flag'),Number(get(b,'days'))]));
a.deepEqual(times,{sh_quote_wait:55,sh_quote_case:100,sh_quote_lock:360});
a.equal(get(get(branch,'else'),'sh_approach'),'yes');
a.deepEqual(get(ef,'sh_end_quote').map(([,,v])=>v),['sh_quote_case','sh_quote_wait']);
const weight=get(get(parse('common/ai_budget/sihai.txt'),'sihai_buffer'),'weight');
const extra=weight.find(([k,,b])=>k==='modifier'&&b.some(([j])=>j==='sh_spot_open'));
a.equal(+get(extra[2],'factor'),2.5);
console.log(JSON.stringify({scope:'Offline interpretation of quote, difficulty and feasibility checks; synthetic combinations, no price or spending forecast.',cases,choose,times},null,2));
