"""Compare postwar motives in the generated observer and trace actual assessments.

python3 -IB tools/check_trial293.py OBSERVER [--before OLD_OBSERVER]
python3 -IB tools/check_trial293.py HISTORICAL_OBSERVER --log PATH/game.log

The historical reconstruction can identify a unique candidate by display
name. It cannot establish identity, replacement eligibility or causality.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import statements
from check_naval286 import check_source, validate
from evidence_navy286 import match, valid, MOTIVE
from observe_naval286 import TAG, SNAPSHOT, without_rearm
from prepare_dpe46 import block, compact, need
from prepare_market133 import NAVAL, RECOVERY
from review_decisions import read_campaign, date

MIL = 'common/scripted_effects/sihai_military.txt'
AGE = 'common/scripted_effects/sihai_age.txt'
ASSESS = re.compile(r'SIHAI240 ASSESS (hold|defend) country=(.+) target=(.+)')


def control(mod, old=False):
    """Exercise the real observer predicate, keeping the original bid live.
    Yard/stock qualifications are inputs, not claims about a campaign.
    """
    source = check_source(mod)
    part = source.split(SNAPSHOT,1)[1].split('log = "'+TAG+'alternative ',1)
    need(len(part)==2, 'Missing comparison')
    guard = part[0].rsplit('else_if = {',1)[1].strip()
    if not old:
        need(compact(guard)=='limit={'+compact(without_rearm(mod))+'}', 'Unexpected comparison')
    # Same character-level parser used for the game's scripts, with true
    # branch conditions taken from the package, not from log categories.
    def parse(s):
        row, = statements(mod, NAVAL, extract=lambda _: s)
        return row[1]
    observed = parse(guard)
    build = parse('test = { OR = { sh135_build_alloys = yes sh135_build_food = yes } }')
    recover = parse('test = { '+RECOVERY+' }')
    trig = mod/'common/scripted_triggers'
    bodies = {k:v for pattern in ('sihai_mask80_route.txt','sihai_refit.txt')
              for k,v,_ in statements(trig,pattern)
              if k in ('sh135_build_alloys','sh135_build_food','sh135_refit_clear','sh139_refit_priority')}

    def allows(rows,rearm):
        def step(row):
            k,v,at=row
            if k=='AND': return all(map(step,v))
            if k=='OR': return any(map(step,v))
            if k=='NOT': return not any(map(step,v))
            if k=='has_country_flag': return v in flags
            if k=='is_variable_set':
                need(v=='sh142_bid','Unexpected variable')
                return rearm
            if k=='count_neighbor_country':
                need(v[0][1]=='1' and v[0].operator=='=' and v[1][1][0][:2]==('sh128_pair','yes'),
                     'Review sole candidate comparison')
                return peers==1
            need(v in ('yes','no'),str(at))
            active = (all(map(step,bodies[k])) if k in bodies else
                      rearm if k=='sh_intel123_rearm' else facts[k])
            return active==(v=='yes')
        return all(map(step,rows))

    count = changes = 0
    covered = set()
    for kind, bio, gate, ship, upgrade, peer_count in product(
            ('build','shortfall','none'), (True,False), (True,False), (True,False), (True,False), (1,2)):
        peers = peer_count
        flags = {'sh_stellar79'}
        if kind=='build': flags.add('sh_refit28_build')
        if kind=='shortfall': flags.add('sh_refit28_due')
        if ship: flags.add('sh_w30_ship')
        if upgrade: flags.add('sh_refit28_upgrade')
        facts = dict(country_uses_bio_ships=bio, stellarai_mineral_navy=False, stellarai_alloy_navy=not bio,
                     stellarai_food_navy=bio, stellarai_managed_empire=True, sh139_refit_currency=True,
                     sh_mask80_route=True, sh132_dispatch=False, sh_mask80_stellar=False,
                     sh_bid33_sh_refit28_build_alloys=gate and not bio,
                     sh_bid33_sh_refit28_build_food=gate and bio, sh152_refit_gap=gate and not upgrade)
        need(not allows(build,True), 'Active ordinary bid must exclude a simultaneous refit')
        # With a single report suppressed, both rearm and bid are false.
        expected = peers==1 and (allows(build,False) or allows(recover,False))
        found = allows(observed,True)
        if expected: covered.add((kind,bio))
        changes += int(found!=expected)
        need(found==(False if old else expected),str((kind,bio,gate,ship,upgrade,peers)))
        count+=1
    need(covered==set(product(('build','shortfall'),(True,False))), 'Missing a live replacement case')
    print('旧观察' if old else '当前观察',count,'组，漏报或误报替代理由',changes,'组。只验候选资格。')


def validate_assessments(mod,log):
    """Reject a changed assessment lifetime or unverified log site."""
    src=(mod/MIL).read_text(encoding='utf-8-sig')
    age=block((mod/AGE).read_text(encoding='utf-8-sig'),'^sh_date_assessment')
    need('set_timed_country_flag={flag=sh143_navy@fromdays=240}' in compact(age),
         'Review eligibility period')
    body=block(src,'^sh_assess_visible')
    need(body.count('sh_date_assessment = yes')==1 and body.count('SIHAI240 ASSESS ')==2 and
         body.rindex('SIHAI240 ASSESS ') < body.index('sh_date_assessment = yes'),
         'Assessment logs no longer precede the record')
    writers=[]
    for folder in ('common','events'):
        for path in (mod/folder).rglob('*.txt'):
            need(not path.is_symlink(), 'Linked installation')
            raw=path.read_bytes()
            if b'sh143_navy' not in raw and b'sh_date_assessment' not in raw: continue
            code=compact(raw.decode('utf-8-sig'))
            for token in ('sh_date_assessment=yes','set_timed_country_flag={flag=sh143_navy','set_country_flag=sh143_navy'):
                writers.extend([path.relative_to(mod).as_posix()]*code.count(token))
    scenario='events/sihai_scenario_intel.txt'
    need(sorted(writers) in [sorted([MIL,AGE]),sorted([MIL,AGE,scenario])], 'Review additional writers')
    sites = {str(i):msg[1] for i,line in enumerate(src.splitlines(),1)
             if (msg:=re.search(r'log = "SIHAI240 ASSESS (hold|defend) country=',line))}
    found=0
    for line in log.read_text(encoding='utf-8-sig').splitlines():
        if '. SIHAI240 ASSESS ' not in line: continue
        m = re.search(re.escape(MIL)+r':(\d+) @ scripted effect sh_assess_visible at ',line)
        record=ASSESS.fullmatch(line.split('. ',1)[-1])
        need(m and record and sites.get(m[1])==record[1], 'Assessment outside the verified branch')
        found+=1
    return found


def candidate(rows,i,actor):
    candidates=[]
    day=rows[i][0]
    for j in range(i-1,-1,-1):
        when,line=rows[j]
        if day-when>240: break
        if line.startswith('SIHAI228 INTEL '): return None
        m=ASSESS.fullmatch(line)
        if not m or m[2]!=actor: continue
        if day-when==240 or actor==m[3] or not valid(m[3]): return None
        candidates.append((j,m[3],m[1]))
    return candidates[0] if len(candidates)==1 else None


def history(mod,log):
    rows=read_campaign(log,require_new_trial=True)[1]
    n=validate_assessments(mod,log)
    need(n==sum(bool(ASSESS.fullmatch(line)) for _,line in rows),'Unparsed assessment')
    validate(rows,log,check_source(mod))
    positions={(day,line[len(MOTIVE):]):i for i,(day,line) in enumerate(rows) if line.startswith(MOTIVE)}
    seen=set()
    total=0
    for day,actor,good,kind,peer in match(rows)[1]:
        match_at=candidate(rows,positions[day,actor],actor)
        if not match_at: continue
        j,target,posture=match_at
        if peer: need(peer==target,'Contemporaneous peer disagrees')
        total+=1
        print(date(day), actor, '→',target, good, posture, day-rows[j][0],'天',
              '与前笔共用同一候选记录' if j in seen else '')
        seen.add(j)
    print('付款前 240 天按国名仅见一条候选评估',total,'次，涉及',len(seen),'条记录。'
          '重名、改名、未记载的报告和替代采购均不能排除，不据此认定唯一原因。')


def cases():
    a='SIHAI240 ASSESS hold country=A target=B'
    def one(*records): return candidate([*records,(250,MOTIVE+'A')],len(records),'A')
    need(one((11,a))==(0,'B','hold') and one((10,a)) is None and one((9,a)) is None,'Wrong lifetime')
    need(not one((11,a),(12,a)) and not one((11,a),(15,a.replace('=B','=C'))),'Duplicate')
    need(not one((11,a.replace('=A','=C'))) and not one((11,a.replace('=B','=A'))),'Wrong actor')
    need(not one((11,a),(19,'SIHAI228 INTEL begin A')),'Controlled writes')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('observer',type=Path)
    parser.add_argument('--before',type=Path)
    parser.add_argument('--log',type=Path)
    opts=parser.parse_args()
    cases()
    if opts.log:
        history(opts.observer,opts.log)
    else:
        if opts.before: control(opts.before,True)
        control(opts.observer)
