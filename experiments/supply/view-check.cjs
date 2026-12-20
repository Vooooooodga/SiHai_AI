'use strict';
// Verify data binding in a minimal DOM. This does not test browser layout.
const a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'preview.html'),'utf8');
const tags=new Map();
function make(){
 return {children:[],setAttribute(k,v){this[k]=v},appendChild(el){this.children.push(el)},
 querySelectorAll(k){a.equal(k,'button');return this.children}}
}
for(const [,id] of html.matchAll(/ id="([^"]+)"/g)){a(!tags.has(id));tags.set(id,make())}
const get=k=>{a(tags.has(k));return tags.get(k)};
get('rise').value=10;get('drain').value=0;
a(!/<script[^>]+src=|\bfetch\(|\bXMLHttpRequest\b|https?:\/\/(?!github\.com)/.test(html));
const src=html.match(/<script>([\s\S]+)<\/script>/)[1];
vm.runInNewContext(src,{document:{getElementById:get,createElement:make}},{timeout:3000});
a.equal(get('dates').children.length,6);
a.match(get('outcome').textContent,/100\.38/);
a.match(get('decision').textContent,/考虑转向/);
a.match(get('numbers').textContent,/33\.36/);
const outcome=get('outcome').textContent;
get('low').onclick();a.match(get('decision').textContent,/能源余量不足/);
a.match(get('numbers').textContent,/15\.36/);
get('none').onclick();a.match(get('decision').textContent,/可承受/);
get('base').onclick();a.equal(get('outcome').textContent,outcome);
get('rise').value=75;get('rise').oninput();a.match(get('decision').textContent,/补齐/);
for(let i=0;i<6;i++){
 get('dates').children[i].onclick();
 a.equal(get('dates').children.filter(t=>t['aria-pressed']==='true').length,1);
 a(!/undefined|NaN|Infinity/.test(get('rows').innerHTML+get('plot').innerHTML));
 a.equal(get('plot').innerHTML.match(/<polyline/g).length,2);
 a.equal(get('rows').innerHTML.match(/<tr>/g).length,6)
}
get('dates').children[1].onclick();
a.match(get('outcome').textContent,/20\.03.*10\.01/);
console.log('6 dates, 4 stress scenarios and 2 plotted series passed (synthetic DOM)');
