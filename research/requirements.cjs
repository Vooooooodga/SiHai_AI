'use strict';
const fs=require('node:fs'),p=require('node:path'),a=require('node:assert/strict');
const read=name=>fs.readFileSync(p.join(__dirname,name),'utf8').trim();
const links=JSON.parse(read('requirement-sources.json'));
const base='https://github.com/Vooooooodga/SiHai_AI/blob/study-uncertainty-1/';
function rows(file){
 const [, ...lines]=read(file).split(/\r?\n/);
 return lines.map(line=>{const row=line.split('|');a.equal(row.length,6,line);a(row.every(Boolean));return row});
}
const req=rows('requirements.psv'),ops=rows('actions.psv');
a.equal(new Set(req.map(r=>r[1])).size,req.length);
a.equal(req.length,65);a.equal(ops.length,59);
for(const item of req){
 const src=links[item[5]];a(src&&fs.statSync(p.join(__dirname,'..',src)).isFile(),item[5]);
}
const id=i=>String(i+1).padStart(2,'0');
const md=['# 四海 AI · 需求核对表','',
 '以 study-uncertainty-1 为准。研究分支暂不试用。0.25.0 朋友包不含取消加成的候选。Z1 在改难度前退出失败，已停止追加启动。','',
 '实测片段只证实局部行为。部分表示覆盖有限。仅离线指模型或对照。待实测指已有实现或检查、尚未进游戏验证。未通过保留失败或未见预期效果的对照。编号和数量仅用于查找。','',
 '可另查 [59 类原版操作与历史分工](README.md) 及 [难度定义、边界和测试](../experiments/difficulty/README.md)。',''];
for(const group of new Set(req.map(r=>r[0]))){
 md.push('## '+group,'','|编号|需求|状态|已有依据|仍需验证或开发|','|---|---|---|---|---|');
 req.forEach(([g,n,s,done,left,ref],i)=>{if(group===g)md.push('|'+id(i)+'|'+n+'|'+s+'|'+done+' [依据](../'+links[ref]+')|'+left+'|')});
 md.push('');
}
if(process.argv.includes('--markdown'))process.stdout.write(md.join('\n'));
else process.stdout.write(read('requirements.template.html').replace('/*DATA*/',()=>JSON.stringify({req,ops,links,base}).replace(/</g,'\\u003c'))+'\n');
