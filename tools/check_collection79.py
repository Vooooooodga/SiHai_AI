"""Read-only 4.6.2 collection audit. Does not touch playsets, saves or archives."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
WORKSHOP = {'Stellar':'3610149307', 'Ariphaos':'1995601384', 'DPE':'1227620643', 'DPEFix':'3804350662',
            'FunEFork':'2183551683', 'Base':'2994821528', 'EED':'2574175110',
            'CCO':'3496262792', 'Patch':'3571310683'}
LOCAL = {'Sihai': ROOT/'mod/sihai', **{
    tag:ROOT/'integrations'/sub/'mod'/('sihai_'+sub)
    for tag,sub in [('Council','council'),('Covert','espionage'),('Economy','stellar'),('Vassals','vassals'),('Politics','politics')]}}
# Quoted strings, comments and operators are not structural braces. Only
# literal assignments are indexed. Repeatedly typed blocks use their own IDs.
TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|#[^\n]*|[{}]|[<>=!]+|[^\s{}#"<>=!]+')
WRAPPERS = {'section_templates':'key','component_templates':'key','global_ship_designs':'name',
            'scripted_loc':'name','special_projects':'key','random_names':'key',
            'ship_behaviors':'name','species_rights':'key'}
ACTIONS = {'set_colony_type','set_policy','assign_leader','queue_actions','set_fleet_stance',
           'recalculate_jobs','add_building','add_district','set_citizenship_type',
           'set_ai_personality','reroll_jobs','resettle_pop','set_diplomatic_relation',
           'set_federation_law','propose_resolution','set_subject_of','declare_war'}
# Separate alternatives competing within a domain, not replacement evidence.
DOMAINS = {'economic_plans','colony_types','personalities','policies','ai_espionage/spynetworks',
           'ai_espionage/operations','resolutions','federation_laws','diplomatic_actions'}


def text(path,root):
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('linked input')
    return path.read_text(encoding='utf-8-sig')


def blocks(s):
    # Collect only direct children for each object. A nested event call is
    # not another top-level event definition.
    stack=[('',{})]
    prior=op=''
    for hit in TOKEN.finditer(s):
        t=hit[0]
        if t.startswith('#'):
            continue
        key=prior if op=='=' else ''
        if t=='{':
            stack.append((key,{}))
        elif t=='}':
            if len(stack)<2:
                raise ValueError('unmatched close')
            obj,fields=stack.pop()
            if len(stack)==1 and obj:
                yield obj,fields
        elif key and len(stack)<=2:
            stack[-1][1][key]=t.strip('"')
        prior,op=op,t
    if len(stack)!=1:
        raise ValueError('unclosed block')
    yield '',stack[0][1]


class Inventory:
    def __init__(self, root):
        self.paths=set()
        self.ids=defaultdict(set)
        self.actions=set()
        self.budgets=defaultdict(set)
        self.hooks=set()
        self.domains=set()
        self.scalars=defaultdict(set)
        self.encoding_fallback=[]
        self.skips=[]
        for folder in ('events','common'):
            for p in sorted((root/folder).rglob('*.txt')):
                path=p.relative_to(root).as_posix()
                self.paths.add(path)
                try:
                    try:
                        data=text(p,root)
                    except UnicodeDecodeError:
                        # ASCII structural tokens only. A legacy comment is
                        # not evidence of the engine's accepted encoding.
                        data=p.read_text(encoding='ascii',errors='replace')
                        self.encoding_fallback.append(path)
                    objects=list(blocks(data))
                except (OSError,ValueError):
                    self.skips.append(path)
                    continue
                kind=p.parent.relative_to(root/'common').as_posix() if folder=='common' else 'events'
                if kind in DOMAINS:
                    self.domains.add(kind)
                if kind in ('events','scripted_effects','inline_scripts') or kind.startswith('inline_scripts/'):
                    # Potential effects only. Branches, disabled cases and
                    # targets can differ even when the command name matches.
                    self.actions.update(a for a in re.findall(r'\b(\w+)\s*=(?!=)',
                        re.sub(r'"(?:[^"\\]|\\.)*"|#[^\n]*',' ',data)) if a in ACTIONS)
                for tag,fields in objects:
                    if not tag:
                        if kind=='scripted_variables':
                            for k in fields:
                                if k.startswith('@'):
                                    self.ids[(kind,k)].add(path)
                        continue
                    if kind=='on_actions':
                        self.hooks.add(tag)
                        continue
                    if kind=='defines':
                        for leaf in fields:
                            scalar=(kind,tag+'.'+leaf)
                            self.ids[scalar].add(path)
                            self.scalars[scalar].add(fields[leaf])
                        continue
                    if kind.startswith('inline_scripts') or kind=='scripted_variables':
                        continue
                    if kind=='events':
                        tag=fields.get('id','') if tag=='event' or tag.endswith('_event') else ''
                    elif kind in WRAPPERS:
                        tag=fields.get(WRAPPERS[kind], '')
                    if not tag or '$' in tag:
                        continue
                    self.ids[(kind,tag)].add(path)
                    if kind=='ai_budget':
                        bucket=tuple(fields.get(k,'') for k in ('resource','type','category'))
                        if all(bucket) and not any('$' in v for v in bucket):
                            self.budgets[bucket].add(tag)


def summarize(items):
    print('Pair: paths | named in different files | event IDs | shared hooks | distinct keys in same budget bucket | effect verbs | rule families')
    totals=Counter()
    for (a,left),(b,right) in combinations(items.items(),2):
        paths=left.paths & right.paths
        keys=left.ids.keys() & right.ids.keys()
        diff={k for k in keys if k[0]!='events' and any(x!=y for x in left.ids[k] for y in right.ids[k])}
        events={k for k in keys if k[0]=='events'}
        budgets={k for k in left.budgets.keys() & right.budgets.keys()
                 if any(x!=y for x in left.budgets[k] for y in right.budgets[k])}
        verbs=left.actions & right.actions
        common=left.domains & right.domains
        hooks=left.hooks & right.hooks
        equal={k for k in diff if k[0]=='defines' and len(left.scalars[k]|right.scalars[k])==1}
        nums=[len(x) for x in (paths,diff,events,hooks,budgets,verbs,common)]
        if not any(nums):
            continue
        totals['any']+=1
        totals['direct']+=bool(paths or diff or events)
        totals['activity']+=bool(budgets or verbs or common)
        if not (paths or diff or events or budgets or (a=='Sihai' and verbs)):
            continue
        samples=[]
        for pool in [sorted(paths),sorted('/'.join(k) for k in diff),sorted(k[1] for k in events)]:
            if pool:
                samples.append(pool[0])
        if equal:
            samples.append('same define values='+str(len(equal)))
        print(a+' / '+b, *nums, ' '.join(samples))
        if a in LOCAL and b in WORKSHOP and (verbs or budgets or common):
            print('  shared:',','.join(sorted(verbs|common)),','.join(sorted('/'.join(k) for k in budgets)[:3]))
    print('Across all pairs (can overlap):',dict(totals))
    print('Omitted indirect rows without path/key/budget overlap or shared core effect verbs.')
    print('Static common/events TXT scan only. No interface, localisation, effective order, DLC, inline expansion or live behavior.')
    print('Shared hooks can be additive. Same domain, verb or budget bucket does not prove competing actions.')


def audit(game,workshop):
    meta=json.loads(text(game/'launcher-settings.json',game))
    if meta.get('gameId')!='stellaris':
        raise ValueError('Expected Stellaris game directory')
    print('Reference:',meta.get('rawVersion','unknown'))
    items={}
    for name,root in {**LOCAL,**{k:workshop/v for k,v in WORKSHOP.items()}}.items():
        if root.is_symlink() or not (root/'descriptor.mod').is_file():
            print(name,'missing local directory or descriptor; skipped')
            continue
        try:
            raw=text(root/'descriptor.mod',root)
        except (ValueError,OSError):
            print(name,'unreadable descriptor; skipped')
            continue
        values=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*"([^"]*)"',raw))
        if name in WORKSHOP and values.get('remote_file_id')!=WORKSHOP[name]:
            print(name,'subscription ID mismatch; skipped')
            continue
        if 'replace_path' in values:
            print(name,'replace_path present, manual replacement review required')
        item=items[name]=Inventory(root)
        print(name,values.get('version','?'),values.get('supported_version','?'),
              'files',len(item.paths),'keys',len(item.ids),'unparsed',len(item.skips),*item.skips[:2])
        if item.encoding_fallback:
            print(name,'non-UTF-8, ASCII tokens only',len(item.encoding_fallback),*item.encoding_fallback[:1])
    summarize(items)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path,help='Steam workshop/content/281990')
    args=parser.parse_args()
    audit(args.game,args.workshop)
