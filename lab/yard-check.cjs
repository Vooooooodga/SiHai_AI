'use strict';
// Exercise the shipped predicates against synthetic, scoped game objects.
const a=require('node:assert/strict'),{parse,get}=require('./syntax.cjs');
const g=parse('common/scripted_triggers/sihai_yard.txt'), ev=parse('events/sihai_yard.txt'), cb=parse('common/on_actions/sihai.txt');
const flat=xs=>xs.flatMap(x=>[x,...(Array.isArray(x[2])?flat(x[2]):[])]);
const collect=(xs,n)=>flat(xs).filter(x=>x[0]===n).map(x=>x[2]);
const evt=(xs,id)=>xs.find(([,,v])=>Array.isArray(v)&&get(v,'id')==='sihaiwater.'+id)[2];
for(const [name,id] of [['on_ship_built',111],['on_ship_destroyed_victim',112]])a(get(get(cb,name),'events').some(x=>x[0]==='sihaiwater.'+id));
const relief=parse('events/sihai_relief.txt'),late=evt(ev,113),gate=evt(relief,110);
a.deepEqual(collect(gate,'sh_yard_alternative'),['no']);
a.deepEqual(collect(gate,'sh_relief_need'),['yes']);
a.deepEqual(collect(late,'sh_yard_alternative'),['yes']);
a.deepEqual(collect(late,'sh_relief_need'),['yes']);
a.deepEqual(collect(late,'remove_country_flag'),['sh_yard_wait']);
a.deepEqual(collect(late,'country_event'),[]);
const remote=collect(gate,'country_event');a.equal(remote.length,1);
a.equal(get(remote[0],'days'),'20');a.equal(get(remote[0],'id'),'sihaiwater.113');a.equal(get(get(remote[0],'scopes'),'from'),'from');
const timers=Object.fromEntries(['set_timed_country_flag','set_timed_ship_flag'].flatMap(k=>collect([...ev,...gate],k)).map(v=>[get(v,'flag'),+get(v,'days')]));
a.deepEqual(timers,{'sh_yard_new@root.owner':12,sh_yard_loss:110,sh_yard_wait:26});
const reopen=get(parse('common/scripted_effects/sihai.txt'),'sh_reopen');
for(const k of ['sh_yard_loss','sh_yard_wait'])a(collect(reopen,'remove_country_flag').includes(k));
const yesno=(x,y)=>{a(['yes','no'].includes(y));return x===(y==='yes')};
function fixture(c={}){
 const flags=['sh_relief_lock','sh_relief_actor@raid',c.first?'sh_relief_first':'sh_relief_second'];
 const own={name:'own',flags:new Set(flags),sh_relief_owner:true,is_gestalt:false,country_uses_bio_ships:false},foe={name:'raid',sh_line_enemy:true,is_hostile:own},friend={name:'ally',has_communications:own,is_hostile:null};
 own.has_communications=foe;
 const base=()=>({owner:own,controller:own,has_starbase_module:'shipyard',has_starbase_size:2,fleet:{flags:new Set(),is_disabled:false,is_in_combat:false}});
 const home=base(),backup=base();
 home.fleet.flags.add('sh_relief_site@own');home.fleet.is_disabled=true;
 const local={starbase:home,is_in_sensor_range_of_country:own,any_fleet_in_system:[]},far={starbase:backup,is_in_sensor_range_of_country:own,any_fleet_in_system:[]};
 home.solar_system=local;backup.solar_system=far;own.any_owned_starbase=[home,backup];
 const craft={flags:new Set(['sh_yard_new@own']),owner:own,is_ship_class:'shipclass_military',solar_system:local};
 const killer={owner:foe,is_ship_class:'shipclass_military',solar_system:local,is_in_sensor_range_of_country:own,is_cloaked:false};
 const env={root:c.ship?craft:own,from:foe,fromfrom:craft,fromfromfrom:killer};
 function check(o,[k,op,v]){
  const path=s=>{const [name,...tail]=s.split('.');return tail.reduce((u,j)=>u?.[j],name in env?env[name]:o[name])};
  const every=(x,arr)=>arr.every(row=>check(x,row));
  if(k==='OR')return v.some(row=>check(o,row));
  if(k==='AND')return every(o,v);
  if(k==='NOT')return !every(o,v);
  if(k==='exists')return !!path(v);
  if(k==='sh_yard_watch')return yesno(every(o,get(g,k)),v);
  if(['has_country_flag','has_ship_flag','has_fleet_flag'].includes(k))return o.flags.has(v.replace(/@(.+)$/,(_,s)=>'@'+path(s).name));
  if(k==='has_starbase_size'){a.equal(op,'>=');a.equal(v,'starbase_starport');return o[k]>=2}
  if(k==='is_owned_by'||k==='is_controlled_by')return o[k==='is_owned_by'?'owner':'controller']===path(v);
  if(k==='is_same_value')return o===path(v);
  if(['has_communications','is_hostile','is_in_sensor_range_of_country'].includes(k))return o[k]===path(v);
  if(k==='has_starbase_module'||k==='is_ship_class')return o[k]===v;
  if(k==='any_owned_starbase'||k==='any_fleet_in_system')return o[k].some(x=>every(x,v));
  if(Array.isArray(v))return !!path(k)&&every(path(k),v);
  a(Object.hasOwn(o,k),k);return yesno(o[k],v);
 }
 const run=k=>get(g,'sh_yard_'+k).every(row=>check(env.root,row));
 return {own,foe,friend,craft,killer,home,backup,local,far,env,run};
}
let rejected=0;
for(const first of [true,false])for(const ship of [true,false]){
 const kind=ship?'launch':'destroyed';
 a(fixture({ship,first}).run(kind));
 const edits=[x=>x.own.flags.add('sh_yard_loss'),x=>x.own.flags.delete('sh_relief_lock'),x=>x.own.sh_relief_owner=false,x=>x.own.is_gestalt=true,x=>x.own.country_uses_bio_ships=true,x=>x.craft.is_ship_class='shipclass_constructor',x=>x.home.controller=x.foe,x=>x.home.owner=x.foe,x=>x.home.has_starbase_module='anchorage',x=>x.home.fleet.is_disabled=false,x=>x.home.fleet.flags.clear()];
 if(!ship)edits.push(x=>x.craft.flags.clear(),x=>x.env.fromfromfrom=null,x=>x.killer.is_cloaked=true,x=>x.killer.is_in_sensor_range_of_country=null,x=>x.killer.owner=x.friend,x=>x.killer.solar_system=x.far,x=>x.foe.is_hostile=null,x=>x.own.has_communications=null,x=>x.own.flags.delete('sh_relief_actor@raid'));
 for(const edit of edits){const x=fixture({first,ship});edit(x);a(!x.run(kind),String(edit));rejected++}
}
let pairs=0;
for(const visitor of ['own','friend','foe','unknown','unowned'])for(let m=0;m<512;m++){
 const x=fixture(),b=x.backup,f=x.far;
 if(m&1)b.controller=x.foe;
 if(m&2)b.has_starbase_module='anchorage';
 if(m&4)b.has_starbase_size=1;
 if(m&8)b.fleet.is_disabled=true;
 if(m&16)b.fleet.is_in_combat=true;
 if(m&32)f.is_in_sensor_range_of_country=null;
 const visitorOwner=({own:x.own,friend:x.friend,foe:x.foe,unknown:{}})[visitor];
 f.any_fleet_in_system.push({...x.killer,owner:visitorOwner,solar_system:f,is_cloaked:!!(m&64),is_in_sensor_range_of_country:(m&128)?null:x.own,is_ship_class:(m&256)?'shipclass_constructor':'shipclass_military'});
 a.equal(x.run('alternative'),!(m&63)&&(!!(m&448)||visitor==='own'||visitor==='friend'),visitor+' '+m);pairs++;
}
console.log(JSON.stringify({mode:'Offline parsed predicate fixtures only',timers,rejected,pairs},null,2));
