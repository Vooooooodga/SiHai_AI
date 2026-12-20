'use strict';
// Minimal DOM for the offline atlas. Checks logic, not a browser rendering.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const s=fs.readFileSync(process.argv[2],'utf8')
class Element{
  constructor(){this.children=[];this.dataset={};this.value='';this.textContent=''}
  append(...items){this.children.push(...items)}
  add(x){this.append(x)}
  replaceChildren(...items){this.children=items;this.value=''}
  setAttribute(k,v){this[k]=v}
}
const nodes=Object.fromEntries([...s.matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],new Element()]))
nodes.data.textContent=s.split('<script id="data" type="application/json">')[1].split('</script>')[0]
const c=vm.createContext({document:{getElementById:k=>nodes[k],createElement:()=>new Element()},Option:class extends Element{constructor(l,v){super();this.value=v;this.textContent=l}}})
vm.runInContext(s.split('<script>')[1].split('</script>')[0],c)
const run=x=>vm.runInContext(x,c)
assert.equal(run('list.length'),59)
nodes.next.onclick();assert.equal(nodes.body.children.length,19)
nodes.prev.onclick()
nodes.body.children[0].children[5].children[0].onclick()
assert.equal(nodes.b.value,'personalities');assert.equal(run("list.length"),52)
nodes.back.onclick();assert.equal(run('view'),0)
nodes.nav.children[1].onclick();assert.equal(run('list.length'),103)
nodes.a.value='外交';nodes.a.oninput();assert.equal(run('list.length'),72)
nodes.has.value='yes';nodes.has.oninput();assert.equal(run('list.length'),21)
nodes.nav.children[2].onclick();assert.equal(run('list.length'),40119)
nodes.a.value='事件选项';nodes.has.value='yes';nodes.has.oninput();assert.equal(run('list.length'),1132)
nodes.clear.onclick();nodes.b.value='policies';nodes.search.value='economic_policy_military';nodes.search.oninput()
assert.equal(run('list.length'),1)
nodes.head.children[0].children[4].children[0].onclick()
assert.equal(run('sort'),4)
nodes.search.value='never_sihai_found';nodes.search.oninput()
assert.equal(run('list.length'),0); assert(nodes.next.disabled&&nodes.prev.disabled)
console.log('atlas checks passed')
