'use strict';
// Rebuild the comparison from saved in-game event excerpts and the actual fixture files.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {parse,get}=require('./syntax.cjs');
const read=(n,f='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',n,f),'utf8');
const qa=n=>read(n,'snapshot/mod/sihai_qa/events/assign.txt');
const offer=get(parse('common/scripted_effects/sihai_warning.txt'),'sh_offer_warning');
const select=get(get(offer,'if'),'random_relation');
function trace(n){
 const text=read(n), file='../../evidence/'+n+'/snapshot/mod/sihai_qa/events/assign.txt';
 a(text.includes('random=1212325994')&&text.includes('Specified Seed: 1411448905')&&text.includes('SHLAB L difficulty 4'),n);
 const event=parse(file).find(([k,,v])=>k==='country_event'&&get(v,'id')==='shlab.21')[2];
 const immediate=get(event,'immediate'), loop=get(immediate,'while'),route=get(loop,'random_relation');
 a.equal(get(loop,'count'),'320');
 for(const k of ['limit','weights'])a.deepEqual(get(route,k),get(select,k));
 a.deepEqual(route.slice(2),[['change_variable','=',[['which','=','qa_hits'],['value','=','1']]]]);
 a.equal((qa(n).match(/id = sihaiwater\.31 /g)||[]).length,1);
 const group=text.split('SHLAB M one staged loss');
 a.equal(group.length,2,n);
 const hits=Object.fromEntries([...group[0].matchAll(/SHLAB M (\d+) draws (\d+)/g)].map(([,k,m])=>[k,+m]));
 a.equal(Object.values(hits).reduce((x,y)=>x+y,0),320,n);
 const eligible=[...group[0].matchAll(/SHLAB M (\d+) eligible (.+)/g)].map(([,id,name])=>[id,name]);
 a.equal(eligible.length,Object.keys(hits).length,n);
 const tags=[...group[0].matchAll(/SHLAB M (\d+) (mutual|open|source|gate|clash|pact|federal)\n/g)].map(([,i,t])=>i+' '+t).sort();
 a.equal((group[1].match(/SHLAB M receipt check/g)||[]).length,2,n);
 const sent=[...new Set([...group[1].matchAll(/SHLAB M (\d+) sent/g)].map(x=>x[1]))];
 const received=[...new Set([...group[1].matchAll(/SHLAB M (\d+) received/g)].map(x=>x[1]))];
 const first=group[1].slice(0,group[1].lastIndexOf('SHLAB M receipt check'));
 const decisions=Array.from(first.matchAll(/SIHAI WARNING (HELD|SENT)/g),x=>x[1]);
 a(group[0].includes('SHLAB M crisis')&&group[0].includes('SHLAB M free'));
 a(group[1].includes('SIHAI CRISIS LOSS'));
 return {eligible,hits,tags,decisions,sent,received};
}
function compare(){
 const row=Object.fromEntries([...Array.from({length:9},(_,i)=>'M'+(i+1)),'M11','M12','M13'].map(n=>[n,trace(n)]));
 for(const n of ['M1','M2'])a.equal(row[n].eligible.length,1);
 for(const n of ['M3','M4','M5']){
  a.deepEqual(row[n].eligible,row.M3.eligible);
  a.equal(row[n].eligible.length,2);
  a(read(n).includes('SHLAB M owns gate'));
 }
 a.equal(qa('M4'),qa('M3').replace('type = gray_goo\n','type = awakened_marauders\n'));
 a(read('M3').includes('SHLAB M edge tracked'));
 a(read('M5').includes('SHLAB M remote structure')&&!read('M5').includes('SHLAB M remote tracked'));
 a(row.M3.tags.includes('40 gate')&&!row.M5.tags.includes('40 gate'));
 a(row.M3.hits[40]>row.M5.hits[40]);
 a.equal(qa('M7'),qa('M6').replace('# retain the measured experience','remove_country_flag = sh_mutual@from'));
 for(const n of ['M6','M7']){
   a(read(n).includes('SIHAI PASS mutual access')&&read(n).includes('SHLAB M reciprocal observed'));
   a(row[n].tags.includes('22 open')&&row[n].tags.includes('40 open')&&row[n].tags.includes('22 source'));
 }
 a.deepEqual(row.M6.eligible,row.M7.eligible);
 a.deepEqual(row.M6.tags.filter(x=>x!=='22 mutual'),row.M7.tags);
 a(row.M6.tags.includes('22 mutual')&&row.M6.hits[22]>row.M7.hits[22]);
 a(!row.M9.tags.includes('40 gate')&&read('M9').includes('SHLAB M edge tracked')&&read('M9').includes('SHLAB M owns gate'));
 a(qa('M9').includes('type = awakened_marauders'));
 a(read('M9','engine.txt').includes('marauder.501')&&!read('M9','engine.txt').includes('Failed to randomize ethics'));
 a(read('M4','engine.txt').includes('Failed to randomize ethics'));
 a.equal(qa('M12'),qa('M11').replace('target = event_target:qa_other.star','target = root.capital_scope.solar_system.star'));
 for(const n of ['M8','M11','M12']){
   a(read(n).includes('SHLAB M visitor visible')&&read(n).includes('SHLAB M intruder visible'));
   a.equal(row[n].tags.includes('40 clash'),n!=='M11');
   a.deepEqual(row[n].eligible,row.M3.eligible);
 }
 for(const n of ['M3','M5','M6','M7','M8','M9','M11','M12']){
   const s=row[n];
   a.deepEqual(s.eligible,[['22','人类联邦'],['40','卡札姆星海国度']]);
   a.equal(s.decisions.length,1,n);
   a.equal(s.sent.length,s.decisions[0]==='SENT'?1:0,n);
   a.deepEqual(s.sent,s.received,n);
 }
 a.deepEqual(row.M8.received,['40']);
 a.deepEqual(row.M11.received,['22']);
 a(read('M11').includes('SIHAI PASS opened')&&read('M11').includes('SIHAI PASS mutual access'));
 const shots=read('M11').split('\n').filter(x=>x.includes('SHLAB L 21 '));
 const seen=(date,signal)=>shots.some(x=>x.includes('['+date+']')&&x.endsWith('SHLAB L 21 '+signal));
 for(const state of ['closes','peer closes'])a(seen('2200.1.22',state));
 for(const state of ['entry','return'])a(seen('2200.3.10',state));
 a(row.M12.hits[40]>row.M11.hits[40]);
 a.equal(qa('M12'),qa('M13'));
 a.deepEqual(row.M12.hits,row.M13.hits);
 a.deepEqual(row.M12.tags,row.M13.tags);
 a.deepEqual(row.M12.received,['40']);
 a.equal(row.M13.decisions.length,1);
 a(read('M13').includes('SIHAI PASS mutual access'));
 a(read('M13').includes('SIHAI PASS opened')&&!read('M12').includes('SIHAI PASS opened'));
 a(read('M11').includes('[2200.3.1]')&&(read('M11').match(/SIHAI CRISIS LOSS/g)||[]).length===2);
 a.deepEqual(row.M13.sent,row.M13.received);
 a.deepEqual(row.M13.received,['22']);
 a(read('M13').includes('SIHAI PASS proposed')&&!read('M12').includes('SIHAI PASS proposed'));
 for(const n of ['M12','M13']){
   const frame=read(n).split('\n').filter(x=>x.includes('[2200.3.10]')&&x.includes('SHLAB L 21 '));
   for(const k of ['entry','return'])a(frame.some(x=>x.endsWith('SHLAB L 21 '+k)),n);
 }
 return {row,scope:'One seed, 320 selection-only draws per setup. Decisions cover only the first staged loss through the second receipt check. M1, M2 and M4 are diagnostics. M9 is a type probe, with engine warnings.'};
}
module.exports={compare};
if(require.main===module)console.log(JSON.stringify(compare(),null,2));
