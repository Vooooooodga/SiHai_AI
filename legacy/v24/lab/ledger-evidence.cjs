'use strict';
// Country-specific readbacks rather than counts of generic log messages (same-day
// duplicates can be suppressed). No running game or original user files needed.
const a=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path');
const read=(n,f='events.txt')=>fs.readFileSync(p.resolve(__dirname,'../evidence',n,f),'utf8');
const input=n=>read(n,'snapshot/mod/sihai_qa/events/assign.txt');
function parse(n){
 const r={global:[],actors:{}};
 for(const raw of read(n).split('\n')){
   const match=/\[(22\d\d)\.(\d+)\.(\d+)\] Log effect.*? (SHLAB P |SHLAB C22 |SIHAI PORT |SIHAI LEDGER |SIHAI INDUSTRY |SHLIVE )(.+)$/.exec(raw);
   if(!match)continue;
   const [,y,m,d,key,row]=match,t=(y-2200)*360+(m-1)*30+(d-1);
   if(!key.startsWith('SHLAB')||!/^\d+ /.test(row)){r.global.push([t,key+row]);continue}
   const id=row.split(' ')[0],event=row.slice(id.length+1),s=r.actors[id]??={events:[],frames:{}};
   if(event==='begin'){a(!s.reading&&!s.frames[t]);s.frames[t]=[];s.reading=true;}
   else if(event==='end'){a(s.reading&&s.frames[t]);delete s.reading;}
   else if(s.reading){a(s.frames[t]);s.frames[t].push(event)}
   else s.events.push([t,event]);
 }
 for(const s of Object.values(r.actors))a(!s.reading,n);
 return r;
}
const ids=['1','2','3'],tags=['base disabled','actual raider','seen','known','same','hostile','owner control'];
const hits=(s,e)=>s.events.filter(x=>x[1]===e).map(x=>x[0]);
const frameHas=(s,d,...keys)=>keys.every(x=>s.frames[d].includes(x));
const includes=(s,d,...keys)=>{a(s.frames[d],String(d));for(const k of keys)a(s.frames[d].includes(k),d+' lacks '+k)};
const excludes=(s,d,...keys)=>{a(s.frames[d],String(d));for(const k of keys)a(!s.frames[d].includes(k),d+' unexpectedly has '+k)};
const values=(s,t,group)=>{
 const rows=s.frames[t].filter(x=>x.startsWith(group+' '));
 a.equal(rows.length,1,group+' day '+t);
 const v=rows[0].slice(group.length+1).split(' ').map(Number);
 a(v.every(Number.isFinite),group);return v;
};
function entry(s,t){
 const month=r=>{const [net,rev,out,ships,parts,ratio,stock]=values(s,t,'monthly '+r);
   return {net,rev,out,ships,parts,ratio,stock};};
 const count=s.frames[t].find(x=>x.startsWith('counts ')).split(' ');
 return {d:+t,local:+count[3],batteries:+count[1],ions:+count[2],rate:+count[5],energy:month('energy'),alloys:month('alloys'),food:month('food')};
}
const vec=(s,t,r)=>Object.values(entry(s,t)[r]);
const close=(x,y,e=.00003)=>a(Math.abs(x-y)<e,JSON.stringify([x,y,e]));
const diff=(x,y)=>+(x-y).toFixed(5);
const at=(s,d,k)=>s.frames[d].includes(k);
const resources=['energy','alloys'],dates=[5,10,22,27,31,35,40,54,56,60,61,63,65,74,76,79,81,83,84,87,89,90,92,94,97,104,107,116,119,124,127,139,148,151,156,179,184];
const stats=(r,i,d)=>entry(r.actors[i],d);
function checked(n){
 const r=parse(n);
 a.deepEqual(Object.keys(r.actors),ids);
 for(const k of ['Apocalypse','Nemesis','level4','clans'])a(r.global.some(([d,t])=>d===4&&t==='SHLAB P '+k));
 a(!/\bset_policy\s*=/.test(input(n)));a(!read(n).includes('leftover'));a(!read(n).includes('unconfirmed'));
 for(const i of ids){
  const s=r.actors[i];a.deepEqual(hits(s,'test installation'),[4]);a.deepEqual(hits(s,'raid placed'),[7]);
  for(const k of tags)a.deepEqual(hits(s,k),[18],n+' '+i+' '+k);
  a.deepEqual(Object.keys(s.frames).map(Number),dates);
  for(const d of dates){
   const f=entry(s,d);a.deepEqual([f.local,f.batteries,f.ions],[2,2,0]);
   for(const resource of resources){
    const {net,rev,out,ratio}=f[resource];a(out>0);close(rev-out,net);close(net/out,ratio);
   }
  }
 }
 return r;
}
function costs(a1,b1,i){
 return dates.map(d=>{
    const x=stats(a1,i,d),y=stats(b1,i,d);
    const delta=r=>Object.fromEntries(Object.keys(x[r]).map(k=>[k,diff(x[r][k],y[r][k])]));
    return {d,energy:delta('energy'),alloys:delta('alloys')};
 });
}
function ratios(trial){
 const summary={nonzero:0,zero:0,comparisons:0,grossMismatches:0};
 for(const s of Object.values(trial.actors))for(const d of dates)for(const r of [...resources,'consumer_goods']){
   const [net,rev,out,b]=values(s,d,'compare '+r);
   if(out>0){summary.nonzero++;close(net/out,b);close(rev-out,net);}
   else{a(net===0&&rev===0&&b>1e8);summary.zero++}
   for(const f of [0,.3,.6,1,1.3,1.6,2]){
      const yes=at(s,d,'ratio '+r+' '+f);summary.comparisons++;
      a.equal(yes,b>f);if(out>0&&yes!==(rev/out>f))summary.grossMismatches++;
   }
 }
 return summary;
}
const policy=(r,which)=>{
 for(const i of ids){
   const s=r.actors[i],applied=which.includes(i);
   for(const k of ['native change','native plating'])a.deepEqual(hits(s,k),applied?[82]:[]);
   for(const d of dates){
     const armed=applied&&d>82;
     for(const k of ['reinforced','capital field','duty'])a.equal(at(s,d,k),armed,i+' d'+d+' '+k);
     a.equal(at(s,d,'standard'),!armed);a.equal(at(s,d,'free'),!armed);
     a.equal(entry(s,d).rate,armed?.3:0);
   }
 }
};
function paired(){
 const series=Object.fromEntries(['P1','P2','P3','P4','P5','P6'].map(n=>[n,checked(n)]));
 const {P1,P2,P3,P4,P5,P6}=series;
 policy(P1,'3');policy(P2,'');policy(P3,'3');policy(P4,'23');policy(P5,'2');policy(P6,'23');
 const prices={};
 for(const [name,x,y,target] of [['P1',P1,P2,3],['P4',P4,P3,2],['P6',P6,P5,3]]){
   a.equal(input(name),input({P1:'P2',P4:'P3',P6:'P5'}[name]));
   for(const id of ids)for(const d of dates.filter(t=>t<=81)){
     a.deepEqual(stats(x,id,d),stats(y,id,d),name+' id '+id+' d'+d);
     if(name==='P6')a.deepEqual(x.actors[id].frames[d],y.actors[id].frames[d]);
   }
   const rows=costs(x,y,target);
   for(const row of rows){
     const due=row.d>=92;
     close(row.energy.parts,due?.96:0);close(row.alloys.parts,due?.18:0);
     close(row.energy.ships,0);close(row.alloys.ships,0);
     if(name==='P1'){close(row.energy.out,due?.96:0);close(row.alloys.out,due?.18:0)}
   }
   prices[name]=rows;
 }
 const audit=ratios(P3);
 a.deepEqual(audit,{nonzero:296,zero:37,comparisons:2331,grossMismatches:466});
 for(const d of [54,81]){
    excludes(P3.actors[2],d,'margin','sample');
    includes(P4.actors[2],d,'margin','sample','gestalt');
    for(const q of [P5,P6])includes(q.actors[3],d,'margin','sample','free');
 }
 const weakened=stats(P5,3,81).alloys;
 close(weakened.net,2.19926);close(weakened.parts,.58074);
 close(weakened.net-weakened.parts/2,1.90889);
 close(stats(P4,1,54).energy.stock,247.95962);
 close(stats(P4,2,54).energy.ratio,.56665);
 a(P5.global.some(([d,k])=>d===82&&k==='SIHAI LEDGER reserve withheld'));
 a(!P6.global.some(([d,k])=>k.includes('reserve withheld')));
 close(stats(P5,3,92).alloys.net,1.88846);close(stats(P6,3,92).alloys.net,1.70846);
 close(prices.P1.at(-1).energy.stock,-3.86215);close(prices.P1.at(-1).alloys.stock,-.72);
 const scenarios=encounters();
 return {series,prices,audit,scenarios};
}
function encounters(){
 const result={};a.equal(input('P8'),input('P9'));
 a.equal(input('P10').replace('type = marauder_raiders','type = awakened_marauders'),input('P11'));
 a.equal(input('P12').replace(/\n   authority = auth_imperial[\s\S]*?ignore_initial_colony_error = yes/,''),input('P11'));
 const names=['卡札姆星海国度','人类联邦','加尔克弗奇邦联','星海德萨坎联合'];
 for(const n of ['P7','P8','P9','P10','P12','P13']){
  const r=parse(n),raid=n==='P10',khan=['P12','P13'].includes(n),short=n==='P12',staged=n!=='P7';
  a(!/\bset_policy\s*=|id = sihaiwater\./.test(input(n)));
  a(r.global.some(([d,x])=>d===8&&x==='SHLAB C22 difficulty 4'));
  a.equal(Object.keys(r.actors).length,4);
  const sample=result[n]=[];
  for(const [i,s] of Object.entries(r.actors)){
   const name=names[i-1];
   for(const e of ['host '+name,'deployed'])a.deepEqual(hits(s,e),[8],n+' '+i+' '+e);
   a.deepEqual(hits(s,'hostile'),raid?[]:[8]);
   a.deepEqual(hits(s,'linked'),n==='P13'?[]:[8]);
   if(n==='P13')a(r.global.some(([t,k])=>t===8&&k==='SHLAB C22 khan raised'));
   if(raid||khan)a.deepEqual(hits(s,raid?'local identity':'crisis identity'),[8]);
   const lost=hits(s,'military lost');a.equal(lost.length,raid?2:1);
   if(raid)a.equal(lost[1],[102,112,91,92][i-1]);
   const day=lost[0],first=day+44,second=day+104;
   if(!khan&&!raid)a.equal(day,[10,12,9,12][i-1]);
   a.deepEqual(hits(s,'fixture new outpost'),staged?[first-1,second-1]:[]);
   includes(s,16,raid?'raid':'loss');
   excludes(s,16,raid?'loss':'raid');
   const native=hits(s,'native military');
   a.deepEqual(hits(s,'native change'),native);
   const switched=(n==='P8'||khan)?i<3:n==='P9'&&i==='2';
   a.deepEqual(native,switched?[day+105]:[],n+' '+i);
   const report=t=>{
     const [net,gross,out,ratio]=values(s,t,'compare consumer_goods');
     const [stock,alloys,reserve]=values(s,t,'balance');
     a(out>0);close(net/out,ratio);close(gross-out,net);
     return {t,net,gross,out,ratio,stock,alloys,reserve,military:at(s,t,'military'),room:at(s,t,'room'),present:at(s,t,'inside'),seen:at(s,t,'visible combatant'),case:at(s,t,'case'),repeat:at(s,t,'repeat')};
   };
   const ahead=staged?[first,second].map(report):[];
   if(staged)for(const t of [first,second]){
     includes(s,t,'consent','legal','available','needs','liquid');
     a.equal(at(s,t,'cautious'),i>=3);
     if(raid||khan)includes(s,t,'visible combatant');
     if(raid){
       includes(s,t,'raid','raid memory');excludes(s,t,'loss','assess','inside','case','repeat');
     }else{
       includes(s,t,'loss','inside');
       a.equal(at(s,t,'case'),switched);
     }
   }
   if(!staged)for(const t of [60,109,124])excludes(s,t,'repeat','case','inside');
   const after=[124,short?133:182].map(report);
   for(const x of after){
     a.equal(x.military,switched);
     if(switched){includes(s,x.t,'switched','cooldown');excludes(s,x.t,'consent')}
   }
   sample.push({name,day,lost,raid,switched:native[0]||null,ahead,after});
  }
 }
 for(let i=0;i<4;i++)for(let j of [0,1]){
  const x=result.P8[i].ahead[j],y=result.P9[i].ahead[j];
  for(const k of ['t','net','gross','out','ratio','stock','alloys','reserve'])a.equal(x[k],y[k]);
 }
 a(result.P8[0].after[0].alloys>result.P9[0].after[0].alloys);
 a(result.P8[0].after[1].alloys<result.P9[0].after[1].alloys);
 return result;
}
function cards(){
 const {series,prices,scenarios}=paired(),frames=[81,83,90,92,124,151,184];
 const pairings=[['P4','P3',2],['P5','P6',3],['P1','P2',3]];
 return {frames,scenarios,bills:pairings.map(pair=>frames.map(t=>pair.slice(0,2).map(n=>{
   const s=series[n].actors[pair[2]],bill=entry(s,t);
   return {n,bill,field:at(s,t,'capital field'),standard:at(s,t,'standard')};
 })))};
}
module.exports={parse,entry,values,paired,cards};
if(require.main===module)console.log(JSON.stringify(paired(),null,2));
