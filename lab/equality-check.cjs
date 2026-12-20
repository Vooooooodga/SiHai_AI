'use strict';
// No engine execution. Strict allowlist for every static override and script value.
const fs=require('node:fs'),p=require('node:path'),a=require('node:assert/strict');
const {parse,base}=require('./syntax.cjs');
const keys={
  player:['difficulty_civilian_player','difficulty_cadet_player'],
  ai:['captain','commodore','admiral','grand_admiral'].map(t=>'difficulty_'+t),
  npc:['ensign','captain','commodore','admiral','grand_admiral'].map(t=>'difficulty_'+t+'_npc'),
  voidworm:['civilian','cadet'].map(t=>'voidworm_scaling_difficulty_'+t)
};
const file=dir=>{
 const root='common/'+dir;
 a.deepEqual(fs.readdirSync(p.join(base,root)),['sihai_difficulty.txt']);
 return parse(root+'/sihai_difficulty.txt');
};
const staticTable=file('static_modifiers'),values=file('script_values');
a.deepEqual(staticTable,Object.values(keys).flat().map(key=>[key,'=',[]]));
a.deepEqual(values,[['ideological_strength_difficulty_bonus','=',[['base','=','0']]]]);
a(!staticTable.some(([k])=>k==='difficulty_ensign'));
const levels=['civilian','cadet','ensign','captain','commodore','admiral','grand_admiral'];
const rows=levels.map((name,level)=>{
 const targets=Object.values(keys).flat().filter(k=>k==='difficulty_'+name||k==='difficulty_'+name+'_npc'||k==='difficulty_'+name+'_player'||k==='voidworm_scaling_difficulty_'+name);
 return {level,name,targets};
});
a.deepEqual(rows.map(r=>r.targets.length),[2,2,1,2,2,2,2]);
console.log(JSON.stringify({scope:'Candidate mod definitions only. No runtime load order or effective stats verified.',rows,ideologyPlayerBonusBase:0},null,2));
