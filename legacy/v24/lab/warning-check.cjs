'use strict';
// Boolean conditions for sh_warnable, on parsed release data. Geography and the
// speaker filter are inputs. Does not assert that an in-game link really exists.
const {parse,get}=require('./syntax.cjs'), assert=require('node:assert/strict');
const src=parse('common/scripted_triggers/sihai_warning.txt');
const gate=get(src,'sh_warnable');
let checks=0,admitted=0;
const bit=(n,i)=>!!(n&(1<<i));
for(let level=0;level<=6;level++)for(let mask=0;mask<16384;mask++){
 const [actor,war,danger,link,firsthand,sent,reset,inbox,same,extra,lock,window,notice,stillValid]=Array.from({length:14},(_,i)=>bit(mask,i));
 const flags={sh_hit_crisis:firsthand,'sh_sent@root':sent,sh_reset:reset,sh_inbox:inbox,'sh_first@from':same,sh_extra:extra,sh_second_lock:lock,sh_window:window,sh_notice:notice};
 function test([key,op,v]){
   switch(key){
     case 'sh_speaker':assert.equal(v,'yes');return actor;
     case 'sh_special_danger':assert.equal(v,'no');return !danger;
     case 'is_at_war':assert.equal(v,'no');return !war;
     case 'is_difficulty':assert.equal(op,'>');return level>+v;
     case 'exists':assert.equal(v,'from');return true;
     case 'from':case 'AND':return v.every(test);
     case 'OR':return v.some(test);
     case 'NOR':return !v.some(test);
     case 'NOT':return !v.every(test);
     case 'sh_warning_link':assert.equal(v,'yes');return link;
     case 'any_relation':assert.equal(get(get(v,'root'),'has_country_flag'),'sh_first@prev');return stillValid;
     case 'has_country_flag':assert(Object.hasOwn(flags,v));return flags[v];
     default:throw Error('unknown gate condition '+key);
   }
 }
 const result=gate.every(test);
 const want=level>=2&&actor&&!war&&!danger&&link&&firsthand&&sent&&!reset&&!inbox&&!same&&!extra&&!lock&&(!window||level>=4&&notice&&stillValid);
 assert.equal(result,want);
 checks++;admitted+=Number(result);
}
const body=get(parse('events/sihai_warning.txt'),'country_event');
const side=get(parse('common/scripted_effects/sihai_warning.txt'),'sh_offer_warning');
const all=(t,k)=>t.flatMap(([i,,v])=>[...(i===k?[v]:[]),...(Array.isArray(v)?all(v,k):[])]);
const time=Object.fromEntries(all(body,'set_timed_country_flag').map(i=>[get(i,'flag'),+get(i,'days')]));
assert.equal(time.sh_notice,time['sh_first@from']);
assert.equal(time.sh_extra,time['sh_second@from']);
assert(time.sh_window>time.sh_notice+time.sh_second_lock);
assert.equal(time.sh_inbox,30);
assert.equal(time.sh_notice,150);
assert.equal(all(body,'sh_offer_warning').length,0);
assert.equal(all(body,'country_event').length,0);
assert.equal(all(side,'country_event').length,1);
assert.equal(+get(all(side,'country_event')[0],'days'),12);
assert.equal(all(side,'random_relation').length,1);
assert.equal(all(get(get(side,'if'),'random_relation'),'is_crisis_faction').length,0);
const weights=get(get(get(side,'if'),'random_relation'),'random_list');
assert.equal(all(get(weights,'60'),'has_country_flag').includes('sh_warned@prev'),true);
assert.equal(get(get(weights,'40'),'log'),'"SIHAI WARNING HELD"');
console.log(JSON.stringify({checks,admitted,time,scope:'offline guard truth table incl. impossible and adversarial inputs, peer legal link abstracted'},null,2));
