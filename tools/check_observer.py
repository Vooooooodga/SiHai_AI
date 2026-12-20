"""Validate the optional observer's commands and field declarations, not gameplay."""
import argparse
from pathlib import Path
import re

from check_engine_scopes import ASSIGN, blocks, metadata, source, table
from check_game_interfaces import read
from review_observations import ACTIONS, ETHICS, FIELDS, ORIGINS, PHASES

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT/'experiments/observatory/mod'
WATCH = PKG/'sihai_observe'
HOOKS = {'on_game_start_country':1,'on_yearly_pulse_country':3,'on_country_destroyed':4,
         'on_new_country_selected':5,'on_district_queued':10,'on_district_unqueued':11,
         'on_district_complete':12,'on_policy_changed':13}
COMMON = set(('NOT OR carrier_event country_event change_variable clear_variable set_variable '
              'days else else_if end_game_years_passed event_target:global_event_country events '
              'every_country every_owned_colony exists export_modifier_to_variable '
              'export_resource_income_to_variable export_trigger_value_to_variable has_authority '
              'has_designation has_ethic has_policy_flag hide_window id if immediate is_ai '
              'is_at_war is_capital is_country_type is_difficulty is_multiplayer is_nomadic '
              'is_subject is_triggered_only is_variable_set job last_changed_policy '
              'last_district_changed limit log mid_game_years_passed modifier namespace '
              'num_districts owner parameters resource shobs_mining shobs_ready shobs_site_id '
              'trigger type value variable which').split())
ROLES = ('common/on_actions','common/scripted_effects','common/scripted_triggers','events')
VARIABLE = re.compile(r'^(?:This|Root|Owner)\.shobs_\w+$')


def check(truth, message):
    if not truth:
        raise ValueError(message)


def audit(game, docs):
    base = game/'common'
    files = {folder:WATCH/folder/'sihai_observe.txt' for folder in ROLES}
    inner,outer = WATCH/'descriptor.mod', PKG/'sihai_observe.mod'
    paths = set(files.values()) | {inner,outer}
    check(all(not p.is_symlink() and (p.is_dir() or p in paths) for p in PKG.rglob('*')),
          'Unexpected file in observer package')
    check(read(inner).strip()+'\npath="mod/sihai_observe"' == read(outer).strip(), 'Descriptor mismatch')
    raw = '\n'.join(read(p) for p in files.values())
    text = '\n'.join(map(source,files.values()))
    check(not re.search(r'(?i)\b(?:sh_|sihaiwater|event_target:(?!global_event_country))',raw),
          'Unexpected gameplay reference')
    for p in (ROOT/'mod').rglob('*'):
        if p.is_file():
            check(not re.search(rb'(?i)\b(?:shobs_|sihaiobs|SHOBS1|sihai_observe)',p.read_bytes()),
                  'Observer entered the player release')
    keys = {m[1] for m in ASSIGN.finditer(text) if m[1]}
    check(keys <= COMMON | HOOKS.keys(), 'Unexpected command: '+str(keys-COMMON-HOOKS.keys()))
    for m in ASSIGN.finditer(text):
        if m[1] in ('which','variable','is_variable_set','clear_variable'):
            check(re.fullmatch(r'shobs_\w+',m[3]), 'Non-observer variable')
        if m[1] == 'value':
            check(re.fullmatch(r'\d+|event_target:global_event_country\.shobs_(?:size|serial)',m[3]),
                  'Unexpected value source')
    check(all(not re.search(r'[^A-Za-z0-9_ .\[\]]',s) and s.startswith('SHOBS1 ')
              for s in re.findall(r'"([^"]*)"',raw)),'Unexpected string')
    check(all(VARIABLE.fullmatch(v) for v in re.findall(r'\[([^\]]+)\]',raw)),
          'Unexpected name or variable in logs')
    hooks = table(WATCH/'common/on_actions')
    stock = read(base/'on_actions/00_on_actions.txt')
    check(hooks.keys()==HOOKS.keys(),'Observer registration')
    for key, num in HOOKS.items():
        check(re.search(r'(?m)^'+key+r'\s*=\s*\{',stock)
              and re.fullmatch(r'\s*events\s*=\s*\{\s*sihaiobs\.'+str(num)+r'\s*\}\s*',hooks[key]),
              'Check observer callback '+key)
    ids = {}
    for k,b,depth in blocks(source(files['events'])):
        if depth:
            continue
        num = int(re.search(r'\bid\s*=\s*sihaiobs\.(\d+)\b',b)[1])
        check(num not in ids and k == ('carrier_event' if num in (10,11,12) else 'country_event'),
              'Event ID or scope')
        check('hide_window = yes' in b and 'is_triggered_only = yes' in b and
              ('is_multiplayer = no' in b or 'shobs_ready = yes' in b or 'shobs_mining = yes' in b),
              'Event isolation')
        ids[num]=b
    check(ids.keys() == set(HOOKS.values()) | {2} and 'sihaiobs.2 days = 5' in ids[1]
          and 'sihaiobs.3' in ids[2], 'Unexpected event graph')
    check('every_country' in ids[2] and 'every_country' in ids[3] and text.count('every_country') == 2,
          'Review census frequency')
    check(text.count('every_owned_colony') == 1 and 'every_owned_colony' in ids[3],
          'Review census of colonies')
    conditions = table(WATCH/'common/scripted_triggers')
    check('is_multiplayer = no' in conditions['shobs_ready'] and
          'shobs_ready = yes' in conditions['shobs_mining'], 'Single player guard')
    check('is_ai = yes is_country_type = default' in ids[2]
          and 'is_variable_set = shobs_id is_ai = yes is_country_type = default' in ids[3],
          'Computer-only sample')
    check(re.search(r'\bset_variable\s*=\s*\{\s*which = shobs_id value = event_target:global_event_country.shobs_size',ids[2]),
          'Initial cohort counter')
    trigs,_=metadata(docs/'triggers.log')
    mods=read(docs/'modifiers.log')
    for name in re.findall(r'\btrigger\s*=\s*(\w+)',text):
        scope='colony' if name in ('num_districts','num_assigned_jobs') else 'country'
        check(scope in trigs[name] or 'all' in trigs[name], 'Review export '+name)
    for name in re.findall(r'\bmodifier\s*=\s*(\w+)',text):
        check(re.search(r'(?m)^- '+re.escape(name)+r', Category: Countries\b',mods),
              'Check modifier '+name)
    for pattern,folder in [('has_authority','governments/authorities'),('has_ethic','ethics'),
                           ('has_designation','colony_types'),('job','pop_jobs'),
                           ('last_district_changed','districts'),('resource','strategic_resources'),
                           ('last_changed_policy','policies')]:
        required=set(re.findall(r'\b'+pattern+r'\s*=\s*(\w+)',text))
        actual=set()
        for path in (base/folder).glob('*.txt'):
            actual.update(re.findall(r'(?m)^\s*(\w+)\s*=\s*\{',source(path)))
        check(required and required <= actual, 'Missing '+pattern+' keys '+str(required-actual))
    messages = re.findall(r'log\s*=\s*"SHOBS1 ([^"\n]+)"',raw)
    check(set(m.split()[0] for m in messages)==FIELDS.keys()|ACTIONS|set(
        'START BEGIN END AUTH ETHIC WAR SUBJECT TIER PHASE SITE HANDOFF'.split()), 'Unknown log family')
    check({m.split()[1] for m in messages if m.startswith('TIER ')}==set('0123456'),'Tiers')
    for name, names in (('AUTH',ORIGINS),('ETHIC',ETHICS),('PHASE',set(PHASES))):
        check({m.split()[-1] for m in messages if m.startswith(name+' ')}==names, 'Review '+name)
    for name, fields in FIELDS.items():
        group = [m for m in messages if m.startswith(name+' ')]
        names = {'POWER':['num_owned_colonies','empire_size','fleet_power','num_researched_techs'],
                 'NET':list(fields), 'MODS':['country_naval_cap_mult','country_resource_max_add','difficulty_modifier_mult'],
                 'RESEARCH':['physics_research','society_research','engineering_research']}[name]
        check(group == [name+' [This.shobs_id] '+' '.join('[This.shobs_'+n+']' for n in names)],
              'Column order '+name)
        for field in names:
            check('variable = shobs_'+field+' }' in text and 'clear_variable = shobs_'+field in text,
                  'Review measurement or cleanup '+field)
    check('SITE [Owner.shobs_id] [This.shobs_site] [This.shobs_cap] [This.shobs_role] [This.shobs_mines] [This.shobs_miners]' in messages,
          'Site fields')
    print('Observer only: 6 files,',len(ids),'events,',len(hooks),'hooks,',len(messages),'log forms')
    print('Reviewed',len(ORIGINS)-1,'authorities,',len(ETHICS),'ethics,',sum(map(len,FIELDS.values())),
          'numeric country fields, 3 phases and 7 tiers. No observer references in mod/.')
    print('Declarations only. No live reads, identity, timing or neutrality verified.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('docs',type=Path)
    args=parser.parse_args()
    audit(args.game,args.docs)
