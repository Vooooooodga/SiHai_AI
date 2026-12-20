'use strict';
// Evaluate the actual annual random_list and phase thresholds with Boolean proxy
// inputs for native triggers. Not a reimplementation of Clausewitz scheduling.
const {parse,get}=require('./syntax.cjs');
const script=parse('events/sihai_context.txt'), context=parse('common/scripted_triggers/sihai_context.txt');
const annualChoices=tree=>get(get(get(get(tree,'country_event'),'immediate'),'else'),'random_list');
const choices=annualChoices(script);
const outputs=['scout','home','bridge','guard','hold'];
function compare(value,op,x){
 if(op==='=')return value===x;
 if(op==='>=')return value>=x;
 if(op==='<')return value<x;
 if(op==='>')return value>x;
 throw Error('unhandled comparison '+op);
}
function phase(y,mid,end){
 if(![y,mid,end].every(Number.isFinite)||mid>end)throw Error('calendar');
 const years={mid_game_years_passed:y-mid,end_game_years_passed:y-end};
 const phases=['sh_early','sh_middle','sh_late'].filter(k=>get(context,k).every(([a,b,v])=>compare(years[a],b,+v)));
 if(phases.length!==1)throw Error('not a partition');
 return phases[0];
}
function weights(view,table=choices,coverEnabled=view.level>=4){
 const p=phase(view.year,view.mid,view.end), truth={
   sh_early:p==='sh_early',sh_middle:p==='sh_middle',sh_late:p==='sh_late',
   sh_interdependent:view.treaties,sh_cover:view.cover&&coverEnabled,
   sh_speaker:view.open,sh_frontier:!view.nomad&&!(view.open&&view.history.includes("sh_notice")&&view.history.includes("sh_extra"))&&view.room&&view.energy&&view.minerals&&!view.history.some(f=>['sh_alarm','sh_defend','sh_edge_gap','sh_hit_crisis','sh_hit_raid','sh_hazard','sh_hazard_contact','sh_fire_crisis','sh_fire_raid','sh_screen','sh_alert_unknown','sh_hit_unknown'].includes(f)),
   is_nomadic:view.nomad
 };
 const test=([k,op,v])=>{
   if(k==='OR')return v.some(test);
   if(k==='NOT')return !v.every(test);
   if(k==='num_rivals'||k==='is_difficulty')return compare(k==='num_rivals'?view.rivals:view.level,op,+v);
   if(k==='has_valid_civic')return view.civics.includes(v);
   if(k==='has_country_flag')return view.history.includes(v);
   if(k==='has_policy_flag'&&v==='economic_policy_military')return !!view.military;
   if(k==='factor')return true;
   if(k==='always'&&['yes','no'].includes(v))return v==='yes';
   if(/^is_(fanatic_)?(xenophile|xenophobe|spiritualist|pacifist|militarist|materialist)$/.test(k)){
      const traits=view.character.map(t=>t.replace(/^is_absolute_/,'is_fanatic_'));
      return traits.some(t=>t===k||t.replace(/^is_fanatic_/,'is_')===k)===(v==='yes');
   }
   if(['is_imperial_authority','is_democratic_authority','is_dictatorial_authority','is_oligarchic_authority',
       'is_megacorp','is_hive_empire','is_machine_empire'].includes(k))return view.character.includes(k)===(v==='yes');
   if(!Object.hasOwn(truth,k)||typeof truth[k]!=='boolean'||!['yes','no'].includes(v))throw Error('unhandled '+k);
   return truth[k]===(v==='yes');
 };
 const entries=table.map(([base,,body])=>{
    const name=get(get(body,'set_timed_country_flag'),'flag').slice(3);
    let w=Number(base);
    for(const [k,,cond] of body){
      if(k==='modifier'&&cond.every(test))w*=Number(get(cond,'factor'));
      else if(!['modifier','set_timed_country_flag'].includes(k))throw Error('unsupported effect '+k);
    }
    return [name,w];
 });
 const sum=entries.reduce((n,[,v])=>n+v,0);
 if(sum<=0||entries.some(([k,v])=>!outputs.includes(k)||!Number.isFinite(v)))throw Error('bad weights');
 return Object.fromEntries(entries.map(([k,v])=>[k,v/sum]));
}
module.exports={phase,weights,annualChoices};
