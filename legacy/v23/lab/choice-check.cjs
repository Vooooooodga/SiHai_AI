'use strict';
// Execute just the tiny decision/follow-up subset. Native inputs are proxies.
// No game events or actual timers are dispatched here.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs'),{weights}=require('./phase.cjs');
const decisions=parse('common/scripted_effects/sihai_choice.txt'),triggers=parse('common/scripted_triggers/sihai_choice.txt'),events=parse('events/sihai_choice.txt');
const action=id=>events.find(([k,,x])=>k==='country_event'&&get(x,'id')==='sihaiwater.'+id)[2];
const ready={sh_active:true,sh_speaker:true,peer:true,known:true,linked:true,sh_special_danger:false,is_at_war:false,dispute:false,cooperative:true,locked:true,level:4,last:true};
const finances={calm:{m:450,net:3},strain:{m:260,net:-4},drain:{m:680,net:-26},inconclusive:{m:680,net:-15},low:{m:299,net:2},flat:{m:301,net:0},seam:{m:400,net:-25}};
function probe({start={},first={},second={},interrupt,initialFlags={}}={}){
 let v={...ready,...start},day=0;
 const flags={'sh_source@root':180,sh_commit:3600,...initialFlags},queue=[],log=[];
 const has=k=>flags[k]>day;
 function test([k,o,x]){
   const is=b=>{a(['yes','no'].includes(x));return !!b===(x==='yes')};
   const cmp=y=>{if(o==='>')return y>+x;if(o==='<')return y<+x;throw Error(o)};
   switch(k){
    case 'NOT':return !x.every(test);
    case 'OR':return x.some(test);
    case 'NOR':return !x.some(test);
    case 'has_country_flag':return has(x);
    case 'can_change_policy':a.equal(x,'diplomatic_stance');return !v.locked;
    case 'has_policy_flag':a.equal(x,'diplo_stance_cooperative');return v.cooperative;
    case 'is_difficulty':return cmp(v.level);
    case 'exists':a.equal(x,'from');return v.known;
    case 'from':a.equal(get(x,'sh_link'),'yes');return v.linked&&v.peer;
    case 'last_changed_policy':a.equal(x,'diplomatic_stance');return v.last;
    case 'sh_disputed':a.equal(get(x,'PEER'),'from');return v.dispute;
    case 'has_resource':a.equal(get(x,'type'),'minerals');return compare(v.m,x[1]);
    case 'resource_income_compare':a.equal(get(x,'resource'),'minerals');return compare(v.net,x[1]);
    case 'sh_trade_calm':case 'sh_trade_strain':case 'sh_partnership_live':return is(get(triggers,k).every(test));
    default:a(Object.hasOwn(v,k),k);return is(v[k]);
   }
 }
 function compare(y,[k,o,x]){
    if(o==='>=')return y>=+x;
    if(o==='>')return y>+x;
    if(o==='<')return y<+x;
    throw Error(k+o);
 }
 function execute(actions){
  let taken;
  for(const [k,o,x] of actions){
    if(k==='limit')continue;
    if(k==='if'||k==='else_if'){
      if(k==='if')taken=false;
      if(!taken&&get(x,'limit').every(test)){taken=true;execute(x)}
    }else if(k==='else'){if(!taken)execute(x)}
    else if(k==='set_timed_country_flag')flags[get(x,'flag').replace('@root','@from')]=day+Number(get(x,'days'));
    else if(k==='remove_country_flag')delete flags[x];
    else if(k==='sh_close_partnership')execute(get(decisions,k));
    else if(k==='country_event'){
      const id=Number(get(x,'id').split('.')[1]);
      a.equal(get(get(x,'scopes'),'from'),id===73?'root':'from');
      queue.push([day+Number(get(x,'days')),id]);
    }
    else if(k==='log')log.push([day,JSON.parse(x)]);
    else throw Error(k);
  }
 }
 const dispatch=id=>{const e=action(id);if(get(e,'trigger').every(test))execute(get(e,'immediate'))};
 execute(get(decisions,'sh_open_partnership'));
 const opened=has('sh_diplomatic_review');
 while(queue.length){
   const [d,id]=queue.shift();day=d;a(day<=105);
   if(id===74&&interrupt){
      if(interrupt==='change'){v.cooperative=false;dispatch(72);v.cooperative=true}
      else if(interrupt==='context')execute(get(decisions,'sh_close_partnership'));
      else if(interrupt==='wrong')delete flags['sh_partner@from'];
   }
   Object.assign(v,id===73?first:second);
   dispatch(id);
 }
 a(!(has('sh_self_supply')&&has('sh_open_trade')));
 const outcome=has('sh_self_supply')?'strain':has('sh_open_trade')?'relief':'none';
 if(outcome!=='none'){
   a.equal(day,105);
   a.equal(flags[outcome==='strain'?'sh_self_supply':'sh_open_trade'],825);
 }
 return {opened,log,outcome};
}
const matrix=[],disruptions=[{sh_active:false},{sh_speaker:false},{is_at_war:true},{sh_special_danger:true},{dispute:true},{peer:false},{linked:false},{known:false},{cooperative:false}];
let interruptions=0;
for(const [k,first] of Object.entries(finances))for(const [j,second] of Object.entries(finances)){
 const cls=n=>['calm','flat'].includes(n)?'relief':['strain','drain'].includes(n)?'strain':'none';
 const result=probe({first,second});
 a.equal(result.outcome,cls(k)===cls(j)?cls(k):'none');
 a.deepEqual(result.log.map(e=>e[0]),cls(k)==='none'?[0,45]:[0,45,105]);
 matrix.push([k,j,result.outcome]);
 for(const interrupt of ['change','wrong','context']){
    a.equal(probe({first,second,interrupt}).outcome,'none');interruptions++;
 }
 for(const d of disruptions){
    a.equal(probe({first:{...first,...d},second}).outcome,'none');
    a.equal(probe({first,second:{...second,...d}}).outcome,'none');interruptions+=2;
 }
}
for(const level of [0,1,2,3,4,5,6])a.equal(probe({start:{level},first:finances.calm,second:finances.calm}).opened,level>=2);
for(const start of [{cooperative:false},{locked:false}])a(!probe({start}).opened);
a(!probe({initialFlags:{'sh_source@root':0}}).opened);
const annual=[];
for(const year of [2220,2315,2420])for(const treaties of [false,true]){
 const v={year,mid:2300,end:2400,room:true,energy:true,minerals:true,rivals:1,level:4,nomad:false,treaties,cover:false,open:true,civics:[],character:['is_democratic_authority','is_xenophile']};
 const base=weights({...v,history:[]}),strain=weights({...v,history:['sh_self_supply']}),relief=weights({...v,history:['sh_open_trade']});
 a(strain.home>base.home&&strain.hold>0);
 if(treaties)a(strain.bridge<base.bridge&&base.bridge<relief.bridge);
 else {a.equal(strain.bridge,0);a.deepEqual(base,relief)}
 annual.push({year,treaties,base,strain,relief});
}
const row=(f,k)=>get(parse('common/scripted_effects/'+f+'.txt'),k);
for(const [f,k] of [['sihai','sh_reopen'],['sihai_interrupt','sh_displace']])a.equal(get(row(f,k),'sh_close_partnership'),'yes');
console.log(JSON.stringify({scope:'Parsed decision subset with proxy engine inputs. Annual choices assume no overriding priority.',matrix,interruptions,annual},null,2));
