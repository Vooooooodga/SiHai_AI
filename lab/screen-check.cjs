'use strict';
// Restricted interpreter of the shipped alert gates. Never loads the game.
const {parse,get}=require('./syntax.cjs'),a=require('node:assert/strict');
const t=parse('common/scripted_triggers/sihai_screen.txt');
const e=parse('events/sihai_screen.txt').filter(([k])=>k==='country_event').map(r=>r[2]);
const f=get(parse('common/scripted_effects/sihai_screen.txt'),'sh_screen_learn');
const hooks=get(get(parse('common/on_actions/sihai.txt'),'on_ship_destroyed_victim'),'events');
a.deepEqual(hooks.map(r=>r[0]),['sihaiwater.112','sihaiwater.114']);
a.equal(get(e[0],'id'),'sihaiwater.114');
a.deepEqual(get(e[0],'trigger'),[['sh_screen_witness','=','yes']]);
const observed=get(get(e[0],'immediate'),'if');
a.equal(get(get(get(observed,'limit'),'fromfromfrom'),'sh_screen_payload'),'yes');
a.equal(get(observed,'sh_screen_learn'),'yes');
a.equal(get(e[1],'id'),'sihaiwater.115');
const decide=get(get(e[1],'immediate'),'if');
a.deepEqual(get(decide,'limit').map(x=>x[0]),['sh_screen_owner','sh_screen_war','sh_screen_gap','sh_screen_means']);
a.equal(get(get(decide,'set_policy'),'option'),'strike_wing_fleet_doctrine');
a.equal(get(get(decide,'set_policy'),'cooldown'),'yes');
const branch=get(get(f,'if'),'if');
a.equal(get(get(branch,'limit'),'has_country_flag'),'sh_screen_seen@from');
const later=get(branch,'country_event');
a.equal(get(later,'days'),'24');
a.equal(get(later,'id'),'sihaiwater.115');
a.equal(get(get(later,'scopes'),'from'),'from');
function flags(b) {return b.filter(r=>r[0]==='set_timed_country_flag').map(r=>[get(r[2],'flag'),+get(r[2],'days')]);}
a.deepEqual(flags(branch),[['sh_screen_quiet',180],['sh_screen_decide@from',35]]);
a.deepEqual(flags(get(get(f,'if'),'else')),[['sh_screen_seen@from',150],['sh_screen_quiet',15]]);
const military='shipclass_military';
function test(c={}){
 const root={sh_active:true,is_difficulty:4,sh_early:true,is_nomadic:false,is_gestalt:false,is_subject:false,country_uses_bio_ships:false,has_policy_flag:'fleet_doctrine_battleline',tech:['tech_pd_tracking_1'],flags:[],has_ai_personality_behaviour:null,has_communications:'from',is_at_war_with:'from',intel:true,can_change_policy:'fleet_doctrine',role:true,any_owned_design:[{is_ship_size:'corvette',has_role:'gunship'}],any_owned_fleet:[],energy:10,alloys:9,stock:200,used_naval_capacity_percent:.45,sh_yard_alternative:true,...c.root};
 const from=c.noFoe?null:{sh_active:true,...c.foe};
 const fromfrom={is_ship_size:'corvette',is_ship_class:military,solar_system:'home',...c.victim};
 const fromfromfrom=c.noKiller?null:{is_owned_by:'from',is_ship_class:military,is_in_sensor_range_of_country:'root',is_cloaked:false,solar_system:'home',payload:'MISSILE_1',...c.killer};
 const env={root,from,fromfrom,fromfromfrom};
 let reads=0;
 const match=(s,tree)=>tree.every(r=>entry(s,r));
 function eq(x,v){return x===(v==='yes'?true:v==='no'?false:v)}
 function entry(s,[k,o,v]){
  if(k==='OR')return v.some(row=>entry(s,row));
  if(k==='NOR')return !v.some(row=>entry(s,row));
  if(k==='NOT')return !match(s,v);
  if(t.some(r=>r[0]===k))return eq(match(s,get(t,k)),v);
  if(k==='exists'){const [tag,...tail]=v.split('.');return !!tail.reduce((u,j)=>u?.[j],env[tag]??s[tag]);}
  if(k in env)return !!env[k]&&match(env[k],v);
  if(k==='is_same_value'){a.equal(v,'fromfrom.solar_system');return s===fromfrom.solar_system}
  if(k==='has_component'){reads++;return s.payload===v}
  if(k==='has_intel'){a.equal(get(v,'who'),'from');a.equal(get(v,'intel'),'intel_military_fleet_details');return s.intel}
  if(k==='has_technology')return s.tech.includes(v);
  if(k==='has_country_flag')return s.flags.includes(v);
  if(k==='is_ai_ship_role'){a.equal(get(v,'ship_size'),'corvette');a.equal(get(v,'role'),'screen');return s.role}
  if(k==='has_monthly_income'){a.equal(v[1][1],'>');return s[get(v,'resource')]>+get(v,'value')}
  if(k==='has_resource'){a.equal(v[1][1],'>');a.equal(get(v,'type'),'alloys');return s.stock>+get(v,'amount')}
  if(k.startsWith('any_'))return s[k].some(u=>match(u,v));
  if(Array.isArray(v))return !!s[k]&&match(s[k],v);
  a(Object.hasOwn(s,k),k);
  if(o==='>')return s[k]>+v;
  if(o==='<')return s[k]<+v;
  a.equal(o,'=');return eq(s[k],v)
 }
 const witness=match(root,get(e[0],'trigger'));
 const seen=witness&&match(root,get(observed,'limit'));
 const ready=match(root,get(decide,'limit'));
 return {witness,seen,reads,ready};
}
a(test().seen&&test().ready);
const hidden=[{noFoe:true},{noKiller:true},{foe:{sh_active:false}},{root:{intel:false}},{root:{has_communications:null}},{root:{is_at_war_with:null}},{killer:{is_cloaked:true}},{killer:{is_in_sensor_range_of_country:'third'}},{killer:{is_owned_by:'ally'}},{killer:{solar_system:'other'}},{victim:{is_ship_size:'destroyer'}},{root:{flags:['sh_screen_quiet']}}];
for(const c of hidden){a(!test(c).seen);a.equal(test(c).reads,0)}
a(!test({killer:{payload:'LASER_1'}}).seen);
a(test({killer:{payload:'TORPEDO_2'}}).seen);
const blocked=[{sh_active:false},{is_difficulty:3},{sh_early:false},{is_nomadic:true},{is_gestalt:true},{is_subject:true},{country_uses_bio_ships:true},{has_policy_flag:'fleet_doctrine_ambush'},{tech:[]},{tech:['tech_pd_tracking_1','tech_destroyers']},{has_ai_personality_behaviour:'sneak_attacker'},{flags:['sh_reset']},{flags:['sh_pace']},{flags:['sh_screen_lock']},{intel:false},{is_at_war_with:null},{can_change_policy:null},{role:false},{any_owned_design:[]},{any_owned_design:[{is_ship_size:'corvette',has_role:'screen'},{is_ship_size:'corvette',has_role:'gunship'}]},{any_owned_fleet:[{is_ship_class:military,any_owned_ship:[{is_ship_size:'corvette',design:{has_role:'screen'}}]}]},{stock:75},{energy:0},{alloys:0},{used_naval_capacity_percent:1},{sh_yard_alternative:false}];
for(const root of blocked)a(!test({root}).ready,JSON.stringify(root));
console.log({mode:'offline synthetic fixture only',excludedAtWitness:hidden.length,excludedAtReview:blocked.length});
