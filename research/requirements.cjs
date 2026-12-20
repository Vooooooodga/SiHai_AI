'use strict';
const fs=require('node:fs'),p=require('node:path'),a=require('node:assert/strict');
const read=name=>fs.readFileSync(p.join(__dirname,name),'utf8').trim();
const links=JSON.parse(read('requirement-sources.json'));
const base='https://github.com/Vooooooodga/SiHai_AI/blob/main/';
function rows(file){
 const [, ...lines]=read(file).split(/\r?\n/);
 return lines.map(line=>{const row=line.split('|');a.equal(row.length,6,line);a(row.every(Boolean));return row});
}
const related=JSON.parse(read('action-links.json'));
const req=rows('requirements.psv'),ops=rows('actions.psv');
a.equal(new Set(req.map(r=>r[1])).size,req.length);
a.equal(req.length,65);a.equal(ops.length,59);
a.equal(related.length,ops.length);a(related.every(n=>Number.isInteger(n)&&n>=1&&n<=65));
for(const item of req){
 const src=links[item[5]];a(src&&fs.statSync(p.join(__dirname,'..',src)).isFile(),item[5]);
}
const id=i=>String(i+1).padStart(2,'0');
const md=['# 四海 AI · 需求核对表','',
 '[main 当前整合包](../CURRENT.zh.md)只做了源码和原版接口核对，尚未实机验证。下表中的实测均指历史版本。0.25.0 朋友包不含取消加成的候选。Z1 退出异常未定因。M3 独立原版与仅四海各一局均退出 0，四海新增一条同名定义提示。','',
 '实测片段只证实局部行为。部分表示覆盖有限。仅离线指模型或对照。待实测指已有实现或检查、尚未进游戏验证。未通过保留失败或未见预期效果的对照。编号和数量仅用于查找。','',
 '本版按全部需求并行推进，含 37 项部分实现、12 项实测片段、6 项待实测、2 项尚未通过、2 项待开发。其余为已整理、保留原版或另案。参见 [M3 实机与离线证据](../experiments/exchange/README.md)。可另查 [59 类原版操作与历史分工](README.md) 及 [难度定义、边界和测试](../experiments/difficulty/README.md)。',''];
for(const group of new Set(req.map(r=>r[0]))){
 md.push('## '+group,'','|编号|需求|状态|已有依据|仍需验证或开发|','|---|---|---|---|---|');
 req.forEach(([g,n,s,done,left,ref],i)=>{if(group===g)md.push('|'+id(i)+'|'+n+'|'+s+'|'+done+' [依据](../'+links[ref]+')|'+left+'|')});
 md.push('');
}
if(process.argv.includes('--markdown'))process.stdout.write(md.join('\n'));
else process.stdout.write(read('requirements.template.html').replace('/*DATA*/',()=>JSON.stringify({req,ops,links,base,related}).replace(/</g,'\\u003c'))+'\n');
