"""Inventory of visible Stellaris decisions. Python 3 stdlib. Never evaluates scripts."""
import bisect
import collections
import csv
import re
import sys
from pathlib import Path

TOKEN = re.compile(r'#[^\n]*|"(?:\\.|[^"\\])*"|[{}=]|[^\s#{}="]+')
FIELD = re.compile(r'^(?:ai_(?:weight|wants|will_do|will_.*|chance|acceptance|hiring_weight|ship_data|resource_production|building_set_affinity|location_weight|design|tags|module_overrides|playable|use_parent_for_resources_upkeep)|should_ai_.*|allow_ai|strategy_weight|network_weight|ai)$', re.I)
HELPERS = set('scripted_effects scripted_triggers static_modifiers script_values game_rules scripted_actions'.split())
INCLUDE = set("""agreement_presets agreement_resources agreement_term_values agreement_terms ai_budget ai_espionage anomalies archaeological_site_types armies artifact_actions ascension_perks astral_actions astral_rifts attitudes bombardment_stances buildings bypass casus_belli colony_automation colony_automation_categories colony_automation_exceptions colony_types component_sets component_templates council_agendas country_focus country_limits country_types crisis_levels crisis_objectives crisis_paths decisions deposits diplomacy_economy diplomatic_actions districts economic_categories economic_plans edicts espionage_assets espionage_operation_types ethics fallen_empires federation_laws federation_perks federation_types first_contact galactic_community_actions galactic_focuses global_ship_designs governments ideologies intel_categories intel_levels lawsuits leader_classes leader_tiers megastructure_modules megastructure_overclock_types megastructures menace_perks missions mutations observation_station_missions on_actions opinion_modifiers patrons personalities policies pop_categories pop_faction_types pop_jobs relics resolutions resource_converters section_templates sector_focuses ship_behaviors ship_categories ship_sizes situations special_projects specialist_subject_perks specialist_subject_types species_rights specimens starbase_buildings starbase_levels starbase_modules starbase_types strategic_resources technology terraform tradable_actions tradition_categories traditions traits war_goals zone_slots zones""".split())
HEADER = ['层级','目录','条目标识','相对文件','起始行','显式字段及次数','其他线索','父项']
def lex(s):
    starts = [i.start() for i in re.finditer('\n',s)]
    for m in TOKEN.finditer(s):
        x = m[0]
        if not x.startswith('#'):
            yield x, bisect.bisect_left(starts,m.start())+1

def scan(s, path):
    group = 'events' if path.startswith('events/') else path.split('/')[1]
    if group=='technology' and len(path.split('/'))>3:
        group='technology_'+path.split('/')[2]
    stack, top, sub = [], None, None
    prev, last, prevline, line = '', '', 0, 0
    def item(key,n):
        return dict(key=key,n=n,fields=collections.Counter(),extra=set(),attrs={},options=[])
    def row(o,kind,label,parent=''):
        fields=' '.join(k+('*'+str(n) if n>1 else '') for k,n in sorted(o['fields'].items()))
        return [kind, group, label, path, o['n'], fields, ' '.join(sorted(o['extra'])), parent]
    for x,n in lex(s):
        assigned = last == '='
        if x == '{':
            key = prev if assigned else ''
            if not stack:
                top = item(key,prevline if assigned else n)
            elif len(stack)==1 and ((group in ('events','policies') and key=='option') or (group=='situations' and key=='approach') or (group=='economic_plans' and key=='subplan')):
                sub=item(key,prevline)
            if group=='defines' and stack==['NAI'] and assigned:
                yield row(item(key,prevline),'引擎参数',key,'NAI')
            stack.append(key)
        elif x == '}':
            if not stack:
                raise ValueError((path,n,'extra closing brace'))
            stack.pop()
            if len(stack)==1 and sub:
                top['options'].append(sub)
                sub=None
            if not stack:
                k=top['key']
                a=top['attrs']
                ident=a.get('key',a.get('id',k))
                if group=='species_names':
                    pass
                elif group=='events':
                    if k.endswith('_event') or k=='event':
                        yield row(top,'事件',ident)
                elif group=='inline_scripts':
                    if '/ai/' in path or top['fields']:
                        yield row(top,'内联片段',k)
                elif group=='defines':
                    pass
                elif group in HELPERS:
                    if k.startswith('ai_') or top['fields']:
                        yield row(top,'辅助逻辑',k)
                elif group in INCLUDE or group.startswith('technology_') or top['fields']:
                    if group=='terraform':
                        ident=a.get('from','?')+' → '+a.get('to','?')
                    if k=='inline_script':
                        yield row(top,'内联引用',a.get('script',k))
                    elif k and not k.startswith('@'):
                        yield row(top,'定义',ident)
                for i,opt in enumerate(top['options'],1):
                    label=next((opt['attrs'][f] for f in ('name','key','set_name') if f in opt['attrs']),opt['key']+'#'+str(i))
                    yield row(opt,{'events':'事件选项','policies':'政策选项','situations':'局势方案','economic_plans':'经济子计划'}[group],label,ident)
                top=None
        elif assigned and top and x!='=':
            if group=='defines' and stack==['NAI']:
                yield row(item(prev,prevline),'引擎参数',prev,'NAI')
            obj=sub or top
            if len(stack)==(2 if sub else 1) and prev in ('id','key','from','to','name','script','set_name'):
                obj['attrs'].setdefault(prev,x.strip('"'))
        elif x=='=' and top and stack:
            k=last
            obj=sub or top
            if FIELD.match(k):
                obj['fields'][k]+=1
            if k in ('weight','potential','trigger','possible','allow','is_ai','inline_script','prerequisites','resources','ai_weight','can_use','can_build','ai_allow','ai_potential','ai_ignore','ai_enabled','ai_plan'):
                obj['extra'].add(k)
        prev,last,prevline,line=last,x,line,n
    if stack:
        raise ValueError((path,line,'missing closing brace'))

def collect(root):
    rows, errors, files = [], [], 0
    for folder in ('common','events'):
        for p in sorted((root/folder).rglob('*.txt')):
            if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
                continue
            path=p.relative_to(root).as_posix()
            files+=1
            try:
                rows.extend(list(scan(p.read_text(encoding='utf-8-sig'),path)))
            except (ValueError,UnicodeDecodeError) as exc:
                errors.append((path,str(exc)[:125]))
    return rows,errors,files

def save(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        for row in rows:
            w.writerow([("'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x) for x in row])

if __name__=='__main__':
    root,out=map(Path,sys.argv[1:])
    if not all((root/k).is_dir() for k in ['events','common/ai_budget','common/defines']):
        raise SystemExit('请指定原版 Stellaris 根目录与独立输出目录')
    if out.resolve().is_relative_to(root.resolve()):
        raise SystemExit('请在游戏目录外输出')
    rows,errors,total=collect(root)
    out.mkdir(exist_ok=True,parents=True)
    groups=collections.defaultdict(list)
    for row in rows:
        groups[row[0],row[1]].append(row)
    save(out/'definitions.csv',[HEADER]+rows)
    save(out/'groups.csv',[['层级','目录','条目数','含显式字段的条目数','涉及文件数']]+[[a,b,len(rs),sum(bool(r[5]) for r in rs),len(set(r[3] for r in rs))] for (a,b),rs in sorted(groups.items())])
    save(out/'exceptions.csv',[['文件','异常']]+errors)
    print(total,'files',len(rows),'rows',len(errors),'exceptions')
    print(collections.Counter(r[0] for r in rows))
    print(errors[:5])
