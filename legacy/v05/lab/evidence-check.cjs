'use strict';
// Checks already collected text, never launches Stellaris. Run from the extracted source kit.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const read=(n,file='events.txt')=>fs.readFileSync(path.join(__dirname,'../evidence',n,file),'utf8');
const check=(n,...terms)=>{
 let at=0,log=read(n);
 for(const term of terms){
  const found=log.indexOf(term,at);
  assert(found>=0,n+' missing or out of order: '+term);
  at=found+term.length;
 }
};
const results=[];
for(const n of 'ABCDEFG'){
 const s=read(n),launch=read(n,'launch.txt'),entry=read(n,'entry.txt'),mods=JSON.parse(read(n,'dlc_load.json')).enabled_mods;
 assert(s.includes('v4.6.2'));
 assert(launch.includes('launcher_exit=0'));
 assert(entry.includes('arch=arm64')&&entry.includes('mode=six')&&entry.includes('SHUTDOWN complete.')&&entry.includes('exit=0'));
 assert.deepEqual(mods,n==='G'?['mod/sihai.mod']:['mod/sihai.mod','mod/sihai_qa.mod']);
 const warnings=read(n,'engine.txt').match(/Other nonempty lines = (\d+)/);
 if(n>='C')assert.equal(+warnings[1],0);
 if(n>='C'&&n<='F'){
   check(n,'SHLAB after TIGHT','policy EXPANSIONIST','can_change yes','TIGHT linked','SIHAI COOPERATIVE','SHLAB after SPARE','policy COOPERATIVE','can_change no','SPARE linked','paired switched and locked');
   const status=kind=>s.split('SHLAB after '+kind)[1].split('\n')[1].match(/minerals [\d.-]+ income [\d.-]+ trade [\d.-]+ fleet [\d.-]+/)[0];
   assert.equal(status('TIGHT'),status('SPARE'));
   assert.equal((s.match(/SIHAI LOSS /g)||[]).length,1);
 }
 assert(!s.includes('SHLAB ERROR'));
 results.push({trial:n,gameSeed:s.match(/random=(\d+)/)[1],worldSeed:s.match(/Specified Seed: (\d+)/)[1],nonWorkshopLines:+warnings[1],exit:0});
}
check('A','SHLAB precondition FAILED');
check('B','SHLAB TIGHT linked','SIHAI ASK','answer stored');
check('C','SHLAB controlled_inactive','SHLAB player_retired','SHLAB ai_return_inactive','SHLAB returned_human');
check('D','difficulty 6','clean link','caught blocked','clean again','SIHAI ASK','SIHAI SPARE','delivery original peer','answer stored','source FRESH','contact CLOSED','source STALE','contact OPEN','open before exposure','attributed closed','open after removal');
check('F','real enclave excluded','real clans excluded','anonymous only','SIHAI HAZARD LOSS','known hazard excluded','actor compare peer BELOW','peer compare actor ABOVE','SIHAI ASK','SIHAI ASK','SIHAI SILENT','SIHAI DECLINED','demand only asked','second waiting','second not waiting','no confirmed rebalance');
check('G','SHLIVE player_out_ai_in','SHLIVE nonstandard_out','SHLIVE home','SHLIVE hold');
assert(!read('G','engine.txt').includes('shlab'));
console.log(JSON.stringify({mode:'receipt assertions, not a new live run',results},null,2));
