'use strict';
// Pure offline reference for comparisons. No variant or installation is written.
const {parseText}=require('./syntax.cjs');
const fs=require('node:fs'),p=require('node:path'),a=require('node:assert/strict');
const source=p.resolve(__dirname,'../mod');
function checkDepth(level){
 a(Number.isInteger(level)&&level>=0&&level<=6,'Expected a decision depth from 0 through 6');
}
function specialize(text,level){
 checkDepth(level);
 // Keep comments, log messages, native scopes and all non-level tests verbatim.
 // Fail closed on new comparisons and preprocessor forms until reviewed.
 let edits=0;
 const rendered=text.replace(/"[^"\n]*"|#[^\n]*|\bis_difficulty\b(?:[ \t]*([<>])[ \t]*([0-6])(?=\s|#|}|$))?/g,(token,op,n)=>{
   if(!token.startsWith('is_difficulty'))return token;
   a(op&&n,'Unsupported difficulty condition');
   edits++;
   return 'always = '+((op==='>'?level>+n:level<+n)?'yes':'no');
 });
 // Verify by walking the parsed original in a different way. All other tokens,
 // nesting, repeated keys, values and ordering must survive exactly.
 let predicates=0;
 function expected(tree){
   return tree.map(([key,op,v])=>{
     if(key==='is_difficulty'){
       a(['<','>'].includes(op)&&/^[0-6]$/.test(v));
       predicates++;
       const pass=op==='>'?level>=Number(v)+1:level<=Number(v)-1;
       return ['always','=',pass?'yes':'no'];
     }
     return [key,op,Array.isArray(v)?expected(v):v];
   });
 }
 a.deepEqual(parseText(rendered),expected(parseText(text)));
 a.equal(edits,predicates);
 return {rendered,edits};
}
function profile(level){
 checkDepth(level);
 const files=new Map(),counts={};
 for(const file of fs.readdirSync(source,{recursive:true}).sort()){
   const abs=p.join(source,file),st=fs.lstatSync(abs),key=file.split(p.sep).join('/');
   a(!st.isSymbolicLink());
   if(st.isDirectory())continue;
   a(st.isFile());
   const raw=fs.readFileSync(abs,'utf8');
   if(key==='sihai.mod'||key==='sihai/descriptor.mod'){
     files.set(key,raw);
   }else{
     a(/^sihai\/(?:common\/[a-z_]+(?:\/[a-z_]+)?|events)\/sihai[a-z_]*\.txt$/.test(key),key);
     const {rendered,edits}=specialize(raw,level);
     if(edits)counts[key]=edits;
     files.set(key,rendered);
   }
 }
 a.equal(files.get('sihai/descriptor.mod').trim()+'\npath="mod/sihai"',files.get('sihai.mod').trim());
 a(Object.keys(counts).length>0);
 return {files,counts};
}
module.exports={specialize,profile};
