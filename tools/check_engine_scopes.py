"""Read-only audit of the actual mod plus installed Stellaris rule metadata.

This is a static source check. It does not run the engine, resolve optional
objects, follow AI decisions or predict which branches occur in a campaign.
Only known, documented scopes are compared. A carrier may be a ship or planet.
"""
from collections import Counter, deque
from functools import lru_cache
from pathlib import Path
import argparse
import json
import re

from check_loading import TEXT, MAX_DEPTH
from check_save_surface import blocks
from check_game_interfaces import read

DEFAULT = Path(__file__).resolve().parents[1] / 'mod' / 'sihai'
ASSIGN = re.compile(r'([^\s{}=<>!]+)\s*(>=|<=|!=|[=<>])\s*(\{|[^\s{}=<>!]+)|(\})')
CALL = re.compile(r'\b(\w+)\s*=\s*(?:yes\b|no\b|\{)')
SUB = re.compile(r'\$([A-Z_0-9]+)\$')
DOC = re.compile(r'(?m)^(\w+) - .*?(?=^\w+ - |\Z)', re.S)
SCOPE = re.compile(r'(?m)^Supported Scopes: ([\w ]+)')
OUT = re.compile(r'(?m)^Output Scope: (\w+)')


def source(path):
    return TEXT.sub(lambda m: ' ' * len(m[0]) if m[0].startswith('#') else
                    'Q' + ' ' * (len(m[0])-1), read(path))


def table(folder):
    result = {}
    for f in sorted(folder.glob('*.txt')):
        for k, body, depth in blocks(source(f)):
            if not depth and k:
                if k in result:
                    raise ValueError('Duplicate rule: ' + k)
                result[k] = body
    if not result:
        raise ValueError('No rule definitions in ' + folder.name)
    return result


def depth_check(mod, base, kind):
    native = table(base / kind)
    own = table(mod / 'common' / kind)
    overlap = own.keys() & native.keys()
    if overlap:
        raise ValueError('Overlapping definitions: ' + str(sorted(overlap)))
    paths = literal_chains(native, own)
    top = max(paths.values(), key=len)
    print(kind, len(own), 'mod and', len(native), 'stock definitions, longest literal chain',len(top))
    print(' -> '.join(top))
    return depth_result(kind, paths)


def literal_chains(native, own):
    # The collection intentionally overrides stock definitions. Resolve
    # the same names as the final profile, including calls back into core.
    all_names = {**native, **own}
    calls = {k: sorted(set(CALL.findall(b)) & all_names.keys()) for k,b in all_names.items()}
    visiting = set()

    @lru_cache(None)
    def chain(name):
        if name in visiting:
            raise ValueError('Recursive rule ' + name)
        visiting.add(name)
        child = max(map(chain,calls[name]),key=len,default=())
        visiting.remove(name)
        return (name,)+child

    return {k:chain(k) for k in own}


def check_market_order(rows):
    """Read the finished purchase branches. Only the observer has the ticket log."""
    goods=('food','consumer_goods','energy','minerals')
    def decisions(items):
        return [(k,v) for k,v,_ in items if k in ('if','else_if','else')]
    def buys(items):
        return tuple(k.removeprefix('sh133_market_') for k,v,_ in items
                     if k.startswith('sh133_market_') and v=='yes')
    # Emergency energy precedes the choice, the wartime alloy check follows.
    paths=decisions(rows)
    if [k for k,_ in paths] not in (['if','if','else','if'],['if','if','if','else','if']):
        raise ValueError('Review market emergency and war checks')
    arms=decisions(paths[-3][1])
    if buys(paths[-2][1])!=goods or [k for k,_ in arms]!=['if','else_if','else_if','else']:
        raise ValueError('Review regular market order')
    for good,(_,body) in zip(goods[1:]+goods[:1],arms):
        if buys(body)!=(good,)+tuple(g for g in goods if g!=good):
            raise ValueError('Missing or repeated purchase for '+good)


def depth_result(kind, paths):
    if kind == 'scripted_triggers':
        for key in ('sh_world_program','sh_office28_market'):
            if key in paths:
                print(key,'including stock calls:',len(paths[key]))
        unsafe = [p for p in paths.values() if len(p) > MAX_DEPTH]
        if unsafe:
            print('Above the project margin:',', '.join(sorted(p[0] for p in unsafe)))
        return bool(unsafe)
    # 4.6.2 reported uninitialised calls and event dispatch inside the
    # fifth scripted effect. Keep every literal path strictly below five.
    unsafe = [p for p in paths.values() if len(p) > 4]
    for path in sorted(unsafe):
        print('Effect initialization risk:', ' -> '.join(path))
    return bool(unsafe)


def metadata(path):
    kinds, outputs = {}, {}
    for hit in DOC.finditer(read(path)):
        allowed = SCOPE.search(hit[0])
        if allowed:
            kinds[hit[1]] = set(allowed[1].split())
        out = OUT.search(hit[0])
        if out:
            outputs[hit[1]] = out[1]
    if not kinds:
        raise ValueError('No documented scopes in ' + path.name)
    return kinds,outputs


class Statement(tuple):
    """Keep the comparison operator as well as the existing (key, value, location)."""
    def __new__(cls, key, op, value, location):
        row = super().__new__(cls, (key, value, location))
        row.operator = op
        return row


def statements(folder, pattern='*.txt', *, extract=None):
    """Parse the assignment syntax used by this mod. Quoted data stays opaque."""
    for path in sorted(folder.glob(pattern)):
        data=source(path)
        if extract is not None:
            data=extract(data)
        groups=[[]]
        for m in ASSIGN.finditer(data):
            if m[4]:
                if len(groups)==1:
                    raise ValueError('Unmatched close: '+path.name)
                fields=groups.pop()
                parent=groups[-1][-1]
                if parent[0]=='num_buildings':
                    # Confirmed 4.6.2 parser constraint, absent from trigger docs.
                    args={k:v for k,v,_ in fields if isinstance(v,str)}
                    if args.get('type')=='any' and args.get('in_construction') in ('yes','any'):
                        raise ValueError(f"Unsupported num_buildings any + in_construction at {parent[2]}")
                continue
            rhs = [] if m[3]=='{' else m[3]
            groups[-1].append(Statement(m[1],m[2],rhs,(path.parent.name+'/'+path.name,data.count('\n',0,m.start())+1)))
            if isinstance(rhs,list):
                groups.append(rhs)
        if len(groups)!=1:
            raise ValueError('Unmatched open: '+path.name)
        yield from groups[0]


# Iterators have no Output Scope line in the engine export. Only iterators
# identified in the installed definitions and stock event call sites are listed.
ITER = {}
for output, suffixes in {
    'country':'country neighbor_country relation attacker defender war_participant subject',
    'agreement':'agreement',
    'mission':'issued_mission',
    'war':'war', 'colony':'owned_colony', 'ship':'owned_ship',
    'galactic_object':'neighbor_system system_within_border',
    'planet':'owned_planet system_planet', 'starbase':'owned_starbase owned_nonprimary_starbase',
    'fleet':'controlled_fleet owned_fleet fleet_in_orbit fleet_in_system',
    'leader':'envoy owned_leader pool_leader', 'design':'owned_design',
    'pop_group':'owned_pop_amount owned_pop_group job_pop_group',
    'job':'owned_pop_job', 'first_contact':'active_first_contact',
    'megastructure':'owned_megastructure', 'spy_network':'spynetwork',
    'espionage_operation':'espionage_operation'
}.items():
    for suffix in suffixes.split():
        for prefix in ('any','count','every','random'):
            ITER[prefix+'_'+suffix]=output
ITER['pop_amount_percentage']='pop_group'
ITER['every_playable_country']='country'
ITER['ordered_owned_colony']='colony'

# FROM scopes described by common/on_actions/00_on_actions.txt. No guesses
# for optional resolution targets, multiple alternative types, or omitted data.
HOOKS = {}
for kinds, names in {
    'country':'''becoming_subject branch_office_closed branch_office_established
      claim_system commercial_pact_broken country_attacked first_contact_finished federation_law_vote_failed
      federation_law_vote_succeed join_federation leave_federation planet_bombarded
      post_communications_established post_communications_established_always_fire
      resolution_vetoed ship_order sign_commercial_pact sign_defensive_pact
      sign_non_aggression_pact sign_research_pact sign_migration_pact starbase_transfer war_entered''',
    'country pop_group':'pop_purged',
    'starbase':'starbase_occupied',
    'colony':'pop_group_abducted',
    'country colony':'colony_attackers_win', 'country country':'colony_transfer system_controller_changed',
    '? country':'colony_ownerless', 'fleet':'fleet_detected starbase_disabled',
    'country fleet fleet':'entering_battle fleet_destroyed_perp fleet_destroyed_victim space_battle_lost space_battle_won',
    'country ship ship':'ship_destroyed_victim ship_destroyed_perp',
    'leader':'ruler_removed', 'spy_network':'spynetwork_formed',
    'country country country war':'status_quo status_quo_forced',
    'country war':'war_end_trade_deal war_won war_lost', 'war':'war_beginning war_exited',
    'planet':'ship_built',
    'ship':'ship_enter_fleet',
    'fleet fleet fleet':'fleet_combat_joined_attacker fleet_combat_joined_defender',
    'galactic_object':'entering_system_fleet leaving_system_fleet',
    'galactic_object country':'system_lost',
    'galactic_object fleet':'system_survey megastructure_build_start',
    'megastructure galactic_object':'megastructure_upgrade_begin'
}.items():
    for name in names.split():
        HOOKS['on_'+name]=tuple(kinds.split())


def named(body,key,default=''):
    return next((v for k,v,_ in body if k==key), default)


def subst(value, args):
    return SUB.sub(lambda m:args.get(m[1],m[0]),value)


STATION_HOOKS = ('on_building_mining_station', 'on_building_research_station')


def check_outpost_scope(rows):
    # The callback's FROM is unreliable. Only allow assignment of a new
    # FROM, under the original owner, from the callback ship's system.
    def scan(body, path=()):
        for key, value, place in body:
            if path==('immediate','if','owner') and key=='country_event':
                if named(value,'id')!='sihaiwater.244' or named(value,'days')!='1':
                    raise ValueError('Unexpected outpost confirmation at '+str(place))
            if path==('immediate','if','owner','country_event','scopes') and key=='from' and value=='root.solar_system':
                yield place
                continue
            if re.search(r'\b(?:from)+\b', key+' '+(value if isinstance(value,str) else ''), re.I):
                raise ValueError('Unreliable outpost FROM at '+str(place))
            if isinstance(value,list):
                yield from scan(value,path+(key,))
    if len(list(scan(rows)))!=1:
        raise ValueError('Need one outpost confirmation bound to builder and actual system')


def station_sources(base):
    """Recognize the complete adjacent 4.6.2 contract. Fail closed on drift."""
    text = read(base/'on_actions'/'00_on_actions.txt')
    sources = {}
    for hook in STATION_HOOKS:
        header = re.compile(r'(?m)^' + hook + r'[ \t]*=[ \t]*\{')
        matches = list(header.finditer(text))
        if len(matches) != 1:
            continue
        lines = text[:matches[0].start()].splitlines()
        if [line.strip() for line in lines[-4:]] == [
            '# This = construction ship',
            '# From = planet OR Astral Rift it is built on',
            '# Fires when construction is complete,',
            '# immediately before station is created',
        ]:
            sources[hook] = ('planet', 'astral_rift')
    return sources


def agreement_country(text, pointers, outputs):
    """Narrow only agreement.target, with the installed subject contract."""
    headers = list(re.finditer(r'(?m)^on_agreement_change_accepted\s*=\s*\{', text))
    if len(headers) != 1:
        return False
    lines = text[:headers[0].start()].splitlines()
    return ([line.strip() for line in lines[-4:]] == [
        '# Fired when a change to an existing subject agreement has been accepted',
        '# This = agreement',
        '# owner = overlord',
        '# target = subject',
    ] and 'agreement' in pointers.get('target', ())
        and outputs.get('target') == 'various'
        and 'agreement' in pointers.get('owner', ())
        and outputs.get('owner') == 'country'
        and pointers.get('overlord') == {'country'}
        and outputs.get('overlord') == 'country')


def stock_templates(folder):
    """Only expand stock parameter blocks fully parsed as assignments."""
    def render(rows):
        for row in rows:
            key, value, _ = row
            yield key
            yield row.operator
            if isinstance(value, list):
                yield '{'
                yield from render(value)
                yield '}'
            else:
                yield value

    native = table(folder)
    result = {}
    for name, body, loc in statements(folder):
        text = native.get(name, '')
        params = set(SUB.findall(text))
        if not params or not isinstance(body, list):
            continue
        # An unsupported construct (e.g. optional parameters or an inline
        # list) must remain unclassified instead of losing part of its rule.
        if '$' in SUB.sub('', text) or any(ch in text for ch in '[]'):
            continue
        if ''.join(render(body)) == ''.join(text.split()):
            result[name] = params, body, loc
    return result


def requires_planet(body):
    """Only direct positive conjuncts count, never OR, NOT or nested scopes."""
    triggers = [row for row in body if row[0] == 'trigger']
    if len(triggers) != 1 or triggers[0].operator != '=' or not isinstance(triggers[0][1], list):
        return False
    return any(row[0] == 'from' and row.operator == '=' and isinstance(row[1], list)
               and any(test[0] == 'is_scope_type' and test.operator == '=' and test[1] == 'planet'
                       for test in row[1])
               for row in triggers[0][1])


def guarded_reply(body, triggers):
    """Accept only a mandatory prefix before any country-specific FROM use."""
    def shape(rows):
        return [(row[0],row.operator,shape(row[1]) if isinstance(row[1],list) else row[1])
                for row in rows]
    if ([k for k,_,_ in body]!=['id','hide_window','is_triggered_only','trigger','immediate']
            or any(row.operator!='=' for row in body)
            or named(body,'is_triggered_only')!='yes'
            or triggers.get('is_scope_type')!={'all'}):
        return False
    return shape(named(body,'trigger')[:3])==[
        ('has_global_flag','=','sh_runtime40_ready'),
        ('exists','=','from'),
        ('from','=',[('is_scope_type','=','country'),
                     ('NOT','=',[('is_same_value','=','root')])])]


def dpe_receivers(profile,mod):
    """Resolve the three foreign dispatches by filename precedence, never by ID alone."""
    providers={}
    requested={'cc_cleanup_events.9997':'pop_group_event',
               'leader.91':'country_event','leader.92':'country_event'}
    for entry in json.loads((profile/'dlc_load.json').read_text())['enabled_mods']:
        if not re.fullmatch(r'mod/[A-Za-z0-9_]+[.]mod',entry):
            raise ValueError('Unexpected local descriptor '+entry)
        desc=profile/entry
        root=desc.with_suffix('')
        if not root.is_dir() or not desc.is_file() or 'replace_path' in source(desc):
            raise ValueError('Review collection paths for '+entry)
        if re.findall(r'(?m)^path\s*=\s*"([^"]+)"',read(desc))!=[entry[:-4]]:
            raise ValueError('Profile descriptor path mismatch '+entry)
        for path in (root/'events').glob('*.txt'):
            providers[path.name]=path
    bridge='sihai_dpe_bridge80.txt'
    if bridge not in providers or providers[bridge].read_bytes()!=(mod/'events'/bridge).read_bytes():
        raise ValueError('Audit the effective DPE bridge from this profile')
    found={}
    for path in providers.values():
        data=source(path)
        if not any(name in data for name in requested):
            continue
        for key,body,depth in blocks(data):
            if depth or not key.endswith('_event'):
                continue
            match=re.match(r'\s*id\s*=\s*([\w.]+)',body)
            if match and match[1] in requested:
                name=match[1]
                if name in found or key!=requested[name]:
                    raise ValueError('Duplicate or wrong DPE receiver '+name)
                found[name]=key
                print('External receiver only:',name,key,path.relative_to(profile))
    if found!=requested:
        raise ValueError('Missing DPE receivers '+str(requested.keys()-found.keys()))
    return found


def score_entries(profile, base):
    """Only the local modifiers on known country scores, never the whole foreign file."""
    from prepare_council46 import policies, DENOUNCE
    from prepare_war94 import GOALS, GATE
    from prepare_subject91 import MERGED, ACTION
    order=json.loads((profile/'dlc_load.json').read_text())['enabled_mods']
    if order[-1]!='mod/sihai_local80.mod':
        raise ValueError('Expected final local scoring provider')
    local=profile/'mod/sihai_local80'
    if 'target country for targeted resolutions' not in read(base/'resolutions/99_README_RESOLUTIONS.txt') or (
            'AI desirability of voting for this law. Scope = Country' not in read(base/'federation_laws/00_example.txt')):
        raise ValueError('Review resolution or federation scoring scope')
    groups=policies()
    if (local/GOALS).is_file():
        gate=next((profile/d[:-4]/GATE for d in reversed(order) if (profile/d[:-4]/GATE).is_file()),None)
        if not gate or 'THIS = attacker, FROM = target' not in read(gate):
            raise ValueError('Review Stellar score context')
        groups[GOALS]={'wg_conquest':[None]}
    if (local/MERGED).is_file() and 'shv91_bid' in source(local/MERGED):
        groups[MERGED]={ACTION:[None]}
        if 'sh97_pair' in source(local/MERGED):
            from prepare_treaties97 import TREATIES, FILE
            from prepare_dpe46 import block, compact
            trade=block(read(local/MERGED),'action_form_commercial_pact')
            accept=compact(block(trade,'ai_acceptance'))
            propose=compact(block(trade,'should_ai_propose'))
            if not ('add=100is_megacorp=yes' in accept
                    and 'sh97_commercial_pact=yesis_megacorp=no' in accept
                    and 'sh97_commercial_pact=yes' in propose and 'is_megacorp=' not in propose
                    and 'is_megacorp=yes' in compact(block(read(local/FILE),'sh97_commercial_pact'))):
                raise ValueError('Merged corporate acceptance must not suppress outbound trade')
            for kind in TREATIES:
                action=block(read(local/MERGED),'action_form_'+kind)
                for score in ('ai_acceptance','should_ai_propose'):
                    checks=compact(block(action,score))
                    expected=2 if kind in ('defensive_pact','non_aggression_pact') else 0
                    if checks.count('sh97_security_caution=')!=expected or checks.count('sh97_caution=')!=2-expected:
                        raise ValueError('Review merged security posture for '+kind+'/'+score)
            groups[MERGED].update({'action_form_'+key:[None]*(6 if key=='defensive_pact' else 7)
                                   for key in TREATIES})
    for path,items in groups.items():
        field='should_ai_propose' if path==MERGED else 'ai_weight'
        seen=set()
        for name,body,_ in statements((local/path).parent, (local/path).name):
            if name not in items:
                continue
            if name in seen or not isinstance(body,list):
                raise ValueError('Invalid local score '+name)
            seen.add(name)
            fields=('ai_acceptance','should_ai_propose') if path==MERGED and name!=ACTION else (field,)
            selected=[row for part in fields for row in named(body,part,[]) if row[0]=='modifier' and
                      any(k.startswith(('sh_','sh79_','shv91_','sh97_')) for k,_,_ in row[1])]
            if len(selected)!=len(items[name]):
                raise ValueError('Review score modifiers for '+name)
            if path.startswith('common/resolutions/') and named(body,'target')!=('yes' if name in DENOUNCE else 'no'):
                raise ValueError('Review resolution target '+name)
            roots=('country','country') if name in DENOUNCE or path in (GOALS,MERGED) else ('country',)
            yield name,selected,roots
        if seen!=items.keys():
            raise ValueError('Missing local scores '+str(items.keys()-seen))


def cco_countries(profile, mod, base, events, pointers, outputs):
    """Resolve only the verified CCO stage receivers in the active collection."""
    stages = {'cco_support.1', 'cco_support.3'}
    if not profile or not any(name.startswith('cco_support.') for name in events):
        return set()
    if not stages <= events.keys():
        raise ValueError('Missing CCO stage receiver')
    providers = {}
    for entry in json.loads((profile/'dlc_load.json').read_text())['enabled_mods']:
        root = (profile/entry).with_suffix('')
        for folder in ('common/espionage_operation_types', 'events'):
            for path in (root/folder).glob('*.txt'):
                providers[folder, path.name] = path
    filename = 'covert_support_events.txt'
    if providers['events', filename].read_bytes() != (mod/'events'/filename).read_bytes():
        raise ValueError('Review effective CCO event file')
    if ('none (spy network target is the target then)' not in read(base/'espionage_operation_types'/'operations.txt')
            or not {'spy_network','espionage_operation'} <= pointers['target']
            or 'espionage_operation' not in pointers['owner'] or outputs['owner'] != 'country'):
        raise ValueError('Review CCO target and owner metadata')
    expected = {'operation_covert_fleet_support', 'operation_covert_fleet_support_ai'}
    found = []
    for (folder, _), path in providers.items():
        if folder != 'common/espionage_operation_types':
            continue
        data = source(path)
        if not re.search(r'\bcco_support\.[13]\b', data):
            continue
        for key, body, depth in blocks(data):
            if depth or (key not in expected and not re.search(r'\bcco_support\.[13]\b', body)):
                continue
            stage_ids = [re.findall(r'\bevent\s*=\s*([\w.]+)', part)
                         for name, part, d in blocks(body) if not d and name == 'stage']
            if (key not in expected or re.findall(r'\btarget\s*=\s*(\w+)', body) != ['none']
                    or stage_ids != [['cco_support.1'], ['cco_support.2'], ['cco_support.3']]
                    or re.findall(r'\bcco_support\.[13]\b',body) != ['cco_support.1','cco_support.3']):
                raise ValueError('Review CCO operation stages '+key)
            found.append(key)
    if sorted(found) != sorted(expected):
        raise ValueError('Missing or duplicate CCO operations')
    def writers(rows, path=()):
        for key, value, _ in rows:
            if isinstance(value,list):
                yield from writers(value,path+(key,))
            elif key in ('save_event_target_as','save_global_event_target_as') and value in targets:
                yield path, key, value
    targets = {'cco_support_sponsor':'owner', 'cco_support_target':'root.target'}
    if any(list(writers([row])) for sub in ('scripted_effects','scripted_triggers')
           for row in statements(mod/'common'/sub)):
        raise ValueError('Additional scripted CCO target writer')
    for name,(kind,body) in events.items():
        actual = list(writers(body))
        if name in stages:
            prefix = ('immediate',) if name == 'cco_support.1' else ('immediate','if')
            if kind != 'espionage_operation' or actual != [
                    (prefix+(scope,), 'save_event_target_as', target) for target,scope in targets.items()]:
                raise ValueError('Review CCO target writers in '+name)
        elif actual:
            raise ValueError('Additional CCO target writer in '+name)
    print('CCO stages 1 and 3: network target and owner are countries')
    return stages


def legacy_flag_reads(mod, absent, defs, readers):
    """Verify historical writers and the surviving read sites, never synthesize a writer."""
    from check_save_surface import baseline, prior_package, PREFIX, code, event_bodies
    old = baseline('7c6bed5', '0.80.14')
    events = event_bodies(old)
    effects = {k:' '.join(body.split()) for path,raw in old.items()
               if path.startswith('common/scripted_effects/')
               for k,body,d in blocks(code(raw)) if not d}
    proven = set()

    def entry(n, effect):
        if effect in defs or effect+' = yes' not in ' '.join(events['sihaiwater.'+str(n)].split()):
            raise ValueError('Review retired entry '+effect)
        return effects[effect]

    def writer(body, scope, name, days):
        if f'set_timed_{scope}_flag = {{ flag = {name} days = {days} }}' not in body:
            raise ValueError('Missing historical writer '+name)
        proven.add((scope,re.sub(r'@.*','@*',name)))

    # Original 0.26 planet lock, before adding a country suffix.
    early = prior_package('SihaiAI-0.26.0-legacy.zip', PREFIX)
    for group in ('strategy','workforce'):
        writer(' '.join(code(early['common/scripted_effects/sihai_'+group+'.txt']).split()),
               'planet','sh_local_rest',3600)

    # A pre-RC32 mining watch may still be delivered to .330/.331. Verify
    # the old writer and let the existing per-file reader check below
    # reject any new dependency on the obsolete 170-day lock.
    writer(effects['sh_watch_shortfall'],'country','sh_ore28_watch',170)

    # The undifferentiated warning can only be consumed to clear old
    # readings. Verify its real writer and constrain the remaining reader.
    writer(effects['sh_mode30_tick'],'country','sh_mode30_low',45)

    # .168 selected the partner, then .396/.484 requested withdrawal.
    # Some current diplomatic predicates still consult these expiring values.
    for stem, number in [('sh_envoy28',396),('sh_flank40',484)]:
        consider = entry(168,stem+'_consider')
        request = entry(number,stem+'_request')
        for name in ('sh_envoy67_window','sh_envoy67_sponsor@ruler','sh_envoy28_open',stem+'_case@prev'):
            writer(consider,'country',name,95)
        writer(request,'country',stem+'_verify@from',15)
        if number == 396:
            writer(consider,'country','sh_envoy28_spy@prev',95)
            writer(request,'country','sh_envoy67_cause@from',15)
            writer(request,'country','sh_envoy28_need@from',210)
            writer(request,'leader','sh_envoy28_requested@root',210)
        else:
            writer(request,'country','sh_flank40_mutual@from',380)
            writer(request,'leader','sh_flank40_request@root',15)

    def development(world,typ,resource):
        if 'sh_dev_begin = { TYPE = '+typ+' PRODUCT = '+resource+' }' not in world:
            raise ValueError('Review development receipt '+typ)
        begin = subst(effects['sh_dev_begin'],dict(TYPE=typ, PRODUCT=resource))
        writer(begin,'carrier','sh_eval_'+typ,570)
        if resource != 'minerals':
            writer(begin,'country','sh_dev_'+resource,570)

    def called(body, effect, args):
        return any(key == effect and args.items() <= dict(re.findall(r'(\w+) = (\w+)',params)).items()
                   for key,params,_ in blocks(body))

    # .166 passed these exact arguments to the old designation templates.
    for selector, jobs in [('sh_choose_industry',('technician','miner','farmer')),
                           ('sh_collective_industry',('technician_drone','mining_drone','agri_drone'))]:
        calls = entry(166,selector)
        for resource,field,designation,job in zip(('energy','minerals','food'),('power','ore','food'),
                                                   ('generator','mining','farming'),jobs):
            types = ['col_'+designation]
            if selector == 'sh_collective_industry':
                types.append('col_wilderness_'+designation)
            for typ in types:
                args = dict(RESOURCE=resource, FIELD='sh_field_'+field, TYPE=typ, JOB=job)
                if not called(calls,'sh_specialise_world',args):
                    raise ValueError('Review legacy designation '+typ)
                world = subst(effects['sh_specialise_world'],args)
                writer(world,'planet','sh_field_'+field,210)
                writer(world,'planet','sh_specialist@root',210)
                if 'sh_crew31_start = { JOB = '+job+' }' not in world:
                    raise ValueError('Review old crew '+job)
                writer(subst(effects['sh_crew31_start'],args),'carrier','sh_crew31_'+job,570)
                if typ != 'col_mining':
                    development(world,typ,resource)
    factory = dict(PRODUCT='consumer_goods', TYPE='col_factory', FIELD='sh_industry_goods')
    if not called(effects['sh_choose_industry'],'sh_redirect_world',factory):
        raise ValueError('Review factory designation')
    world = subst(effects['sh_redirect_world'],factory)
    writer(world,'planet',factory['FIELD'],260)
    development(world,factory['TYPE'],factory['PRODUCT'])

    # Match the file, enclosing script/event, scope and literal (including
    # @FROM vs @PREV). A new reader of an old flag needs its own review.
    def sites(text):
        result = Counter()
        for key,body,d in blocks(text):
            if d:
                continue
            if key.endswith('_event'):
                key = re.search(r'\bid\s*=\s*([\w.]+)',body)[1]
            for scope,raw in re.findall(r'\bhas_(\w+)_flag\s*=\s*([\w@$.]+)',body):
                family = scope,re.sub(r'@.*','@*',raw)
                if family in proven:
                    result[key,scope,raw] += 1
        return result

    for rel in ('events','common/scripted_effects','common/scripted_triggers'):
        for path in (mod/rel).glob('*.txt'):
            now = sites(source(path))
            if now:
                additions = now - sites(code(old.get(rel+'/'+path.name,b'')))
                if additions:
                    raise ValueError('New reader of retired flags '+path.name+' '+str(additions))
    for flag in sorted(proven & absent):
        if not readers[flag] or any(re.sub(r'@.*','@*',raw) != flag[1] or
                not file.startswith(('events/','scripted_triggers/','scripted_effects/'))
                for raw,file in readers[flag]):
            raise ValueError('Unverified legacy flag reference '+str(flag))
        print('Historical timed writer only:',*flag)
    return proven & absent


def watch_interfaces(mod, collection):
    """Check the optional operation callbacks against the core's bilateral markers."""
    delivered = collection or (mod if (mod/'events/sihai_operation92.txt').is_file() else None)
    folder = delivered/'events' if delivered else DEFAULT.parents[1]/'integrations/local_templates'
    events = list(statements(folder, 'sihai_operation92.txt'))

    def at(rows, *keys):
        for key in keys:
            rows = next((row[1] for row in rows if row[0] == key and row.operator == '='), [])
        return rows

    def immediate(kind, number):
        body, = [rows for key, rows, _ in events if key == kind
                 and named(rows, 'id') == 'sihaioperation92.'+str(number)]
        return at(body, 'immediate')

    peer = 'root.spynetwork.target'
    linked = at(immediate('espionage_operation_event', 1), 'if')
    gap, = [rows for key, rows, _ in linked if key == 'if'
            and named(rows, 'set_espionage_operation_flag') == 'sh120_gap@'+peer]
    watch, = [rows for key, rows, _ in gap if key == 'if'
              and at(rows, 'limit', 'spynetwork', 'sh166_verify') == 'yes']
    named_question, = [rows for key, rows, _ in linked if key == 'if'
                       and named(rows, 'set_espionage_operation_flag') == 'sh188_peer@'+peer]
    contact = at(gap, 'if', 'owner', 'if')
    if (at(linked, 'limit', 'sh86_link') != 'yes'
            or at(gap, 'limit', 'has_espionage_type') != 'operation_gather_information'
            or at(contact, 'limit', 'sh_observer28_pair', 'PEER') != peer
            or at(watch, 'limit', 'has_espionage_operation_flag') != 'sh120_owner@root.owner'
            or [row[1] for row in at(watch, 'limit', 'owner') if row[0] == 'has_country_flag']
               != ['sh166_blind@'+peer, 'sh120_contact@'+peer]
            or at(named_question, 'limit', 'owner', 'sh_observer28_pair', 'PEER') != peer):
        raise ValueError('Review WATCH operation owner and peer guards')
    unknown = at(immediate('country_event', 4), 'else_if')
    dry = at(unknown, 'if')
    fleet = at(unknown, 'limit', 'NOT', 'sh_trend_fresh')
    if (at(fleet, 'PEER') != 'from' or at(fleet, 'INTEL') != 'relative_fleet'
            or at(dry, 'limit', 'has_country_flag') != 'sh189_follow@from'
            or at(dry, 'limit', 'is_neighbor_of') != 'from'
            or at(dry, 'limit', 'NOR', 'has_country_flag') != 'sh130_pause_fleet@from'):
        raise ValueError('Review consumed WATCH and existing fleet pause for the same peer')
    writers = set()
    for rows, flag, target, days in (
            (contact, 'sh120_contact', peer, '1804'),
            (at(watch, 'owner'), 'sh166_asked', peer, '540'),
            (at(watch, 'owner'), 'sh189_follow', peer, '1804'),
            (at(named_question, 'owner'), 'sh188_contact', peer, '1804'),
            (at(immediate('country_event', 2), 'else', 'if'), 'sh79_defer', 'from', '540'),
            (dry, 'sh130_pause_fleet', 'from', '540'),
            (at(immediate('country_event', 6), 'else', 'if'), 'sh130_pause_fleet', 'from', '540')):
        stamps = [row[1] for row in rows if row[0] == 'set_timed_country_flag'
                  and at(row[1], 'flag') == flag+'@'+target]
        if len(stamps) != 1 or len(stamps[0]) != 2 or at(stamps[0], 'days') != days:
            raise ValueError('Review optional operation writer '+flag)
        writers.add(('country', flag+'@*'))
    report = at(immediate('country_event', 4), 'else')
    marker = at(report, 'if')
    if (not report or report[0][0] != 'if' or len(marker) != 2 or len(at(marker, 'limit')) != 1
            or at(marker, 'limit', 'sh205_earlier_report') != 'yes' or at(marker, 'log') != 'Q'
            or [(row[0], row.operator, row[1]) for row in report[1:3]] != [
                ('sh_assess_visible', '=', 'yes'), ('sh166_report', '=', 'yes')]):
        raise ValueError('Review fresh assessment and warning order')

    # Without the adapter the core exports this trigger but never calls it.
    # For a delivered profile verify the actual network-to-owner binding too.
    triggers = (delivered or mod)/'common/scripted_triggers'
    live, = [b for k,b,_ in statements(triggers, 'sihai_warning166.txt') if k == 'sh166_watch_live']
    roles = at(live, '$PEER$', 'if', 'OR')
    human, ai = [body for key,body,_ in roles if key == 'AND']
    if (at(human, 'is_ai') != 'no' or at(ai, 'is_ai') != 'yes'
            or at(human, 'prev', 'has_country_flag') != 'sh166_human@prev'
            or at(ai, 'prev', 'NOT', 'has_country_flag') != 'sh166_human@prev'):
        raise ValueError('Review WATCH controller reads')
    if delivered:
        verify, = [b for k,b,_ in statements(triggers, 'sihai_partner79.txt') if k == 'sh166_verify']
        if at(verify, 'owner', 'sh166_watch_live', 'PEER') != 'prev.target':
            raise ValueError('Review WATCH network binding')
    return writers


def prior_domestic_reads(mod, missing, readers):
    """Match old, time-bounded project references against the actual RC31 code.

    A reader is not a live signal. A new consumer, changed scope/owner or
    new name must not silently inherit any of these historical exceptions.
    """
    from check_save_surface import baseline, code, SITE_IDS, check_site_cleanup
    live = {f.relative_to(mod).as_posix():f.read_bytes() for rel in ('events','common/scripted_effects')
            for f in (mod/rel).glob('sihai*.txt')}
    current_events = {match[1]:body for path,raw in live.items() if path.startswith('events/')
                      for key,body,d in blocks(code(raw)) if not d and key.endswith('_event')
                      and (match := re.search(r'\bid\s*=\s*(sihaiwater\.\d+)\b',body))}
    check_site_cleanup(current_events, '\n'.join(code(raw) for raw in live.values()),
                       {key:body for path,raw in live.items() if path.startswith('common/')
                        for key,body,d in blocks(code(raw)) if not d})
    old = baseline('0cb92be', '1.1.0')
    prior = {name:code(data) for name,data in old.items()}
    goods = 'energy minerals food consumer_goods alloys'.split()
    jobs = 'technician miner farmer artisan foundry'.split()
    eligible = {
        'carrier': set(('booking@* cap28_site@* dev_site@* order58_site@* site74_weak@* '
                        'site_busy site_unclear').split()) |
            {'new_district_'+key+'@*' for key in
             'farming generator hollow_mountains mining orchard_forests photosynthesis_fields'.split()},
        'country': set(('build_valid cap28_factory_window cap28_foundry_window cap28_lab_window '
                        'dev_alloys dev_grant dev_live dev_minerals dev_research home_test '
                        'invested local_lock local_window orbital_window project_lock site_test '
                        'task290_jobs').split()) |
            {'input38_'+key for key in 'consumer_goods edge energy exchange home hulls lab minerals organics retry'.split()},
        'planet': set(('jobs42_busy jobs47_idle@* jobs47_pending jobs60_due@* jobs72_fresh@* '
                       'jobs72_window staff28_wait@*').split()) |
            {prefix+name+'@*' for prefix, group in (('j31_retry_',jobs), ('j31_short_',goods),
               ('jobs42_need_',jobs), ('jobs66_shift_',goods), ('staff68_weak_',jobs)) for name in group}
    }
    possible = {(scope,'sh_'+key) for scope,flags in eligible.items() for key in flags} & missing
    source_text = '\n'.join(prior.values())
    declared = set()
    for scope,raw in re.findall(r'\bset_timed_(\w+)_flag\s*=\s*\{\s*flag\s*=\s*([\w@$.]+)\s+days\s*=\s*\d+',source_text):
        key = re.sub(r'@.*','@*',raw)
        slots = SUB.findall(key)
        if not slots:
            declared.add((scope,key))
        elif len(slots)==1:
            arg = slots[0]
            for value in set(re.findall(r'\b'+arg+r'\s*=\s*(\w+)\b',source_text)):
                declared.add((scope,subst(key,{arg:value})))
    def sites(data,kind,raw,ident):
        hits = Counter()
        for key,body,d in blocks(data):
            if d: continue
            if key.endswith('_event'):
                key = re.search(r'\bid\s*=\s*([\w.]+)',body)[1]
            if raw:
                pattern = r'\bhas_'+kind+'_flag\s*=\s*'+re.escape(raw)+r'(?=\s|\})'
            else:
                pattern = r'\btimed_flag_days_left\s*=\s*\{\s*flag\s*=\s*'+re.escape(ident)+r'(?=\s|\})'
                if ident=='sh_local_lock':
                    pattern += r'|\btimed_flag_days_left\s*=\s*\{\s*flag\s*=\s*\$LOCK\$'
            hits[key] += len(re.findall(pattern,body))
        return hits
    def without_diagnostics(name):
        text = source(mod/name)
        if name not in ('events/sihai_refit.txt','events/sihai.txt') or not (mod/'events/sihai_observe158.txt').exists():
            return text
        # The observer copies the same blocker into a log-only branch.
        # Exclude only those specific conditional diagnostics, never effects.
        rendered = read(mod/name)
        for key,body,d in blocks(rendered):
            if key not in ('if','else_if') or 'has_country_flag = sh_invested' not in body:
                continue
            if re.fullmatch(r'\s*limit\s*=\s*\{.*\}\s*log\s*=\s*"SIHAI(?:137 DEFER committed|147 WINDOW [a-z_]*occupied) [^"]+"\s*',body,re.S):
                if [k for k,_,depth in blocks(body) if depth==0] == ['limit']:
                    rendered = rendered.replace(body,body.replace('has_country_flag = sh_invested','always = no'))
        return re.sub(r'"[^"\n]*"|#[^\n]*', ' ',rendered)
    for flag in possible:
        if flag not in declared or not readers.get(flag):
            raise ValueError('No earlier timed project tag: '+str(flag))
        for raw,file in readers[flag]:
            name = file if file.startswith('events/') else 'common/'+file
            if name not in prior:
                raise ValueError('Unverified historical tag in '+file+' '+str(flag))
            current = sites(without_diagnostics(name),flag[0],raw,flag[1])
            if not sum(sites(source(mod/name),flag[0],raw,flag[1]).values()) or set(current-sites(prior[name],flag[0],raw,flag[1]))-SITE_IDS:
                raise ValueError('New dependency on retired project: '+str((flag,file,raw)))
    print('RC31 timed project flags with legacy readers only:',len(possible))
    return possible


def check_delegation(folder):
    """The engine may still deserialize these events. No new deliveries."""
    retired = {44,45,46,47,60,61,62,167,194,232,260,261,262,330,331,332,380,381,382,383,385,386,394,395,
               431,439,495,496,512,513,7237}
    writes = re.compile(r'\b(?:set_colony_type|check_planet_employment|assign_leader|'
                        r'unassign_leader|add_building|add_district)\s*=')
    mentions = Counter()
    for path in folder.rglob('sihai*.txt'):
        body = source(path)
        if match := writes.search(body):
            raise ValueError('Local execution belongs to the engine: '+path.name+' '+match[0])
        mentions.update(int(n) for n in re.findall(r'\bsihaiwater\.(\d+)\b',body) if int(n) in retired)
    if mentions != Counter(retired):
        raise ValueError('Review missing legacy events or renewed dispatch: '+repr(mentions))
    print('Checked',len(retired),'retired callbacks and local execution boundary.')


def check_scopes(mod, docs, base, profile=None, collection=None, *, observer=False):
    check_delegation(mod)
    if collection:
        check_delegation(collection)
    external=dpe_receivers(profile,mod) if profile else {}
    common=mod/'common'
    triggers,_=metadata(docs/'triggers.log')
    effects,_=metadata(docs/'effects.log')
    pointers,outputs=metadata(docs/'scopes.log')
    defs={k:b for sub in ['scripted_triggers','scripted_effects']
          for k,b,_ in statements(common/sub)}
    stock = stock_templates(base/'scripted_triggers')
    expanded = set()
    if effects.get('system_event') != {'galactic_object'}:
        raise ValueError('Review system event root type')
    events={}
    for kind,body,loc in statements(mod/'events'):
        if not kind.endswith('_event') and kind!='event':
            continue
        name=named(body,'id')
        if not name or name in events:
            raise ValueError('Missing or duplicate event ID '+name+' at '+str(loc))
        typ='galactic_object' if kind=='system_event' else 'none' if kind=='event' else kind.removesuffix('_event')
        events[name]=(typ,body)
    # A valid country scope does not make an effect a valid condition.
    # Check the role at the definition and use, before applying any scopes.
    side_issues=set()
    roles=0
    conditions = set(triggers) | set(stock) | {k for k,_,_ in statements(common/'scripted_triggers')}
    changes = set(effects) | {k for k,_,_ in statements(common/'scripted_effects')}

    documented = conditions | changes

    def check_role(rows,role):
        nonlocal roles
        for key,rhs,loc in rows:
            child=role
            if key in ('trigger','abort_trigger','pre_triggers','limit','potential','allow',
                       'ai_chance','modifier','weight','network_weight','strategy_weight','fail_trigger'):
                child='condition'
            elif key in ('immediate','abort_effect','option','after','hidden_effect','effect'):
                child='effect'
            elif key in ('if','else_if','else','OR','AND','NOT','NAND','NOR','random_list'):
                pass
            elif key in outputs and isinstance(rhs,list):
                pass
            elif role and key in documented:
                roles+=1
                proper=conditions if role=='condition' else changes
                if key not in proper:
                    side_issues.add((loc,key,role))
                if key not in ITER and key not in ('pop_amount_percentage','random'):
                    continue  # Fields inside an action are its own data.
            if isinstance(rhs,list):
                check_role(rhs,child)

    scores=list(score_entries(profile,base)) if profile else []
    for name,rows,_ in scores:
        for row in rows:
            for key,_,_ in row[1]:
                if key.startswith(('sh_','sh79_','shv91_','sh97_')) and key not in conditions:
                    raise ValueError('Unknown score trigger '+key+' in '+name)
        check_role(rows,'condition')
    for sub,role in [('scripted_triggers','condition'),('scripted_effects','effect'),
                     ('ai_budget',None),('economic_plans',None),('decisions',None),('game_rules','condition'),
                     ('ai_espionage/operations',None),('ai_espionage/spynetworks',None)]:
        for _,body,_ in statements(common/sub):
            if isinstance(body,list):
                check_role(body,role)
    for _,body in events.values():
        check_role(body,None)
    for (file,line),key,role in sorted(side_issues):
        print('Review command role:',file,line,key,'used as',role)
    print('Command roles examined:',roles,'conflicts:',len(side_issues))
    work=deque()
    stations=station_sources(base)
    on_actions=read(base/'on_actions'/'00_on_actions.txt')
    subject_target = agreement_country(on_actions, pointers, outputs)
    print('Subject agreement target:', 'country' if subject_target else 'unconfirmed')
    for hook in ('on_entering_system_fleet','on_leaving_system_fleet'):
        if not re.search(r'(?m)^# Scope = Fleet\s*^# From = System\s*^'+hook+r'\s*=\s*\{',on_actions):
            raise ValueError('Check fleet/system callback signature: '+hook)
    # Verify the global observer's counter holder against its creation site.
    targets = {}
    targets['event_target:sh229_peer']='country'
    for name in ('sh234_boat','sh234_chosen'):
        targets['event_target:'+name]='fleet'
    for actor in ('root','this','from.controller'):
        targets['event_target:sh234_fleet@'+actor]='fleet'
        targets['event_target:sh234_site@'+actor]='galactic_object'
    for flag in ('cooldown','reserved','blocked','no_body'):
        targets['event_target:sh234_'+flag]='galactic_object'
    for name in ('sh234_prospect','sh234_plain_post','sh234_plain_claim',
                 'sh234_first_post','sh234_first_claim','sh234_other_post','sh234_other_claim'):
        targets['event_target:'+name]='galactic_object'
    for name in ('sh230_post', 'sh230_claim', 'sh232_site@root', 'sh232_site@this', 'sh245_post@this',
                 'sh232_other@root', 'sh232_other@this'):
        targets['event_target:'+name]='galactic_object'
    if 'shpersona228.1' in events:
        for name in ('persona_peer','militarist','pacifist','memory_actor','memory_peer',
                     'intel_actor','intel_peer','intel_other'):
            targets['event_target:sh228_'+name]='country'
    cco = cco_countries(profile,mod,base,events,pointers,outputs)
    if cco:
        targets.update({'event_target:cco_support_sponsor':'country','event_target:cco_support_target':'country'})
    if 'origin.5730' in events:
        # Scope only. A missing recipient still needs live guards at transfer.
        def splinter_writers(rows, path=()):
            for key,value,_ in rows:
                if isinstance(value,list):
                    yield from splinter_writers(value,path+(key,))
                elif key == 'save_event_target_as' and value == 'current_splinter':
                    yield path
        kind, body = events['origin.5730']
        systems = ('immediate','every_system_within_border')
        if (kind != 'country' or list(splinter_writers(body)) != [
                systems+('root',), systems+('random_system_planet','create_country','effect')]
                or any(list(splinter_writers(other)) for name,(_,other) in events.items()
                       if name != 'origin.5730')
                or 'effect = { <effects executed on country scope> }' not in source(docs/'effects.log')):
            raise ValueError('Review Fiefdom country target writers')
        targets['event_target:current_splinter']='country'
    if any(name.startswith('sihaiobs.') for name in events):
        startup=source(base.parent/'events'/'game_start.txt')
        candidates=[b for k,b,_ in blocks(startup) if k=='create_country' and
                    re.search(r'\bsave_global_event_target_as\s*=\s*global_event_country\b',b)]
        if len(candidates) != 1 or not re.search(r'\btype\s*=\s*global_event\b',candidates[0]):
            raise ValueError('Review the observer counter holder')
        targets['event_target:global_event_country']='country'
    for file in sorted((common/'on_actions').glob('*.txt')):
        for hook,b,d in blocks(source(file)):
            if not d:
                for name in re.findall(r'\b(?:sihaiwater|sihaiobs|sihaicovert|sihaicouncil|sihaistellar|sihaivassals|sihaimask|sihaipolitics|sihailoss|sihaisubject89|sihaidpe80|sihainetwork112|sihaiindirect109|sihaiobserve136|sihaiobserve158|sihaiobserve160|sihaiobserve163|shpersona228|shmemory228|sihaiscenariointel228)\.\d+',b):
                    # 4.6.2 actually delivered a ship in the 0.28.32 live run.
                    # Check that contract as well as the fleet in the vanilla comment.
                    if hook == 'on_system_survey':
                        work.append((name, ('galactic_object','ship')))
                        print(hook,name,'FROMFROM ship + fleet')
                    if hook == 'on_building_starbase_outpost':
                        check_outpost_scope(events[name][1])
                    if hook not in STATION_HOOKS:
                        work.append((name,HOOKS.get(hook,())))
                        continue
                    # Infer only simple direct event registrations, preserving
                    # unknown inputs for other forms or undocumented contracts.
                    direct = re.fullmatch(r'\s*events\s*=\s*\{(?:\s*sihaiwater\.\d+\s*)+\}\s*', b)
                    if hook not in stations or not direct or events[name][0] != 'ship':
                        print('Unknown station FROM contract or registration:',hook,name)
                        work.append((name,()))
                        continue
                    print(hook,name,'FROM', ' or '.join(stations[hook]),
                          'guarded effects: planet' if requires_planet(events[name][1]) else 'no narrowing')
                    work.append((name,(stations[hook],)))
    checked=set()
    calls=set()
    problems={}
    unresolved=set()
    sites=set()
    untyped=set()
    unknown_paths={}
    written=set()
    used_flags=set()
    readers={}
    dynamic=set()
    flag_command=re.compile(r'(set|has)_(?:timed_)?(\w+)_flag')


    def family(literal,args):
        key,marked,_=subst(literal,args).partition('@')
        return key+('@*' if marked else '')

    def inspect(key,typ,allowed,loc,origin):
        if not allowed:
            return
        if typ in ('?', 'various'):
            untyped.add((key,loc))
            unknown_paths.setdefault(origin.split(" / ",1)[0],set()).add((key,loc))
            return
        sites.add((key,loc,typ))
        possible = {'planet','ship','colony'} if typ=='carrier' else {typ}
        if 'all' not in allowed and possible.isdisjoint(allowed):
            problems.setdefault((loc,key,typ), (origin,' '.join(sorted(allowed))))

    def walk(rows, stack, roots, args, origin, parent):
        current=stack[0]

        def pointer(path,loc):
            if path in targets:
                return targets[path]
            typ=current
            for i,part in enumerate(path.split('.')):
                if part in targets:
                    typ=targets[part]
                elif part=='root':
                    typ=roots[0]
                elif re.fullmatch(r'(from)+',part):
                    n=len(part)//4
                    typ=roots[n] if n<len(roots) else '?'
                elif re.fullmatch(r'(prev)+',part):
                    n=len(part)//4
                    typ=stack[n] if n<len(stack) else '?'
                elif part=='this':
                    typ=current
                elif part in outputs:
                    inspect(part,typ,pointers.get(part),loc,origin)
                    # scopes.log specifies a country for a spy network's target.
                    # A particular operation may target something different.
                    if (path == 'root.target' and part == 'target' and typ == 'espionage_operation'
                            and origin in cco):
                        typ = 'country'
                    elif part == 'target' and (typ == 'spy_network' or (typ == 'agreement' and subject_target)):
                        typ = 'country'
                    else:
                        typ = outputs[part]
                else:
                    return '?'
            return typ

        for raw,rhs,loc in rows:
            key=subst(raw,args)
            if re.fullmatch(r'(?:FROM)+',key):
                key=key.lower()
            group=isinstance(rhs,list)
            if key=='save_event_target_as' and not group:
                dest='event_target:'+subst(rhs,args)
                if dest in targets and current!=targets[dest]:
                    raise ValueError('Review target scope '+dest+' in '+origin)
            # Compare the declared flag family only. Dynamic object identity
            # and the overlap of two time windows require live observations.
            signal=flag_command.fullmatch(key)
            if signal:
                literal=named(rhs,'flag') if group else rhs
                label=family(literal,args)
                if '$' in label:
                    dynamic.add(label)
                elif re.match(r'sh(?:v?\d+)?_',label):
                    bucket=written if signal[1]=='set' else used_flags
                    bucket.add((signal[2],label))
                    if signal[1]=='has':
                        readers.setdefault((signal[2],label),set()).add((literal,loc[0]))
            if key=='timed_flag_days_left' and group:
                label=family(named(rhs,'flag'),args)
                if re.match(r'sh(?:v?\d+)?_',label):
                    # Match the engine's set_timed_star_flag and
                    # set_timed_spynetwork_flag naming for these two scopes.
                    flag_scope = {'galactic_object':'star','spy_network':'spynetwork'}.get(current,current)
                    used_flags.add((flag_scope,label))
                    readers.setdefault((flag_scope,label),set()).add(('',loc[0]))
            if key=='queue_actions' and group:
                # Only the postwar singleton may ask to join the exact
                # fleet on the previous scope. No move/clear operation.
                if not (loc[0]=='events/sihai_refit.txt' and current=='fleet'
                        and parent=='from' and pointer('from',loc)=='fleet'
                        and pointer('prev',loc)=='fleet' and roots[0]=='country'
                        and len(rhs)==1 and rhs[0][0]=='merge_fleet'
                        and rhs[0].operator=='=' and isinstance(rhs[0][1],list)
                        and len(rhs[0][1])==1 and rhs[0][1][0][0]=='target'
                        and rhs[0][1][0].operator=='=' and rhs[0][1][0][1]=='prev'):
                    raise ValueError('Unexpected fleet action, scope or destination at '+str(loc))
            if key in defs or (group and key in stock):
                if key in defs:
                    body = defs[key]
                else:
                    params, body, definition = stock[key]
                    if (len(rhs) != len(params) or {k for k,_,_ in rhs} != params
                            or any(row.operator != '=' or not isinstance(row[1], str)
                                   or not re.fullmatch(r'\w+', subst(row[1], args)) for row in rhs)):
                        unresolved.add(key)
                        continue
                    if key not in expanded:
                        expanded.add(key)
                        print('Inspect stock trigger:', key, *definition)
                nested={k:subst(v,args) for k,v,_ in rhs} if group else {}
                tag=key,stack,roots,tuple(sorted(nested.items()))
                if tag not in calls:
                    calls.add(tag)
                    walk(body,stack,roots,nested,origin+' / '+key,key)
                continue
            if key.endswith('_event') and group and key in effects:
                inspect(key,current,effects[key],loc,origin)
                target=subst(named(rhs,'id'),args)
                env=named(rhs,'scopes',[])
                values=tuple(pointer(subst(named(env,'from'*n),args),loc) for n in range(1,5)
                             if named(env,'from'*n))
                if target in events:
                    work.append((target,values))
                elif target in external and loc[0]=='events/sihai_dpe_bridge80.txt':
                    if key!=external[target]:
                        raise ValueError('Invalid DPE call at '+str(loc))
                elif target:
                    raise ValueError('Unresolved local event at '+str(loc)+': '+target)
                continue
            if key.isdigit() and group and parent!='random_list':
                raise ValueError('Weight outside random_list: '+str(loc))
            if key in ITER and group:
                inspect(key,current,triggers.get(key,effects.get(key)),loc,origin)
                walk(rhs,(ITER[key],)+stack[:4],roots,args,origin,key)
                continue
            if group and (key in targets or key.split('.')[0] in outputs or
                          re.fullmatch(r'(?:root|this|(?:from)+|(?:prev)+)(?:\.\w+)*',key)):
                walk(rhs,(pointer(key,loc),)+stack[:4],roots,args,origin,key)
                continue
            if key=='exists' and not group:
                pointer(subst(rhs,args),loc)
            if key in triggers or key in effects:
                inspect(key,current,triggers.get(key,set()) | effects.get(key,set()),loc,origin)
            if not group:
                continue
            if key in ('AND','NOT','OR','NOR','NAND','if','else','else_if','trigger',
                       'limit','modifier','potential','abort_trigger','abort_effect','triggered_desc',
                       'immediate','option','hidden_effect','random_list','pre_triggers','desc',
                       'weights','weight','ai_chance','after','fail_trigger','subplan',
                       'allow','strategy_weight','network_weight','effect','custom_tooltip','ai_weight') or key.isdigit():
                walk(rhs,stack,roots,args,origin,key)
            elif key in ('desired_min','desired_max','focus') and all(
                    re.fullmatch(r'\d+(?:\.\d+)?',str(v)) for _,v,_ in rhs):
                continue  # Numeric resource goals in the current economic data.
            elif key not in triggers and key not in effects:
                unresolved.add(key)

    if profile and 'sihaiindirect109.1' in events:
        # Audit actual on_create sites, not a synthetic flag declaration.
        # Only parse the two final providers with the operation scope.
        files = {}
        for descriptor in json.loads((profile/'dlc_load.json').read_text())['enabled_mods']:
            folder=(profile/descriptor).with_suffix('')/'common/espionage_operation_types'
            for path in folder.glob('*.txt'):
                files[path.name] = path
        matches=set()
        for path in files.values():
            if 'sh109_observed' not in source(path):
                continue
            for op,body,_ in statements(path.parent,path.name):
                if isinstance(body,str):
                    continue  # script constants outside operation definitions
                for row in named(body,'on_create',[]):
                    if row[0]!='if' or named(row[1],'set_espionage_operation_flag')!='sh109_observed':
                        continue
                    if op in matches or named(named(named(row[1],'limit',[]),'owner',[]),'sh_mask80_ready')!='yes':
                        raise ValueError('Review indirect operation scope '+op)
                    matches.add(op)
                    walk([row],('espionage_operation',),('espionage_operation',),{},op,'on_create')
        if matches!={'operation_arm_privateers','operation_covert_fleet_support_ai'}:
            raise ValueError('Missing or unexpected indirect action receipt '+repr(matches))
    for name,rows,roots in scores:
        walk(rows,('country',),roots,{},name,'modifier')
    if scores:
        print('Local score inputs:',len(scores),'objects,',sum(len(rows) for _,rows,_ in scores),'modifiers')
    for sub in ('ai_budget','economic_plans','game_rules','ai_espionage/operations','ai_espionage/spynetworks'):
        for key,body,loc in statements(common/sub):
            if sub == 'game_rules' and key not in ('ai_will_join_offensive_wars','ai_will_leave_wars'):
                raise ValueError(f'Check scope of new game rule {key}')
            for row in body:
                if sub.endswith('spynetworks') and row[0] not in ('network_weight','strategy_weight'):
                    continue
                typ='spy_network' if sub.endswith('operations') or row[0]=='network_weight' else 'country'
                walk([row],(typ,),(typ,),{},key,key)
    # Only these two manual capital decisions have this planet/FROM contract.
    manual = {'decision_sihai_resync':None,'decision_sihai_inbox':'sihaiwater.420', 'decision_sihai_journal':'sihaiwater.560'}
    seen = set()
    def decision_shape(rows):
        return [(k,row.operator,decision_shape(v) if isinstance(v,list) else v)
                for row in rows for k,v,_ in (row,)]
    for key,body,loc in statements(common/'decisions'):
        if key not in manual or key in seen:
            raise ValueError('Unknown or duplicate decision scope at '+str(loc))
        seen.add(key)
        if key == 'decision_sihai_resync':
            walk(body,('planet',),('planet','country'),{},key,key)
            continue
        ready = ('has_global_flag','=','sh_runtime40_ready')
        capital = ('sh_inbox28_capital','=','yes')
        safe = ('sh_inbox28_safe','=','yes')
        extra = [('owner','=',[('sh_journal39_available','=','yes')])] if key=='decision_sihai_journal' else []
        dispatch = ('owner','=',[('country_event','=',[('id','=',manual[key])])])
        branch = [('limit','=',[ready,capital,safe]+extra),dispatch]
        expected = [('owned_planets_only','=','yes'), ('icon','=','decision_resources'),
                    ('potential','=',[ready,capital]+extra),
                    ('allow','=',[ready,('custom_tooltip','=',[('fail_text','=','SIHAI_INBOX_BLOCKED'),safe])]),
                    ('effect','=',[('hidden_effect','=',[('if','=',branch)])]),
                    ('ai_weight','=',[('weight','=','0')])]
        if decision_shape(body)!=expected:
            raise ValueError('Manual decision contract changed at '+str(loc))
        walk(body,('planet',),('planet','country'),{},key,key)
    if seen != manual.keys():
        raise ValueError('Missing manual decisions: '+str(sorted(manual.keys()-seen)))
    # The only producer of civil and military plans is the scheduled
    # country pulse. Never bind this graph to the player's UI selection.
    pulses=[(hook,name) for file in (common/'on_actions').glob('*.txt')
            for hook,b,d in blocks(source(file)) if not d
            for name in re.findall(r'\bsihaiwater\.(?:125|710[012]|711[02]|7237)\b',b)]
    if pulses != [('on_monthly_pulse_country','sihaiwater.7100')]:
        raise ValueError('Unexpected strategy entry points: '+repr(pulses))
    for n in (125,7100,7101,7102,7110,7112):
        if events['sihaiwater.'+str(n)][0]!='country':
            raise ValueError('Plan must run on a country: '+str(n))
    if events['sihaiwater.7237'][0]!='planet':
        raise ValueError('Legacy employment cleanup needs the original planet')
    # Queued 0.80.14 (7c6bed5) calls retain their original scopes.
    # scripted_effects/sihai_{strategy:144,workforce:57,development:113,
    # extraction:83/86}.txt send .167/.194/.232/.332/.431 to planets
    # with FROM = the country ROOT. events/sihai_extraction.txt:179
    # forwards that same FROM from .431 to .439. Conversely the planet
    # event .496 (events/sihai_orders.txt:161) sends .512 to its country
    # with FROM = the planet ROOT. These old receivers have no new sender.
    # sihai_envoy.txt: random_envoy -> envoy_location_country -> ROOT
    # passes PREV (country), PREVPREV (leader) to .396/.484. Their requests
    # forward both to .397/.485. Only .486 drops the leader.
    for number,kind,env in [(n,'planet',('country',)) for n in (167,194,232,332,431,439)] + [
                            (512,'country',('planet',)), (397,'country',('country','leader')),
                            (398,'country',('country','leader')), (485,'country',('country','leader')),
                            (486,'country',('country',))]:
        name = 'sihaiwater.'+str(number)
        if events[name][0] != kind:
            raise ValueError('Changed legacy callback type '+name)
        work.append((name,env))
        print('Historical 0.80.14 callback:',name,kind,'FROM chain',env)
    # Follow explicitly typed event edges only. A callback missing FROM data
    # cannot establish what object will be present during gameplay.
    if collection is None and 'sh195_filled' in defs:
        # The core exports this country effect to the generated market.
        # Check its declared input here. The collection pass additionally
        # verifies the actual caller and its payment receipt.
        walk(defs['sh195_filled'], ('country',), ('country',), {},
             'market callback contract','sh195_filled')
    for pending in (work,deque((k,()) for k in events)):
        if pending is not work:
            work.extend((k,env) for k,env in pending if not any(n==k for n,_ in checked))
        while work:
            name,env=work.popleft()
            if (name,env) in checked:
                continue
            checked.add((name,env))
            kind,body=events[name]
            if name=='sihaiwater.312' and not env:
                if kind!='country' or not guarded_reply(body,triggers):
                    raise ValueError('Legacy mineral reply lacks a mandatory FROM country guard')
                print('Guarded legacy receiver:',name,'FROM country only after explicit type check')
                # No sender is assumed for an old save. Check the runtime
                # precondition above, then the surviving country path.
                env=('country',)
            # The trigger itself is checked for BOTH inputs. Only effects
            # after a mandatory planet test are unreachable for a rift.
            if env and isinstance(env[0],tuple):
                guarded=requires_planet(body)
                for row in body:
                    inputs=env[0]
                    if guarded and row[0] in ('immediate','option','after'):
                        inputs=('planet',)
                    for typ in inputs:
                        walk([row],(kind,),(kind,typ),{},name,name)
            else:
                walk(body,(kind,),(kind,)+env,{},name,name)
    print('Event definitions:',len(events),'documented command/site/type combinations:',len(sites))
    print('Without a known input type:',len(untyped),'unclassified blocks:',sorted(unresolved))
    for entry,items in sorted(unknown_paths.items()):
        print('Unconfirmed entry:',entry,len(items),'sites')
    for key,(file,line) in sorted(untyped):
        print('Unknown source type:',file,line,key)
    for (loc,key,typ),(origin,allowed) in sorted(problems.items()):
        print('%s:%d'%loc,key,typ,'expected',allowed,'at',origin)
    print('Scope mismatches requiring review:',len(problems))
    # Local test presets can also assign country flags on generation.
    # Match the declaration to the nation that actually references it.
    registry=mod/'common/prescripted_flags/sihai_test85.txt'
    if registry.exists():
        from prepare_owners80 import spans
        from prepare_dpe46 import compact
        templates={}
        for path in (mod/'prescripted_countries').glob('*.txt'):
            raw=source(path)
            for key,i,j in spans(raw):
                if key in templates:
                    raise ValueError('Duplicate country template '+key)
                templates[key]=raw[i:j]
        for line in source(registry).splitlines():
            if not line.strip():
                continue
            match=re.fullmatch(r'sh_test85_(\w+)=\{flags=\{(sh_seen85_\1)\}\}',compact(line))
            if not match:
                raise ValueError('Review test empire flag declaration')
            name,flag=match.groups()
            template=templates.get(name,'')
            if (not re.search(r'(?m)^\s*flag\s*=\s*sh_test85_'+re.escape(name)+r'\s*$',template)
                    or 'spawn_enabled=always' not in compact(template)):
                raise ValueError('Missing test empire flag source for '+flag)
            written.add(('country',flag))
        print('Checked preset country flag sources. Actual spawning is unverified.')
    optional = set()
    # The monthly snapshots and roster labels have consumers in the private Mac trial.
    if (common/'on_actions/sihai_muster220.txt').is_file():
        native = DEFAULT.parents[1]/'native'
        reader = read(native/'mac_country_batch.hpp')
        decision = read(native/'natural_ship.inc')
        labels = {('country',f'sh222_slot{n:02d}') for n in range(1,65)}
        snapshots = labels | {('country','sh220_funded'), ('country','sh222_alarm'), ('country','sh222_reviewed')}
        start = read(mod/'events/sihai_start.txt')
        if 'SIHAI220 STRATEGY_ONLY' in start:
            if any(k in start for k in ('sh220_base', 'sh220_initial', 'SIHAI220 BASE')):
                raise ValueError('Unexpected baseline in strategy-only trial')
        else:
            snapshots.add(('country','sh220_base'))
        if (not (mod/'events/sihai_observe158.txt').is_file()
                or 'name == "sh220_base") flags.baseline = true;' not in reader
                or 'name == "sh220_funded") flags.funded = true;' not in reader
                or 'name == "sh222_alarm") flags.alarm = true;' not in reader
                or 'name == "sh222_reviewed") flags.reviewed = true;' not in reader
                or 'flags.push && !flags.reviewed' not in decision
                or 'timed_flag_days_left = { flag = sh166_deadline value < 121 }' not in start
                or 'sh166_alloy_push = yes' not in start
                or 'flags.roster.see(name,"sh222_slot")' not in reader
                or 'flags.roster.slot()' not in decision
                or 'flags.alarm && flags.disadvantaged && flags.assessed' not in decision
                or '!flags.push && !alarm && !flags.baseline' not in decision
                or 'sh128_alarm = yes' not in start
                or start.count('SIHAI220 ACTOR slot=') != len(labels)
                or start.count('SIHAI220 REVIEWED slot=') != len(labels)
                or 'flags.funded && flags.shipBid && flags.committed && flags.mandateWindow' not in decision
                or not snapshots <= written):
            raise ValueError('Missing private demand consumer or isolated script snapshot')
        used_flags.update(snapshots)
    if 'sh166_uncertain' in defs and 'sh166_report' in defs:
        writers = watch_interfaces(mod, collection)
        if 'sihaioperation92.1' not in events:
            if not writers <= used_flags:
                raise ValueError('Missing core inquiry readers: '+str(sorted(writers-used_flags)))
            optional.update(writers)
            used_flags.add(('country','sh166_human@*'))
    print('Flag families in inspected paths:',len(written),'written,',len(used_flags),'tested,',
          len(dynamic),'unresolved templates')
    absent=used_flags-written
    allowed=legacy_flag_reads(mod,absent,defs,readers) | optional
    allowed |= prior_domestic_reads(mod,absent-allowed,readers)
    # Core reads these only when the separately packaged Stellar adapter
    # has installed a short-lived country marker. Verify its real writers.
    if not (mod/'events/sihai_stellar79.txt').exists():
        adapter=DEFAULT.parents[1]/'integrations/stellar/mod/sihai_stellar'
        data='\n'.join(source(f) for f in adapter.rglob('*.txt'))
        markers=set(re.findall(r'set_timed_country_flag\s*=\s*\{\s*flag\s*=\s*(sh_stellar79|sh_persona79_\w+)\s+days\s*=\s*45\s*\}',data))
        expected={'sh_stellar79'}|{'sh_persona79_'+x for x in 'science trade bloc friend closed honor hegemony profit'.split()}
        if markers!=expected or 'sh_persona79_refresh = yes' not in data:
            raise ValueError('Missing adapter writers')
        allowed.update(('country',m) for m in markers)
    if not (mod/'events/sihai_politics79.txt').exists():
        path=DEFAULT.parents[1]/'integrations/politics/mod/sihai_politics/events/sihai_politics79.txt'
        if 'set_timed_country_flag = { flag = sh_dpe79_shock days = 90 }' not in source(path):
            raise ValueError('Missing political shock writer')
        allowed.add(('country','sh_dpe79_shock'))
    if not (mod/'events/sihai_cast80.txt').exists():
        adapter=DEFAULT.parents[1]/'integrations/espionage/mod/sihai_espionage'
        draw=source(adapter/'events/sihai_cast80.txt')
        if ('sh_mask80_pick = yes' not in draw or 'set_global_flag = sh_mask80_drawn' not in draw
                or 'set_country_flag = sh_mask80_cast' not in source(mod/'common/scripted_effects/sihai_mask80.txt')
                or 'sihaimask.1' not in source(adapter/'common/on_actions/sihai_cast80.txt')):
            raise ValueError('Missing optional casting entry')
        allowed.update([('country','sh_mask80_cast'),('global','sh_mask80_drawn')])
    if not (mod/'events/sihai_vassals80.txt').exists():
        addon=DEFAULT.parents[1]/'integrations/vassals/mod/sihai_vassals/events/sihai_vassals80.txt'
        for scope,flag in [('country','shv80_verified@overlord'),('agreement','shv80_upheld')]:
            if 'set_timed_'+scope+'_flag = { flag = '+flag+' days = 180 }' not in source(addon):
                raise ValueError('Missing optional subject flag writer '+flag)
            allowed.add((scope,family(flag,{})))
        petition=source(addon.parents[1]/'common/scripted_effects/sihai_vassals80.txt')
        clauses=re.findall(r'shv80_file = \{ CLAUSE = (\w+) \}',petition)
        if ('set_timed_agreement_flag = { flag = shv80_ask_$CLAUSE$ days = 1080 }' not in petition
                or sorted(clauses)!=['autonomy','ballot','market','shield','survey']):
            raise ValueError('Review optional petition writers')
        allowed.update(('agreement','shv80_ask_'+name) for name in clauses)
    if collection is not None:
        # The core-only walk cannot see the flattened Stellar adapter.
        # Verify actual consumers, never infer one from the generator.
        folder=collection/'common'
        # In both the collection and the isolated profiles, survey evidence
        # comes from ordinary completion. No ship-specific proposal can run.
        effect=read(folder/'scripted_effects/sihai_survey.txt')
        receipts=read(collection/'events/sihai_survey.txt')
        pulse=read(collection/'events/sihai.txt')
        hulls=read(folder/'ship_sizes/00_ship_sizes.txt')
        if ((folder/'scripted_actions/sihai_survey234.txt').exists()
                or 'sh234_survey' in hulls
                or any(tag in effect+receipts+pulse for tag in
                       ('sh234_search','sh234_scout','sh234_chosen','sh234_survey_next'))
                or 'sh234_charted = yes' not in receipts or 'flag = sh_chart28_mine@root' not in receipts):
            raise ValueError('Survey action still active or ordinary chart receipt missing')
        start=read(collection/'events/sihai_start.txt')
        arm=re.findall(r'SIHAI233 RUN ([1-9][0-9]{15}) ((?:survey-)?(?:control|once))"',start)
        if arm:
            run=arm[0][0]
            slots=re.findall(r'SIHAI243 ACTOR '+run+r' ([0-9a-v]) ',effect)
            if (not observer or len(arm)!=1 or 'sh243_open' not in start
                    or slots!=list('0123456789abcdefghijklmnopqrstuv')
                    or pulse.count('sh243_observe = yes')!=2
                    or effect.count('sh243_sample = { PAIR = ')!=32):
                raise ValueError('Incomplete or misplaced local observation')
            print('Checked local frontier observer and country slots.')
        elif 'sh243_' in effect+receipts+pulse+start:
            raise ValueError('Unexpected local frontier instrumentation')
        print('Checked ordinary survey completion without an additional ship instruction.')
        plan=folder/'scripted_triggers/sihai_plan.txt'
        from prepare_war94 import check_viable, _viable_rule
        from prepare_stellar90 import naval_inputs, NAVAL_PLAN, NAVAL_PEACE, NAVAL_TREND
        core_plan=read(mod/NAVAL_PLAN)
        stub='sh_w145_viable = { exists = $PEER$ }'
        check_viable(read(plan))
        if core_plan.count(stub)!=1 or read(plan)!=naval_inputs(core_plan.replace(stub,_viable_rule(),1),NAVAL_PLAN):
            raise ValueError('Generated plan differs from the inspected core')
        if read(collection/NAVAL_PEACE)!=naval_inputs(read(mod/NAVAL_PEACE),NAVAL_PEACE):
            raise ValueError('Review generated truce ship resources')
        if read(collection/NAVAL_TREND)!=naval_inputs(read(mod/NAVAL_TREND),NAVAL_TREND):
            raise ValueError('Review generated mobile defence resources')
        # The player and observer profiles both expand scripted effects.
        # Test the delivered files as well as the unmerged first-party core.
        for path in (folder/'scripted_effects').glob('*.txt'):
            if re.search(r'\blog\s*=\s*"SIHAI[^"\n]*(?<!\\\\)\[\w+\.GetName\]', read(path)):
                raise ValueError('Unescaped country name in SiHai effect '+path.name)
        merged=table(folder/'scripted_triggers')
        paths=literal_chains(table(base/'scripted_triggers'),merged)
        deep=[p for p in paths.values() if len(p)>MAX_DEPTH]
        if deep:
            raise ValueError('Collection above project margin: '+' / '.join(' -> '.join(p) for p in deep))
        print('Collection literal trigger depth:',max(map(len,paths.values())),
              'across',len(paths),'definitions')
        # Check the roles of the actual generated calls, beyond core files.
        conditions.update(merged)
        merged_effects=table(folder/'scripted_effects')
        effect_paths=literal_chains(table(base/'scripted_effects'),merged_effects)
        market_path=effect_paths['stellarai_run_monthly_market']
        cover, refill = 'stellarai_market_cover_deficits', 'stellarai_market_refill_buffers'
        # A filled reserve can tie the deficit route for longest chain.
        # Prove both paths exist and stay within four levels independently.
        if (len(market_path)>4 or market_path[1:2] not in ((cover,), (refill,))
                or any(CALL.findall(merged_effects['stellarai_run_monthly_market']).count(k) != 1
                       or len(effect_paths[k]) > 3 for k in (cover, refill))):
            raise ValueError('Check purchase call depth: '+' -> '.join(market_path))
        def selected(rows,marker):
            for item in rows:
                if item[0]==marker:
                    yield item
                elif isinstance(item[1],list):
                    yield from selected(item[1],marker)
        if 'sh195_filled' in merged_effects:
            handoff = ''.join(merged_effects[refill].split())
            if (handoff.count('stellarai_ship_resource_market_purchase=yesif={limit={is_variable_set=sh195_receipt}'
                              'sh195_filled=yesclear_variable=sh195_receipt}') != 1
                    or handoff.count('sh195_filled=') != 1 or len(effect_paths['sh195_filled']) > 2):
                raise ValueError('Review synchronous ship purchase receipt and release depth')
            # This country effect is entered only through the Stellar refill
            # above. Follow the actual body, including the trial's deferred
            # approval, before deciding which markers have no visible writer.
            filled = 'sh195_filled'
            if (filled not in defs or
                    read(folder/'scripted_effects/sihai_reserve166.txt') !=
                    read(mod/'common/scripted_effects/sihai_reserve166.txt')):
                raise ValueError('Mismatched post-purchase reserve effects')
            walk(defs[filled], ('country',), ('country',), {}, refill, filled)
            absent = used_flags - written
            if ('country', 'sh207_market') in used_flags:
                stamps = [named(row, 'days') for _, row, _ in selected(defs[filled], 'set_timed_country_flag')
                          if named(row, 'flag') == 'sh207_market']
                if stamps != ['2'] or ('country', 'sh207_market') not in written:
                    raise ValueError('Missing or duplicate deferred review after market settlement')
        print('Monthly market literal effect depth:',len(market_path))
        changes.update(merged_effects)
        documented.update(conditions | changes)
        viability=[body for name,body,_ in statements(folder/'scripted_triggers','sihai_plan.txt')
                   if name=='sh_w145_viable']
        if len(viability)!=1:
            raise ValueError('Missing or duplicate Stellar conquest check')
        check_role(viability[0],'condition')
        count_before=roles
        for name,body,_ in statements(folder/'scripted_effects','stellarai_market_effects.txt'):
            if name=='stellarai_market_cover_deficits':
                check_market_order(body)
                # Observer-only source attribution must follow a paid mineral quote.
                observer=(mod/'events/sihai_fleet136.txt').is_file()
                receipt=''.join(merged_effects[name].split())
                settled='sh_end_quote=yeslog=Q'
                for branch,marker in (('if','sh257_obs_price'),('else_if','sh262_obs_search')):
                    uses=[v for _,v,_ in selected(body,'has_country_flag') if v==marker]
                    clears=[v for _,v,_ in selected(body,'remove_country_flag') if v==marker]
                    if observer:
                        settled+=branch+'={limit={has_country_flag='+marker+'}log=Qremove_country_flag='+marker+'}'
                        if (uses!=[marker] or clears!=[marker] or ('country',marker) not in written
                                or receipt.count(settled)!=1):
                            raise ValueError('Review observer-only attribution after local mineral payment '+marker)
                        used_flags.add(('country',marker))
                    elif uses or clears or ('country',marker) in written:
                        raise ValueError('Observer-only mineral receipt in player rules')
            if name.startswith('sh133_market_') or name=='stellarai_market_cover_deficits':
                check_role(body,'effect')
        ship_market = [body for name,body,_ in statements(folder/'scripted_effects','stellarai_market_strategy_effects.txt')
                       if name == 'stellarai_ship_resource_market_purchase']
        if len(ship_market) != 1:
            raise ValueError('Check generated ship reserve market entry')
        check_role(ship_market[0], 'effect')
        # The instrumented .283 lives in the inspected core. Its two
        # short-lived payment witnesses are in the generated market only.
        def receipts(rows, path=()):
            for key, value, _ in rows:
                if not isinstance(value, list):
                    continue
                if key == 'set_timed_country_flag' and named(value,'flag') == 'sh143_obs_paid':
                    yield path, named(value,'days')
                yield from receipts(value, path+(key,))
        witnesses=list(receipts(ship_market[0]))
        if (mod/'events/sihai_fleet136.txt').is_file():
            if (witnesses != [(('if','if','if','if'),'90'), (('if','else_if','if','if'),'90')]
                    or ('country','sh143_obs_paid') not in used_flags):
                raise ValueError('Review observer-only hull payment proof')
            written.add(('country','sh143_obs_paid'))
            absent.discard(('country','sh143_obs_paid'))
            print('Verified observer-only payment writers for replacement delivery.')
        elif witnesses:
            raise ValueError('Observer-only hull payment marker in player collection')
        if roles == count_before or side_issues:
            raise ValueError('Check generated market call roles: '+str(sorted(side_issues)))
        print('Additional market command roles examined:',roles-count_before)
        # Only the assembled profile contains the operation dispatch.
        # Trace the actual creation branch, its delayed receiver and both
        # terminal uses, including the scope of the parameterized order.
        types=('espionage_operation',)
        events_dir=collection/'events'
        effects_dir=folder/'scripted_effects'
        staff = list(statements(effects_dir,'sihai_assets146.txt'))
        if [key for key,_,_ in staff]!=['sh146_select','sh146_assign','sh146_receipt','sh146_report']:
            raise ValueError('Missing asset selection or receipt')
        # In the observer pass the event walk has already seen these calls.
        # Traverse the assembled effects again so all three delayed receivers
        # must be registered by this independent, ordered check.
        staff_keys = {key for key,_,_ in staff}
        calls.difference_update({tag for tag in calls if tag[0] in staff_keys})
        for key,body,_ in staff:
            defs[key]=body
            check_role(body,'effect')
        for filename in ('sihai_covert78.txt','sihai_partner79.txt'):
            for key,body,_ in statements(folder/'scripted_triggers',filename):
                if key in ('sh78_related','sh86_link','sh78_focus','sh114_context','sh114_can_probe','sh130_same',
                           'sh223_fit','sh223_same','sh223_repeat','sh268_repeat','sh114_current'):
                    defs[key]=body
        for key,body,_ in statements(folder/'scripted_effects','sihai_covert78.txt'):
            if key=='sh292_resolved':
                defs[key]=body
                check_role(body,'effect')
                for topic in ('sh222_fleet','sh222_terms'):
                    walk(body,('country',),('country','country'),{'TOPIC':topic},key,key)
        def operation(filename,ident):
            body,=[rows for kind,rows,_ in statements(events_dir,filename+'.txt')
                   if kind=='espionage_operation_event' and named(rows,'id')==ident]
            return body
        create=operation('sihai_operation92','sihaioperation92.1')
        task='sihaioperation92.7'
        events[task]=(types[0],operation('sihai_operation92',task))
        for review in ('sihaioperation92.5','sihaioperation92.6'):
            body,=[rows for kind,rows,_ in statements(events_dir,'sihai_operation92.txt')
                   if kind=='country_event' and named(rows,'id')==review]
            events[review]=('country',body)
        entry,=[
            item for item in named(named(create,'immediate'),'if')
            if item[0]=='if' and any(named(value,'id')==task
                                     for _,value,_ in selected(item[1],'espionage_operation_event'))]
        origins=[([entry],'create')]
        for suffix,keys in [('3',['sh146_report','sh146_receipt']),('4',['sh146_receipt'])]:
            body=operation('sihai_covert78','sihaicovert.'+suffix)
            for key in keys:
                site,=selected(body,key)
                origins.append(([site],suffix))
        # A command inspected in both passes has the same file and line.
        # Collect this traversal's sites separately instead of subtracting
        # all earlier sites, which would erase the shared confirmations.
        before_sites, sites = sites, set()
        before_unknown=set(untyped)
        hire,=[rows for key,rows,_ in statements(folder/'ai_espionage/operations','sihai_gather106.txt')
               if key=='sh146_hire']
        check_role(hire,'condition')
        walk(hire,('spy_network',),('spy_network',),{},'sh146_hire','sh146_hire')
        actions=list(statements(folder/'espionage_operation_types','operations.txt'))
        gather,=[named(rows,'allow') for key,rows,_ in actions if key=='operation_gather_information']
        for clause in gather:
            if clause[0]=='NAND':
                check_role([clause],'condition')
                walk([clause],('spy_network',),('spy_network',),{},'operation_gather_information','allow')
        recruitment,=[rows for key,rows,_ in actions if key=='operation_acquire_asset']
        consume,=[item for item in named(recruitment,'on_create') if item[0]=='if' and
                  any(value=='sh146_vacancy' for _,value,_ in selected(item[1],'remove_spynetwork_flag'))]
        check_role([consume],'effect')
        walk([consume],types,types,{},'operation_acquire_asset','on_create')
        # The paid recruitment action ends independently of a gather
        # mission. Follow its own completion and cancellation events.
        if any(value == 'sh223_owner@root.owner'
               for _,value,_ in selected([consume],'set_espionage_operation_flag')):
            for suffix in ('8', '9'):
                ident = 'sihaioperation92.' + suffix
                body = operation('sihai_operation92',ident)
                check_role(body,None)
                walk(body,types,types,{},ident,ident)
            for name in ('sh223_fit','sh223_repeat'):
                check_role(defs[name],'condition')
                walk(defs[name],('spy_network',),('spy_network',),{},name,name)
            follow,=[item for item in named(named(create,'immediate'),'if')
                     if item[0]=='if' and any(selected(item[1],'sh223_same'))]
            check_role([follow],'effect')
            walk([follow],types,types,{},'operation_follow','on_create')
            print('Verified recruitment completion and cancellation scopes.')
        if 'sh268_repeat' in defs:
            check_role(defs['sh268_repeat'],'condition')
            walk(defs['sh268_repeat'],('spy_network',),('spy_network',),{},'sh268_repeat','sh268_repeat')
            for body,action in ((create,'set_timed_espionage_operation_flag'),
                                (operation('sihai_covert78','sihaicovert.3'),'remove_espionage_operation_flag')):
                outer=named(named(body,'immediate'),'if')
                candidates=([r for k,b,line in outer if k=='if' for r in b] if body is create else outer)
                arm,=[r for r in candidates if r[0]=='if'
                      if any((named(v,'flag') if isinstance(v,list) else v)=='sh268_actor@root.owner'
                             for k,v,line in r[1] if k==action)]
                origins.append(([arm],action))
        for rows,origin in origins:
            check_role(rows,'effect')
            walk(rows,types,types,{},'assets.'+origin,origin)
        if list(work)!=[(task,()),('sihaioperation92.6',('country',)),('sihaioperation92.5',('country',))]:
            raise ValueError('Review delayed operation registration '+repr(list(work)))
        work.popleft()
        # sh130_same is defined by the assembled adapter. The controller
        # stamps are per question, so one may expire independently.
        for _ in range(2):
            receiver,env=work.popleft()
            check_role(events[receiver][1],None)
            walk(events[receiver][1],('country',),('country',)+env,{},receiver,receiver)
        check_role(events[task][1],None)
        walk(events[task][1],types,types,{},task,task)
        direct={key for key,_,typ in sites if typ==types[0]}
        sites.update(before_sites)
        choices={dict(params)['TYPE'] for key,_,_,params in calls if key=='sh146_assign'}
        if (work or problems or side_issues or untyped-before_unknown or len(choices)!=15 or
                not {'assign_espionage_asset','has_espionage_asset','num_espionage_assets'} <= direct):
            raise ValueError('Check generated operation scopes: '+str((problems, side_issues, untyped-before_unknown,choices)))
        print('Verified asset dispatch scopes for',len(choices),'types and both terminal receipts.')
        hold=merged['sh_posture42_hold']
        if 'has_country_flag = sh_posture42_hold' not in hold:
            raise ValueError('No hold flag test in the generated trigger')
        if not re.search(r'\bsh_posture42_hold\s*=\s*no\b',source(folder/'war_goals/~stellarai_war_goals.txt')):
            raise ValueError('Missing fiscal hold in war goal')
        # The final readiness and market decisions now consume one muster
        # trigger. Its negative inline test must still match the whole
        # original hold, including reversion from an unprepared posture.
        squash=lambda s: ''.join(s.split())
        gate=squash(merged['sh149_muster'])
        budget=squash(merged['stellarai_fleet_readiness_focus'])
        market=squash(source(folder/'scripted_effects/stellarai_market_strategy_effects.txt'))
        if ('NOT={AND={'+squash(hold)+'}}' not in gate or
                'NOT={has_country_flag=sh_w30_hold}' not in gate or
                'sh_w30_target_valid=yes' not in gate or 'sh_arm43_funds=yes' not in gate):
            raise ValueError('Muster lost its original hold, financing or opponent check')
        for route in ('sh149_muster','sh149_after_truce'):
            if (budget.count(route+'=yes')!=1 or market.count('limit={'+route+'=yes}')!=1 or
                    'is_same_value=root' not in squash(merged[route]) or
                    'sh150_muster_yard=yes' not in squash(merged[route])):
                raise ValueError('Missing common readiness and ship purchase route '+route)
        # Follow the actual generated market in country ROOT. Its flag
        # writers are not in the core tree that initialized "absent".
        walk(ship_market[0],('country',),('country',),{},'naval purchase','stellarai_ship_resource_market_purchase')
        obs=(mod/'events/sihai_fleet136.txt').is_file()
        markers=Counter((named(item,'flag'),named(item,'days')) for _,item,_ in
                        selected(ship_market[0],'set_timed_country_flag') if named(item,'flag').startswith(('sh150_', 'sh152_')))
        expected=Counter({('sh150_prefunded','190'):1})
        if obs:
            expected[('sh152_paid_obs','135')]=2
            expected.update({('sh150_before@prev','1'):1, ('sh150_muster_uncertain','150'):1,
                             ('sh150_truce_uncertain','150'):1, ('sh150_preflight_paid@prev','190'):3,
                             ('sh150_muster_paid@prev','150'):3, ('sh150_truce_paid@prev','120'):3})
        if markers!=expected:
            raise ValueError('Review staged market payment records '+str(markers))
        for marker,_ in expected:
            item=('country',family(marker,{}))
            if item not in written or item not in used_flags:
                raise ValueError('No verified market write/read for '+marker)
            absent.discard(item)
        trend_checks={'sh159_clear','sh159_ports','sh159_patrol'}
        if 'sh_front209_free' in defs:
            # The core trigger is a stub. Inspect the actual Stellar
            # conditions used for admission, spending and the yard review.
            trend_checks.add('sh_front209_route')
        for name,body,_ in statements(folder/'scripted_triggers','sihai_mask80_route.txt'):
            if name.startswith('sh149_') or name in trend_checks:
                trend_checks.discard(name)
                check_role(body,'condition')
                walk(body,('country',),('country',),{},name,name)
        if trend_checks:
            raise ValueError('Missing defence budget guards '+str(sorted(trend_checks)))
        inputs={'sh_w98_base','sh_w98_stock','sh_w98_consider','sh_posture42_reserve','sh_arm43_funds',
                'sh_course48_short','sh_route50_pause','sh_trend_means','sh161_patrol_room','sh161_defence_open'}
        for filename in ('sihai_plan.txt','sihai_peace.txt','sihai_trend.txt'):
            for name,body,_ in statements(folder/'scripted_triggers',filename):
                if name in inputs:
                    check_role(body,'condition')
                    walk(body,('country',),('country',),{},name,name)
                    inputs.remove(name)
        if inputs:
            raise ValueError('Missing ship resource conditions '+str(sorted(inputs)))
        # These predicates actually run under the engine's desired ship
        # counts. A walk starting only at events would miss their scopes.
        targets = {'sh153_colonizers','sh154_titan','sh154_bio_titan','sh154_cosmo_crisis_titan'}
        value_files=['sihai_colonizer153.txt','sihai_capital154.txt']
        reader='sihai_demand155.txt'
        if obs:
            value_files.append(reader)
            targets.update('sh155_read_'+name for name in
                           ('colonizer','titan','bio_titan','cosmo_crisis_titan'))
        elif (folder/'script_values'/reader).exists():
            raise ValueError('Diagnostic ship demand in player collection')
        for path in value_files:
            for key,body,_ in statements(folder/'script_values',path):
                if key not in targets:
                    raise ValueError('Unexpected naval quantity formula '+key)
                targets.remove(key)
                modifier, = [v for k,v,_ in body if k=='modifier']
                conditions_only = [x for x in modifier if x[0] not in ('add','factor')]
                check_role(conditions_only,'condition')
                walk(conditions_only,('country',),('country',),{},key,key)
        if targets:
            raise ValueError('Missing quantity formulas '+str(sorted(targets)))
        # Stock hulls contain anonymous slot lists outside the assignment
        # grammar. Parse only the fraction of each recruitable light class.
        from prepare_hull138 import HULLS, MOBILIZE
        from prepare_dpe46 import block as naval_block
        from observe_demand155 import mobilize_sites
        if 'sh230_alloy_gap' in defs:
            def expansion(data):
                return naval_block(data,'alloys_expenditure_starbases_expand')
            (_,row,_), = statements(folder/'ai_budget','01_alloys_budget.txt',extract=expansion)
            potential=named(row,'potential')
            weight=named(row,'weight')
            if (named(row,'category')!='starbases' or named(row,'resource')!='alloys'
                    or named(potential,'has_ai_expansion_plan')!='yes'
                    or named(weight,'weight')!='0.2' or named(named(row,'desired_min'),'base')!='150'):
                raise ValueError('Unexpected starbase expansion allocation')
            for stance,factor in [('advance','1.25'),('caution','0.8')]:
                flag='sh230_'+stance
                branch,=[v for k,v,_ in weight if k=='modifier' and named(v,'has_country_flag')==flag]
                gates=[item for item in branch if item[0]!='factor']
                labels={v for k,v,_ in gates if k=='has_country_flag'}
                if (named(branch,'factor')!=factor or named(branch,'is_ai')!='yes'
                        or named(branch,'is_at_war')!='no'
                        or not {'sh_site63_guide_post','sh_aim31_edge','sh_chart28_route',
                                'sh_chart28_lead','sh_mode30_valid'} <= labels):
                    raise ValueError('Missing national and local conditions on '+flag)
                check_role(gates,'condition')
                walk(gates,('country',),('country',),{},flag,'modifier')
            print('Verified opposite preferences in the existing starbase expansion weight.')
        if 'sh239_funded' in defs:
            from prepare_reserve166 import COLONY_ROW
            def colony_row(data):
                return naval_block(data, COLONY_ROW)
            (_,row,_), = statements(folder/'ai_budget','01_alloys_budget.txt',extract=colony_row)
            weight = named(row,'weight')
            if (named(row,'category')!='colonies' or named(row,'resource')!='alloys'
                    or named(weight,'weight')!='0.5'):
                raise ValueError('Unexpected ordinary colony allocation')
            branch, = [b for k,b,_ in weight if k=='modifier' and named(b,'sh239_funded')=='yes']
            if (named(branch,'factor')!='1.2' or named(branch,'is_ai')!='yes'
                    or named(branch,'is_same_value')!='root' or named(branch,'is_at_war')!='no'
                    or named(branch,'sh_bid33_sh_settle_colony_alloys')!='yes'
                    or named(branch,'stellarai_war_fleet_push')!='no'):
                raise ValueError('Missing colony vote, financial checks or military priority')
            gates = [item for item in branch if item[0]!='factor']
            check_role(gates,'condition')
            walk(gates,('country',),('country',),{},'sh239_funded','modifier')
            if 'sh262_colony_follow' in defs:
                follow, = [b for k,b,_ in weight if k=='modifier' and named(b,'sh262_colony_follow')=='yes']
                if (named(follow,'factor')!='1.1' or named(named(follow,'NOT'),'has_country_flag')!='sh_settle_funding'
                        or named(follow,'has_country_flag')!='sh_settle_check_posts'
                        or named(follow,'is_ai')!='yes' or named(follow,'is_same_value')!='root'
                        or named(follow,'is_at_war')!='no' or named(follow,'stellarai_war_fleet_push')!='no'):
                    raise ValueError('Review native settlement budget and vote exclusion')
                gates = [item for item in follow if item[0]!='factor']
                check_role(gates,'condition')
                walk(gates,('country',),('country',),{},'sh262_colony_follow','modifier')
            print('Verified the recent-outpost preference in the existing colony expenditure weight.')
        if mobilize_sites(collection):
            for leaf,(_,sizes) in HULLS.items():
                for hull in sorted(sizes.keys() & MOBILIZE.keys()):
                    def fraction(data):
                        ship = naval_block(data,hull)
                        return naval_block(naval_block(ship,'ai_ship_data'),'fraction')
                    (_,body,_), = statements(folder/'ship_sizes',leaf,extract=fraction)
                    candidates = [v for k,v,_ in body if k=='modifier' and any(selected(v,'sh149_commit'))]
                    if len(candidates)!=1:
                        raise ValueError('Missing mobilization demand for '+hull)
                    checks = [item for item in candidates[0] if item[0]!='factor']
                    check_role(checks,'condition')
                    walk(checks,('country',),('country',),{},hull,'fraction')
            print('Checked mobilization in',len(MOBILIZE),'recruitable hull fractions.')
        if obs:
            # All diagnostic call sites are country conditions in the
            # real budget, hull mix, or absolute minimum. No events should
            # print these messages or call the instrumented copies.
            from observe_demand155 import check_sites
            n_sites=check_sites(collection)
            if 'log' not in triggers or 'all' not in triggers['log']:
                raise ValueError('Missing diagnostic trigger in the game export')
            print('Checked',n_sites,'distinct naval demand read sites, separate from the event samples.')
        if problems or side_issues or untyped-before_unknown:
            raise ValueError('Check generated fleet financing scopes: '+str((problems, side_issues, untyped-before_unknown)))
        used_flags.add(('country','sh_posture42_hold'))
        print('Verified Stellar hold, muster and post-truce spending in war goal, readiness and purchase rules.')
        # In a player-only check the asset walker follows the selected
        # branches, not the whole adapter. Resolve remaining inputs against
        # literal setters in the generated files, never the template.
        def setters(rows):
            for key,value,_ in rows:
                match = flag_command.fullmatch(key)
                if match and match[1]=='set':
                    literal = named(value,'flag') if isinstance(value,list) else value
                    yield match[2],family(literal,{})
                if isinstance(value,list):
                    yield from setters(value)
        for directory, filename in ((events_dir,'sihai_covert78.txt'),
                                    (events_dir,'sihai_operation92.txt'),
                                    (effects_dir,'sihai_covert78.txt')):
            written.update(used_flags.intersection(setters(statements(directory,filename))))
    # Creation handlers in the merged operation definitions are traversed
    # after their on_action readers. Include both sides of the final graph.
    absent = used_flags - written
    for kind,name in sorted(absent-allowed):
        print('Test without a visible writer:',kind,name)
    for kind,name in sorted(written-used_flags):
        print('Write without a visible test:',kind,name)
    flag_gap=dynamic or (absent-allowed) or (written-used_flags)
    return bool(problems or side_issues or flag_gap)


def observer_sources(core, player, observer, dest):
    """Check instrumented core files plus the actual posting event chain.

    Don't import unrelated upstream content into the core flag checks.
    Generated budgets and other adapters are checked via collection=.
    """
    import shutil
    required = {
        'events/sihai_fleet136.txt', 'common/on_actions/sihai_fleet136.txt',
        'common/scripted_triggers/sihai_watch150.txt', 'events/sihai_observe158.txt',
        'common/on_actions/sihai_observe158.txt', 'events/sihai_observe131.txt',
        'common/on_actions/sihai_covert78.txt', 'events/sihai_covert78.txt',
        'events/sihai_retry130.txt', 'events/sihai_operation92.txt',
        'common/scripted_effects/sihai_covert78.txt',
        'common/scripted_triggers/sihai_covert78.txt',
        'common/scripted_triggers/sihai_partner79.txt',
        'common/scripted_triggers/sihai_inquiry90.txt',
        'common/scripted_triggers/sihai_vassals91.txt',
        'common/scripted_effects/sihai_assets146.txt',
        'common/scripted_effects/sihai_trend.txt',
        'common/scripted_effects/sihai_military.txt', 'events/sihai_start.txt',
        'events/sihai_observe160.txt','common/on_actions/sihai_observe160.txt',
    }
    from observe_birth163 import sources as birth_sources
    scenarios = {place+'/sihai_scenario_'+kind+'.txt'
                 for place in ('events','common/on_actions') for kind in ('persona','intel','memory')}
    if any((player/rel).exists() for rel in scenarios) or 'sh228_trial' in source(player/'events/sihai_start.txt'):
        raise ValueError('Test-only scenario in player collection')
    if any((observer/rel).exists() for rel in scenarios):
        required.update(scenarios)
        import scenario_intel228, scenario_memory228, scenario_persona228
        header = source(observer/'events/sihai_start.txt')
        options = dict(muster='sh220_trial' in header, baseline='sh220_initial' in header)
        if 'flag = sh228_trial days = 65' not in header or 'remove_global_flag = sh228_trial' not in header:
            raise ValueError('Check isolated first-year scenario and load boundaries')
        suite = {**scenario_intel228.scripts(), **scenario_memory228.scripts(),
                 **scenario_persona228.scripts(**options)}
        if set(suite)!=scenarios or any(read(observer/rel)!=body for rel,body in suite.items()):
            raise ValueError('Regenerate first-year scenario scripts')
    muster = 'common/on_actions/sihai_muster220.txt'
    if (player/muster).exists() or 'sihaiwater.22000' in source(player/'events/sihai_start.txt'):
        raise ValueError('Private ship trial in the player collection')
    if 'sihaiwater.22000' in source(observer/'events/sihai_start.txt'):
        required.add(muster)
        if (re.sub(r'\s+', '', source(observer/muster)) !=
                'on_monthly_pulse_country={events={sihaiwater.22001}}'):
            raise ValueError('Review the private first-year fleet snapshot')
    warning = 'common/scripted_effects/sihai_warning166.txt'
    if (core/warning).is_file() and 'sh166_uncertain' in source(core/warning):
        receiver = 'events/sihaiobserve166.txt'
        call = 'root = { country_event = { id = sihaiobserve166.1 days = 30 scopes = { from = prev } } }'
        if ((player/receiver).exists() or 'sihaiobserve166' in source(player/warning)
                or ' '.join(source(observer/warning).split()).count(call) != 2):
            raise ValueError('Review observer-only WATCH follow-ups and peer scopes')
        required.add(receiver)
    for rel, content in birth_sources().items():
        if (player/rel).exists() or read(observer/rel) != content:
            raise ValueError('Review isolated country creation observer '+rel)
        required.add(rel)
    from trace_holdings86 import EVENTS as holding_events, HOOKS as holding_hooks
    for rel in (holding_events, holding_hooks):
        if (player/rel).exists():
            raise ValueError('Holding observer in player profile')
        if (observer/holding_events).exists() or (observer/holding_hooks).exists():
            required.add(rel)
    if any((player/p).exists() for p in required if '158.' in p or '136.' in p or '160.' in p):
        raise ValueError('Diagnostic event in player profile')
    shutil.copytree(core, dest)
    for f in observer.rglob('*.txt'):
        rel = f.relative_to(observer)
        if rel.as_posix() in required:
            required.remove(rel.as_posix())
        elif not (dest/rel).is_file() or ((player/rel).is_file() and f.read_bytes() == (player/rel).read_bytes()):
            continue
        (dest/rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest/rel)
    if required:
        raise ValueError('Missing observer sources '+repr(sorted(required)))
    event = source(dest/'events/sihai_covert78.txt')
    calls = re.findall(r'id\s*=\s*sihaiobserve158\.1\s+days\s*=\s*(\d+)\s+scopes\s*=\s*\{\s*from\s*=\s*prev\s*\}',event)
    late = re.findall(r'id\s*=\s*sihaiobserve158\.3\s+days\s*=\s*(\d+)\s+scopes\s*=\s*\{\s*from\s*=\s*prev\s*\}',event)
    if (calls != ['30','90','144'] or late != ['240','299']
            or read(dest/'events/sihai_covert78.txt').count('SIHAI158 POST planned300 ') != 1
            or len(re.findall(r'flag\s*=\s*sh79_(?:partner|peer@prev)\s+days\s*=\s*300\b',event)) != 2):
        raise ValueError('Review partner posting days or delayed target')
    hook = source(dest/'common/on_actions/sihai_observe158.txt')
    if re.sub(r'\s+','',hook) != 'on_spynetwork_formed={events={sihaiobserve158.2}}':
        raise ValueError('Review network creation observer')
    hook = source(dest/'common/on_actions/sihai_observe160.txt')
    hearing = source(dest/'common/scripted_effects/sihai_trend.txt')
    followups = re.findall(r'id\s*=\s*sihaiobserve160\.(\d+)\s+days\s*=\s*300\s+scopes\s*=\s*\{\s*from\s*=\s*prev\s*\}',hearing)
    if (followups != ['2','3'] or re.sub(r'\s+','',hook) != 'on_ship_built={events={sihaiobserve160.1}}'):
        raise ValueError('Review defence observation hooks and retained neighbours')
    # Check the actual log strings against the report, including the order
    # of fields. A previous observer remains readable without this marker.
    from evidence_personality import _FIELDS
    signals = [('events/sihai_start.txt',None),('common/scripted_effects/sihai_military.txt','VIEW'),
               ('common/scripted_effects/sihai_trend.txt','YEAR')]
    for path,site in signals:
        if 'SIHAI162 ' in read(player/path):
            raise ValueError('Isolated personality reader in player scripts')
        raw = read(observer/path)
        if site is None:
            if raw.count('log = "SIHAI162 OBS ready"') != 2:
                raise ValueError('Missing start or resume marker for personality evidence')
            continue
        peer = 'From' if site=='VIEW' else 'Prev'
        suffix = r' \\[This.GetName] / \\['+peer+'.GetName]'
        seen = re.findall(r'log\s*=\s*"SIHAI162 '+site+r' ([^"]+)"',raw)
        expected = [key+' '+tag+suffix for key,options in _FIELDS[site].items() for tag in options]
        if (Counter(seen) != Counter(expected) or
                list(dict.fromkeys(s.split()[0] for s in seen)) != list(_FIELDS[site])):
            raise ValueError('Review emitted observation fields for '+site)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('docs',type=Path)
    p.add_argument('--mod',type=Path,default=DEFAULT)
    p.add_argument('--dpe-profile',type=Path,help='Resolve DPE callbacks in a staged collection. Checks receiver declarations only.')
    p.add_argument('--collection',type=Path,help='Check additional hold consumers in a flattened player mod')
    p.add_argument('--observer',type=Path,help='Check instrumented core and posting routes against --collection')
    opt=p.parse_args()
    if opt.observer:
        if not opt.collection or opt.dpe_profile:
            p.error('--observer needs a player --collection, not --dpe-profile')
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            mod = Path(tmp)/'sources'
            observer_sources(opt.mod, opt.collection, opt.observer, mod)
            failed = depth_check(mod, opt.game/'common', 'scripted_triggers')
            failed = depth_check(mod, opt.game/'common', 'scripted_effects') or failed
            failed = check_scopes(mod, opt.docs, opt.game/'common', collection=opt.observer, observer=True) or failed
            print('Observer source checks only. No engine execution or guarantee of live object validity.')
            return int(failed)
    failed=depth_check(opt.mod,opt.game/'common','scripted_triggers')
    failed=depth_check(opt.mod,opt.game/'common','scripted_effects') or failed
    failed=check_scopes(opt.mod,opt.docs,opt.game/'common',opt.dpe_profile,opt.collection) or failed
    print('Literal source checks only. No engine execution or guarantee of live object validity.')
    return int(failed)


if __name__=='__main__':
    raise SystemExit(main())
