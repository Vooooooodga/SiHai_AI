'use strict';
const fs=require('node:fs'),a=require('node:assert/strict');
const live=require('./live.json'), land=require('./terrain.json');
const {base,mod}=live.arms;
const waits=require('./results.json').waits;
a.deepEqual(waits.map(x=>x.marker),['wait','wait','research offer']);
a.equal(mod.events.length,69);a.equal(live.counts['ACCORD wait'],4);
a.equal(mod.events.filter(x=>x[1].startsWith('ACCORD')).length,4);
a.equal(mod.events.filter(x=>x[1].startsWith('PLAN ENACT ')).length,5);
a.equal(live.counts['PROJECT MINING VERIFIED'],8);
a.equal(live.counts['PROJECT INCONCLUSIVE'],4);
a.equal(live.counts['PROJECT DOMESTIC COMPLETED'],8);
a.equal(base.events.length,0);a(live.sameSeeds&&live.sameMissingFileList);
a.equal(base.exit,0);a.equal(mod.exit,0);a.equal(mod.otherErrorLines,0);a.equal(mod.duplicateValue,1);
a.equal(base.missingFiles,26);a.equal(mod.missingFiles,26);
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const data=fs.readFileSync(__dirname+'/plan.csv','utf8').trim().split('\n').slice(1).map(x=>x.split(','));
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
console.log(`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>四海 AI · M2 证据记录</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f4ed;color:#17383b;font:16px/1.72 system-ui,"PingFang SC",sans-serif}header{background:#0e363d;color:#fff;padding:45px 0 35px}main,header div{width:min(92%,940px);margin:auto}small{color:#9eddd0;letter-spacing:1px}h1{line-height:1.24;font-size:clamp(28px,4vw,43px);margin:16px 0}h2{font-size:23px}section{margin:22px 0;background:white;padding:clamp(14px,4vw,32px);border-top:4px solid #21726b}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{border-bottom:1px solid #dfe6e1;text-align:left;padding:9px 6px}th{color:#345759}.wide{overflow:auto}details{border-top:1px solid #d9e6dd;padding:13px 0}summary{cursor:pointer;font-weight:650;color:#146c68}p{max-width:52em}strong{color:#985009}.bar{display:block;padding:4px;background:linear-gradient(90deg,#c2e8d9 var(--w),#f5f7f4 var(--w))}.events{max-height:450px;overflow:auto;font:14px/1.5 monospace}.events td+td{overflow-wrap:anywhere}h2{margin-top:0}header p{color:#d5ebe7}a{color:#11635c}footer{margin:24px 0 45px} @media print{.events{max-height:none}}
</style><header><div><small>四海 AI　/　M2　·　STELLARIS 4.6.2　·　APPLE SILICON</small><h1>原版和四海各开了一局</h1><p>先确认原版从菜单正常退出，再单独加载四海。下方把屏幕与引擎记录、离线结果和后续计划分开列出。</p></div></header>
<main><section><h2>01　两次真实启动</h2>
<table><tr><th>界面与日志</th><th>原版</th><th>仅四海</th></tr>
<tr><th>游戏日期</th><td>2201.01.14</td><td>2210.01.04</td></tr>
<tr><th>星系生成种子</th><td>${base.starSeed}</td><td>${mod.starSeed}</td></tr>
<tr><th>四海事件标记</th><td>0</td><td>${mod.events.length}</td></tr>
<tr><th>error.log 行数</th><td>26</td><td>27</td></tr>
<tr><th>菜单退出码</th><td>0</td><td>0</td></tr></table>
<p>两局均选地球联合国、上将、200 恒星椭圆星系、6 个普通电脑帝国、无高级开局、航路 1×、非铁人。首个接触事件都选第一项。四海高级设置显示资源丰富度 2×、保底 2、危机 0.5×。原版未单独读取高级页。生成阶段记有 193 颗星，界面标称数与该阶段计数分开保留。两局时长不同，不能横比收益。</p>
<p><strong>仍有一条新增记录。</strong> 两局各有相同的 26 条缺失 Mod 文件记录。四海多出一次意识形态难度脚本值重复定义，引擎采用四海定义。不能据此证明所有国家加成归零。两局另有 DLC 挂载与图形警告。此前 Z1 退出码 133 的原因仍未查明。</p></section>
<section><h2>02　四海在局内做了什么</h2><p>实机共计 5 次年度提案获批，科研 2 次、内政 1 次、扩张 2 次。还看到 4 次能源短缺、2 次防御和 1 次停止计划。矿站归属核验 8 次，研究站 1 次。本土项目完成 8 次，另有 4 次项目判断未定。新外交分支 4 次都记录等待，尚未观察到实际改姿态、开境或民船通过。</p>
<p>标记没有稳定国家编号，不能把相邻行拼成同一个文明的因果链。预算方向、原版受理、建成后的状态以及最终收益需要分别核实。</p>
<details open><summary>按时间查看 ${mod.events.length} 条引擎标记</summary><div class="events"><table><tr><th>游戏日</th><th>脚本标记（已去掉 SIHAI 前缀与动态名称）</th></tr>${timeline}</table></div></details></section>
<section><h2>03　离线对照能说明什么</h2><p><b>四次等待的原因仍未知。</b> 在同一组科研计划条件下，邻国已开境、只能等时，日志写 wait。关境后可以提议，固定同一抽样值 0.99 仍写 wait，仅改抽样值为 0.01 才出现提议。这个例子说明两类等待共用一个标记。</p><p>固定其他本地条件，改变 AI 眼前能看见的机会。表格给出一个脚本例子的相对权重占比，并未测量玩家在游戏里看到的实际频率。</p><table><tr><th>本地证据</th><th>侦察</th><th>联络</th></tr>${bars}</table><p>630 对隐藏输入检查重复使用相同局部模板。双边试探另有 672 对受控检查。两种检查都不能代替实机生成地图和验证原版接口。</p></section>
<section><h2>04　不同星系和资源还要怎么测</h2><p>75 行全部待测。每种尺寸先比资源 0–5 档，另测邻国密度、航路、保底、星形、宜居与组合压力。统一危机 1×，计划每项至少三对种子。UI-min 和 UI-max 留到实际开局时确认。上面的短局单独列账。</p>${scenarios}</section>
<footer>研究标签 study-accord-1　·　<a href="https://github.com/Vooooooodga/SiHai_AI/tree/study-accord-1/experiments/accord">源码与记录</a>　·　单机隔离研究，不作稳定版分发</footer></main></html>`);
