'use strict';
// Independent observation of both government flags and capital-system fleet access.
// Times are days since 2200.01.01, not exact switching times between snapshots.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const read=(k,n='events.txt')=>fs.readFileSync(path.resolve(__dirname,'../evidence',k,n),'utf8');
const slots=[11,21,31],days=[8,19,21,35,49,55,57,58,62,69,85,87,103,132,145,147,162,178];
const parse=k=>{
 const trace=[],subjects={},events=[];
 for(const [idx,line] of read(k).trimEnd().split('\n').entries()){
    const m=line.match(/\[(22\d\d)\.(\d+)\.(\d+)\] Log effect, .*?line: \d+\. (.*)$/);
    if(!m){a(idx<3);continue}
    const [_,yy,mo,dd,raw]=m,day=(+yy-2200)*360+(+mo-1)*30+(+dd-1),msg=raw.trim(),r={day,msg,line:idx+1};
    trace.push(r);
    const q=msg.match(/^SHLAB L (11|21|31) (.+)$/);
    if(!q){events.push(r);continue}
    const id=q[1],v=q[2];
    if(v.startsWith('pair ')){a(!subjects[id]);subjects[id]={name:v.slice(5),samples:[],signals:[]};continue}
    const owner=subjects[id],last=owner.samples.at(-1);
    if(v==='begin'){
       a(!last||last.end&&day>last.day);
       owner.samples.push({day,line:idx+1,facts:[]});continue;
    }
    if(v==='end'){a(last&&!last.end&&last.day===day);last.end=idx+1;continue}
    if(last&&!last.end){a.equal(day,last.day);a(!last.facts.includes(v));last.facts.push(v);}
    else owner.signals.push({day,tag:v,line:idx+1});
 }
 a.deepEqual(Object.keys(subjects).map(Number),slots);
 for(const s of Object.values(subjects)){
   for(const {facts,end} of s.samples){
      a(end);a(facts.includes('host AI')&&facts.includes('peer AI'));
      a.notEqual(facts.includes('closes'),facts.includes('entry'));
      // A battlefield can make capital-system access diverge from the bilateral setting.
      if(!['L6','L7','L9'].includes(k))a.notEqual(facts.includes('peer closes'),facts.includes('return'));
   }
   a.deepEqual(s.samples.map(f=>f.day),k==='L1'?[8,20,33,45,47,63,83,112,157]:days);
 }
 a.deepEqual([trace.at(-1).day,trace.at(-1).msg],[k==='L1'?165:185,'SHLIVE '+k+' player_out ai_in specials_out end']);
 return {subjects,events,trace};
};
const frame=(trial,id,day)=>trial.subjects[id].samples.find(t=>t.day===day);
const has=(r,f)=>r.facts.includes(f);
function check(trial,id,day,yes,no=[]){
 const row=frame(trial,id,day); a(row);
 for(const k of yes)a(has(row,k),[id,day,'expected',k].join(' '));
 for(const k of no)a(!has(row,k),[id,day,'unexpected',k].join(' '));
}

const fixture=k=>read(k,'snapshot/mod/sihai_qa/events/assign.txt');
function compare(){
 const a1=parse('L1'),b=parse('L2'),c=parse('L3');
 for(const id of slots){
   check(a1,id,45,['control','closes','peer closes'],['entry','return']);
   check(a1,id,47,['entry','peer closes'],['closes','return']);
   a.equal(a1.subjects[id].signals[0].tag,'interface');
   a.equal(a1.subjects[id].signals[0].day,46);
   a.equal(b.subjects[id].name,c.subjects[id].name);
   a.deepEqual(b.subjects[id].signals,c.subjects[id].signals);
   a.deepEqual(b.subjects[id].samples.slice(0,2),c.subjects[id].samples.slice(0,2));
 }
 check(a1,21,157,['entry','return']);check(a1,31,157,['closes','peer closes']);
 check(a1,11,157,['closes','return']);
 const skip=fixture('L2').replace('country_event = { id = sihaiwater.33 days = 12 scopes = { from = from } }','# Report delivery omitted.');
 a.deepEqual(skip,fixture('L3'));
 const banner='SIHAI PASS ';
 const prompt=b.trace.filter(r=>r.msg.startsWith(banner));
 a(prompt.some(r=>r.day===20&&r.msg===banner+'proposed'));
 for(const step of ['opened','hold'])a(prompt.some(r=>r.day===56&&r.msg===banner+step));
 a(prompt.some(r=>r.day===86&&r.msg===banner+'first mutual'));
 a(prompt.some(r=>r.day===146&&r.msg===banner+'mutual access'));
 for(const id of [21,31]){
  for(const d of [21,35,49,55])check(b,id,d,['alert','addressed','queued','option','closes','peer closes'],['decision','entry','return']);
  check(b,id,57,['decision'],['option','queued']);
 }
 check(b,31,57,['closes','peer closes'],['attempt','tracking','entry']);
 check(b,21,57,['entry','peer closes','attempt','tracking','pace'],['return','closes','mutual']);
 for(const d of [69,85])check(b,21,d,['entry','return','tracking'],['both','mutual']);
 for(const d of [87,103,132,145])check(b,21,d,['entry','return','tracking','both'],['mutual']);
 for(const d of [147,162,178])check(b,21,d,['entry','return','mutual','previous access'],['tracking','both','pace','asymmetric']);
 check(b,21,178,['attempt','decision'],['alert','addressed']);
 for(const r of b.subjects[11].samples)for(const k of ['speaker','queued','alert','decision','attempt','mutual'])a(!has(r,k));
 a(!c.trace.some(r=>r.msg.startsWith(banner)));
 for(const id of slots)for(const r of c.subjects[id].samples)
   for(const k of ['queued','alert','decision','attempt','mutual'])a(!has(r,k));
 
 const d=parse('L4');
 a(!/sihaiwater\.(?:33|9\d)|flag = sh_(?:hit_crisis|sent@root) days/.test(fixture('L4')));
 for(const id of [21,31]){
   check(d,id,8,['incoming prepared','loss']);
   check(d,id,21,['alert','queued','addressed']);
   check(d,id,57,['decision']);
 }
 check(d,21,57,['closes'],['attempt']);
 check(d,31,57,['entry','tracking','attempt'],['closes','return']);
 check(d,31,58,['entry']);check(d,31,62,['closes'],['entry']);
 check(d,31,87,['closes','attempt'],['tracking','mutual','asymmetric']);
 check(d,31,178,['closes','attempt'],['tracking','mutual','asymmetric','alert']);
 check(d,11,8,['loss'],['incoming prepared']);
 a(d.events.some(t=>t.day===86&&t.msg==='SIHAI PASS interrupted'));
 const war=parse('L6');
 a(!/sihaiwater\.|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_/.test(fixture('L6')));
 a(read('L6','snapshot/mod/sihai_qa/common/on_actions/qa.txt').includes('on_fleet_destroyed_victim = { events = { shlab.11 } }'));
 const recorded=(day,msg)=>war.events.find(t=>t.day===day&&t.msg===msg);
 for(const [day,label] of [[10,'SHLAB L 32 engine victim'],[10,'SIHAI WARNING SENT'],[12,'SHLAB L 22 engine victim'],[12,'SIHAI WARNING HELD'],[22,'SIHAI REGIONAL ONE'],[22,'SIHAI PASS proposed'],[58,'SIHAI PASS opened'],[88,'SIHAI PASS first mutual']])a(recorded(day,label),label);
 check(war,31,8,['closes'],['loss','alert']);
 check(war,31,19,['loss','incoming prepared','peer closes','return'],['entry','alert']);
 check(war,21,19,['loss'],['incoming prepared']);
 check(war,31,35,['option','alert','queued','closes'],['entry']);
 check(war,31,57,['closes','queued'],['entry','attempt']);
 check(war,31,62,['entry','tracking','attempt'],['closes']);
 check(war,31,103,['entry','both','tracking'],['mutual']);
 a(recorded(148,'SIHAI PASS mutual access'));
 check(war,31,162,['entry','mutual','previous access'],['tracking']);

 const shock=parse('L5');
 for(const id of [21,31]){
   check(shock,id,35,['alert','queued','option']);
   check(shock,id,49,['alert','inflicted','queued'],['option']);
   check(shock,id,57,['inflicted','closes','alert'],['queued','decision','attempt']);
   check(shock,id,132,['closes','alert'],['inflicted','queued','decision','attempt']);
   check(shock,id,178,['closes'],['alert','queued','decision','attempt']);
   for(const f of shock.subjects[id].samples)a(!has(f,'attempt'));
 }
 a(shock.events.some(r=>r.day===56&&r.msg==='SIHAI PASS changed'));

 const noReview=parse('L7');
 a.equal(fixture('L6'),fixture('L7'));
 a(!noReview.trace.some(t=>t.msg.startsWith('SIHAI PASS')));
 const seq=x=>x.map(r=>[r.day,r.msg]);
 const both=seq(war.trace),natural=seq(noReview.trace);
 a.deepEqual(both.slice(0,228),natural.slice(0,228));
 a.deepEqual(both[228],[22,'SIHAI PASS proposed']);
 const skipped=both.filter(([d,m])=>!['SIHAI PASS proposed','SHLAB L 31 queued'].includes(m));
 a.deepEqual(skipped.slice(0,512),natural.slice(0,512));a.deepEqual(skipped[512],[58,'SIHAI PASS opened']);
 for(const date of days.filter(d=>d>=62)){
   check(noReview,31,date,['entry','return'],['attempt','decision','mutual']);
   check(war,31,date,['entry','return','attempt','decision']);
 }
 const discordance=exp=>slots.flatMap(id=>exp.subjects[id].samples.filter(t=>has(t,'peer closes')===has(t,'return')).map(t=>({id,day:t.day,line:t.line})));
 for(const exp of [war,noReview])a(discordance(exp).length>0);
 const surprise=parse('L9');
 const cleanQA=k=>fixture(k).split('\n').filter(line=>!line.includes('qa_nano')&&!line.includes('peer anonymous loss')&&!line.includes('attacker unknown')&&!line.includes('# No communications')).join('\n');
 a.equal(cleanQA('L9'),cleanQA('L6'));
 a(!fixture('L9').includes('establish_communications_no_message = event_target:qa_nano'));
 a(!surprise.events.some(t=>t.day<13&&/SIHAI (CRISIS LOSS|WARNING SENT)/.test(t.msg)));
 for(const id of slots){
   const tag='SHLAB L '+(id+1)+' ';
   const heard=surprise.events.find(t=>t.msg===tag+'attacker unknown');
   const classified=surprise.events.find(t=>t.msg===tag+'engine classified');
   a(heard&&classified&&heard.day<classified.day);
   a(surprise.events.some(t=>t.msg===tag+'engine victim'&&t.day===classified.day));
   check(surprise,id,19,['loss','peer anonymous loss'],['alert']);
   check(surprise,id,103,['loss'],['peer anonymous loss']);
 }
 for(const id of [21,31]){
   check(surprise,id,35,['alert','queued','addressed']);
   check(surprise,id,69,['entry','alert'],['queued','attempt']);
 }
 a(!surprise.events.some(t=>t.msg==='SIHAI PASS opened'));
 const motion=t=>t.facts.filter(s=>['closes','peer closes','entry','return'].includes(s));
 const contrasts=[];
 for(const [key,l,r] of [['L2/L3',b,c],['L6/L7',war,noReview],['L6/L9',war,surprise]]){
    for(const id of slots){
      const left=l.subjects[id],right=r.subjects[id];a.equal(left.name,right.name);
      const changes=left.samples.filter((t,i)=>motion(t).join()!==motion(right.samples[i]).join()).map(t=>t.day);
      a.deepEqual(changes,key==='L2/L3'&&id===21?days.filter(v=>v>=57):[]);
      contrasts.push({key,id,changes});
    }
 }
 for(const id of ['L6','L7','L9'])a.equal(discordance({L6:war,L7:noReview,L9:surprise}[id]).length,9);
 for(const id of slots)for(const d of days.filter(d=>d>=19))check(c,id,d,['closes','peer closes'],['entry','return']);
 const arms={L1:a1,L2:b,L3:c,L4:d,L5:shock,L6:war,L7:noReview,L9:surprise};
 return {contrasts,capitalDisagreements:Object.fromEntries(Object.entries(arms).map(([k,e])=>[k,discordance(e)])),scope:'Single seed, artificial borders. Capital-system entry permission is not a path, a transit order or proof of intent.',arms:Object.fromEntries(Object.entries(arms).map(([id,{subjects,events}])=>[id,{subjects,events}]))};
}
module.exports={parse,compare};
if(require.main===module)console.log(JSON.stringify(compare(),null,2));
