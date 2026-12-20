"use strict";
// Restricted text parser for the EXACT declarative subset in this package.
// It rejects unhandled conditions. This is not the Stellaris game engine.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const base=path.resolve(__dirname,"..","mod","sihai_l3");
const read=file=>fs.readFileSync(path.join(base,file),"utf8");
const get=(a,k)=>{const r=a.filter(t=>t[0]===k);assert.equal(r.length,1,k);return r[0][2]};
function parse(file){
 const ts=read(file).replace(/#.*/g,"").match(/"[^"]*"|[{}=<>]|[^\s{}=<>]+/g);
 let n=0;
 function group(isBlock){
  const out=[];
  while(n<ts.length&&ts[n]!=="}"){
    const k=ts[n++];
    if(!["=","<",">"].includes(ts[n])){out.push([k,"literal",k]);continue}
    const op=ts[n++],v=ts[n++];
    assert.ok(v&&v!=="}");
    out.push([k,op,v==="{"?group(true):v]);
  }
  if(isBlock)assert.equal(ts[n++],"}");
  return out;
 }
 const tree=group(false);assert.equal(n,ts.length);return tree;
}
const descriptor=parse("descriptor.mod"),outer=parse("../sihai_l3.mod");
assert.deepEqual(outer.slice(0,-1),descriptor);
assert.equal(get(outer,"path"),'"mod/sihai_l3"');
const hooks=parse("common/on_actions/sihai_l3_actions.txt");
const triggers=parse("common/scripted_triggers/sihai_l3_checks.txt");
const events=parse("events/sihai_l3_events.txt");
const budget=get(parse("common/ai_budget/sihai_l3_trade.txt"),"sihai_l3_trade_contingency");
assert.equal(get(budget,"category"),"trade");assert.equal(get(budget,"resource"),"trade");assert.equal(get(budget,"type"),"expenditure");
const ns=get(events,"namespace");
const scripts=new Map();
for(const [k,,e] of events)if(k==="country_event"){
 const id=get(e,"id");
 assert.ok(id.startsWith(ns+"."));assert.ok(!scripts.has(id));
 assert.equal(get(e,"hide_window"),"yes");assert.equal(get(e,"is_triggered_only"),"yes");scripts.set(id,e)
}
for(const [,op,h] of hooks){
 assert.equal(op,"=");for(const [id]of get(h,"events"))assert.ok(scripts.has(id));
}
const world=(edit={})=>({day:0,flags:new Map(),is_ai:"yes",is_multiplayer:"no",is_country_type:"default",is_xenophile:"no",is_xenophobe:"no",trade:300,minerals:400,income:-14,logs:0,...edit});
const expand=(name,w)=>name.replace("@from","@"+w.from);
function test(w,[k,op,v]){
 assert.equal(op,"=");
 if(k==="NOT")return !condition(w,v);
 if(k==="exists"){assert.equal(v,"from");return !!w.from}
 if(k==="has_country_flag")return w.flags.get(expand(v,w))>w.day;
 if(k==="has_resource"||k==="has_monthly_income"){
  const resource=get(v,k==="has_resource"?"type":"resource");
  const [prop,sign,num]=v[1];assert.equal(prop,k==="has_resource"?"amount":"value");
  if(k==="has_monthly_income")assert.equal(resource,"minerals");
  const actual=k==="has_resource"?w[resource]:w.income;
  assert.ok(["<",">"].includes(sign)&&Number.isFinite(actual));
  return sign===">"?actual>Number(num):actual<Number(num);
 }
 if(k.startsWith("sihai_l3_")){assert.equal(v,"yes");return condition(w,get(triggers,k))}
 assert.ok(["is_ai","is_multiplayer","is_country_type","is_xenophile","is_xenophobe"].includes(k),k);
 return w[k]===v
}
function condition(w,list){return list.every(t=>test(w,t))}
function apply(w,list){
 for(const [k,op,v]of list){
  assert.equal(op,"=");
  if(k==="set_country_flag")w.flags.set(expand(v,w),Infinity);
  else if(k==="remove_country_flag")w.flags.delete(expand(v,w));
  else if(k==="set_timed_country_flag")w.flags.set(expand(get(v,"flag"),w),w.day+Number(get(v,"days")));
  else if(k==="if"){if(condition(w,get(v,"limit")))apply(w,v.filter(t=>t[0]!=="limit"))}
  else if(k==="log")w.logs++;
  else throw Error("unsupported effect "+k)
 }
}
function fire(w,hook,from=null){
 w.from=from;
 for(const [id] of get(get(hooks,hook),"events")){
  const e=scripts.get(id);if(condition(w,get(e,"trigger")))apply(w,get(e,"immediate"))
 }
 w.from=null;
}
const open=w=>fire(w,"on_game_start_country"),lost=(w,b)=>fire(w,"on_commercial_pact_broken",b);
function weight(w){
 if(!condition(w,get(budget,"potential")))return 0;
 const g=get(budget,"weight");let value=+get(g,"weight");
 for(const [k,,v]of g)if(k==="modifier"&&condition(w,v.filter(t=>t[0]!=="factor")))value*=Number(get(v,"factor"));
 return value;
}
const close=(x,y)=>assert.ok(Math.abs(x-y)<1e-8, x+" vs "+y);
let count=0;
for(const ai of ["yes","no"])for(const mp of ["yes","no"])for(const type of ["default","fallen_empire"])
for(const trade of [100,101])for(const minerals of [999,1000])for(const income of [-2,-1])
for(const culture of ["neutral","is_xenophile","is_xenophobe"])for(const day of [0,359,360,719,720,999]){
 const w=world({is_ai:ai,is_multiplayer:mp,is_country_type:type,trade,minerals,income,[culture]:"yes"});
 open(w);close(weight(w),0);lost(w,"B");w.day=day;
 const included=ai==="yes"&&mp==="no"&&type==="default";
 const enough=trade>100&&minerals<1000&&income< -1;
 const adjust=culture==="neutral"?1:culture==="is_xenophile"?1.15:.85;
 close(weight(w),included&&enough?(day<360 ? .08 : day<720 ? .04 : 0)*adjust:0);
 assert.equal(w.logs,Number(included));count++;
}
const one=world();lost(one,"B");close(weight(one),0);open(one);lost(one,null);close(weight(one),0);
lost(one,"B");one.day=89;lost(one,"B");assert.equal(one.logs,1);
one.day=360;close(weight(one),.04);one.day=720;close(weight(one),0);
const two=world();open(two);lost(two,"B");two.day=40;lost(two,"C");assert.equal(two.logs,2);close(weight(two),.08);
two.day=370;close(weight(two),.08);two.day=401;close(weight(two),.04);
two.is_ai="no";close(weight(two),0);lost(two,"D");assert.equal(two.logs,2);
two.is_ai="yes";two.is_multiplayer="yes";close(weight(two),0);
console.log(JSON.stringify({mode:"subset parser + independent flag-clock simulation, no engine",events:[...scripts.keys()],cases:count,checks:["descriptor pair","hook references","trigger order","thresholds","expiry","dedupe","non-stacking refresh","non-AI handover","no enrolment","missing other party"]},null,2));
