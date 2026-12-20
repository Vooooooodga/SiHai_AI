'use strict';
const a=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path'),{observe}=require('./hull-evidence.cjs');
function verify(){
 const read=(n,f='events.txt')=>fs.readFileSync(p.join(__dirname,'../evidence',n,f),'utf8');
 const qa=n=>read(n,'snapshot/mod/sihai_qa/events/assign.txt');
 a.equal(qa('R4'),qa('R5'));
 a.equal(qa('R6').replace('which = r_day value = 223','which = r_day value = 240'),qa('R7'));
 a.equal(qa('R7').replace('module = shipyard','module = anchorage').replace('test shipyard','test anchorage'),qa('R8'));
 const cut=qa('R9').indexOf('  if = {\n   limit = { check_variable = { which = r_day value = 241');
 a(cut>0);
 a.equal(qa('R9').slice(0,cut)+qa('R9').slice(qa('R9').indexOf('  export_resource_stockpile_to_variable = { resource = alloys variable = r_stock }')),qa('R7'));
 const rows={};
 for(const [n,shifts,wait,alt,decision] of [
  ['R4',[],true,[],'no outlet'],['R5',[230],false,[],null],['R6',[230],false,[234,254,330],null],
  ['R7',[250],true,[254,330],'converted'],['R8',[],true,[],'no outlet'],['R9',[],true,[254,330],'stand down']]){
  const r=observe(n),hits=k=>r.actions.filter(x=>x[1]===k).map(x=>x[0]);
  a(!/\bset_policy\s*=|id = sihaiwater\.|set_(timed_)?country_flag\s*=\s*(\{\s*flag\s*=\s*)?sh_/.test(qa(n)));
  a.deepEqual(hits('lost marked'),[212]);
  a.deepEqual(hits('loss memory'),n==='R5'?[]:[215,234,254]);
  a.deepEqual(hits('waiting'),wait?[234]:[]);
  a.deepEqual(hits('alternative'),alt);
  a.deepEqual(r.shifts,shifts);
  a.deepEqual(hits('military policy'),[215,234,254,330].filter(t=>t>=shifts[0]));
  a.deepEqual(hits('free policy'),[215,234,254,330].filter(t=>!shifts.length||t<shifts[0]));
  a.deepEqual(hits('test withdraw'),n==='R9'?[241]:[]);
  if(decision)a(read(n).split('\n').some(x=>x.includes('[2200.9.11]')&&x.endsWith('SIHAI YARD '+decision)));
  if(wait)a(read(n).split('\n').some(x=>x.includes('[2200.8.21]')&&x.endsWith('SIHAI YARD wait')));
  const yard=n==='R6'?223:['R7','R9'].includes(n)?240:null;
  a.deepEqual(hits('test shipyard'),yard?[yard]:[]);
  a.deepEqual(hits('test anchorage'),n==='R8'?[240]:[]);
  a.equal(r.days[245-100].yard,yard?2:1);
  a.equal(r.days[245-100].open,yard?1:0);
  rows[n]=r;
 }
 a.deepEqual(rows.R4.days.slice(0,141),rows.R5.days.slice(0,141));
 for(const r of Object.values(rows))a.deepEqual(r.days.slice(0,123),rows.R4.days.slice(0,123));
 return Object.values(rows).map(r=>({id:r.id,shifts:r.shifts,events:r.actions.filter(([t])=>t>=210),days:r.days.filter(d=>[210,213,225,245,254,330,540,640].includes(d.day))}));
}
module.exports={verify};
if(require.main===module)console.log(JSON.stringify(verify(),null,2));
