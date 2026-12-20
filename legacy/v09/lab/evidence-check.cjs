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
for(const n of [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ','A1']){
 const s=read(n),launch=read(n,'launch.txt'),entry=read(n,'entry.txt'),mods=JSON.parse(read(n,'dlc_load.json')).enabled_mods;
 assert(s.includes('v4.6.2'));
 assert(launch.includes('launcher_exit=0'));
 assert(entry.includes('arch=arm64')&&entry.includes('mode=six')&&entry.includes('SHUTDOWN complete.')&&entry.includes('exit=0'));
 assert.deepEqual(mods,'GKQUZ'.includes(n)?['mod/sihai.mod']:['mod/sihai.mod','mod/sihai_qa.mod']);
 const warnings=read(n,'engine.txt').match(/Other nonempty lines = (\d+)/);
 if(n>='C')assert.equal(+warnings[1],n==='I'?9:n==='J'?3:n==='N'?8:n==='R'?2:n==='S'?1:n==='T'?8:n==='W'?6:0);
 if(n>='C'&&n<='F'){
   check(n,'SHLAB after TIGHT','policy EXPANSIONIST','can_change yes','TIGHT linked','SIHAI COOPERATIVE','SHLAB after SPARE','policy COOPERATIVE','can_change no','SPARE linked','paired switched and locked');
   const status=kind=>s.split('SHLAB after '+kind)[1].split('\n')[1].match(/minerals [\d.-]+ income [\d.-]+ trade [\d.-]+ fleet [\d.-]+/)[0];
   assert.equal(status('TIGHT'),status('SPARE'));
   assert.equal((s.match(/SIHAI LOSS /g)||[]).length,1);
 }
 assert(!s.includes('SHLAB ERROR'));
 results.push({trial:n,gameSeed:s.match(/random=(\d+)/)[1],worldSeed:s.match(/Specified Seed: (\d+)/)[1],nonWorkshopLines:+warnings[1],exit:0});
}
check('M','engine formed pair network','PRE existing task','SIHAI WAIT uncertain','CHECK ready','after_M');
assert(!read('M').includes('WATCH requested'));
check('N','SHLAB 12 CONTROL force inquiry only','SIHAI WATCH requested','SHLAB 12 engine formed pair network','SIHAI NETWORK formed during inquiry','SIHAI ASSIGNED matching envoy','SHLAB 12 CHECK matching task','SHLAB 12 LATE before tracked','SHLAB 12 LATE report received','SIHAI CURRENT fleet assessment','SHLAB 12 LATE assessed no active case');
check('N','SHLAB 22 CHECK watching','SHLAB 22 CHECK qualified capacity','SHLAB 22 still watching','SIHAI ACTIVE gather observed','SHLIVE 21 gather_record','SHLIVE 21 live_operation','SHLIVE 21 live_gather','SHLAB engine gather finished','SIHAI FINISHED matching inquiry','SIHAI FINISHED fleet still unknown','SHLIVE 21 inconclusive_retained');
check('O','difficulty 6','SHLAB 11 PUBLIC now fresh','SIHAI DEFEND','SHLAB 11 PUBLIC observed defense instead','SHLAB 11 PUBLIC ship budget eligible');
check('O','SHLAB 12 NATURAL watch','SHLAB 12 engine formed pair network','SIHAI ASSIGNED matching envoy','SHLAB 12 LATE before tracked','SHLAB 12 LATE report received','SHLAB 12 LATE assessed no active case','SHLAB 12 TREND earlier parity','SHLAB 12 TREND fresh');
check('O','21 CHECK exact operation gate','SIHAI CLOSED envoy reassigned','SIHAI CLOSED changed costs');
for(const id of [11,12,21,22,31,32]){
 const dir='SHLAB '+id+' DIR ';
 check('P', ...['caught baseline clears','own exposure no blame','allegation not proof','restored pressure'].map(s=>dir+s));
}
check('P','difficulty 6','11 PUBLIC now fresh','11 PUBLIC observed defense instead','11 PUBLIC ship budget eligible');
check('P','12 NATURAL watch','12 engine formed pair network','SIHAI ASSIGNED matching envoy','12 LATE before tracked','12 LATE report received','SIHAI CURRENT fleet assessment','12 LATE assessed no active case');
check('P','12 TREND earlier parity','12 TREND both unmodified','12 TREND fresh','12 TREND now weaker','12 TREND reinforced','12 TREND ship budget eligible');
check('P','21 CHECK exact operation gate','31 CHECK exact operation gate','SIHAI CLOSED horizon','P first_three_years','SIHAI CLOSED changed costs');
assert(!read('P').includes('CONTROL force inquiry only'));
assert(!read('Q','engine.txt').includes('shlab'));
check('P','SIHAI CLOSED changed costs','SHLAB engine gather finished','SHLAB engine gather finished','SHLIVE end_P');
assert(!read('P').includes('SIHAI FINISHED matching inquiry'));
assert.equal((read('P').match(/SHLAB engine gather finished/g)||[]).length,2);
check('Q','SHLIVE Q player_out','SHLIVE Q ai_in','SHLIVE Q specials_out');
check('A','SHLAB precondition FAILED');
check('B','SHLAB TIGHT linked','SIHAI ASK','answer stored');
check('C','SHLAB controlled_inactive','SHLAB player_retired','SHLAB ai_return_inactive','SHLAB returned_human');
check('D','difficulty 6','clean link','caught blocked','clean again','SIHAI ASK','SIHAI SPARE','delivery original peer','answer stored','source FRESH','contact CLOSED','source STALE','contact OPEN','open before exposure','attributed closed','open after removal');
check('F','real enclave excluded','real clans excluded','anonymous only','SIHAI HAZARD LOSS','known hazard excluded','actor compare peer BELOW','peer compare actor ABOVE','SIHAI ASK','SIHAI ASK','SIHAI SILENT','SIHAI DECLINED','demand only asked','second waiting','second not waiting','no confirmed rebalance');
check('G','SHLIVE player_out_ai_in','SHLIVE nonstandard_out','SHLIVE home','SHLIVE hold');
assert(!read('G','engine.txt').includes('shlab'));
check('H','EARLY exclusive','real clans excluded','CLAN quiet contact','DIRECT INCURSION','CLAN direct single pause','SIHAI RESERVE','SHLAB missed deferred','SIHAI FOLLOW UP','SIHAI COOPERATIVE','SHLAB receipt repaired','paired switched and locked');
check('H','SHLAB consecutive lab conditions','SIHAI REBALANCE','CLAN quiet again','SIHAI RAID LOSS','CLAN loss persists','balanced and locked','CLAN loss expired','MIDDLE exclusive','LATE exclusive','SHLIVE current_late');
check('I','trial I level6','A reserved','A scheduled duplicate','SIHAI FOLLOW UP','A delayed receipt restored','SIHAI NO UPDATE');
check('I','C no prior miss','C suppress update','C still pending','C late lower reliance fallback');
check('I','SHLAB A prompt but unhelpful');
for(const tag of 'IJL')check(tag,'SHLAB NANO anonymous first','SHLAB NANO contact alone quiet','SIHAI DIRECT CRISIS','SHLAB NANO pre-loss alert','SIHAI CRISIS LOSS','SHLAB NANO loss classified');
check('J','SIHAI ASK','SHLIVE J asking_without_break','SIHAI SPARE','SIHAI RECOVERED');
assert(!read('J').includes('SIHAI LOSS'));
check('L','SHLAB L eligible','SHLAB L notified','SIHAI LOSS','SIHAI ASK','SIHAI SPARE','SHLAB L offer from selected source','SIHAI FOLLOW UP','SHLAB L timely named update','SIHAI UNRESOLVED','SHLAB L complete timely but local');
check('L','SIHAI DECLINED');
assert(!read('K','engine.txt').includes('shlab'));
check('K','SHLIVE K early_player_out_ai_in','SHLIVE K special_out','SHLIVE K home','SHLIVE K hold','SHLIVE K clan_excluded');
for(const n of 'HIL'){
 const count=(read(n).match(/SIHAI FOLLOW UP/g)||[]).length;
 assert.equal(count,1);
}
const time=(tag,term)=>{
 const line=read(tag).split('\n').find(s=>s.includes(term));
 const [,y,m,d]=line.match(/\[(22\d+)\.(\d+)\.(\d+)\]/);
 return +y*360 + +m*30 + +d;
};
check('R','difficulty 4','A withhold first update','C schedule B update','SIHAI FOLLOW UP','SIHAI NO UPDATE','A two missed B','A duplicate ignored','C prompt but unmet B','D unknown B no hint','D no prior comms B','SIHAI TIGHT','SIHAI LEAD ','D C suggested B only','D both valid','D direct conflict wins','D referrer conflict wins','D revalidated','D no inquiry','offer gate closed','C two prompt B','D hint retained','D ready','SIHAI LEAD CHOSEN','SIHAI ASK','D consumed','SIHAI DECLINED','D throttled');
assert.equal((read('R').match(/SIHAI LEAD (?!CHOSEN)/g)||[]).length,1);
assert.equal((read('R','engine.txt').match(/Failed to find position/g)||[]).length,2);
assert.equal(time('R','SIHAI DECLINED')-time('R','SIHAI ASK'),30);
assert.equal(time('R','SIHAI ASK')-time('R','SIHAI TIGHT'),598);
check('S','A double miss and reserved','SIHAI FOLLOW UP','one step repaired','policy EXPANSIONIST','can_change yes','A residual blocks','A unchanged','A neutral eligible','SIHAI COOPERATIVE','A switched locked');
assert.equal(time('S','A double miss')-time('S','switched locked'),0);
check('S','SIHAI CRISIS LOSS','WARNING HELD','WEST controlled','REGIONAL ONE','single notice no identity','no ship budget','repeat blocked after inbox','WARNING HELD','EAST controlled','REGIONAL TWO','independent sources no identity','modest ships eligible','oldest expired no extension','ships closed');
assert(read('S','engine.txt').includes('Empty every_country effect'));
assert.equal((read('S').match(/REGIONAL TWO/g)||[]).length,1);
assert.equal(time('S','REGIONAL ONE')-time('S','WEST controlled'),12);
assert.equal(time('S','REGIONAL TWO')-time('S','EAST controlled'),12);
assert(time('S','oldest expired')-time('S','REGIONAL ONE')>150);
assert(time('S','oldest expired')-time('S','REGIONAL TWO')<150);
check('T','31 pair 32','31 sender link','31 free','SIHAI WARNING SENT','31 witnessed','31 voluntary send to peer','REGIONAL ONE','32 delivered from peer','32 no identity','32 sender link','32 prior help from peer','32 free','WARNING HELD','32 witnessed','31 no matched receipt');
assert.equal(time('T','REGIONAL ONE')-time('T','WARNING SENT'),12);
for(const id of [11,12,21,22,31,32])check('T',id+' witnessed');
assert.equal((read('T').match(/delivered from peer/g)||[]).length,1);
assert.equal((read('T','engine.txt').match(/invalid component template/g)||[]).length,4);
assert(!/sihaiwater\.33|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_/.test(read('T','snapshot/mod/sihai_qa/events/learning.txt')));
check('U','SHLIVE U clan_out','SHLIVE U home','SHLIVE U scout','SHLIVE U hold','SHLIVE U player_out','SHLIVE U ai_in','SHLIVE U specials_out','SHLIVE U difficulty_2');
assert(!read('U','engine.txt').includes('shlab'));
assert(read('U','engine.txt').includes('sihaiwater'));
for(const n of 'ST'){
 const folder=path.join(__dirname,'../evidence',n,'snapshot/mod');
 const release=path.join(__dirname,'../legacy/v08/mod');
 for(const f of fs.readdirSync(release,{recursive:true})){
   if(fs.statSync(path.join(release,f)).isFile()){
     assert(fs.readFileSync(path.join(release,f)).equals(fs.readFileSync(path.join(folder,f))),n+' '+f);
   }
 }
}
check('V','difficulty 4','7 oligarchic_authority','7 xenophile','7 spiritualist','7 year home','7 callback district','PROJECT DISTRICT COMPLETED','7 track domestic','PROJECT DOMESTIC STABLE','7 after home_fit','7 year home_fit');
check('V','5 year scout','5 year orbital_window','5 callback mining','PROJECT MINING VERIFIED','5 track orbital','PROJECT ORBITAL STABLE','5 after frontier_fit','5 year scout','5 year frontier_fit');
check('V','1 track domestic','1 after home_fit','1 year scout','1 year home_fit');
check('V','4 track domestic','PROJECT INCONCLUSIVE','4 review closed','9 after home_fit','9 after frontier_fit','SHLIVE V player_out');
assert.equal(time('V','SIHAI PROJECT DOMESTIC STABLE')-time('V','PROJECT DISTRICT COMPLETED'),104);
assert.equal(time('V','SIHAI PROJECT ORBITAL STABLE')-time('V','PROJECT MINING VERIFIED'),105);
assert(!/set_resource|add_resource|set_policy|shlab\.\d+\s+scopes|sihaiwater\.|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_/.test(read('V','snapshot/mod/sihai_qa/events/passive.txt')));
for(const i of [1,2,3])check('W','W '+i+' unavailable','W '+i+' active','W '+i+' link','W '+i+' calm');
assert(!/SHLIVE W [1-3] near/.test(read('W')));
assert(read('W','engine.txt').includes('has_variable is invalid'));
for(const i of [1,2,3]){
 const label='SHLAB X '+i+' ';
 check('X',label+'neighbor',label+'pressure',label+'legal pair',label+'outside sensor',label+'relative unknown',label+'no close contact',label+'no inference');
 const power=read('X').split('\n').filter(line=>line.includes(label+'power')).map(line=>line.split('power ')[1].trim());
 assert.equal(power.length,3);
 assert.equal(new Set(power).size,1);
 if(i===2){
   assert(!read('X').includes(label+'close visible'));
   assert(!read('X').includes(label+'patrol away'));
 }else{
   check('X',label+'close visible',label+'sensor',label+'home idle',label+'relative unknown',label+'local cover',label+'baseline no extra',label+'close visible',label+'sensor',label+'relative unknown',label+'patrol away exposed',label+'alloys only',label+'recheck cleared',label+'extra closed');
 }
}
assert.equal(time('X','BORDER NO CURRENT CONTACT')-time('X','BORDER GAP'),30);
assert(!read('X').includes('WATCH requested'));
const receipts=require('./observations.cjs');
assert.equal(receipts.length,18);
for(const [key,n] of Object.entries({'ORBITAL STABLE':5,'DOMESTIC STABLE':10,'INCONCLUSIVE':2,'observation ended':1})){
 assert.equal(receipts.filter(r=>r.outcome===key).length,n);
}
for(const n of ['W','X','Y','A1']){
 const base=path.join(__dirname,'../mod');
 const snapshot=path.join(__dirname,'../evidence',n,'snapshot/mod');
 const files=d=>fs.readdirSync(d,{recursive:true}).filter(f=>fs.statSync(path.join(d,f)).isFile()&&(f==='sihai.mod'||f.startsWith('sihai/'))).sort();
 assert.deepEqual(files(base),files(snapshot));
 for(const f of files(base))assert(fs.readFileSync(path.join(base,f)).equals(fs.readFileSync(path.join(snapshot,f))),n+' '+f);
}
for(const [i,res] of ['cautious','neutral','strong preference','neutral','neutral','preference','preference','preference'].entries()){
 const y='SHLAB Y '+(i+1)+' ',status=i<2?'stress input':'solvent input';
 check('Y',y+'synthetic receipt',y+'single lock',y+status,y+(i<2?'red':'green')+' first',y+(i===4?'simulated interruption':status),y+'closed still locked',y+res);
}
check('Y','4 bio','4 food only','4 low food blocked');
assert.equal(time('Y','SIHAI PROJECT DOMESTIC STRAIN')-time('Y','2 synthetic receipt'),105);
check('Z','SIHAI PROJECT DISTRICT COMPLETED','SIHAI PROJECT DOMESTIC STABLE','SIHAI PROJECT DISTRICT COMPLETED','SIHAI PROJECT INCONCLUSIVE','SIHAI PROJECT MINING VERIFIED','SIHAI PROJECT RESEARCH VERIFIED','SIHAI PROJECT DISTRICT COMPLETED','SIHAI PROJECT ORBITAL STABLE','SIHAI PROJECT ORBITAL STABLE','SIHAI PROJECT DOMESTIC STABLE','SIHAI PROJECT MINING VERIFIED','SIHAI PROJECT ORBITAL STABLE',...['player_out','ai_in','specials_out','difficulty_2','home_fit','orbital_fit'].map(t=>'SHLIVE Z '+t));
assert(!read('Z','engine.txt').includes('shlab')&&read('Z','engine.txt').includes('sihaiwater'));
assert(!read('Z').includes('SHLAB'));
assert.equal((read('Z').match(/SIHAI PROJECT /g)||[]).length,12);
for(const n of [...'VWXYZ','A1']){
 const entry=read(n,'entry.txt');
 assert(/^exit=0$/m.test(entry)&&entry.includes('modules_installed=6/6 detours=57')&&entry.includes('SHUTDOWN complete.'));
}
check('A1','SHLAB A1 difficulty 2','DLC Distant Stars','DLC Apocalypse','SHLAB A1 original clan excluded');
for(const [kind,alert,damage] of [['raid','INCURSION','RAID'],['crisis','CRISIS','CRISIS']]){
 const q='SHLAB A1 '+kind+' ';
 check('A1',q+'identity',q+'unknown only',q+'link quiet','SIHAI DIRECT '+alert,q+'under fire','SIHAI '+damage+' LOSS',q+'loss classified');
 for(const delay of [63,124,185,365]){
    assert.equal(time('A1',q+'checked '+delay)-time('A1',q+'loss classified'),delay);
 }
}
assert.equal((read('A1').match(/SIHAI DIRECT (?:INCURSION|CRISIS)/g)||[]).length,2);
assert.equal((read('A1').match(/SIHAI (?:RAID|CRISIS) LOSS/g)||[]).length,2);
check('A1','SHLAB A1 raid checked 365','SHLAB A1 crisis checked 365','SHLIVE A1 two_clear');
const l=t=>time('L','SIHAI '+t);
assert.equal(l('ASK')-l('LOSS'),1);
assert.equal(l('SPARE')-l('ASK'),30);
assert.equal(l('FOLLOW UP')-l('SPARE'),65);
assert.equal(l('UNRESOLVED')-l('SPARE'),90);
assert.equal(time('I','SIHAI FOLLOW UP')-time('I','A scheduled duplicate'),65);
assert.equal(time('I','SIHAI NO UPDATE')-time('I','C suppress update'),90);
console.log(JSON.stringify({mode:'receipt assertions, not a new live run',results},null,2));
