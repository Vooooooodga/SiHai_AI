"""Verify retirement of ship nominations. Run standalone or pass GAME PLAYER_MOD."""
from argparse import ArgumentParser
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from prepare_dpe46 import block, compact, masked, need, read

CORE = Path(__file__).resolve().parents[1]/'mod/sihai'
LEGACY = re.compile(r'\b(?:sh234_(?:survey(?:_next)?|free|ours|unknown|chosen|fleet|site|scout|search|hold|notice|'
                    r'boat|seen|later|clear|release|consider|rate|wait|best|score|prospect|reserved|blocked|'
                    r'cooldown|no_body)|sh242_(?:forget|stall|idle))\b')


def check_migration(mod):
    hook = read(mod,'common/on_actions/sihai.txt')
    need('sihaiwater.550' in block(hook,'on_single_player_save_game_load'),'Missing single-player migration')
    start = statements(mod/'events','sihai_start.txt')
    resume, = [v for k,v,_ in start if k=='event' and named(v,'id')=='sihaiwater.550']
    need(named(named(resume,'trigger'),'is_multiplayer')=='no','Unexpected multiplayer migration')
    countries = named(named(resume,'immediate'),'every_country')
    need([k for k,_,_ in countries]==['sh260_secret_cleanup','if','if'] and
         named(countries,'sh260_secret_cleanup')=='yes',
         'Review bonus cleanup before survey migration')
    countries=countries[-1][1]
    need(named(named(countries,'limit'),'is_country_type')=='default', 'Check load scope')
    migrations = [v for k,v,_ in countries if k=='if' and named(v,'remove_country_flag')=='sh234_search']
    need(len(migrations)==1, 'Expected exactly one old survey cleanup on load')
    migration = migrations[0]

    # Exercise the actual cleanup instructions. The target's PREV must
    # be the enrolled observer, even if it no longer controls the vessel.
    def run(flags, targets, controlled=True):
        pointers = {'sh234_'+x+'@this' for x in targets}
        changes = []
        def allowed(body):
            for key,v,_ in body:
                if key=='OR':
                    ok = any(allowed([r]) for r in v)
                elif key=='has_country_flag':
                    ok = v in flags
                elif key=='exists':
                    ok = v.removeprefix('event_target:') in pointers
                elif key in ('is_owned_by','is_controlled_by'):
                    ok = v=='prev' and (controlled or key=='is_owned_by')
                else:
                    raise ValueError('Unexpected migration guard '+key)
                if not ok:
                    return False
            return True
        def apply(body, scope='country'):
            if not allowed(named(body,'limit',[])):
                return
            for key,v,_ in body:
                if key=='limit':
                    continue
                if key=='if':
                    apply(v,scope)
                elif key.startswith('event_target:'):
                    need(key.split(':')[1] in pointers,'Missing or unbound object')
                    apply(v,{'event_target:sh234_fleet@this':'fleet','event_target:sh234_site@this':'star'}[key])
                elif key=='clear_global_event_target':
                    need(scope=='country','Wrong pointer owner')
                    pointers.remove(v)
                elif key=='remove_'+scope+'_flag':
                    changes.append(v)
                else:
                    raise ValueError('Unexpected migration effect '+key)
        apply(migration)
        count = len(changes)
        apply(migration)
        need(len(changes)==count,'Repeated migration')
        return set(changes)

    country = {'sh234_search','sh234_notice','sh234_hold'}
    ship = {'sh234_scout','sh234_seen'}
    site = {'sh234_scout@prev','sh234_later@prev','sh242_idle@prev','sh242_stall@prev'}
    both = ('fleet','site')
    enrolled = {'sh_start','sh_campaign_028'}
    need(not any(run(partial,both) for partial in [set(),{'sh_start'},{'sh_campaign_028'}])
         and not run(enrolled,()),'Migration requires enrollment and a surviving reference')
    need(run(enrolled,both)==country|ship|site and run(enrolled,both,False)==country|site
         and run(enrolled,['fleet'])==country|ship and run(enrolled,['site'])==country|site,
         'Incorrect handling of a transferred or missing vessel')


def audit(game, mod):
    need(not (mod/'common/scripted_actions/sihai_survey234.txt').exists(),'Retired action file still present')
    check_migration(mod)
    for folder in ('events','common'):
        for path in (mod/folder).rglob('*.txt'):
            if path.name=='sihai_start.txt':
                continue
            data = path.read_bytes()
            if b'sh234_' in data or b'sh242_' in data:
                need(not LEGACY.search(masked(data.decode('utf-8-sig'))),'Retired assignment in '+str(path))
    if game:
        hull = 'common/ship_sizes/00_ship_sizes.txt'
        need(block(read(game,hull),'science')==block(read(mod,hull),'science'),
             'Ordinary science hull differs from installed vanilla')
    need(compact(read(mod,'common/on_actions/sihai_survey.txt'))=='on_system_survey={events={sihaiwater.384}}',
         'Survey completion must remain subscribed')
    receipts = read(mod,'events/sihai_survey.txt')
    event = compact(block(receipts,r'country_event(?=\s*=\s*\{\s*id\s*=\s*sihaiwater\.384\b)'))
    classify = block(read(mod,'common/scripted_effects/sihai_survey.txt'),'sh247_classify')
    need('fleet={is_ship_class=shipclass_science_shipis_owned_by=rootis_controlled_by=rootis_leased=no'
         'exists=solar_systemsolar_system={is_same_value=from.solar_system}' in event
         and 'from={is_in_sensor_range_of_country=rootis_surveyed={who=rootstatus=yes}}' in event
         and event.index('sh234_charted=yes') < event.index('flag=sh_chart28_mine@rootdays=600')
         and event.index('flag=sh_chart28_mine@rootdays=600') < event.index('from={sh247_classify=yes}')
         and 'limit={sh238_prospect=yes}' in compact(classify)
         and r'log = "SIHAI234 CHART \\[Root.GetName] / \\[This.GetName]"' in classify,
         'Lost natural completion, actor, visibility or future colony evidence')
    for key, flag in [('383','pending'),('386','observe')]:
        old = block(receipts,r'country_event(?=\s*=\s*\{\s*id\s*=\s*sihaiwater\.'+key+r'\b)')
        need(compact(block(old,'immediate'))=='immediate={remove_country_flag=sh_chart28_'+flag+'}',
             'A legacy callback must only clear its old mark')
    print('No ship nominations. Natural survey, ownership, migration and old callbacks checked offline.')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game',nargs='?',type=Path)
    parser.add_argument('mod',nargs='?',type=Path)
    args = parser.parse_args()
    if bool(args.game) != bool(args.mod):
        parser.error('Pass GAME and PLAYER_MOD together, or omit both for source checks')
    audit(args.game,args.mod or CORE)
