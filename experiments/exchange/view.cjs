'use strict';
const fs=require('node:fs'),a=require('node:assert/strict');
const live=require('./live.json'), land=require('../accord/terrain.json'),sim=require('./results.json'),ui=require('./observations.json');
const {base,mod}=live.arms;
a.equal(base.events.length,0);a(live.sameSeeds&&live.sameMissingFileList);
for(const x of [base,mod]){
 a.equal(x.exit,0);a.equal(x.crashEntries,0);a.equal(x.missingFiles,26);a.equal(x.generatorStarCount,393);
 a.equal(x.otherErrorLines,0);a.equal(x.lines,x.missingFiles+x.duplicateValue);
}
a.equal(mod.duplicateValue,1);a.equal(base.duplicateValue,0);
a.deepEqual(require('./accord.json').waits.map(x=>x.marker),['no options','wait','research offer']);
a.equal(sim.privacy.pairs,600);a.equal(sim.depth.length,7);
const markers=Object.keys(live.decisions);
const total=prefix=>Object.entries(live.counts).filter(([k])=>k.startsWith(prefix)).reduce((n,[,v])=>n+v,0);
const n=k=>live.counts[k]||0;
const cultures=sim.culture.map(({stance,starts,switches},i)=>'<tr><th>'+['基准','亲外','排外'][i]+'</th>'+[starts,switches].map(v=>'<td><span class="bar" style="--w:'+v+'%">'+v+' / 100</span></td>').join('')+'</tr>').join('');
const levels=sim.depth.map(x=>'<tr><th>'+x.level+'</th>'+[x.visible,x.absentNow,x.threeChecks,x.expired,x.broken].map(v=>'<td>'+(v?'尝试':'—')+'</td>').join('')+'</tr>').join('');
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const queues=require('./queues.json');
const labels={district_hive:'蜂巢集群',district_city:'城市区划',district_hab_energy:'反应堆区划',district_hab_housing:'居住站区划',district_nexus:'中央枢纽',district_generator:'发电区划',district_mining:'采矿区划',district_farming:'农业区划',district_hab_science:'研究区划',unresolved:'未核准'};
const columns=[queues.m2.toFive,queues.m3.toFive,queues.m2.firstTen,queues.m3.firstTen];
const known=[...new Set(columns.flatMap(x=>Object.keys(x.items)))];
const grid=(label,values)=>'<tr><th>'+esc(label)+'</th>'+values.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>';
const breakdown=known.map(k=>grid(labels[k]||k,columns.map(x=>x.items[k]||0))).join('')
  +[['logged','跟踪排队合计'],['completed','完工标记'],['released','解除跟踪'],['withoutCredit','无法计入'],['stable','完成后稳定']].map(([k,title])=>grid(title,columns.map(x=>x[k]))).join('');
a.deepEqual(queues.m3.entries,mod.orders);
for(const x of columns)a.equal(Object.values(x.items).reduce((a,b)=>a+b,0),x.logged);
const data=fs.readFileSync(__dirname+'/../accord/plan.csv','utf8').trim().split('\n').slice(1).map(x=>x.split(','));
a.equal(data.length,75);a(data.every(x=>x.at(-1)==='planned'));
const fmt=n=>(n*100).toFixed(2)+'%';
const bars=Object.entries({baseline:'未发现新机会',rich:'可见矿点',exits:'已知多个出口',known:'邻国密集'}).map(([key,title])=>{
 const w=land.examples[key].weights;
 return '<tr><th>'+title+'</th>'+[w.scout,w.bridge].map(v=>'<td><span class="bar" style="--w:'+fmt(v)+'">'+fmt(v)+'</span></td>').join('')+'</tr>';
}).join('');
const timeline=mod.events.map(([day,kind])=>'<tr><td>'+esc(day)+'</td><td>'+esc(kind)+'</td></tr>').join('');
const scenarios=[200,400,600,800,1000].map(n=>{
 const subset=data.filter(x=>Number(x[1])===n);a.equal(subset.length,15);
 return '<details><summary>'+n+' 恒星 · 15 组待测</summary><div class="wide"><table><thead><tr><th>测试项</th><th>AI</th><th>资源档</th><th>航路</th><th>宜居</th><th>保底</th><th>星形</th></tr></thead><tbody>'+subset.map(x=>'<tr>'+[x[0].split('-').slice(1).join('-'),...x.slice(2,8)].map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div></details>';
}).join('');
console.log(`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>四海 AI · M3 证据记录</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f4ed;color:#17383b;font:16px/1.72 system-ui,"PingFang SC",sans-serif}header{background:#0e363d;color:#fff;padding:45px 0 35px}main,header div{width:min(92%,940px);margin:auto}small{color:#9eddd0;letter-spacing:1px}h1{line-height:1.24;font-size:clamp(28px,4vw,43px);margin:16px 0}h2{font-size:23px}section{margin:22px 0;background:white;padding:clamp(14px,4vw,32px);border-top:4px solid #21726b}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{border-bottom:1px solid #dfe6e1;text-align:left;padding:9px 6px}th{color:#345759}.wide{overflow:auto}details{border-top:1px solid #d9e6dd;padding:13px 0}summary{cursor:pointer;font-weight:650;color:#146c68}p{max-width:52em}strong{color:#985009}.bar{display:block;padding:4px;background:linear-gradient(90deg,#c2e8d9 var(--w),#f5f7f4 var(--w))}.events{max-height:450px;overflow:auto;font:14px/1.5 monospace}.events td+td{overflow-wrap:anywhere}h2{margin-top:0}input{font:inherit;padding:.5em;width:min(100%,360px);border:1px solid #9bb9ac;border-radius:5px}header p{color:#d5ebe7}a{color:#11635c}footer{margin:24px 0 45px} @media print{.events{max-height:none}}
</style><header><div><small>四海 AI　/　M3　·　STELLARIS 4.6.2　·　APPLE SILICON</small><h1>400 颗恒星，AI 能看到什么？</h1><p>两次真实开局和四海 M3 的决策记录。下半页用离线反例区分有意等待、没有选择和证据过期。</p></div></header>
<main><section><h2>01　同一组生成种子，两次独立启动</h2>
<table><tr><th>界面与日志</th><th>原版</th><th>仅四海</th></tr>
<tr><th>结束日期</th><td>${esc(ui.base.end)}</td><td>${esc(ui.mod.end)}</td></tr>
<tr><th>本地开始至结束</th><td>${esc(ui.base.time)}</td><td>${esc(ui.mod.time)}</td></tr>
<tr><th>星系设定与资源</th><td>400 星 · 1×</td><td>400 星 · 1×</td></tr>
<tr><th>四海标记</th><td>0</td><td>${mod.events.length}</td></tr>
<tr><th>错误日志行数</th><td>${base.lines}</td><td>${mod.lines}</td></tr>
<tr><th>退出码 / 崩溃目录条目</th><td>0 / 0</td><td>0 / 0</td></tr></table>
<p>两局选择地球联合国、上将、非铁人、椭圆形、6 个普通电脑帝国、高级开局关闭。航路、宜居和资源均为 1×，保证宜居星球 2，危机强度 0.75×。生成世界种子 ${base.world}，恒星种子 ${base.starSeed}。生成恒星这一步记录 ${base.generatorStarCount} 颗，和界面标称数分开记。时间取 UTC+8。</p>
<p><strong>仍有新增警告。</strong> 双方同有 26 条缺失文件记录，四海新增 1 条意识形态难度脚本值同名定义。不能据此判定全体数值归零。历史 Z1 退出 133 仍未定因。M2 是旧版 200 星、四海局 2× 的试验。版本、星数、资源和危机设置都变了，无法分离单项影响。</p></section>
<section><h2>02　只看游戏确实记录的事</h2>
<p>${esc(ui.finding)}</p><table><tr><th>记录类型</th><th>数量</th><th>可以读出的信息</th></tr>
<tr><td>计划通过</td><td>${total('PLAN ENACT ')}</td><td>取得方向授权，开支尚未知</td></tr>
<tr><td>无可选项</td><td>${n('ACCORD no options')}</td><td>通过初筛后没有适用选项</td></tr>
<tr><td>主动等待</td><td>${n('ACCORD wait')}</td><td>有可行动作，抽选仍选择等</td></tr>
<tr><td>研究邻国</td><td>${n('ACCORD study started')}</td><td>只花本国注意力，不给情报</td></tr>
<tr><td>姿态即时确认</td><td>${total('ACCORD stance immediate ')}</td><td>不保证持续生效</td></tr>
<tr><td>矿站 / 科研站</td><td>${n('PROJECT MINING VERIFIED')} / ${n('PROJECT RESEARCH VERIFIED')}</td><td>归属复核，无法据此归因</td></tr></table>
<p>脚本标记没有稳定的国家编号。同一天的相邻行可能来自不同国家。若没有标记，只能说日志未观察到。</p>
<details open><summary>查阅本次引擎标记</summary><label>过滤日期或事件　<input id="filter" placeholder="例如 2203、PLAN、ACCORD"></label>　<span id="count" role="status"></span>
<div class="events"><table><thead><tr><th>游戏日</th><th>四海脚本标记，已去动态名称</th></tr></thead><tbody id="rows">${timeline}</tbody></table></div></details></section><section><h2>03　AI 实际排队建了什么？</h2><p>按游戏日志中的调用行号回查同一份订单脚本。两次四海局分别截到 2205.05.07 和 2209.12.30，都是从开局起算的累计值。原版没有四海的跟踪器，表中不包含原版组。</p>
<div class="wide"><table><thead><tr><th>区划或记录</th><th>M2 五年余</th><th>M3 五年余</th><th>M2 前十年</th><th>M3 前十年</th></tr></thead><tbody>${breakdown}</tbody></table></div>
<p>跟踪器对单一国家最多同时记一笔，并先检查本国计划和资格。解除跟踪可能源于撤单、归属改变或重叠。完工和稳定是另两种通知，不能逐笔配对、相减或换算成转化率。</p>
<details><summary>玩家方同日资源读数 · 2205.05.07</summary><p>原版暂停，四海仍在运行。消费品分别显示 831 和 843，合金为 899 和 910，两项月度净增均显示 +11。人工读数仅代表玩家，取帧时点与事件不同，无法归因。原版在 2204 年确认过彗星事件。</p></details></section>
<section><h2>04　离线实验 · 开放边境后还要观察吗？</h2>
<p>给有科研协定、双方开放的两国设置同样的财力和计划。用固定抽签演示可能的选择。表中“尝试”表示调用姿态调整，真实的条约、侦测、延迟回调和政策执行还要在游戏里验证。</p>
<div class="wide"><table><tr><th>脚本档位</th><th>目击后复查</th><th>没见船</th><th>第三次检查</th><th>记忆过期</th><th>协议中止</th></tr>${levels}</table></div>
<p>复查在 105 天后发生。第三次检查单独假设第二年又通过科研计划。两次开放不证明中间持续开放，看到民船也不证明已经履约。</p>
<h3>思潮改变同一选择的概率</h3><p>各栏各自使用 100 个等距抽签点。后一栏已假设完成调查且看到合格民船。两栏分母相同，不能解读为连续 100 局的结果。</p>
<table><tr><th>其他条件相同</th><th>先观察</th><th>有目击后尝试合作</th></tr>${cultures}</table>
<p>另外 600 对离线反例只改变对方私有经济与忙碌状态，没有单独改变观察方决策。商业路线新增分部信号，仍保留原版冷却。</p>
<details><summary>已发现资源与出口怎样影响方向权重</summary><p>同一组本地状态只改观察项。下表是相对权重占比，非实机频率。</p><table><tr><th>本地信息</th><th>侦察</th><th>联络</th></tr>${bars}</table></details></section>
<section><h2>05　环境测试的剩余范围</h2><p>下面是尚待跑完的 75 组设计。每个组合需统一危机强度 1×，至少三对种子。本轮是单组短局，尚不满足这些条件。</p>${scenarios}</section>
<footer>研究标签 study-exchange-1　·　<a href="https://github.com/Vooooooodga/SiHai_AI/tree/study-exchange-1/experiments/exchange">源码与复核方法</a>　·　仅供隔离研究</footer></main>
<script>
const search=document.getElementById('filter'), rows=Array.from(document.getElementById('rows').rows);
function update(){
 let count=0;
 for(const row of rows){
  row.hidden=!row.textContent.toUpperCase().includes(search.value.trim().toUpperCase());
  if(!row.hidden)count++
 }
 document.getElementById('count').textContent=count+' / '+rows.length;
}
search.addEventListener('input',update);update();
</script></html>`);
