'use strict';
// Packaging audit. This does not emulate NTFS, a launcher, Steam or another CPU.
const fs=require('node:fs'),p=require('node:path'),a=require('node:assert/strict');
const root=p.resolve(process.argv[2]||p.join(__dirname,'../mod'));
const top=fs.readdirSync(root).sort();
a.deepEqual(top,['sihai','sihai.mod']);
const seen=new Set(),rows=[];
function walk(dir,key=''){
 for(const name of fs.readdirSync(dir).sort()){
  const rel=key+name,abs=p.join(dir,name),st=fs.lstatSync(abs);
  a(!st.isSymbolicLink()&&(st.isDirectory()||st.isFile()),rel);
  a(/^[a-z0-9_]+(\.[a-z]+)?$/.test(name),rel);
  a(!/^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?$/i.test(name),rel);
  const normalized=rel.normalize('NFC').toLowerCase();
  a(!seen.has(normalized));seen.add(normalized);
  if(st.isDirectory()){walk(abs,rel+'/');continue}
  a(/^(sihai\.mod|sihai\/descriptor\.mod|sihai\/(?:common\/[a-z_]+\/(?:[a-z_]+\/)?|events\/)sihai[a-z_]*\.txt)$/.test(rel),rel);
  const b=fs.readFileSync(abs),s=new TextDecoder('utf-8',{fatal:true}).decode(b);
  a(b.equals(Buffer.from(s))&&!s.includes('\0')&&!s.includes('\r'),rel);
  a(!/([A-Za-z]:\\|\/Users\/|\/home\/|\/Volumes\/|\.exe\b|\.dll\b|\.dylib\b|remote_file_id|replace_path|\bshlab\b|qa_|sihai_qa|MTS_OPT_|https?:\/\/)/i.test(s),rel);
  rows.push([rel,st.size]);
 }
}
walk(root);
const inner=fs.readFileSync(p.join(root,'sihai/descriptor.mod'),'utf8');
a(!/^\s*path\s*=/m.test(inner));
a(inner.includes('version="0.25.0"')&&inner.includes('supported_version="v4.6.*"'));
a.equal(inner.trim()+'\npath="mod/sihai"',fs.readFileSync(p.join(root,'sihai.mod'),'utf8').trim());
console.log(JSON.stringify({scope:'Static only. Desktop OS and CPU support not certified.',count:rows.length,bytes:rows.reduce((x,[,n])=>x+n,0),longest:Math.max(...rows.map(([f])=>f.length)),files:rows},null,2));
