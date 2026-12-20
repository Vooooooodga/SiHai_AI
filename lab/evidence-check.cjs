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
const runsR=Array.from({length:10},(_,i)=>'R'+(i+1));
const runsQ=Array.from({length:12},(_,i)=>'Q'+(i+1));
const runsP=Array.from({length:14},(_,i)=>'P'+(i+1));
const results=[],runsN=['N1','N2','N3','N4','N5','N6','N7','N8','N9'];
for(const n of [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ','A1','B1','B2','B3','B4','B5','B6','C1','C2','C3','C4','C5','C6','C7','D1','D2','D3','E1','E2','E3','F1','F2','F3','F4','F5','F6','F7','F8','G1','G2','G3','G4','G5','G6','G7','G8','G9','H1','H2','H3','H4','H5','H6','H7','H8','H9','H10','J1','J2','J3','J4','J5','K1','K2','K3','K4','K5','K6','K7','L1','L2','L3','L4','L5','L6','L7','L8','L9','M1','M2','M3','M4','M5','M6','M7','M8','M9','M10','M11','M12','M13',...runsN,...runsP,...runsQ,...runsR]){
 const s=read(n),launch=read(n,'launch.txt'),entry=read(n,'entry.txt'),mods=JSON.parse(read(n,'dlc_load.json')).enabled_mods;
 assert(s.includes('v4.6.2'));
 assert(/^launcher_exit=0\r?$/m.test(launch));
 assert(entry.includes('arch=arm64')&&entry.includes('mode=six')&&entry.includes('SHUTDOWN complete.')&&/^exit=0\r?$/m.test(entry));
 assert.deepEqual(mods,('GKQUZ'.includes(n)||n==='B6'||n==='C7'||n==='D3'||n==='E3'||n==='F8'||n==='G9'||n==='H10'||n==='J5'||n==='K6'||n==='L8'||n==='M10'||n==='N9'||n==='P14'||n==='Q12'||n==='R10')?['mod/sihai.mod']:['mod/sihai.mod','mod/sihai_qa.mod']);
 const warnings=read(n,'engine.txt').match(/Other nonempty lines = (\d+)/);
 if(n>='C'||/^B\d/.test(n))assert.equal(+warnings[1],n==='M2'?2:n==='M4'?108:n==='M9'?14:n==='I'?9:n==='J'?3:n==='N'?8:n==='R'?2:n==='S'?1:n==='T'?8:n==='W'?6:n==='B3'?4:n==='B4'?12:n==='B6'?3:n==='C1'?12:n==='C2'?9:n==='C4'?4:n==='C6'?195:n==='D1'?2:n==='E1'?1:n==='E2'?3:n==='F1'?1:n==='G1'?198:['G2','G3'].includes(n)?1:n==='H1'?6:n==='H2'?18:['P5','P6'].includes(n)?1:n==='P11'?228:n==='P12'?14:n==='P13'?1:n==='Q6'?15:0);
 if(n.length===1&&n>='C'&&n<='F'){
   check(n,'SHLAB after TIGHT','policy EXPANSIONIST','can_change yes','TIGHT linked','SIHAI COOPERATIVE','SHLAB after SPARE','policy COOPERATIVE','can_change no','SPARE linked','paired switched and locked');
   const status=kind=>s.split('SHLAB after '+kind)[1].split('\n')[1].match(/minerals [\d.-]+ income [\d.-]+ trade [\d.-]+ fleet [\d.-]+/)[0];
   assert.equal(status('TIGHT'),status('SPARE'));
   assert.equal((s.match(/SIHAI LOSS /g)||[]).length,1);
 }
 assert(!s.includes('SHLAB ERROR'));
 if(n==='B3'){
  assert(!s.includes('Generating Galaxy')&&read(n,'engine.txt').includes('Invalid macro entry in qa_status'));
  results.push({trial:n,stage:'main menu only, QA rejected',nonWorkshopLines:+warnings[1],exit:0});
  continue;
 }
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
for(const n of ['W','X','Y','A1','B1','B3','B4','B5','C1','C2','C3','C4','C5','C6','D1','D2','E1','E2','F1','F2','F3','F4','F5','F6','F7','G1','G2','G3','G4','G5','G6','G7','G8','H1','H2','H3','H4','H5','H6','H7','H8','H9','J1','J2','J3','J4','K1','K2','K3','K4','K5','K7','L1','L2','L3','L4','L5','L6','L7','L9','M1','M2','M3','M4','M5','M6','M7','M8','M9','M11','M12','M13',...runsN.filter(k=>k!=='N9'),...runsP.filter(k=>k!=='P14'),...runsQ.filter(k=>k!=='Q12'),...runsR.filter(k=>k!=='R10')]){
 const base=path.join(__dirname,['W','X','Y','A1','B1'].includes(n)?'../legacy/v09/mod':['B3','B4','B5','C1'].includes(n)?'../legacy/v10/mod':/^C[2-6]$/.test(n)?'../legacy/v11/mod':/^D/.test(n)||n==='E1'?'../legacy/v12/mod':n==='E2'?'../legacy/v13/mod':/^F[1-5]$/.test(n)?'../legacy/v14a/mod':/^F[67]$/.test(n)?'../legacy/v14/mod':/^G[1-6]$/.test(n)?'../legacy/v15a/mod':/^(G[78]|H[1-4])$/.test(n)?'../legacy/v15/mod':/^(H[5-9]|J[12])$/.test(n)?'../legacy/v16/mod':/^(J[34]|K1)$/.test(n)?'../legacy/v17/mod':/^K[23]$/.test(n)?'../legacy/v18a/mod':n==='K4'?'../legacy/v18b/mod':/^K[57]$/.test(n)||n==='L1'?'../legacy/v18/mod':/^L/.test(n)?'../legacy/v19/mod':/^M\d/.test(n)||n==='N1'?'../legacy/v20/mod':/^N\d/.test(n)||/^P[1-3]$/.test(n)?'../legacy/v21/mod':/^P\d/.test(n)||/^Q[1-3]$/.test(n)?'../legacy/v22/mod':/^Q\d/.test(n)||/^R[1-3]$/.test(n)?'../legacy/v23/mod':/^R/.test(n)?'../legacy/v24/mod':'../mod');
 const snapshot=path.join(__dirname,'../evidence',n,'snapshot/mod');
 const files=d=>fs.readdirSync(d,{recursive:true}).filter(f=>fs.statSync(path.join(d,f)).isFile()&&(f==='sihai.mod'||f.startsWith('sihai/'))).sort();
 assert.deepEqual(files(base),files(snapshot));
 const changed=files(base).filter(f=>!fs.readFileSync(path.join(base,f)).equals(fs.readFileSync(path.join(snapshot,f))));
 assert.deepEqual(changed,n==='P6'?['sihai/common/scripted_effects/sihai_ledger.txt']:n==='P9'?['sihai/common/scripted_triggers/sihai_response.txt']:['N3','P2','Q2','Q5','R3','R5'].includes(n)?['sihai/common/on_actions/sihai.txt']:n==='M13'?['sihai/common/scripted_effects/sihai_warning.txt']:n==='L7'?['sihai/events/sihai_warning.txt']:n==='K7'?['sihai/common/scripted_triggers/sihai_funding.txt']:n==='J2'?['sihai/common/ai_espionage/spynetworks/sihai.txt']:n==='E1'?['sihai/common/ai_espionage/operations/sihai.txt','sihai/common/ai_espionage/spynetworks/sihai.txt']:[],n);
 for(const f of changed){
   if(n==='P6'||n==='P9'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     const control=n==='P6'?original.replace('subtract_variable = { which = sh_line_net_alloys value = sh_line_cost_alloys }','# Control only. Do not debit projected alloy component expenses.'):
       original.replace('resource = consumer_goods value > 0.6','resource = consumer_goods value > 1.6').replace('resource = consumer_goods value > 1 }','resource = consumer_goods value > 2 }');
     assert.equal(control,fs.readFileSync(path.join(snapshot,f),'utf8'));
     continue;
   }
   if(n==='R5'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('on_ship_destroyed_victim = { events = { sihaiwater.112 } }\n',''),fs.readFileSync(path.join(snapshot,f),'utf8'));continue;
   }
   if(n==='Q5'||n==='R3'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('sihaiwater.36 sihaiwater.107','sihaiwater.36'),fs.readFileSync(path.join(snapshot,f),'utf8'));continue;
   }
   if(['N3','P2','Q2'].includes(n)){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('on_starbase_disabled = { events = { sihaiwater.100 } }','# Control only. Do not start a reinforcement review after a starbase breach.'),fs.readFileSync(path.join(snapshot,f),'utf8'));
     continue;
   }
   if(n==='M13'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('factor = 2\n                    root','factor = 1\n                    root'),fs.readFileSync(path.join(snapshot,f),'utf8'));
     continue;
   }
   if(n==='L7'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('            sh_gate_invite = yes','            # Control arm: no border review after the same signal.'),fs.readFileSync(path.join(snapshot,f),'utf8'));
     continue;
   }
   if(n==='K7'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('    sh_inquiry_finance = yes','    has_resource = { type = influence amount > 250 }'),fs.readFileSync(path.join(snapshot,f),'utf8'));
     continue;
   }
   if(n==='J2'){
     const original=fs.readFileSync(path.join(base,f),'utf8');
     assert.equal(original.replace('weight = 12','weight = 0'),fs.readFileSync(path.join(snapshot,f),'utf8'));
     continue;
   }
   const trial=fs.readFileSync(path.join(snapshot,f),'utf8').split('\n').filter(s=>!s.includes('qa_trace')&&!s.includes('qa_shut')).join('\n');
   assert.equal(trial,fs.readFileSync(path.join(base,f),'utf8'));
 }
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
for(const n of [...'VWXYZ','A1','B1','B2','B3','B4','B5','B6','C1','C2','C3','C4','C5','C6','C7','D1','D2','D3','E1','E2','E3','F1','F2','F3','F4','F5','F6','F7','F8','G1','G2','G3','G4','G5','G6','G7','G8','G9','H1','H2','H3','H4','H5','H6','H7','H8','H9','H10','J1','J2','J3','J4','J5','K1','K2','K3','K4','K5','K6','K7','L1','L2','L3','L4','L5','L6','L7','L8','L9','M1','M2','M3','M4','M5','M6','M7','M8','M9','M10','M11','M12','M13',...runsN,...runsP,...runsQ,...runsR]){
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
const track=require('./receipts.cjs');
const b1=track('B1'),b2=track('B2');
check('B1','2 district_queued 478.70426 228.70426','2 type farming','2 tick 478.70426 228.70426 -250','2 district_complete','2 type farming','2 same_site','2 angler','2 wet capital');
check('B1','3 building_queued','3 building_complete','3 eligible','3 same_site','SIHAI PROJECT BUILDING COMPLETED','SIHAI PROJECT DOMESTIC STABLE');
assert.equal(b1.nextDayMatches,12);
const old=b1.queue.find(x=>x.id===3&&x.kind==='building'&&x.end);
assert(!old.eligible&&old.end.eligible&&!old.typeConfirmed);
check('B2','SHLAB B2 difficulty 4','2 district_queued 868.7056 368.7056','2 type hive','2 candidate','SIHAI ORDER ACCEPTd2$','2 tick 868.7056 368.7056 -500','2 booked','2 district_complete','2 type hive','2 own receipt','SIHAI PROJECTDISTRICT$ COMPLETED','2 tracking','SIHAI PROJECT DOMESTIC STABLE','2 later','2 positive','SHLIVE B2 player_out ai_in specials_out');
const accepted=b2.queue.filter(x=>x.booked);
assert.equal(accepted.length,1);
const item=accepted[0];
assert(item.nextDayConfirmed&&item.end.reviewing&&item.memory==='positive'&&item.elapsed===480&&item.followDay===108);
assert.equal(b2.sites,3);assert.equal(b2.complete,4);
assert(b2.queue.some(x=>x.id===4&&x.type==='unknown'&&x.uncertain&&!x.booked&&!x.end));
assert(b2.queue.some(x=>x.id===3&&x.type==='hive'&&x.elapsed===480&&!x.booked&&!x.end.reviewing));
assert.equal(b2.nextDayMatches,9);assert.equal(b2.queued,10);
assert.equal(b2.queue.filter(x=>x.end&&!x.booked&&x.end.reviewing).length,0);
assert.equal(time('B2','SIHAI PROJECT DOMESTIC STABLE')-time('B2','2 district_complete'),104);
check('B4','SHLAB B4 difficulty 4','SHLAB B4 4 stock 700 income -35.89661 trade 700','SIHAI ASK','SIHAI MARKET TRY',
 'SHLAB B4 4 asking','SHLAB B4 3 trade trial','SHLAB B4 2 high fee','SHLAB B4 2 waiting','SHLAB B4 1 trade trial','SIHAI MARKET RECONSIDER',
 'SHLAB B4 3 day 26','SHLAB B4 3 trade trial','SHLAB B4 2 high fee','SHLAB B4 2 asking','SHLAB B4 1 high fee','SHLAB B4 1 asking',
 'SIHAI SPARE','SHLAB B4 4 answered','SHLAB B4 3 asking','SHLIVE B4 player_out ai_in specials_out');
assert.equal((read('B4','engine.txt').match(/Backslash followed/g)||[]).length,12);
check('B5','SHLAB B5 difficulty 4','SHLAB B5 2 reference','SHLAB B5 2 repriced','SHLAB B5 2 selected','SIHAI ASK','SIHAI MARKET TRY','SHLAB B5 2 asking','SHLAB B5 3 trade trial','SHLAB B5 6 trade trial','SHLAB B5 5 trade trial','SHLIVE B5 player_out ai_in specials_out');
const trials=require('./prices.cjs')('B5');
function seen(stage,key){return trials.events.filter(v=>v.step===stage&&v.items.includes(key)).map(v=>+v.id).sort()}
assert.deepEqual(seen('reference','spot candidate'),[1,2,3,4,5,6]);
assert.deepEqual(seen('repriced','high fee'),[1,2,3,4,5,6]);
assert.deepEqual(seen('repriced','spot candidate'),[]);
assert.deepEqual(seen('selected','spot candidate'),[1,3,4,5,6]);
assert.deepEqual(seen('day 2','trade trial'),[3,5,6]);
assert.deepEqual(seen('day 2','asking'),[2]);
assert.deepEqual(seen('day 55','asking'),[3,6]);
for(const i of [1,2,3,4,5,6]){
 const prev=trials.events.filter(r=>r.id==i).slice(0,3);
 assert(prev.every(v=>v.minerals===700&&v.trade===700));
}
assert.equal(trials.balances.filter(x=>x.dm===100&&x.dt<0).length,16);

check('B6','SIHAI ORDER ACCEPT','SIHAI PROJECT DOMESTIC COMPLETED','SIHAI PROJECT DOMESTIC STABLE','SIHAI PROJECT MINING VERIFIED','SIHAI PROJECT MINING VERIFIED','SIHAI PROJECT ORBITAL STABLE','SIHAI PROJECT ORBITAL STABLE','SHLIVE B6 player_out ai_in specials_out','SHLIVE B6 level2','SHLIVE B6 learned','SHLIVE B6 pending_order','SHLIVE B6 BioGenesis','SHLIVE B6 outer');
assert.equal((read('B6').match(/SIHAI ORDER ACCEPT/g)||[]).length,4);
assert.equal((read('B6','engine.txt').match(/file:  line: 1/g)||[]).length,3);
for(const bad of ['o','f']) assert(read('B6','engine.txt').includes('Invalid scripted effect: '+bad+' at'));
assert(!read('B6','engine.txt').includes('shlab')&&read('B6','engine.txt').includes('sihaiwater'));
assert(!read('B6').includes('SHLAB'));
const combat=require('./combat.cjs');
const subjects=(n,i)=>combat(n).actors.find(a=>a.id===i);
function point(n,i,day,kind='deployment'){
 const obs=subjects(n,i).checks.filter(x=>x.day===day&&x.since===kind);
 assert.equal(obs.length,1,n+' actor '+i+' '+day);
 return obs[0].values;
}
const hasAll=(values,...args)=>args.forEach(x=>assert(values.includes(x),x+' absent: '+values.join(',')));
for(const n of ['C1','C2','C3','C4','C5','C6']){
 const qa=read(n,'snapshot/mod/sihai_qa/events/combat.txt');
 assert(!/sihaiwater\.|set_policy\s*=\s*\{\s*policy\s*=\s*economic_policy\s+option\s*=\s*economic_policy_military\s+cooldown|set_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_/.test(qa));
 assert(read(n,'engine.txt').includes('sihaiwater'));
 check(n,'SHLAB '+n+' difficulty '+(n==='C1'?2:4),'SHLAB DLC Distant Stars','SHLAB DLC Apocalypse','SHLIVE '+n+' player_out ai_in specials_out');
}
hasAll(point('C1',2,1),'anonymous fire','engaged');
assert(!point('C1',2,1).includes('known'));
hasAll(point('C1',2,12),'known','crisis loss','anonymous damage');
hasAll(point('C1',3,12),'raid loss','raid fire');
hasAll(point('C1',1,12),'crisis loss','crisis fire');
hasAll(point('C2',1,9),'watch','review');
hasAll(point('C2',3,28),'watch','inside visible');
assert(!point('C2',1,28).includes('watch'));
assert(!point('C2',2,9).includes('watch'));
check('C2','SIHAI INDUSTRY HOLD','SHLIVE C2 no_shift');
const dated=(n,i,d)=>point(n,i,d,'loss');
hasAll(dated('C3',2,45),'margin','test','persistent');
hasAll(dated('C3',2,105),'margin','free','unlocked');
assert(!dated('C3',2,105).includes('persistent'));
check('C3','SIHAI INDUSTRY CONSIDER','SIHAI INDUSTRY RELEASE','SHLIVE C3 no_shift');
assert(read('C4','engine.txt').includes('set_location is setting a location'));
assert(!subjects('C4',2).signals.some(x=>x.label==='military lost'));
for(const i of [1,4])hasAll(dated('C4',i,107),'committed','locked','shift','military');
hasAll(dated('C4',3,45),'persistent','free','solvent','alloy 210 cg 150');
assert(!dated('C4',3,107).includes('military'));
for(const i of [1,2]){
 hasAll(dated('C5',i,45),'alloy 210 cg 1500','test','free','unlocked');
 hasAll(point('C5',i,51),'consider');
}
check('C5','SIHAI INDUSTRY SHIFT','SIHAI INDUSTRY RELEASE','SHLIVE C5 active');
for(const d of [107,146]){
 hasAll(dated('C5',1,d),'military','shift','locked','committed');
 hasAll(dated('C5',2,d),'margin','unlocked');
 assert(!dated('C5',2,d).includes('military'));
}
const engine6=read('C6','engine.txt');
assert.equal((engine6.match(/origin_events_grand_archive\.txt line: 1811/g)||[]).length,6);
assert.equal((engine6.match(/clone_army_events\.txt line: /g)||[]).length,3);
assert(engine6.includes('on_action_events_2.txt line: 2925')&&engine6.includes('mindwarden_enclave_system'));
assert(!/file: .*?(?:sihai|combat\.txt)/i.test(engine6));
check('C6','SHLIVE C6 date','SHLIVE C6 absent','SHLIVE C6 none');
const c6=combat('C6');
assert.deepEqual(c6.actors.map(k=>k.id),[1,2,3]);
check('C6','SHLAB C6 2 fixture remote','SIHAI INDUSTRY RELEASE','SHLAB C6 1 native economic change','SHLAB C6 1 native military change','SIHAI INDUSTRY SHIFT','SHLIVE C6 active','SHLIVE C6 player_out ai_in specials_out','SHLIVE C6 term');
for (const i of [1,2,3]){
 const cs=subjects('C6',i),mil=cs.signals.find(s=>s.label==='military lost');
 assert(mil);
 const day=s=>s.split('.').map(Number).reduce((acc,d,j)=>acc+d*[360,30,1][j],0);
 for (const d of [45,105,107,146]){
   const snap=cs.checks.find(x=>x.since==='loss'&&x.day===d);
   assert.equal(day(snap.date)-day(mil.date),d-(i===1?1:0));
   assert.equal(snap.elapsed,d-(i===1?1:0));
   if(d===45||d===105)hasAll(snap.values,'alloy 210 cg '+(i===3?150:1500));
   if(d>=107){
    if(i===1)hasAll(snap.values,'committed','locked','shift','military');
    else{hasAll(snap.values,'unlocked');assert(!snap.values.includes('military'));}
   }
 }
 hasAll(dated('C6',i,45),'persistent','inside visible','unlocked','solvent');
 if(i!==3)hasAll(dated('C6',i,45),'margin','test');
}
hasAll(dated('C6',1,105),'persistent','inside visible','peaceful');
hasAll(dated('C6',2,105),'free','remote unseen','margin','unlocked','legal');
assert(!dated('C6',2,105).includes('persistent'));
assert(!dated('C6',3,45).includes('margin'));
hasAll(dated('C6',3,105),'persistent','inside visible');
assert(!dated('C6',1,146).includes('persistent'));
check('C6','SHLIVE C6 term','SHLIVE C6 date','SHLIVE C6 absent','SHLIVE C6 none');
assert(!read('C7','engine.txt').includes('shlab')&&read('C7','engine.txt').includes('sihaiwater'));
assert(!read('C7').includes('SHLAB'));
check('C7','SIHAI ORDER ACCEPT','SHLIVE C7 player_out ai_in specials_out','SHLIVE C7 level4','SHLIVE C7 home','SHLIVE C7 hold');
assert(!read('D3','engine.txt').includes('shlab')&&read('D3','engine.txt').includes('sihaiwater'));
assert(!read('D3').includes('SHLAB'));
check('D3','SHLIVE D3 level4','SIHAI ORDER ACCEPT','SIHAI ORDER RELEASED','SHLIVE D3 home','SHLIVE D3 hold','SHLIVE D3 player_out ai_in specials_out','SHLIVE D3 end');
for(const n of ['D1','D2','D3']){
 assert(read(n,'engine.txt').includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
}
for(const id of ['E1','E2','E3']){
 const engine=read(id,'engine.txt');
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(id!=='E3'));
 assert(read(id,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(id,'SHLIVE '+id+' player_out ai_in specials_out');
 check(id,'SHLIVE '+id+' end');
}
assert(!read('E3').includes('SHLAB'));
check('E3','SHLIVE E3 level4','SHLIVE E3 readout','SHLIVE E3 home','SHLIVE E3 player_out ai_in specials_out','SHLIVE E3 hold','SHLIVE E3 end');
assert(read('E1','engine.txt').includes('Empty if/else_if'));
assert(read('E2','engine.txt').includes('Scripted Trigger R is invalid'));
check('E2','SHLIVE E2 end','SHLIVE E2 11 rival','SHLIVE E2 12 rival');
for(const n of ['E1','E2']){
 const diag=read(n,'engine.txt').split('\n').filter(x=>x.includes('.cpp:')&&!x.includes('eventmanager.cpp:'));
 assert(diag.every(r=>r.includes('file:  line: 1')));
}
for(const id of ['F1','F2','F3','F4','F5','F6','F7','F8']){
 const engine=read(id,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(id!=='F8'));
 assert(read(id,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 check(id,'random=1212325994','Specified Seed: 1411448905','SHLIVE '+id+' player_out ai_in specials_out end');
 if(id!=='F8')check(id,'SHLAB F level4','SHLAB F register','SHLAB F customer','SHLAB F partner');
}
assert(!read('F8').includes('SHLAB'));
check('F8','SHLIVE F8 home','SHLIVE F8 hold','SHLIVE F8 player_out ai_in specials_out end','SHLIVE F8 level4');
check('F1','SHLAB F ineligible');
assert(!read('F1').includes('SHLAB F single answer'));
assert(read('F1','engine.txt').includes('qa.txt(7)'));
require('./choice-evidence.cjs').compare();
for(const id of ['G1','G2','G3','G4','G5','G6','G7','G8','G9']){
 const engine=read(id,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(id!=='G9'));
 assert(read(id,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 check(id,'random=1212325994','Specified Seed: 1411448905','SHLIVE '+id+' player_out ai_in specials_out end');
 if(id!=='G9')check(id,'SHLAB G level4','SHLAB G Apocalypse','SHLAB G Distant Stars','SHLAB G 1 host','SHLAB G 2 host');
}
for(const id of ['G2','G3'])assert(read(id,'engine.txt').includes('on_action_events_2.txt line: 2794'));
assert(!read('G9').includes('SHLAB'));
check('G9','[2201.3.6]','SHLIVE G9 player_out ai_in specials_out end','SHLIVE G9 level4','SHLIVE G9 home','SHLIVE G9 hold');
require('./shelter-evidence.cjs').compare();
for(const n of ['H1','H2','H3','H4','H5','H6','H7','H8','H9','H10']){
 const engine=read(n,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(n!=='H10'));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905');
 if(n!=='H10')check(n,'SHLAB H level4','SHLAB H Apocalypse','SHLAB H Distant Stars','SHLAB H 1 host','SHLAB H 2 host');
 check(n,'SHLIVE '+n+' player_out ai_in specials_out end');
}
assert(!read('H10').includes('SHLAB'));
check('H10','[2201.3.6]','SHLIVE H10 level4','SHLIVE H10 home','SHLIVE H10 hold');
for(const n of ['J1','J2','J3','J4','J5']){
 const engine=read(n,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(n!=='J5'));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905');
 if(n!=='J5')check(n,'SHLAB J DLC Nemesis','SHLAB J difficulty 4');
 check(n,'SHLIVE '+n+' player_out ai_in specials_out end');
}
assert(!read('J5').includes('SHLAB'));
check('J5',...['home','hold','player_out ai_in specials_out end','level4'].map(s=>'[2201.3.6] Log effect, file:  line: 1. SHLIVE J5 '+s));
for(const n of ['K1','K2','K3','K4','K5','K6','K7']){
 const engine=read(n,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(n!=='K6'));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905');
 if(n!=='K6')check(n,'SHLAB K DLC Nemesis','SHLAB K difficulty 4');
 check(n,'SHLIVE '+n+' player_out ai_in specials_out end');
}
assert(!read('K6').includes('SHLAB'));
assert.equal((read('K6').match(/SHLIVE K6 /g)||[]).length,7);
for(const v of ['home','hold','player_out ai_in specials_out end','level4','clans present','khan absent','tempest absent'])
 assert(read('K6').includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE K6 '+v));
require('./funding-evidence.cjs').compare();
require('./passage-evidence.cjs').compare();
for(const msg of ['player_out ai_in specials_out end','level4','home','hold','clans present no special proposal']){
 assert(read('L8').includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE L8 '+msg));
}
for(const n of ['L1','L2','L3','L4','L5','L6','L7','L8','L9']){
 const engine=read(n,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(n!=='L8'));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(engine.includes('Other nonempty lines = 0'));
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905');
 if(n!=='L8')check(n,'SHLAB L DLC Nemesis','SHLAB L difficulty 4');
 else assert(!read(n).includes('SHLAB'));
 check(n,'SHLIVE '+n+' player_out ai_in specials_out end');
}
require('./assignment-evidence.cjs').compare();
require('./orbit-evidence.cjs')();
for(const msg of ['level4','home','hold','player_out ai_in specials_out end','clans present no special proposal']){
 assert(read('M10').includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE M10 '+msg));
}
require('./reach-evidence.cjs').compare();
for(let i=1;i<=13;i++){
 const n='M'+i,engine=read(n,'engine.txt');
 assert(engine.includes('sihaiwater')&&engine.includes('shlab')===(i!==10));
 assert(engine.includes('Workshop missing-file messages (IDs omitted) = 26'));
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905');
 if(i!==10)check(n,'SHLAB L DLC Nemesis','SHLAB L difficulty 4');
 else assert(!read(n).includes('SHLAB'));
}
for(const n of runsR){
 const entry=read(n,'entry.txt'),err=read(n,'engine.txt'),day=n==='R10'?'2201.3.6':/^R[6-9]$/.test(n)?'2200.12.16':'2201.10.26';
 assert(entry.includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 assert(err.includes("sihaiwater")&&err.includes("shlab")===(n!=='R10'));
 assert.equal(read(n).includes('SHLAB'),n!=='R10');
 check(n,'random=1212325994','Specified Seed: 1411448905','['+day+'] Log effect, file:  line: 1. SHLIVE '+n+' finished');
 if(n==='R10')for(const msg of ['player_out ai_in specials_out end','level4','home','hold','neutral clan excluded','quiet']){
   assert(read(n).includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE R10 '+msg));
 }
}
const siege=require('./siege-evidence.cjs').verify();
for(const n of runsQ){
 const entry=read(n,'entry.txt'),err=read(n,'engine.txt'),day=n==='Q12'?'2201.3.6':n==='Q11'?'2200.7.21':['Q1','Q2','Q3','Q10'].includes(n)?'2200.10.16':'2201.7.21';
 assert(entry.includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 assert(err.includes("sihaiwater")&&err.includes("shlab")===(n!=='Q12'));
 assert.equal(read(n).includes('SHLAB'),n!=='Q12');
 check(n,'random=1212325994','Specified Seed: 1411448905','['+day+'] Log effect, file:  line: 1. SHLIVE '+n+' finished');
 if(n==='Q6')assert(err.includes('events/assign.txt line: 441')&&err.includes('events/assign.txt line: 442')&&!err.includes('events/sihai_'));
 if(n==='Q12')for(const msg of ['player_out ai_in specials_out end','level4','home','hold','neutral clan excluded','quiet']){
   assert(read(n).includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE Q12 '+msg));
 }
}
require('./ledger-evidence.cjs').paired();
for(const n of runsP){
 const receipt=read(n,'entry.txt'),engine=read(n,'engine.txt');
 assert(receipt.includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905', (n==='P14'?'[2201.3.6]':n==='P12'?'[2200.5.26]':'[2200.7.21]')+' Log effect, file:  line: 1. SHLIVE '+n+' finished');
 assert(engine.includes('sihaiwater')); assert.equal(engine.includes("shlab"),n!=='P14');assert.equal(read(n).includes('SHLAB'),n!=='P14');
 if(n==='P12'){assert(engine.includes('marauder.501'));assert(!engine.includes('randomize ethics'))}
 if(n==='P13'){assert(engine.includes('councilor_trait_not_allowed'));assert(!engine.includes('marauder.501'))}
 if(n==='P11'){
    assert.equal((engine.match(/Failed to randomize ethics/g)||[]).length,24);
    assert(engine.includes('Failed to find ethics/government configuration'));
 }
 if(n==='P5'||n==='P6')assert(engine.includes('Missing modifier localization: qa_pressure'));
 if(n==='P14')for(const msg of ['player_out ai_in specials_out end','level4','cleared','home','hold','neutral clan excluded']){
  assert(read(n).includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE '+n+' '+msg),msg);
 }
}
require('./port-evidence.cjs').current();
for(const n of runsN){
 assert(read(n,'entry.txt').includes('verified=arm64-six-distance6-hooks57-clean-exit'));
 check(n,'random=1212325994','Specified Seed: 1411448905',n==='N6'?'[2200.8.4]':'SHLIVE '+n+' finished');
 if(n==='N6')assert(read(n).trim().endsWith('SHLAB N 3 end')&&!read(n).includes('SHLIVE'));
 assert(read(n,'engine.txt').includes('sihaiwater'));
 assert.equal(read(n).includes('SHLAB'),n!=='N9');assert.equal(read(n,'engine.txt').includes("shlab"),n!=='N9');
 if(n==='N9')for(const msg of ['finished','player_out ai_in specials_out end','level4','home','hold','clans no special review']){
  assert(read(n).includes('[2201.3.6] Log effect, file:  line: 1. SHLIVE '+n+' '+msg),msg);
 }
}
require('./incident-evidence.cjs')();
const l=t=>time('L','SIHAI '+t);
assert.equal(l('ASK')-l('LOSS'),1);
assert.equal(l('SPARE')-l('ASK'),30);
assert.equal(l('FOLLOW UP')-l('SPARE'),65);
assert.equal(l('UNRESOLVED')-l('SPARE'),90);
assert.equal(time('I','SIHAI FOLLOW UP')-time('I','A scheduled duplicate'),65);
assert.equal(time('I','SIHAI NO UPDATE')-time('I','C suppress update'),90);
console.log(JSON.stringify({mode:'receipt assertions, not a new live run',results},null,2));
