"""Prepare a private, untested 4.6.2 DPE + Expanded Mods Base overlay.

Use Python 3.9+ with GAME_ROOT WORKSHOP_281990. Without --out this only
checks the local transforms. --out requires a new directory in an existing
scratch folder. Never publish the generated files (third-party content).
Use below both sources, without other DPE/zzz_actions fixes. Recheck source
versions on every update. No installation, launch, or save access.
"""
import argparse
import json
from pathlib import Path
import re

BASE = 'common/diplomatic_actions/zzz_actions.txt'
INSULT = 'common/diplomatic_actions/dpe_insult.txt'
XENO = 'common/ascension_perks/dpe_xenocompatibility_overwrite.txt'
STOCK = 'common/ascension_perks/00_ascension_perks.txt'
HOOKS = {
    'cc_events_on_actions': (2851, 'cc_cleanup_events.1', 'cc_cleanup_events.9993'),
    'dpe_diplo_missions_on_actions': (666, 'dpe_spiritualist_mission.97', None),
    'dpe_royal_marriage_on_actions': (474, 'dpe_royal_marriages_events.906', 'dpe_royal_marriages_events.906'),
}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(root, name, length=None):
    p = root / name
    need(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and p.is_file(),
         f'Missing or linked input: {name}')
    source = p.read_text(encoding='utf-8-sig')
    # Counts are only a coarse version guard. Also check edited blocks below.
    need(length is None or len(source) == length, f'Unreviewed file revision: {name}')
    need(not str(name).endswith('.txt') or '\ufeff' not in source,'Unexpected script BOM')
    return source


def subscription(ws, ident, version, game):
    root = ws / ident
    need(not root.is_symlink(), 'Linked subscription')
    s = read(root, 'descriptor.mod')
    for key, value in [('version', version), ('supported_version', game), ('remote_file_id', ident)]:
        need(re.findall(r'(?m)^\s*'+key+r'\s*=\s*"([^"]+)"', s) == [value], f'Unexpected {ident} {key}')
    need(not re.search(r'(?m)^\s*replace_path\s*=', s), 'Unreviewed replacement')
    return root


def masked(s):
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|#[^\n]*', lambda m: ' '*len(m[0]), s)


def block(s, name):
    body = masked(s)
    hits = list(re.finditer(r'(?m)^[ \t]*'+name+r'\s*=\s*\{', body))
    need(len(hits) == 1, 'Expected one block: '+name)
    start = hits[0].start()
    depth = 1
    for i in range(hits[0].end(),len(body)):
        depth += (body[i]=='{') - (body[i]=='}')
        if not depth:
            return s[start:i+1]
    raise ValueError('Unclosed '+name)


def check_one(s, key):
    item = block(s, key)
    need(not masked(s.replace(item, '')).strip(), 'Unexpected extra definitions in '+key)
    return item


def prepare(game, ws):
    meta = json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId') == 'stellaris' and meta.get('rawVersion') == 'v4.6.2'
         and '(9281)' in meta.get('version',''), 'Expected Stellaris 4.6.2 (9281)')
    dpe = subscription(ws,'1227620643','4.4','v4.4.*')
    base = subscription(ws,'2994821528','4.6.*','v4.6.*')
    out = {}

    # Keep Base eligibility and costs. Append only the DPE-specific callback
    # inside the SAME tech + cooldown gate, never a second trust/reward event.
    actions = read(base, BASE, 191856)
    a = block(actions,'action_insult')
    b = check_one(read(dpe, INSULT, 3483),'action_insult')
    gates = [block(block(x,'on_accept'),'if') for x in (a,b)]
    for gate in gates:
        need(re.sub(r'\s+', '', masked(block(gate,'limit'))) ==
             'limit={has_technology=tech_satisfying_insultsNOT={has_modifier=satisfying_insult_recently}}',
             'Changed insult gate')
        need('fircon.20' in gate and gate.count('add_resource')==1,'Changed payoff')
    need('from_has_antagonistic_ethics' in a and 'dpe_insult' not in actions
         and 'dpe_hw_duel' not in actions and actions.count(gates[0])==1,'Unexpected Base content')
    start = gates[1].index('set_timed_relation_flag')
    extra = gates[1][start:-1].strip()
    need(re.sub(r'\s+', '', extra) ==
         'set_timed_relation_flag={flag=dpe_insultwho=fromdays=3}from={country_event={id=dpe_hw_duel.1}}',
         'Changed DPE duel')
    need(re.search(r'\bid\s*=\s*dpe_hw_duel\.1\b',masked(read(dpe,'events/dpe_honourbound_warrior.txt'))),
         'Missing duel event')
    i = actions.index(gates[0])+len(gates[0])-1
    out[BASE] = actions[:i]+'\t'+extra+'\n\t\t'+actions[i:]
    out[INSULT] = '# The DPE duel is included in the Base action in zzz_actions.txt.\n'

    # Use the stock eligibility, modifiers and weighting. DPE adds marriage
    # handling only; retain the shared unlock tooltip exactly once.
    perk = block(read(game,STOCK,55000),'ap_xeno_compatibility')
    dperk = check_one(read(dpe,XENO,2912),'ap_xeno_compatibility')
    old, new = block(perk,'on_enabled'), block(dperk,'on_enabled')
    need(re.sub(r'\s+','',old)=='on_enabled={custom_tooltip="allow_crossbreeding"}'
         and new.count('allow_crossbreeding')==1 and 'cc_interspecies_marriage' in new
         and 'cc_has_had_interspecies_marriage' in new, 'Changed ascension effect')
    need(all(x in perk for x in ['has_megacorp_dlc','refugee_attraction',
          'add_attunement_the_composer_of_strands','ethic_absolute_xenophile']),
         'Changed stock ascension')
    out[XENO] = perk.replace(old,new)+'\n'

    # 4.6.2 stock action.89 is a carrier_event registered on both callbacks,
    # just like the four DPE carrier_event destinations. No purge remapping.
    stock = read(game,'common/on_actions/00_on_actions.txt')
    events = '\n'.join(masked(read(dpe,'events/'+f+'.txt')) for f in
                       ['cc_cleanup_colony_events','dpe_spiritualist_mission','dpe_royal_marriages_events'])
    for name,(length,transfer,loss) in HOOKS.items():
        path = 'common/on_actions/'+name+'.txt'
        s = read(dpe,path,length)
        for suffix,target in [('transfer',transfer),('ownerless',loss)]:
            if not target:
                continue
            before,after = 'on_planet_'+suffix,'on_colony_'+suffix
            hook = block(s,before)
            need(re.sub(r'\s+','',masked(hook)) == before+'={events={'+target+'}}'
                 and after not in masked(s) and 'action.89' in block(stock,after)
                 and before not in masked(stock), 'Unexpected callback '+path)
            need(len(re.findall(r'\bcarrier_event\s*=\s*\{\s*id\s*=\s*'+re.escape(target)+r'\b',events))==1,
                 'Missing or changed event '+target)
            s = s.replace(hook,hook.replace(before,after,1))
        out[path] = s
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('workshop',type=Path)
    p.add_argument('--out',type=Path,help='New private staging directory outside sources and repository')
    args = p.parse_args()
    game, ws = args.game.resolve(strict=True), args.workshop.resolve(strict=True)
    files = prepare(game,ws)
    print('Checked local insult, ascension and five colony callbacks. No engine compatibility test.')
    if not args.out:
        return
    dest = args.out.parent.resolve(strict=True) / args.out.name
    need(args.out.name not in ('','.','..') and not dest.is_symlink() and not dest.exists()
         and not any(dest.is_relative_to(root) for root in (game,ws,Path(__file__).resolve().parents[1])),
         'Expected a new, private output directory outside the source trees')
    dest.mkdir()
    mod = dest/'mod'
    package = mod/'sihai_dpe46'
    for path,s in files.items():
        f = package/path
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(s)
    desc = 'name="Sihai DPE + Base (private experimental overlay)"\nversion="0.1"\nsupported_version="4.6.2"\n'
    (package/'descriptor.mod').write_text(desc,encoding='utf-8')
    (mod/'sihai_dpe46.mod').write_text(desc+'path="mod/sihai_dpe46"\n',encoding='utf-8')
    print('Staged privately. Never redistribute. Regenerate after updates. No files installed.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError) as e:
        raise SystemExit(str(e))
