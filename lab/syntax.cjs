"use strict";
// Restricted text parser for the EXACT declarative subset in this package.
// It rejects unhandled conditions. This is not the Stellaris game engine.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const base=path.resolve(__dirname,"..","mod","sihai");
const read=file=>fs.readFileSync(path.join(base,file),"utf8");
const get=(a,k)=>{const r=a.filter(t=>t[0]===k);assert.equal(r.length,1,k);return r[0][2]};
function parse(file){return parseText(read(file))}
function parseText(source){
 const ts=source.replace(/#.*/g,"").match(/"[^"]*"|>=|<=|[{}=<>]|[^\s{}=<>]+/g);
 let n=0;
 function group(isBlock){
  const out=[];
  while(n<ts.length&&ts[n]!=="}"){
    const k=ts[n++];
    if(!["=","<",">","<=",">="].includes(ts[n])){out.push([k,"literal",k]);continue}
    const op=ts[n++],v=ts[n++];
    assert.ok(v&&v!=="}");
    out.push([k,op,v==="{"?group(true):v]);
  }
  if(isBlock)assert.equal(ts[n++],"}");
  return out;
 }
 const tree=group(false);assert.equal(n,ts.length);return tree;
}

module.exports={parse, parseText, base, get, read};
