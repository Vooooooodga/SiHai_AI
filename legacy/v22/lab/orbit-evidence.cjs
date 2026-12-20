'use strict';
// Parses only packaged excerpts. Does not launch the engine.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const root=path.join(__dirname,'../evidence');
const file=(n,f='events.txt')=>fs.readFileSync(path.join(root,n,f),'utf8');
function read(n){
 return file(n).split('\n').flatMap((s,i)=>{
  const m=s.match(/\[(22\d+)\.(\d+)\.(\d+)\] Log effect, .*?file: .*? line: \d+\. (SHLAB H ([1-3]) |(?:SHLAB H |SIHAI |SHLIVE ))(.*)/);
  if(!m)return [];
  const [,yr,mo,d,tag,id='',what]=m;
  const day=(+yr-2200)*360+(+mo-1)*30+(+d-1);
  return [{day,at:[yr,mo,d].join('.'),line:i+1,who:id?+id:0,tag:tag.split(' ')[0],what:what.trim()}];
 });
}
const concise=(r,t)=>r.filter(x=>t.test(x.what));
const index=(rows,who,term)=>rows.filter(x=>x.who===who&&x.what===term);
function one(rows,who,term){
 const xs=index(rows,who,term);
 a.equal(xs.length,1,[who,term,'expected one'].join(' '));return xs[0];
}
function snapshots(rows,who){
 const rr=rows.filter(x=>x.who===who);
 const frames=[];
 for(let i=0;i<rr.length;i++){
  if(!rr[i].what.startsWith('ledger '))continue;
  const b=rr[i],xs=[];
  while(++i<rr.length&&rr[i].what!=='end'){a.equal(rr[i].day,b.day);xs.push(rr[i].what);}
  a(rr[i]&&rr[i].what==='end'&&rr[i].day===b.day);
  frames.push({day:b.day,at:b.at,line:b.line,to:rr[i].line,flags:xs,ledger:b.what.slice(7).replaceAll('\\','').split(' ').map(Number)});
 }
 return frames;
}
const frame=(r,w,d)=>{const t=snapshots(r,w).find(x=>x.day===d);a(t,d);return t.flags};
function fixture(n,f='events/shelter.txt'){
 return file(n,'snapshot/mod/sihai_qa/'+f);
}
const check=(r,w,off,...terms)=>{const marks=frame(r,w,off);for(const t of terms)a(t.startsWith('!')?!marks.includes(t.slice(1)):marks.includes(t),[w,off,t].join(' '))};
const events=rr=>rr.filter(r=>r.tag==='SIHAI'&&r.what.startsWith('SHELTER ')).map(r=>[r.day,r.what.slice(8)]);
const compare=(n1,n2)=>{const r1=read(n1),r2=read(n2);let same=0;
 while(same<Math.min(r1.length,r2.length)&&['at','tag','who','what'].every(k=>r1[same][k]===r2[same][k]))same++;
 return {n1,n2,same,left:r1[same],right:r2[same]};};
function screen(n){
 const r=read(n);
 a(!/sihaiwater\.|refugees\.\d|refugee_pop_effect|transfer_pop|resettle_pop|refugees_allowed cooldown|sh_(?:choose_asylum|send_sos)|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_(?:sos|ward|inbox|pace)/.test(fixture(n).replace(/#.*/g,'')),n);
 a(fixture(n,'common/on_actions/qa.txt').includes('on_planet_bombarded = { events = { shlab.10 } }'));
 for(const who of [1,2]){
  check(r,who,69,'citizens','unlocked','!open','!species present','!accepted origin','!accepted species','neighbor');
  a.equal(one(r,who,'deployed').day,69);
  const start=one(r,who,'native hit');
  a(start.day>69);
  a.equal(one(r,who,'crisis orbit').day,start.day);
  a.equal(one(r,who,'known').day,start.day);
 }
 return r;
}
function main(){
 const observations={};
 const pilot=read('H1');
 a(!pilot.some(x=>x.what==='deployed'));
 a.equal((file('H1','engine.txt').match(/Wrong scope for trigger 'any_fleet_in_orbit'/g)||[]).length,2);
 const baseline=screen('H2'),emergency=screen('H3'),brief=screen('H4');
 const strip=s=>s.replace(/^\s*#.*$/gm,'').replace(/\s+/g,' ').trim();
 a.equal(strip(fixture('H2')),strip(fixture('H3').replace('set_global_flag = galactic_crisis_happened','')));
 a(file('H2','engine.txt').includes('origin_events_grand_archive.txt line: 1811'));
 for(const r of [baseline,brief]){
  a.equal(one(r,1,'global no').day,86);a.equal(one(r,2,'global no').day,87);
  a(!r.some(x=>/escape |accepted |species present|recent species/.test(x.what)));
  a.equal(one(r,2,'native policy').day,119);
  a.equal(one(r,2,'native open').day,119);
  check(r,2,117,'citizens','ticket','sh_ward_pending','possible');
  check(r,2,141,'open','!unlocked','sh_ward_lock');
  a.deepEqual(events(r).filter(([d])=>d<180),[[86,'local'],[86,'silent'],[87,'local'],[87,'sent'],[99,'considering'],[119,'opened']]);
 }
 check(baseline,2,117,'orbit','seen','annual signal','damaged','bombarded');
 check(brief,2,117,'!orbit','!seen','damaged','!bombarded');
 a(!emergency.some(x=>x.what==='native open'));
 for(const w of [1,2]){
  a.equal(one(emergency,w,'global yes').day,85+w);
  a.equal(one(emergency,w,'escape started').day,85+w);
  check(emergency,w,117,'citizens','!species present','escape pending');
  check(emergency,w,w===1?141:167,'citizens','recent species','species present','!accepted origin');
 }
 const full=screen('H5'),limited=screen('H6');
 a.equal(strip(fixture('H5')),strip(fixture('H6').replace(/from.species = \{ set_citizenship_type = \{ country = root type = citizenship_limited cooldown = no \} \}/,'')));
 for(const r of [full,limited]){
    a.equal(one(r,2,'native hit').day,87);
    a.equal(one(r,0,'SHELTER repeat hit').day,103);
    check(r,2,94,'declared','ticket','orbit appeal','!corroborated');
    check(r,2,117,'declared','ticket','corroborated','bombarded','seen','sh_inbox');
    check(r,2,167,'!declared','!ticket','!orbit appeal','!corroborated');
 }
 check(full,2,117,'full rights','!sh_ward_pending','eligible group','!possible');
 check(full,2,141,'citizens','unlocked','free');
 a.equal(one(full,0,'SHELTER no new access').day,99);
 a(!full.some(x=>x.what==='native open'));
 check(limited,2,117,'limited rights','sh_ward_pending','possible','!eligible group');
 a.equal(one(limited,0,'SHELTER considering').day,99);
 a.equal(one(limited,2,'native policy').day,119);
 a.equal(one(limited,2,'native open').day,119);
 check(limited,2,141,'open','!unlocked','full rights','eligible group');
 check(limited,1,141,'citizens','limited rights','!eligible group');
 check(limited,1,167,'citizens','full rights','eligible group');
 const stopped=screen('H7');
 a.deepEqual(index(stopped,0,'withdrawal order').map(x=>x.day),[94,95]);
 check(stopped,2,94,'bombarded','seen','limited rights','ticket');
 check(stopped,2,117,'sh_ward_pending','possible','limited rights','declared','!bombarded','!seen','!orbit','!corroborated');
 check(stopped,2,141,'citizens','unlocked','!sh_ward_pending','!sh_ward_lock');
 a.equal(one(stopped,0,'SHELTER stale report').day,119);
 a.equal(one(stopped,0,'SHELTER considering').day,99);
 a(!stopped.some(x=>x.what==='native open'||x.what==='SHELTER repeat hit'));
 const early=screen('H8');
 check(early,2,117,'limited rights','citizens','!eligible group');
 check(early,2,141,'full rights','citizens','eligible group','!species present');
 check(early,2,167,'full rights','citizens','species present','recent species');
 check(early,1,167,'full rights','citizens','!species present');
 a.equal(one(early,0,'SHELTER reserve').day,118);
 a(!early.some(x=>x.what==='native open'));
 const late=screen('H9');
 a.equal(one(late,0,'late global').day,129);
 a.equal(one(late,2,'native open').day,119);
 check(late,2,117,'limited rights','corroborated','!escape pending');
 check(late,2,141,'full rights','open','escape pending','!species present');
 for(const w of [1,2]){
   check(late,w,167,'full rights','!recent species','!species present');
   check(late,w,199,'full rights','recent species','species present',w===1?'citizens':'open','!accepted origin');
 }
 a.equal(compare('H6','H7').same,141);
 a.equal(compare('H2','H4').same,158);
 a.equal(compare('H2','H3').same,85);
 check(late,2,167,'jobs','space','!stress','!recent species');
 check(late,2,199,'!jobs','housing','stable','stress','!space','recent species');
 a.equal(one(late,0,'SHELTER first pressure').day,239);
 check(late,2,274,'open','sh_ward_first','sh_ward_track','stress');
 for(const what of ['open locked','danger tracking off','load absent','crisis loss','under fire'])a.equal(one(late,0,'H9 two '+what).day,375);
 a(!late.some(x=>/SHELTER (recovered|lasting pressure)/.test(x.what)));
 for(const n of ['H2','H3','H4','H5','H6','H7','H8','H9']){
    const r=screen(n);
    observations[n]={rows:concise(r,/^(?:native |SHELTER |global |crisis orbit|escape started|withdrew|withdrawal order|.*player_out)/),pairs:[1,2].map(w=>snapshots(r,w))};
 }
 return {source:'Engine excerpts. Scripted fleet deployment and relationships. Original effects handle damage and refugees.',observations,prefixes:[compare('H2','H3'),compare('H2','H4'),compare('H5','H6'),compare('H6','H7'),compare('H8','H9'),compare('H6','H9')]};
}
if(require.main===module)console.log(JSON.stringify(main(),null,2));
module.exports=main;
