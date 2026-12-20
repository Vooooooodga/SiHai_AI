'use strict';
// Owner-side ten- and twenty-day snapshots. Does not call or inspect a live game.
const fs=require("node:fs"),path=require("node:path"),a=require('node:assert/strict');
const file=(n,f='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',n,f),'utf8');
const actors=[11,12,21,22,31,32];
function parse(n,tag='J'){
 a(['J','K'].includes(tag));
 const prefix=new RegExp('^SHLAB '+tag+' (11|12|21|22|31|32) (.*)$');
 const res={id:n,actors:Object.fromEntries(actors.map(i=>[i,{id:i,frames:[],callbacks:[]}])) ,trace:[]};
 let raw=file(n).trimEnd().split('\n');
 for(const [i,s] of raw.entries()){
   const m=s.match(/\[(22\d+)\.(\d+)\.(\d+)\] Log effect, .*?line: \d+\. (.*)$/);
   if(!m){a(i<3,s);continue}
   const [,y,mo,d,msg]=m,at=y+'.'+mo+'.'+d,day=(+y-2200)*360+(+mo-1)*30+(+d-1);
   const row={at,day,line:i+1,msg:msg.trim()};
   res.trace.push(row);
   const t=msg.match(prefix);
   if(!t)continue;
   const p=res.actors[t[1]],z=t[2].trim();
   if(z.startsWith('pair ')){a(!p.pair);p.pair=z.slice(5);continue;}
   if(z.startsWith('engine ')){p.callbacks.push({at,day,line:i+1,kind:z.slice(7)});continue;}
   if(z==='initial'||z.startsWith('round ')){
     const r=z==='initial'?0:+z.slice(6);a.equal(r,p.frames.length);
     p.frames.push({r,day,at,line:i+1,flags:[]});
     continue;
   }
   const q=p.frames.at(-1);
   a(q&&!q.end&&q.day===day,[n,s].join(' '));
   if(z.startsWith('ledger ')){
     q.stock=z.slice(7).split(/\s+/).map(Number);a.equal(q.stock.length,4);a(q.stock.every(Number.isFinite));
   }
   else if(z==='end'||z==='initial end'){q.end=i+1;a(q.stock);}
   else q.flags.push(z);
 }
 for(const p of Object.values(res.actors)){
    a(p.pair);
    for(const q of p.frames){
     a(q.end>q.line);
     const d=q.r===0?46:47+10*Math.min(q.r-1,16)+20*Math.max(0,q.r-17);
     a.equal(q.day,d,n+' '+p.id+' '+q.r);
    }
 }
 return res;
}
const first=(p,k)=>p.frames.find(f=>f.flags.includes(k));
const entry=(p,k='network')=>p.callbacks.find(r=>r.kind===k);
const firstDiff=(x,y)=>{
 let i=0;
 while(x.trace[i]&&y.trace[i]&&x.trace[i].day===y.trace[i].day&&x.trace[i].msg===y.trace[i].msg)i++;
 return {same:i,left:x.trace[i],right:y.trace[i]};
};

const firstAt=(p,k)=>first(p,k)?.day??null;
const point=q=>q?{day:q.day,at:q.at,line:q.line}:null;
const has=(f,k)=>f.flags.includes(k);
const qa=n=>path.join(__dirname,'../evidence',n,'snapshot/mod');
function checkFixture(l,r,change){
 const files=n=>fs.readdirSync(qa(n),{recursive:true}).filter(f=>f.startsWith('sihai_qa')&&fs.statSync(path.join(qa(n),f)).isFile()).sort();
 a.deepEqual(files(l),files(r));a(files(l).includes('sihai_qa/events/assign.txt'));
 for(const f of files(l)){
   const x=file(l,'snapshot/mod/'+f),y=file(r,'snapshot/mod/'+f);
   if(change&&f==='sihai_qa/events/assign.txt'){
     a.notEqual(x,y);a.equal(x.replace('always = no } # only experimental switch','always = yes } # only experimental switch'),y);
   }else a.equal(x,y);
   a(!/assign_envoy\s*=|create_spy_network\s*=|set_intel\s*=|start_espionage_operation\s*=/.test(x+y));
 }
}
function compare(){
 checkFixture('J1','J2',false);
 checkFixture('J3','J4',true);
 const [x,y,u,v]=['J1','J2','J3','J4'].map(n=>parse(n));
 const pairs=[21,22,32];
 const result={experiment:'conditioned allocation, 1 shared world seed. No natural occurrence rates.',firstDifference:[firstDiff(x,y),firstDiff(u,v)],arms:{}};
 for(const arm of [x,y,u,v]){
  const n=arm.id,extended=arm===u||arm===v;
  const end=arm.trace.at(-1);
  a.equal(end.msg,'SHLIVE '+n+' player_out ai_in specials_out end');
  a.equal(end.day,extended?600:420);a(!file(n).includes('mismatch'));
  const report=result.arms[n]={end:point(end),series:{}};
  for(const id of actors){
   const p=arm.actors[id],f=p.frames[0],ref=x.actors[id];
   a.equal(p.pair,ref.pair);a.deepEqual(f.stock,ref.frames[0].stock);
   a.equal(p.frames.length,extended?37:28);
   a.equal(has(f,'controlled intent'),pairs.includes(id));
   a.equal(has(f,'skipped'),!pairs.includes(id));
   if(pairs.includes(id)){
    for(const k of ['idle','known attribution','PRE staff','PRE pressure','PRE budget'])a(has(f,k),n+' '+id+' '+k);
    for(const k of ['PRE envoy','PRE gather','PRE fresh','paired network'])a(!has(f,k));
    a.equal(has(f,'spare'),id===32);
    if(extended){
     a(has(f,id===22?'unseen raid':'unseen gray'));
     a.equal(has(f,'simulated loss'),arm===v);
    }
   }
   const net=entry(p),post=first(p,'tasked');
   if(net){
     a(post&&post.day>=net.day&&post.day-net.day<=20);
     a(has(post,'paired network')&&has(post,'envoy locked'));
   }else a(!post);
   report.series[id]={
    pair:p.pair,daysAfterRequest:net&&pairs.includes(id)?net.day-f.day:null,
    frames:p.frames.length,initial:point(f),flags:f.flags,stock:f.stock,formation:point(net),taskAndLock:point(post),
    eligible:point(first(p,'eligible')),gather:point(first(p,'gather')),intel:point(first(p,'fresh')),
    stopped:point(first(p,'inactive spent')),callbacks:p.callbacks,
   };
  }
 }
 a.equal(result.firstDifference[0].same,79);
 for(const id of pairs){
  const i=pairs.indexOf(id);
  for(const arm of [x,u]){
   const p=arm.actors[id];
   a.equal(entry(p).day,[52,49,46][i]);a.equal(firstAt(p,'tasked'),[57,57,47][i]);
  }
  const p=y.actors[id];
  a.equal(firstAt(x.actors[id],'eligible'),[307,307,347][i]);
  a.equal(entry(p)?.day??null,[374,280,null][i]);
  a.equal(firstAt(p,'inactive spent'),[77,197,77][i]);
  a.equal(firstAt(p,'eligible'),null);
  for(const z of [x,y])a.equal(firstAt(z.actors[id],'gather'),null);
 }

 for(const id of pairs){
   const p=v.actors[id],same=u.actors[id];
   a(!first(same,'unknown')&&!first(same,'reserve'));
   a(!first(p,'identified'));
   for(const f of p.frames.filter(f=>f.day<=147))a.equal(has(f,'unknown'),f.day<=127);
   a(has(same.frames[0],'push'));
   a.equal(has(p.frames[0],'push'),id===32);
   a.equal(has(p.frames[0],'reserve'),id!==32);
   if(id!==32){
    a.equal(firstAt(p,'inactive spent'),77);
    a(p.frames.filter(f=>f.day<=77).every(f=>has(f,'idle')&&!has(f,'tasked')));
    a(!entry(p)||entry(p).day>196);
   }else{
    a.equal(entry(p).day,46);
    a.equal(firstAt(p,'tasked'),47);
    a(has(p.frames[1],'idle')&&has(p.frames[1],'reserve')&&!has(p.frames[1],'push'));
    a(has(p.frames[4],'push')&&has(p.frames[4],'awaiting intel'));
   }
 }
 a.equal(firstAt(v.actors[21],'discover'),87);
 a.equal(entry(v.actors[22]).day,280);
 a.equal(entry(v.actors[21]).day,374);
 for(const z of [x,y,u,v])for(const id of pairs){
  const p=z.actors[id];
  a(!first(p,'gather')&&!first(p,'fresh'));
  a(!p.callbacks.some(c=>c.kind.includes('gather')));
 }
 return result;
}
if(require.main===module)console.log(JSON.stringify(compare(),null,2));
module.exports={parse,first,entry,firstDiff,compare};
