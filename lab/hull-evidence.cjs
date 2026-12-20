'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path');
function parseHull(data){
 const days=[],actions=[],changes=[];
 for(const raw of data.split(/\r?\n/)){
  const match=/\[(22\d\d)\.(\d+)\.(\d+)\] Log effect.*? SHLAB R 3 (.+)$/.exec(raw);
  if(!match)continue;
  const [,y,m,d,txt]=match,time=(y-2200)*360+(m-1)*30+(d-1);
  if(!txt.startsWith('day ')){actions.push([time,txt]);continue}
  const parts=txt.split(' ');
  assert.deepEqual(parts.filter((_,j)=>j%2===0),['day','stock','net','mil','build','science','yard','open']);
  const v=parts.filter((_,j)=>j%2===1).map(Number);
  assert(v.every(Number.isFinite));
  const [day,stock,net,mil,build,science,yard,open]=v;
  assert.equal(day,time);
  assert.equal(day,days.length+100);
  const prev=days.at(-1),row={day,stock,net,mil,build,science,yard,open};
  if(!prev||Math.abs(stock-prev.stock)>20||['mil','build','science','yard','open'].some(k=>prev[k]!==row[k]))changes.push([day,prev?+(stock-prev.stock).toFixed(3):null,mil,build,science,yard,open]);
  days.push(row);
 }
 return {days,actions,changes};
}


function observe(id,dir=p.resolve(__dirname,'../evidence')){
 const read=f=>fs.readFileSync(p.join(dir,id,f),'utf8');
 const log=read('events.txt'),proc=read('entry.txt');
 assert(/^exit=0$/m.test(proc)&&/SHUTDOWN complete\./.test(proc)&&/^launcher_exit=0$/m.test(read('launch.txt')));
 assert(log.includes('SHLIVE '+id+' finished')&&log.includes('SHLAB Q 3 host 人类联邦'));
 assert(log.includes('random=1212325994')&&log.includes('Specified Seed: 1411448905'));
 const {days,actions,changes}=parseHull(log);
 const end=/^R[6-9]$/.test(id)?330:640;
 assert.equal(days.length,end-99);
 assert.deepEqual(actions.at(-1),[end,'done']);
 const hits=k=>actions.filter(x=>x[1]===k).map(x=>x[0]);
 const dates=key=>log.split('\n').filter(s=>s.endsWith('SHLAB Q 3 '+key)).map(s=>{
  const [,y,m,d]=/\[(22\d\d)\.(\d+)\.(\d+)\] Log effect/.exec(s);
  return (y-2200)*360+(m-1)*30+(d-1);
 });
 const shifts=dates('native military');
 assert.deepEqual(shifts,dates('economic changed'));
 return {id,shifts,days,actions,changes,built:hits('built military'),lost:hits('lost military'),tagged:hits('lost tagged'),constructors:hits('built constructor'),samples:days.filter(s=>[158,225,245,361,540,640].includes(s.day))};
}
module.exports={parseHull,observe};
if(require.main===module){
 for(const id of process.argv.slice(2)) {
  const {shifts,actions,samples}=observe(id);
  console.log(JSON.stringify({id,shifts,actions,samples}));
 }
}
