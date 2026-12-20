'use strict';
// Generate a design only. No game is launched. The live smoke test is separate.
const a=require('node:assert/strict'), {maps,abundance,guaranteed}=require('./native.json');
a.deepEqual(maps.map(x=>x.stars),[200,400,600,800,1000]);
a.deepEqual(abundance,[0,2,5]); a.deepEqual(guaranteed,[0,2,2]);
const out=['id,stars,ai,abundance_index,lanes,habitable,guaranteed,shape,crisis,difficulty,advanced_empires,arms,seed_pairs,status'];
for (const m of maps) {
 const put=(id,over={})=>{
  const {ai,r,l,w,g,s}={ai:m.normal,r:2,l:1,w:1,g:2,s:'elliptical',...over};
  a(ai>=m.ai[0]&&ai<=m.ai[1]&&m.shapes.includes(s)&&m.lanes[0]<=l&&l<=m.lanes[1]);
  a(m.normal===3*m.stars/200);
  out.push([m.key+'-'+id,m.stars,ai,r,l,w,g,s,1,'admiral',0,'base+mod',3,'planned'].join(','));
 };
 for(let i=0;i<=5;i++)put('resource'+i,{r:i});
 put('sparse',{ai:Math.floor(m.normal/2)});
 put('crowded',{ai:m.ai[1]});
 put('corridors',{l:m.lanes[0]});put('mesh',{l:m.lanes[1]});
 put('no-guarantee',{g:0});put('ring',{s:'ring'});
 put('few-worlds',{w:'UI-min'});put('many-worlds',{w:'UI-max'});
 put('stress',{ai:m.ai[1],l:m.lanes[0],g:0,r:0,s:'ring',w:'UI-min'});
}
a.equal(out.length,76);a.equal(new Set(out.slice(1).map(r=>r.split(',').slice(1).join(','))).size,75);
console.log(out.join('\n'));
