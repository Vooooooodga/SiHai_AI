'use strict';
// Evaluate only the bundled local report scripts with a minimal DOM. No graphical rendering.
const assert=require("node:assert/strict"), fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const page=fs.readFileSync(path.resolve(__dirname,'../annual.html'),'utf8');
const ids=Array.from(page.matchAll(/ id="([^"]+)"/g),m=>m[1]);
assert.equal(new Set(ids).size,ids.length);
for(const [,target] of page.matchAll(/href="#([^"]+)"/g))assert(ids.includes(target));
assert.equal(page.match(/id="outsider-kind">([\s\S]+?)<\/select>/)[1].match(/<option>/g).length,101);
const fields=Object.fromEntries(ids.map(k=>[k,{selectedIndex:0,value:'2',addEventListener(e,fn){this[e]=fn}}]));
const context=vm.createContext({document:{getElementById(id){assert(fields[id],id);return fields[id]}}});
for(const [,script] of page.matchAll(/<script>([\s\S]*?)<\/script>/g))vm.runInContext(script,context,{timeout:2000});
let yardViews=0,makeViews=0;
for(let i=0;i<6;i++)for(let j=0;j<3;j++){
 fields['make-doctrine'].selectedIndex=i;fields['make-unlock'].selectedIndex=j;fields['make-unlock'].onchange();
 const x=fields['make-rows'].innerHTML;
 assert.equal(x.match(/<tr>/g).length,[2,4,5][j]);assert(!/NaN|undefined/.test(x));
 const shares=[...x.matchAll(/>([\d.]+)%<\/td>/g)].map(m=>Number(m[1]));
 assert(Math.abs(shares.reduce((a,b)=>a+b,0)-100)<.3);
 if(!j&&!i)assert.deepEqual(shares,[60,40]);
 if(!j&&i===1)assert.deepEqual(shares,[66.7,33.3]);
 makeViews++;
}
for(let i=0;i<4;i++)for(let j=0;j<6;j++){
 fields['yard-case'].selectedIndex=i;fields['yard-time'].selectedIndex=j;fields['yard-time'].onchange();
 const x=fields['yard-rows'].innerHTML;
 assert.equal(x.match(/<tr>/g).length,2);assert(!/NaN|undefined/.test(x));
 assert.equal((x.match(/天转产/g)||[]).length,j<=2?0:j===3?[1,1,0,0][i]:[1,2,1,1][i]);yardViews++;
}
const sg=require('./siege-evidence.cjs').verify();
let siegeViews=0,reliefViews=0;
for(const [i,group] of sg.pairs.entries())for(const [j,frame] of group[0].series.entries()){
 fields['siege-sub'].selectedIndex=i;fields['siege-date'].selectedIndex=j;fields['siege-date'].onchange();
 const rows=fields['siege-rows'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,2);
 assert(!/NaN|undefined/.test(rows));assert(fields['siege-text'].textContent.length>10);
 assert.equal((rows.match(/加固/g)||[]).length,+(i>0&&frame.day>=83));
 if(frame.day===184)assert.equal((rows.match(/瘫痪/g)||[]).length,i===2?1:2);
 siegeViews++;
}
for(const [j,f] of sg.rows.Q4.entries()){
 fields['relief-day'].selectedIndex=j;fields['relief-day'].onchange();
 const rows=fields['relief-rows'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,5);
 assert(!/NaN|undefined/.test(rows));
 assert(fields['relief-text'].textContent.includes('第 '+f.day+' 天'));
 assert.equal((rows.match(/已转产/g)||[]).length,f.day>=245?2:0);
 reliefViews++;
}
for(let i=0;i<5;i++)for(let j=0;j<2;j++){
 fields['enc-game'].selectedIndex=i;fields['enc-after'].selectedIndex=j;fields['enc-game'].onchange();
 const rows=fields['enc-body'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,4);
 assert.equal((rows.match(/天转产/g)||[]).length,[2,0,2,0,1][i]);
 assert(!/NaN|undefined/.test(rows));assert(fields['enc-result'].textContent.startsWith(['P13','P10','P8','P7','P9'][i]));
}
for(let i=0;i<3;i++)for(let j=0;j<7;j++){
 fields['bill-pair'].selectedIndex=i;fields['bill-date'].selectedIndex=j;fields['bill-pair'].onchange();
 const rows=fields['bill-body'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,2);
 assert.equal(rows.includes('加固生效'),j>0);
 assert.equal(fields['bill-result'].textContent.includes('0.96 能量、0.18 合金'),j>=3);
 assert(!/NaN|undefined|待核/.test(rows));
}
for(let i=0;i<4;i++)for(let j=0;j<2;j++){
 fields['reach-case'].selectedIndex=i;fields['reach-mode'].selectedIndex=j;fields['reach-case'].onchange();
 const rows=fields['reach-rows'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,2);
 assert.equal(rows.includes('次 ·'),!j);
 assert(!/NaN|undefined/.test(rows));
 if(!i&&!j)assert(rows.includes('214 次')&&rows.includes('149 次'));
 if(i===2&&!j)assert(rows.includes('211 次')&&rows.includes('182 次'));
}
for(let i=0;i<11;i++){
 const el=fields['inc-day'];el.selectedIndex=i;el.onchange();
 const rows=fields['inc-rows'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,6);
 assert.equal(rows.includes('反复遭劫'),i===5||i===6);
 assert.equal(rows.includes('双边暂缓'),i>=1&&i<=9);
 assert(!rows.includes('undefined'));
}
assert.equal(fields['net-rows'].innerHTML.match(/<tr>/g).length,6);
for(let i=0;i<8;i++){
 fields['fork-time'].selectedIndex=i;fields['fork-time'].onchange();
 const rows=fields['fork-rows'].innerHTML;assert.equal(rows.match(/<tr>/g).length,2);
 assert.equal(rows.includes('冷却中'),i>0);assert.equal(rows.includes('自给压力'),i>=5);
 assert(!/NaN|undefined/.test(rows));
}
for(let i=0;i<8;i++){
 fields['relay-case'].selectedIndex=i;fields['relay-case'].onchange();
 const s=fields['relay-plot'].innerHTML;
 assert(!/undefined|NaN|Infinity/.test(s));
 assert.equal(s.includes('没有新增同类标记'),[1,4,6].includes(i));
 if(i===0)assert(s.includes('袭扰损失，保留 180 天')&&s.includes('危机损失，保留 360 天'));
 if(i===3)assert(s.includes('匿名损失')&&!s.includes('袭扰损失')&&fields['relay-detail'].textContent.includes('第一次仍是匿名'));
 if(i===6)assert(!s.includes('灰蛊')&&!s.includes('劫掠'));
}
for(let i=0;i<101;i++){
  fields['outsider-kind'].selectedIndex=i;
  const read=()=>['fire','loss','summary','memory','story','port'].map(k=>fields['outsider-'+k].textContent).join('|');
  fields['outsider-info'].selectedIndex=0;fields['outsider-kind'].onchange();
  assert.equal(fields['outsider-port'].textContent.includes('仍可继续'),i===1||i===2);
  assert(!/undefined|NaN/.test(read()));
  if(i<7)assert(read().includes(['纳米机械','氏族','劫掠舰队','大可汗','赠礼','L 星龙','灰风'][i]));
  if([0,3].includes(i))assert(read().includes('危机 · 120 天|危机 · 360 天'));
  if([1,2].includes(i))assert(read().includes('袭扰 · 60 天|袭扰 · 180 天')&&read().includes('雇主仍然未知'));
  fields['outsider-info'].selectedIndex=1;fields['outsider-info'].onchange();
  assert(read().startsWith('匿名危险 · 45 天|匿名危险 · 90 天'));
  if(i===0)fields.anonymous=read();else assert.equal(read(),fields.anonymous);
}
const reportShelter=require('./shelter-evidence.cjs').compare().records;
for(let j=0;j<2;j++)for(let i=0;i<8;i++){
 fields['haven-actor'].selectedIndex=j;fields['haven-day'].selectedIndex=i;fields['haven-day'].onchange();
 const r=fields['haven-table'].innerHTML.split('<tr>').slice(1);
 assert.equal(r.length,4);assert(!/undefined|NaN/.test(r.join('')+fields['haven-note'].textContent));
 for(const [m,rec] of reportShelter.entries()){
   const f=rec.pairs[j===0?2:1].frames[i];
   assert(r[m].includes(f.ledger[0].toFixed(1))&&r[m].includes(f.ledger[1].toFixed(1))&&r[m].includes('L'+f.line));
   assert(r[m].includes(f.flags.includes('open')?'放宽接收':'只接收公民'));
   assert.equal(r[m].includes('冷却中'),!f.flags.includes('unlocked'));
   assert.equal(r[m].includes('记住持续压力'),f.flags.includes('sh_ward_load'));
 }
}
let variants=0;
for(let g=0;g<7;g++)for(let e=0;e<7;e++)for(let s=0;s<11;s++)for(let level of ['0','2','4','6']){
 if(g>4&&e!==6)continue;
 fields.gov.selectedIndex=g;fields.eth.selectedIndex=e;fields.env.selectedIndex=s;fields.lvl.value=level;
 fields.gov.onchange();
 assert(!/undefined|NaN/.test(fields.plot.innerHTML+fields.readout.textContent));
 assert.equal(fields.eth.disabled,g>4);variants++;
}
const settings=[[120,360],[60,180],[120,360],[60,180],[45,90]];
for(const [i,[a,b]] of settings.entries()){
 fields.encounter.selectedIndex=i;fields.encounter.change();
 assert.equal(parseInt(fields.attacked.textContent),a);
 assert.equal(parseInt(fields.destroyed.textContent),b);
 assert(fields.scope.textContent.length>10);
}
for(let i=0;i<3;i++){
 fields.brief.selectedIndex=i;fields.brief.change();
 assert.equal(fields.briefRows.innerHTML.match(/<tr>/g).length,4);
 assert(fields.briefNote.textContent.length>12);
}
let memoryCases=0;
for(let i=0;i<3;i++)for(let j=0;j<4;j++)for(let k=0;k<3;k++)for(let l=0;l<3;l++){
 fields.prior.selectedIndex=i;fields.news.selectedIndex=j;fields.depth.selectedIndex=k;fields.elapsed.selectedIndex=l;
 fields.news.change();
 assert(!/undefined|NaN/.test(fields.past.textContent+fields.truth.textContent+fields.others.textContent));
 if(k===0||l===2)assert.equal(fields.balance.textContent,'持中性看法');
 if(i===0&&j===0&&k===2&&!l)assert.equal(fields.balance.textContent,'仍有顾虑');
 const vs=(fields.truth.textContent+fields.others.textContent).match(/[0-9]+\.[0-9]/g).map(Number);
 assert.equal(vs.length,3);assert(Math.abs(vs.reduce((x,y)=>x+y)-100)<0.2);
 memoryCases++;
}
const projectRows=[18,3,2,1,1,3,1,4,1,2];
for(let i=0;i<10;i++){
 fields.actor.selectedIndex=i;fields.actor.change();
 assert.equal(fields.history.innerHTML.match(/<tr>/g).length,projectRows[i]);
 assert(!/NaN|undefined/.test(fields.history.innerHTML));
}
for(let i=0;i<3;i++)for(let j=0;j<4;j++){
 fields.observer.selectedIndex=i;fields.moment.selectedIndex=j;fields.moment.change();
 assert(!/undefined|NaN/.test(fields.sight.textContent+fields.power.textContent));
 assert.equal(fields.response.textContent.includes('合金造舰预算条件成立'),j===2&&i!==1);
}
for(let n=0;n<8;n++){
 fields.a1step.selectedIndex=n;fields.a1step.change();
 assert(!/undefined|NaN/.test(fields.raidView.textContent+fields.crisisLine.textContent));
 assert.equal(fields.raidView.textContent.includes('已解除'),n>=6);
 assert.equal(fields.crisisView.textContent.includes('已解除'),n===7);
 if(n===6){assert(fields.raidLine.textContent.includes('2200.7.14'));assert(fields.crisisLine.textContent.includes('2200.7.16'))}
}
for(let i=0;i<10;i++){
 fields.orderPick.selectedIndex=i;fields.orderPick.change();
 assert.equal(fields.orderOutcome.textContent.includes('正向'),i===2);
 assert(!/NaN|undefined/.test(fields.orderInfo.textContent+fields.orderCost.textContent));
}
for(let i=0;i<6;i++)for(let j=0;j<11;j++){
 fields.bn.selectedIndex=i; fields.bt.selectedIndex=j;fields.bt.change();
 assert(!/NaN|undefined/.test(fields.priceInfo.textContent+fields.priceStock.textContent+fields.priceLine.textContent));
 if(j<3)assert.equal(fields.priceInfo.textContent.includes('符合市场条件'),j===0||(j===2&&i!==1));
 if(j===3)assert.equal(fields.priceAct.textContent.includes('先观察市场'),[2,4,5].includes(i));
}
for(let i=0;i<2;i++)for(let j=0;j<4;j++){
 fields.wave.selectedIndex=i;fields.lossDay.selectedIndex=j;fields.lossDay.change();
 const rows=fields.trialRows.innerHTML;
 assert.equal((rows.match(/<tr>/g)||[]).length,3-i);
 assert(!/NaN|undefined/.test(rows));
 assert.equal((rows.match(/已转军工/g)||[]).length,j===0||i===1&&j===1?0:1);
 if(i===0&&j<3)assert(rows.includes('210 / 150<'));
 if(j===2)assert(rows.includes('锁定')&&rows.includes('可改'));
}
for(let i=0;i<6;i++){
 fields.contactDay.selectedIndex=i;fields.contactDay.change();
 const rows=fields.contactRows.innerHTML;
 assert.equal((rows.match(/<tr>/g)||[]).length,4);
 if(i===1)for(const w of ['危机','袭扰','匿名'])assert(rows.includes(w));
 if(i===4)assert(!rows.includes('匿名'));
}
for(let i=0;i<4;i++)for(let j=0;j<2;j++){
 fields.publicLvl.selectedIndex=i;fields.publicPrice.selectedIndex=j;fields.publicLvl.change();
 const rows=fields.commonsRows.innerHTML;
 assert.equal(rows.match(/<tr>/g).length,2);
 assert(!/NaN|undefined/.test(rows+fields.publicSummary.textContent));
 const stats=[...rows.matchAll(/<td>([0-9]+)<\/td>/g)].map(m=>+m[1]);
 assert.equal(stats.length,8);
 assert(stats[0]>stats[4]&&stats[1]>0&&stats[5]===0&&stats[2]<stats[6]&&stats[3]>stats[7]);
}
const records=require('./recovery.cjs').timeline('D2');
const first=records.actors[1],nMonths=first.pulses.length;
assert(nMonths>=17&&nMonths===records.actors[2].pulses.length);
for(let i=0;i<nMonths;i++){
 fields.afterDate.selectedIndex=i;fields.afterDate.change();
 const html=fields.afterRows.innerHTML;assert.equal(html.match(/<tr>/g).length,2);
 for(const a of Object.values(records.actors)){
  const p=a.pulses[i];assert.equal(p.date,first.pulses[i].date);
  assert(html.includes('L'+p.line)&&html.includes(p.cg.toFixed(1))&&html.includes(p.net.toFixed(1)));
 }
 assert(!/undefined|NaN|缺少/.test(html+fields.afterInfo.textContent));
}
for(let g=0;g<5;g++)for(let e=0;e<3;e++)for(let l=0;l<4;l++){
 fields.afterGov.selectedIndex=g;fields.afterEra.selectedIndex=e;fields.afterLevel.selectedIndex=l;
 fields.afterLevel.change();const text=fields.afterChances.innerHTML;
 assert(!/undefined|NaN/.test(text+fields.afterOdds.textContent));
 const nums=[...text.matchAll(/<b>([0-9.]+)%<\/b>/g)].map(s=>Number(s[1]));
 assert.equal(nums.length,10);assert.equal(l===1,nums[2]===nums[3]);assert.equal(l!==1,nums[3]>nums[2]&&nums[1]<nums[0]);
 for(let i=0;i<2;i++)assert(Math.abs(nums.reduce((n,x,j)=>n+(j%2===i?x:0),0)-100)<0.31);
}
assert(!page.includes('@@MONTHS@@'));
assert(!/undefined|NaN/.test(fields.afterPolicies.innerHTML));
let orbitFrames=0;
for(let scenario=0;scenario<5;scenario++)for(let step=0;step<7;step++){
 fields['orbit-phase'].selectedIndex=step;fields['orbit-scenario'].selectedIndex=scenario;
 fields['orbit-scenario'].onchange();
 const cards=fields['orbit-cards'].innerHTML,table=fields['orbit-table'].innerHTML;
 assert.equal(cards.split('<article>').length,3);assert.equal(table.split('<tr>').length,3);
 assert(!/undefined|NaN/.test(cards+table+fields['orbit-note'].textContent));
 if(step===6&&scenario===0)assert.equal(cards.split('本局已结束').length-1,2);
 if(step===6&&scenario===4)assert.equal(table.split('<td>有</td>').length-1,6);
 if(step===0&&scenario===0){assert(cards.includes('开放接收'));assert(cards.includes('没有等到受袭更新'));assert(cards.includes('只接收公民'))}
 if(step===0&&scenario===1)assert(cards.includes('已足够'));
 if(step===4&&scenario===0)assert(cards.includes('已收到后续受袭消息')&&cards.includes('未收到第二次报告'));
 orbitFrames++;
}
fields['orbit-phase'].selectedIndex=fields['orbit-scenario'].selectedIndex=0;fields['orbit-phase'].onchange();
let dispatchViews=0;
for(let j=0;j<2;j++)for(let i=0;i<3;i++){
 fields['dispatch-pair'].selectedIndex=j;fields['dispatch-actor'].selectedIndex=i;
 fields['dispatch-pair'].onchange();
 const cards=fields['dispatch-cards'].innerHTML;
 assert.equal((cards.match(/<article>/g)||[]).length,2);
 assert(cards.includes(j===0?'J4':'J2'));
 assert(!/undefined|NaN/.test(cards));
 assert(cards.includes(['第 6 天建网','第 3 天建网','当天建网'][i]));
 assert.equal(cards.includes('暂缓额外派遣偏好'),j===0&&i<2);
 assert.equal(cards.includes('第 234 天建网'),i===1);
 assert.equal(cards.includes('观察期内未见建网'),i===2&&j===1);
 dispatchViews++;
}
let gateViews=0;
for(let c=0;c<7;c++)for(let day=0;day<18;day++){
 fields['gate-case'].selectedIndex=c;fields['gate-time'].selectedIndex=day;fields['gate-case'].onchange();
 const html=fields['gate-cards'].innerHTML;
 assert(!/NaN|undefined/.test(html));assert.equal(html.match(/<article>/g).length,2);
 assert.equal(html.match(/[■□]/g).length,72);
 if(c===0&&day===6)assert(html.includes('正在复查开放结果')&&html.includes('无本次预警记录'));
 if(c===0&&day===17)assert(html.includes('已记住双向开放'));
 if(c===3&&day===6)assert(html.includes('已见预警，无待办'));
 if(c===5&&day===8)assert.equal(html.match(/本国对邻国 · 边境开放/g).length,2);
 if(c===6&&day===1)assert(html.includes('邻国对本国 · 边境关闭</div><small>进入该方首都星系　允许'));
 gateViews++;
}
let autonomousViews=0;
for(let i=0;i<4;i++)for(let j=0;j<2;j++){
 fields['reach-case'].selectedIndex=i;fields['reach-mode'].selectedIndex=j;fields['reach-case'].onchange();
 const rows=fields['reach-rows'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,2);
 assert.equal(rows.includes('次 ·'),!j);
 assert(!/NaN|undefined/.test(rows));
 if(!i&&!j)assert(rows.includes('214 次')&&rows.includes('149 次'));
 if(i===2&&!j)assert(rows.includes('211 次')&&rows.includes('182 次'));
}
for(let i=0;i<11;i++){
  fields['autonomy-day'].selectedIndex=i;fields['autonomy-day'].onchange();
  const cards=fields['autonomy-cards'].innerHTML,notes=fields['autonomy-note'].textContent;
  assert.equal(cards.match(/<article>/g).length,2);
  assert(!/undefined|NaN/.test(cards+notes));
  if(i===1)assert(notes.includes('-500.00'));
  if(i===6)assert((cards.match(/226.26/g)||[]).length===2&&cards.includes('可以提出行动预算'));
  if(i===7)assert.equal(cards.match(/收集情报中/g).length,1);
  if(i===10)assert(notes.includes('第 954 天')&&cards.includes('调查未解答军力问题'));
  autonomousViews++;
}
let costViews=0;
for(let who=0;who<3;who++)for(let step=0;step<3;step++){
 fields['cost-who'].selectedIndex=who;fields['cost-stage'].selectedIndex=step;fields['cost-who'].onchange();
 const cards=fields['cost-cards'].innerHTML,note=fields['cost-why'].textContent,table=fields['cost-row'].innerHTML;
 assert(!/undefined|NaN/.test(cards+note+table));
 assert.equal(cards.match(/<article>/g).length,2);
 assert.equal(table.match(/<tr>/g).length,3);
 assert.equal((cards.match(/正在收集情报/g)||[]).length,step===1?0:1);
 if(step===0){
  assert(note.includes('少了 '+(who===2?'25':'20')+' 影响力'));
  assert(cards.includes(['238.09','239.41','254.10'][who]));
 }
 costViews++;
}
let portFrames=0,portConditions=0;
for(let i=0;i<12;i++)for(let j=0;j<3;j++){
 fields['port-day'].selectedIndex=i;fields['port-nation'].selectedIndex=j;fields['port-day'].onchange();
 const r=fields['port-rows'].innerHTML;
 assert.equal(r.match(/<tr>/g).length,3);
 assert.equal((r.match(/加固钣金/g)||[]).length,(i===0||i>7)?(j===2?2:1):0);
 assert(!/undefined|NaN/.test(r+fields['port-detail'].textContent));portFrames++;
}
let waveViews=0;
for(let i=0;i<10;i++){
 const e=fields['port-wave'];e.selectedIndex=i;e.onchange();
 const rows=fields['port-comparison'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,6);assert(!/NaN|undefined/.test(rows));
 assert.equal((rows.match(/加固钣金/g)||[]).length,i===0||i===9?3:0);
 assert.equal((rows.match(/反复受袭/g)||[]).length,i===0||i>=5?3:0);
 waveViews++;
}
let horizons=0;
for(let i=0;i<14;i++){
 const e=fields['port-horizon'];e.selectedIndex=i;e.onchange();
 const rows=fields['port-trend'].innerHTML;
 assert.equal(rows.match(/<tr>/g).length,3);assert(!/NaN|undefined/.test(rows));
 if(i===0||i===5)assert(rows.includes('加固钣金')&&rows.includes('0.3 / 0.3')&&rows.includes(i?'仍记得':'无记录'));
 if(i===7)assert.equal(rows.match(/加固钣金/g).length,1);
 if(i>7)assert(!rows.includes("加固钣金"));
 horizons++;
}
const counts=[0,0,0,0];
for(const l of [0,1,2,3,4,5,6])for(const m of [0,1,2,3])for(const f of [0,1,2,3])for(const b of [0,1,2,3,4,5])for(let s=0;s<9;s++){
 const lv=[4,3,5,6,2,1,0][l],mem=m===1||m===2&&lv>3;
 for(const [i,key] of ['level','memory','force','stock','shift'].entries())fields['port-'+key].selectedIndex=[l,m,f,b,s][i];
 fields['port-shift'].onchange();
 const pick=lv<3||f===1||f===2?0:b===5||lv>=5&&b!==0||!mem&&(lv===3||f===3||b===1)?1:s?2:3;
 assert.equal(fields['port-outcome'].textContent,['未启动加固复核','第 32 天未通过','第 64 天取消','第 64 天选择加固'][pick],[lv,m,f,b,s].join());
 counts[pick]++;portConditions++;
}
console.log(JSON.stringify({yardViews,makeViews,siegeViews,reliefViews,encounterViews:10,ledgerViews:21,portFrames,portConditions,waveViews,horizons,counts,reachViews:8,gateViews,autonomousViews,costViews,dispatchViews,orbitFrames,shelterFrames:16,relayViews:8,outsiderViews:202,choiceViews:8,incidentViews:11,networkRows:6,months:nMonths,policyContrasts:60,collective:8,policyChecks:8,encounters:6,orders:10,marketReadings:66,alertPairs:8,projectRows,patrol:12,memoryCases,briefs:3,scope:"DOM stub, not screenshot validation",variants,settings},null,2));
