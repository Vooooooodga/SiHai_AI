'use strict';
const a=require('node:assert/strict'),{memory}=require('./age.cjs');
const times=[90,239,240,360,449,450,540,720,729,730,735,900];
const sample=(s,day,weaker,from='B',level=4)=>s.simulate('read',{status:'fresh',day,weaker,from,level});
function trial({level=4,age=360,ethic='none',status='stale',prior='even',...other}={}){
 const s=memory();
 if(prior==='flip')sample(s,0,true,'B',level);
 if(prior!=='unknown')sample(s,prior==='flip'?90:0,prior==='behind','B',level);
 const day=age+(prior==='flip'?90:0);
 const v={day,level,ethic,status,...other};
 for(const f of v.flags||[])s.bank(v.root||'A').set(f,day+30);
 const before=[...s.bank('A')].filter(([f])=>/read_|parity|outmatched|fleet_flip/.test(f));
 const result=s.simulate('decide',v);
 if(status!=='fresh'){
  a.equal(result.reads,0);
  a.deepEqual([...s.bank('A')].filter(([f])=>/read_|parity|outmatched|fleet_flip/.test(f)),before);
 }
 return result;
}
function expect(level,age,ethic,prior,status){
 if(status!=='stale')return null;
 if(level<2)return .7;
 if(prior==='unknown'||age>=730)return null;
 if(prior==='flip'&&level>=4)return 1.4;
 const bad=prior==='behind';
 if(age<240)return bad?1.55:.55;
 const keep=bad?'militarist':'pacifist',drop=bad?'pacifist':'militarist';
 if(ethic===drop||age>=450&&ethic!==keep)return null;
 return bad?1.25:.8;
}
let pairs=0;
const grid=[];
for(const level of [0,1,2,3,4,5,6])for(const age of times)
 for(const ethic of ['none','militarist','pacifist','xenophile'])
 for(const prior of ['even','behind','unknown','flip'])for(const status of ['missing','stale']){
  const v={level,age,ethic,prior,status};
  const result=trial({...v,weaker:true});
  a.deepEqual(result,trial({...v,weaker:false}));
  const f=expect(level,age,ethic,prior,status);
  a.equal(result.applied,f,JSON.stringify(v));
  const baseline=45*({militarist:1.5,pacifist:.5,xenophile:.6}[ethic]??1)*(f??1);
  a(Math.abs(result.prob-baseline/(55+baseline))<1e-10);
  pairs++;
  if(level===4&&['none','militarist','pacifist'].includes(ethic)&&[90,360,540,730].includes(age)&&status==='stale')
    grid.push({age,ethic,prior,factor:f??1,pInvestigate:result.prob});
 }
for(const blocked of [{gap:true},{sh_watch_budget:false},{sh_staff_case:false},{sh_no_reentry:true},
 {has_research_agreement:true},{flags:['sh_spent']},{sh_pressure:false},{sh_free:false},{sh_deficit:true},
 {is_at_war:true},{sh_special_danger:true},{sh_active:false},{has_rival:false}]){
 const result=trial({...blocked,draw:0});
 a.equal(result.decision,'skip');a.equal(result.timer,null);
}
a.equal(trial({patrol:true}).applied,1.4);
a.equal(trial({flags:['sh_guard']}).applied,1.4);
a.equal(trial({prior:'behind',patrol:true}).applied,1.25);
a.equal(trial({flags:['sh_outmatched@B']}).applied,null);
a.equal(trial({from:'C'}).applied,null);
a.equal(trial({root:'C'}).applied,null);
a.equal(trial({prior:'unknown',patrol:true}).applied,null);
a.equal(trial({prior:'flip',flags:['sh_guard'],patrol:true}).applied,1.4);
const example={};
for(const prior of ['even','unknown','behind','flip']){
 example[prior]=trial({ethic:'pacifist',draw:.27,prior,age:360});
}
a.equal(example.even.decision,'wait');
a.equal(example.unknown.decision,'investigate');
a.equal(example.unknown.timer,390);
const story=memory();
sample(story,0,false);
const stale=story.simulate('decide',{day:360,ethic:'pacifist',status:'stale',weaker:true,draw:.27});
a.equal(stale.decision,'wait');a(!story.bank('A').has('sh_defend'));
const corrected=story.simulate('decide',{day:720,ethic:'pacifist',status:'fresh',weaker:true,level:4});
a.equal(corrected.decision,'defend');a.equal(corrected.reads,1);
a(!story.bank('A').has('sh_parity@B'));a(story.bank('A').has('sh_outmatched@B'));
a(story.bank('A').has('sh_fleet_flip@B'));
const verify=story.simulate('decide',{day:1080,status:'stale',ethic:'pacifist'});
a.equal(verify.applied,1.4);
sample(story,1440,true);a(!story.bank('A').has('sh_fleet_flip@B'));
const cases=memory();
sample(cases,0,false);sample(cases,12,true,'C');
cases.simulate('read',{day:99,status:'fresh',weaker:true,root:'B',from:'A'});
cases.simulate('reconnect',{day:100});
a(!cases.bank('A').has('sh_parity@B')&&!cases.bank('B').has('sh_outmatched@A'));
a(cases.bank('A').has('sh_outmatched@C'));
cases.simulate('reset',{day:110});
a(!cases.bank('A').has('sh_outmatched@C'));
a(!cases.bank('A').has('sh_read_short@C'));
a(!cases.bank('A').has('sh_any_assessment'));
const unavailable=memory();
for(const status of ['stale','missing']){
 a.equal(unavailable.simulate('read',{day:0,status,weaker:true}).reads,0);
 a.equal(unavailable.bank('A').size,0);
}
const pending=memory();
sample(pending,0,true);
const requested=pending.simulate('decide',{day:360,draw:0,status:'stale'});
a.equal(requested.timer,390);
a.equal(pending.bank('A').get('sh_spent'),1080);
a.equal(pending.simulate('decide',{day:720,draw:0,status:'stale'}).decision,'skip');
a.equal(pending.bank('A').get('sh_spent'),1080);
console.log(JSON.stringify({scope:'Offline conditional inquiry weights with supplied legal gates. Hypothetical hidden state, no measured AI error rate or completed operation.',
 hiddenPairs:pairs,example,story:{stale,corrected,verify},grid},null,2));
