"""Local 4.6.2 diagnostic overlay. No save access or AI/economy overrides."""
import re

from prepare_dpe46 import need, read, masked, compact, block
from prepare_owners80 import PREFIX, spans

# Keep identifiers, home systems, species and government prerequisites.
# The two machine variants are mutually exclusive via vanilla DLC checks.
GROUPS = {
    '99_prescripted_countries': ('tzynn', 'yondar', 'glebsig', 'jehetma', 'scyldari', 'kel_azaan'),
    '97_utopia_prescripted_countries': ('ixidar',),
    '96_syndaw_prescripted_countries': ('tebrid', 'tebrid_machine_age'),
    '94_megacorp_prescripted_countries': ('hazbuzan', 'chinorr'),
}


def put(entries, rel, text):
    need(PREFIX+rel not in entries, 'Unexpected private provider for '+rel)
    list(spans(masked(text)))
    entries[PREFIX+rel] = text.encode('utf-8')


def seed(game, entries):
    flags = {}
    for filename, names in GROUPS.items():
        rel = 'prescripted_countries/'+filename+'.txt'
        need(not any(k.endswith('/'+rel) for k in entries), 'Review empire provider '+rel)
        source = read(game, rel)
        parts = [(n,i,j) for n,i,j in spans(source) if n in names]
        need(sorted(n for n,_,_ in parts)==sorted(names), 'Review empire list '+rel)
        for n,i,j in reversed(parts):
            body = source[i:j]
            spawn = 'spawn_enabled = yes'
            need(body.count(spawn)==1 and 'origin_default' in body, 'Review '+n)
            extra = ''
            if n=='chinorr':
                need('flag = empire_chinorr_combine' in body and
                     'empire_chinorr_combine={flags={chinorr_combine}}' in
                     compact(read(game,'common/prescripted_flags/00_default_empire_flags.txt')),
                     'Review corporate flag')
                flags[n]='chinorr_combine'
            else:
                need(not re.search(r'(?m)^\s*flag\s*=',masked(body)), 'Flag already assigned: '+n)
                flags[n]='sh_seen85_'+n
                extra+='\tflag = sh_test85_'+n+'\n'
            if n=='kel_azaan':
                need(body.count('"civic_warrior_culture"')==1 and '"civic_citizen_service"' in body
                     and '"auth_oligarchic"' in body, 'Review military government')
                body=body.replace('"civic_warrior_culture"','"civic_shadow_council"')
            if n in ('jehetma','scyldari'):
                origin,dlc = ('imperial_vassal','overlord') if n=='jehetma' else ('common_ground','federations')
                need('playable' not in masked(body) and body.count('"origin_default"')==1,'Review origin gate')
                extra+='\tplayable = has_'+dlc+'_dlc\n'
                body=body.replace('"origin_default"','"origin_'+origin+'"')
            body=body.replace(spawn,(extra+'\tspawn_enabled = always').lstrip('\t'))
            source=source[:i]+body+source[j:]
        put(entries,rel,source)
    put(entries,'common/prescripted_flags/sihai_test85.txt',''.join(
        'sh_test85_'+n+' = { flags = { '+flag+' } }\n' for n,flag in flags.items() if n!='chinorr'))
    return flags


def trace(test, label):
    return 'if = { limit = { '+test+' } log = "SIHAI85 '+label+'" }'


def instrument_cast(cast, flags):
    start='log = "SIHAI80 CAST new game draw completed"'
    need(cast.count(start)==1, 'Review cast completion')
    lines=[start, trace('galaxy_size = small','SETUP small'), trace('is_difficulty = 4','SETUP commodore'),
           trace('is_difficulty = 5','SETUP admiral'), trace('is_difficulty = 6','SETUP grand_admiral'),
           'every_country = {', 'limit = { is_ai = yes is_country_type = default }',
           'log = "SIHAI85 SETUP normal"']
    lines.extend(trace('has_country_flag = '+flag,'ROSTER '+n) for n,flag in flags.items())
    for label,condition in (
        ('shadow','has_valid_civic = civic_shadow_council'),
        ('criminal','has_valid_civic = civic_criminal_heritage'),
        ('subject','is_subject = yes'), ('federated','has_federation = yes'),
        ('democracy','has_authority = auth_democratic'),
        ('hive','is_hive_empire = yes'), ('machine','is_machine_empire = yes'),
        ('imperial_subject','has_origin = origin_imperial_vassal is_subject = yes'),
        ('common_ground','has_origin = origin_common_ground has_federation = yes'),
    ):
        lines.append(trace(condition,'SETUP '+label))
    return cast.replace(start,'\n        '.join(lines+['}']))


def prepare(game, entries, order):
    need(len(order)==15, 'Need the private observer profile')
    flags = seed(game,entries)
    # Once, after the normal draw. No selection, reward or shared intel.
    rel='events/sihai_cast80.txt'
    cast=entries['mod/sihai_espionage/'+rel].decode('utf-8')
    put(entries,rel,instrument_cast(cast,flags))

    # Log the preset cohort at the same decision and date as PRIORITY.
    # Never grant a bonus or use the test identifier in the decision itself.
    rel='common/scripted_effects/sihai_plan.txt'
    plan=entries[PREFIX+rel].decode('utf-8')
    site='# Observe the actual gates at selection time.'
    need(plan.count(site)==1 and 'years_passed < 51' in plan,'Missing trace window')
    checks=['if = { limit = { has_country_flag = '+flag+' } log = "SIHAI PROFILE '+name+
            r' \\[This.GetName]" }' for name,flag in flags.items()]
    checks.append(r'if = { limit = { sh_bilateral85_open = yes } log = "SIHAI OPTION bilateral \\[This.GetName]" }')
    plan=plan.replace(site,'\n            '.join(checks+[site]))
    list(spans(masked(plan)))
    entries[PREFIX+rel]=plan.encode('utf-8')

    # Report all blockers, not just the first one. Reuse the exact tested
    # conditions so the diagnostic cannot drift from the production gate.
    rel='common/scripted_effects/sihai_mask80.txt'
    src=entries['mod/sihai/'+rel].decode('utf-8')
    at='sh_mask80_prepare = {'
    need(src.count(at)==1, 'Review role effect')
    gate=src.split(at)[1].split('limit = {',1)[1]
    depth=1
    for idx,c in enumerate(gate):
        depth+=(c=='{')-(c=='}')
        if depth==0:
            break
    need(depth==0, 'Missing readiness limit')
    items=list(re.finditer(r'(?m)^            (\w+) = ',gate[:idx]))
    need([x[1] for x in items]==['sh_mask80_ready','sh_mode30_civil','sh_mask99_surplus',
         'sh_free','NOR','sh_mask87_direction','OR'],'Review readiness conditions')
    probes=[at,'log = "SIHAI85 MASK reviewed"']
    for m,end,label in zip(items,[x.start() for x in items[1:]]+[idx],
                           ('availability','civil','reserves','busy','commitments','direction','mandate')):
        test=gate[m.start():end].strip()
        probes.append(trace('NOT = { '+test+' }','MASK blocked '+label))
    # Reuse the actual stock conditions rather than copying thresholds.
    # Failed components can overlap. No new sampling outside a review.
    campaign=entries['mod/sihai/common/scripted_triggers/sihai_campaign.txt'].decode()
    capacity='used_naval_capacity_percent < 0.85'
    need(capacity in block(campaign,'sh_mask80_stock') and
         compact(capacity+' sh_mask80_route = yes sh_yard_alternative = yes') in compact(src),
         'Review construction-only gate')
    probes.append(trace('NOT = { '+capacity+' }','MASK standby capacity'))
    for condition,label in [('sh_mask80_route','stellar'),('sh_yard_alternative','shipyard')]:
        probes.append(trace(capacity+' '+condition+' = no','MASK blocked '+label))
    stock=block(campaign,'sh_mask99_surplus')
    checks=list(re.finditer(r'(?m)^    (\w+) [=<] ',stock))
    need([m[1] for m in checks]==['sh_special_danger','NOR','NOR',
         'resource_income_compare','has_resource','NOT','NOR','OR'],'Review stock diagnostic groups')
    for m,end,label in zip(checks,[n.start() for n in checks[1:]]+[stock.rindex('}')],
                           ('danger','rebuild','stage','income','energy','consumption','other','hulls')):
        probes.append(trace('NOT = { '+masked(stock[m.start():end]).strip()+' }','MASK stock '+label))
    put(entries,rel,src.replace(at,'\n    '.join(probes)))

    # Distinguish a direct origin grant from a later queued construction.
    rel='events/origin_events_3.txt'
    need(PREFIX+rel in entries, 'Missing Fiefdom succession repair')
    src=entries[PREFIX+rel].decode('utf-8')
    grant='\t\t\tadd_holding = {\n\t\t\t\tholding = holding_garrison\n\t\t\t\towner = event_target:overlord_empire\n\t\t\t}'
    need(src.count(grant)==1 and 'capital_scope = {\n'+grant in src,'Review garrison grant')
    entries[PREFIX+rel]=src.replace(grant,'\t\t\tlog = "SIHAI85 GARRISON origin attempt"\n'+grant+
        '\n\t\t\t'+trace('num_buildings = { type = holding_garrison owner_type = subject_holding value > 0 }',
                         'GARRISON origin present')).encode('utf-8')
    print('Private roster requested. Verify actual empires, contracts and casting in live logs.')

    # Use only existing callbacks. A quiet channel is not a failed action.
    for addon,rel,anchor,probe in (
        ('sihai_politics','events/sihai_politics79.txt','immediate = {',
         trace('NOT = { has_country_flag = sh_dpe79_baseline }','DPE baseline')),
        ('sihai_vassals','events/sihai_vassals79.txt','random_agreement = {',
         'log = "SIHAI85 VER subject review"'),
        ('sihai','common/scripted_effects/sihai_ratify79.txt','\nsh_ratify79 = {',
         'log = "SIHAI85 RATIFY received"\n    '+trace('is_democratic_authority = yes','RATIFY democratic recipient')),
    ):
        src=entries['mod/'+addon+'/'+rel].decode('utf-8')
        need(src.count(anchor)==1,'Review observation site '+rel)
        if addon=='sihai':
            gate='sh_ratify80_evidence = { PEER = $PEER$ }\n        }'
            need(src.count(gate)==1,'Review ratification intake')
            src=src.replace(gate,gate+'\n        '+trace('is_democratic_authority = yes','RATIFY democratic eligible'))
        if addon=='sihai_vassals':
            put(entries,rel,src.replace(anchor,probe+'\n        '+anchor))
        else:
            put(entries,rel,src.replace(anchor,anchor+'\n        '+probe))
