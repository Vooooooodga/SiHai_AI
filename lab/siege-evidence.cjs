'use strict';
// Country-specific readbacks rather than counts of generic log messages (same-day
// duplicates can be suppressed). No running game or original user files needed.
const a=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path');
const read=(n,f='events.txt')=>fs.readFileSync(p.resolve(__dirname,'../evidence',n,f),'utf8');
const input=n=>read(n,'snapshot/mod/sihai_qa/events/assign.txt');
function parse(n){
 const r={global:[],actors:{}};
 for(const raw of read(n).split('\n')){
   const match=/\[(22\d\d)\.(\d+)\.(\d+)\] Log effect.*? (SHLAB Q |SIHAI PORT |SIHAI LEDGER |SIHAI INDUSTRY |SIHAI RELIEF |SHLIVE )(.+)$/.exec(raw);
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

const days=[5,22,54,81,83,92,104,108,110,111,113,115,118,121,124,128,132,136,140,144,148,152,158,164,170,176,184,195,208,225,245,270];
const more=[284,305,319,325,330,345,361,367,381,405,432,450,484,510,540];
function bill(s,d){
 const x=values(s,d,'monthly alloys'),q=s.frames[d].find(k=>k.startsWith('counts ')).split(' '),p=values(s,d,'base');
 return {day:d,hp:p[0],armor:p[1],shield:p[2],platforms:+q[3],upkeep:+q[5],alloys:x[0],stock:x[6],parts:x[4],flags:s.frames[d].filter(k=>!k.includes(' ')),consumer:s.frames[d].some(k=>k.startsWith('consumer '))?values(s,d,'consumer'):null};
}

function run(n){
 const r=parse(n),short=['Q1','Q2','Q3','Q10'].includes(n);
 a.deepEqual(Object.keys(r.actors),ids);
 a(!/\bset_policy\s*=|id = sihaiwater\.|\bset_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_/.test(input(n)));
 for(const i of ids){
   const s=r.actors[i];
   a.deepEqual(hits(s,'test installation'),[4]);a.deepEqual(hits(s,'raid placed'),[7]);
   a(hits(s,'base disabled').includes(18));
   a.deepEqual(Object.keys(s.frames).map(Number),short?days:[...days,...more],n+' '+i);
   for(const t of [5,81,108])a.equal(bill(s,t).platforms,2,n+' platforms');
   const q=bill(s,108);
   a.equal(q.upkeep,hits(s,'native plating').length?.3:0);
   a(hits(s,'native plating').length<=1);
   if(q.upkeep)includes(s,108,'reinforced','capital field','duty');
   else includes(s,108,'standard');
 }
 return r;
}
// Compare physical and fiscal variables. Memory and case flags are the treatment.
const measured=(s,t)=>{const {flags,...v}=bill(s,t);return v;};
function contrast(q1,q2){
 a.equal(input('Q1'),input('Q2'));
 const pairs=[];
 for(const i of ids){
   const x=q1.actors[i],y=q2.actors[i];
   a.deepEqual(hits(x,'native plating'),i==='1'?[]:[82]);
   a.deepEqual(hits(y,'native plating'),[]);
   a.deepEqual(hits(x,'attack 3 2'),[109]);a.deepEqual(hits(y,'attack 3 2'),[109]);
   for(const d of days.filter(v=>v<=81))a.deepEqual(measured(x,d),measured(y,d));
   a.deepEqual(values(x,110,'opposition'),values(y,110,'opposition'));
   a.equal(values(x,110,'opposition')[0],5);
   for(const s of [x,y]){
     const held=i==='3'&&s===x;
     a.equal(hits(s,'battery loss 2').length,held?0:1);
     a.equal(bill(s,184).platforms,held?2:0);
     a.equal(bill(s,184).flags.includes('offline'),!held);
     a.equal(hits(s,'base disabled').length,held?1:2);
     if(held){
       a.deepEqual(hits(s,'battle won'),[178]);
       a.deepEqual(hits(s,'exit survivors'),[178]);
       a.deepEqual(hits(s,'enemy loss 5'),[178]);
       a.equal(bill(s,184).hp,.19568);
     }else a.deepEqual(hits(s,'port lost'),hits(s,'base disabled').slice(1));
   }
   pairs.push([x,y].map(s=>({actor:i,losses:[...hits(s,'battery loss 1'),...hits(s,'battery loss 2')],disabled:hits(s,'base disabled')[1]||null,win:hits(s,'battle won')[0]||null,series:days.map(t=>bill(s,t))})));
 }
 return pairs;
}

function escalation(all){
 const {Q3,Q4,Q5,Q6,Q7}=all;
 a.equal(input('Q4'),input('Q5'));
 const rows={};
 for(const n of ['Q3','Q4','Q5','Q6','Q7']){
   const r=all[n],p=r.actors[3],enabled=['Q4','Q6','Q7'].includes(n);
   a.deepEqual(hits(p,'reserves'),[90]);
   a.deepEqual(hits(p,'attack 4 3'),[109]);
   for(const k of ['has batteries','military loss','identified killer'])a(hits(p,k).includes(121));
   a.deepEqual(hits(p,'base disabled'),[18,153]);
   a.deepEqual(hits(p,'trace matched'),[153]);
   a.deepEqual(hits(p,'breach check'),[188,233]);
   a.deepEqual(hits(p,'native military'),n==='Q4'?[233]:[],n);
   a.deepEqual(hits(p,'economic changed'),hits(p,'native military'));
   a.deepEqual(hits(p,'native plating'),[82]);
   if(enabled){
     includes(p,124,'relief_open','actor','site','relief_lock');
     includes(p,158,'relief_first','relief_loss_seen','relief_lock');
     excludes(p,158,'relief_open','relief_second');
     includes(p,195,'relief_second','relief_loss_seen');excludes(p,195,'relief_first');
     excludes(p,245,'relief_first','relief_second');
     includes(p,319,'site','relief_lock','relief_loss_seen');
     excludes(p,325,'actor','site');
     includes(p,450,'relief_lock');excludes(p,484,'relief_lock');
     includes(p,540,'relief_loss_seen');
     a.deepEqual(hits(p,'eligible'),[188]);
   }else if(n==='Q5')for(const t of Object.keys(p.frames))excludes(p,t,'relief_lock','site','actor','relief_first','relief_second','relief_loss_seen');
   const seen=p.frames[245].includes('mobilized');
   a.equal(seen,n==='Q4');
   if(n==='Q4'){
     for(const d of [245,361,540]){includes(p,d,'mobilized','conversion','commit_econ');excludes(p,d,'flexible')}
     includes(p,319,'pace');excludes(p,325,'pace');
   }else for(const d of [245,270])includes(p,d,'flexible');
   if(n!=='Q3')rows[n]=[108,124,152,158,195,208,225,245,319,325,361,405,484,540].map(t=>bill(p,t));
 }
 const x=Q4.actors[3],y=Q5.actors[3],z=Q7.actors[3];
 for(const i of ids)for(const d of days.filter(t=>t<=225))a.deepEqual(measured(Q4.actors[i],d),measured(Q5.actors[i],d),'pre-decision '+i+' '+d);
 a.deepEqual(hits(y,'siege'),[188,233]);a.deepEqual(hits(x,'siege'),[188,233]);
 a.deepEqual(hits(y,'civil room'),[188,233]);a.deepEqual(hits(z,'civil room'),[188,233]);
 a.deepEqual(hits(z,'peer lives'),[188,233]);
 a.deepEqual(hits(z,'transferred'),[208]);
 a.deepEqual(hits(z,'successor threat'),[232]);a.deepEqual(hits(z,'successor distinct'),[232]);a.deepEqual(hits(z,'successor authorized'),[]);
 a.deepEqual(hits(z,'siege'),[188]);
 for(const n of ['Q6','Q7'])a(all[n].global.some(([day,txt])=>day===233&&txt==='SIHAI RELIEF release'));
 a(bill(x,245).alloys>bill(y,245).alloys&&bill(x,245).consumer[0]<bill(y,245).consumer[0]);
 a(bill(x,540).stock<bill(y,540).stock);
 return rows;
}

function supplies(all,rows){
 const a8=all.Q8.actors[3],a9=all.Q9.actors[3];
 a(!/\b(?:set_resource|add_resource|add_modifier)\s*=/.test(input('Q8')));
 a.equal((input('Q9').match(/\bset_resource\s*=/g)||[]).length,1);
 a(input('Q9').includes('resource = consumer_goods value = qa_drain'));
 for(const k of ['Q8','Q9']){
  const s=all[k].actors[3];
  a.deepEqual(hits(s,'attack 4 3'),[109]);
  a.deepEqual(hits(s,'reserves'),[]);
  a.deepEqual(hits(s,'trace matched'),[154]);
  a.deepEqual(hits(s,'base disabled'),[18,154]);
  a.deepEqual(hits(s,'siege'),[189,234]);a.deepEqual(hits(s,'attention'),[189,234]);
  a.deepEqual(hits(s,'civil room'),k==='Q8'?[189,234]:[189]);
  a.deepEqual(hits(s,'native military'),k==='Q8'?[234]:[]);
  includes(s,195,'relief_second','relief_loss_seen','room');
  excludes(s,245,'relief_second');
  rows[k]=rows.Q4.map(x=>bill(s,x.day));
 }
 for(const d of days.filter(t=>t<=208))a.deepEqual(bill(a8,d),bill(a9,d));
 a.deepEqual(hits(a9,'supply shock'),[210]);
 const x=bill(a8,225),y=bill(a9,225);
 a.deepEqual(x.consumer,[28.877,29.089,702.43]);
 a.deepEqual(y.consumer,[28.877,29.089,428.877]);
 a.equal(x.alloys,y.alloys);a.equal(x.stock,y.stock);
 for(const d of [245,361,540]){
   includes(a8,d,'mobilized','conversion','commit_econ');excludes(a8,d,'flexible');
   includes(a9,d,'flexible');excludes(a9,d,'mobilized','conversion','commit_econ');
 }
 a(all.Q9.global.some(([d,k])=>d===234&&k==='SIHAI RELIEF release'));
}
function verify(){
 const all=Object.fromEntries(Array.from({length:10},(_,j)=>['Q'+(j+1),run('Q'+(j+1))]));
 const pairs=contrast(all.Q1,all.Q2),rows=escalation(all);
 supplies(all,rows);
 const held=all.Q10.actors[3];
 a.deepEqual(hits(held,'attack 3 2'),[109]);
 a.deepEqual(hits(held,'military loss'),[122]);a.deepEqual(hits(held,'battle won'),[178]);
 a.deepEqual(hits(held,'base disabled'),[18]);a.deepEqual(hits(held,'native military'),[]);
 includes(held,208,'relief_open','relief_lock');excludes(held,225,'relief_open');
 for(const d of days)excludes(held,d,'relief_loss_seen','relief_first','relief_second');
 a.equal(bill(held,270).platforms,2);
 const ledger=require('./ledger-evidence.cjs');
 a.equal(input('Q11'),input('P8'));a.deepEqual(ledger.parse('Q11').actors,ledger.parse('P8').actors);
 for(const f of ['common/on_actions/qa.txt','common/static_modifiers/qa.txt']){
    const rel='snapshot/mod/sihai_qa/'+f;
    a.equal(read('Q11',rel),read('P8',rel));a.equal(read('Q4',rel),read('Q5',rel));a.equal(read('Q8',rel),read('Q9',rel));
 }
 a(!read('Q11').includes('SIHAI RELIEF'));
 return {pairs,rows};
}

module.exports={parse,bill,hits,verify};if(require.main===module)console.log(JSON.stringify(verify(),null,2));
