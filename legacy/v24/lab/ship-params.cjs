'use strict';
// Optional, reads only an explicitly supplied vanilla common directory.
// Does not need a game process. Never copy game files to this kit.
const a=require('node:assert/strict'),fs=require('node:fs'),p=require('node:path');
if(process.argv.length!==3)throw Error('Supply path to Stellaris/common');
const read=f=>fs.readFileSync(p.join(process.argv[2],f),'utf8').replace(/#.*$/gm,'');
const sizes=read('ship_sizes/00_ship_sizes.txt'),v=read('scripted_variables/00_scripted_variables.txt')+'\n'+read('scripted_variables/03_scripted_variables_ships.txt');
const coeff=Object.fromEntries([...v.matchAll(/^@(\w+)\s*=\s*([0-9.]+)/gm)].map(m=>[m[1],+m[2]]));
const doc=fs.readFileSync(p.join(__dirname,'report.html'),'utf8');
const array=k=>JSON.parse(doc.match(new RegExp(k+'=(\\[[\\d.,\\[\\]]+\\])'))[1].replace(/([\[,])\./g,'$10.'));
const factors=array('factors'),cost=array('cost'),weights=array('w');
const hulls=['corvette','frigate','destroyer','cruiser','battleship'];
const profile=['BATTLELINE','SPEARHEAD','BARRAGE','STRIKE_WING','AMBUSH','PHALANX'];
const actual=[];
for(const [i,k] of hulls.entries()){
 const block=sizes.match(new RegExp('^'+k+'\\s*=\\s*\\{([\\s\\S]*?)^\\}','m'))[1];
 const ai=block.split('ai_ship_data = {')[1];
 const unit=coeff[block.match(/^\s*size_multiplier\s*=\s*@(\w+)/m)[1]];
 a.equal(cost[i],unit);
 const weight=+ai.match(/add\s*=\s*(\d+)\s+uses_standard_ship_sizes\s*=\s*yes/)[1];
 a.equal(weights[i],weight);
 a.equal(ai.includes('@composition_tech_taper'),i<2);
 if(i<2)a(ai.includes('tech_battleships'));
 const multipliers=profile.map((d,j)=>{const m=coeff[ai.match(new RegExp('^\\s*'+d+'\\s*=\\s*@(\\w+)','m'))[1]];a.equal(m,factors[j][i]);return m});
 actual.push({hull:k,weight,unit,multipliers});
}
a.equal(coeff.composition_tech_taper,.7);
a(doc.includes('unlocked===2&&i<2?.7:1'));
console.log(JSON.stringify({scope:'Static comparison only. No orders, roles, design or combat simulated.',profile,actual,taper:coeff.composition_tech_taper},null,2));
