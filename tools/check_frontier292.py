"""Replay the second approach to an already surveyed mine or habitable world.

python3 -IB tools/check_frontier292.py PLAYER [OBSERVER] [--before PRIOR_PLAYER] [--log GAME_LOG]
The day of the new station, direction and all non-geographic qualifications
are supplied. No ship order, payment or actual construction is inferred.
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_frontier_action249 import weight_fn
from check_horizon248 import ballot, load, site
from check_passage249 import setup, MARK, LEAD
from prepare_dpe46 import need


REST='sh_consult39_rest'
JOIN='sh292_joined@root'
TARGET='sh232_target@root'


def check(mod, old=False):
    factory=setup(mod)
    plan,=[v for k,v,_ in statements(mod/'common/scripted_effects','sihai_civil71.txt')
           if k=='sh_civil71_plan']
    delay,=[int(named(v,'days')) for k,v,_ in plan if k=='set_timed_country_flag'
            and named(v,'flag')==REST]
    need(delay==353,'Revisit annual spacing')

    def first(*, habitat=False, hearing=19):
        # H owns a working post. H-B and H-A-B are all real lanes.
        f=factory()
        f.lanes.add(frozenset('HB'))
        f.graph['H'].append('B')
        f.graph['B'].append('H')
        if not habitat:
            f.data['world'].update(is_colonizable='no',has_deposit_for='shipclass_mining_station',
                                   num_minerals=3)
        f.observe('B',1)
        need(f.eligible('B') and f.ends['B',MARK]==601 and ('B',JOIN) not in f.ends,
             'A single approach used the two-lane reason')
        if hearing:
            f.ends['root',REST]=hearing+delay
        return f

    def next_review(f,day):
        # An unfinished observation elsewhere advances the clock only.
        history=f.ends.copy()
        f.observe('C',day,complete=False)
        need(history==f.ends and f.ends.get(('root',REST),0)<=day,'Not a free review')
        return f.eligible('B')

    for habitat in (False,True):
        for day in (370,371):
            f=first(habitat=habitat)
            f.built(day)
            expected=not old or day==371
            need(f.ends['B',MARK]==f.ends['root',LEAD]==(day+600 if expected else 601),
                 'Unexpected term on day '+str(day))
            need(next_review(f,379)==expected,'One day of earlier completion lost the next review')
            need(('B',TARGET) not in f.ends and not f.flags,'Survey created an authorization')

    if old:
        print('Prior comparison at day 379. Station at day 370: ineligible, at day 371: eligible.')
        return

    # The scheduled review already ran. Supply every possible delay while
    # its ordinary cooldown is live, without assuming an annual re-vote.
    for offset in range(delay):
        f=first(hearing=370-offset)
        f.built(370)
        need(next_review(f,370-offset+360),'Missed second approach at offset '+str(offset))

    # A chart with >590 days left can already cover 360 days.
    for day in (10,11):
        f=first(hearing=9)
        f.built(day)
        need(f.ends['B',MARK]==(601 if day==10 else 611),'Annual margin changed')
        need(next_review(f,day+360),'Annual margin insufficient')

    for cause in ('unknown','blind','blocked','occupation','no_lane','selected','no_hearing','low'):
        f=first(hearing=None if cause=='no_hearing' else 19)
        if cause=='unknown':
            f.data['B']['surveyed']=False
        elif cause=='blind':
            f.data['B']['is_in_sensor_range_of_country']='other'
        elif cause=='blocked':
            f.data['B']['has_access_fleet']='none'
        elif cause=='occupation':
            f.data['station']['is_controlled_by']='other'
        elif cause=='no_lane':
            f.lanes.remove(frozenset('AB'))
        elif cause=='selected':
            f.ends['B',TARGET]=420
        elif cause=='low':
            f.data['root']['is_difficulty']=2
        before=f.ends.copy()
        f.built(370)
        need(f.ends==before,'New term despite '+cause)

    f=first()
    f.built(370)
    now=f.ends.copy()
    need(now['B',JOIN]==now['B',MARK]==970,'Two-lane memory should die with the chart')
    for day in (370,371,381,739,740,969):
        f.built(day)
        need(now==f.ends,'Repeated completion extended the chart at '+str(day))
    need(not next_review(f,970),'Expired chart stayed alive')

    # Supply all other admission and economic conditions, and the same
    # two unexposed controlled neighbours, for the actual local ballot.
    f=first()
    f.built(370)
    need(next_review(f,379),'Mine was lost before ranking')
    result=ballot(load(mod),[site('B',2,0,retired=2,minerals=True)])
    need(result==('B',1000,1000,2),'Unexpected local ballot '+str(result))
    if (mod/'common/ai_budget/01_alloys_budget.txt').exists():
        budget=weight_fn(mod)
        f.fund(result[2],target='B')
        need(f.witness() and f.evaluate()[1],'Approved site no longer eligible')
        need(budget(result[2],True)==Decimal('0.25') and
             budget(result[2],True,age=90)==Decimal('0.20'),'Budget lost original expiry')
        f.data['B']['is_in_sensor_range_of_country']='none'
        need(not f.evaluate()[1] and budget(result[2],False)==Decimal('0.20'),
             'Lost sensors did not withdraw approval')
    print('Mine and habitat at days 370/371 both eligible at 379. All 353 live cooldown offsets, '
          '8 exclusions, duplicate and expired handoffs passed. Ballot under supplied conditions only.')


def history(path):
    from collections import Counter, defaultdict
    from evidence_colony239 import _events, _named, _station_receipts, _unique_charts
    from review_decisions import read_campaign
    from site_funnel247 import funnel, _gates, _index, _scored
    _,rows,_=read_campaign(path,require_new_trial=True)
    stats,_,_=funnel(rows)
    need(stats['numbered'] and stats['window']==370 and stats['life']==600,
         'Expected the 370-day hearing window, 600-day chart and same-ticket hearings')
    days=[d for d,_ in rows]
    events,ballots,counts=_events(rows)
    receipts,_=_station_receipts(events,counts,days)
    need(receipts is not None,'No next-day station receipts')
    sites=_unique_charts(events,days,600)
    hearings,_=_index(rows,True)
    linked=_gates(hearings,ballots,Counter())

    def find(pair,i):
        return next((j for j in events['CHART'].get(pair,())
                     if j in sites and j<i and days[i]-days[j]<370),None)
    scored,_,_=_scored(hearings,find,Counter())
    proposed={find(pair,i) for seq in ballots.values() if seq.get('bid')
              for stage,i,pair in _named(seq,days) if stage=='bid'}
    posts=defaultdict(list)
    for (actor,star),indices in events['POST'].items():
        posts[actor].extend((j,star) for j in indices if j in receipts)
    single=possible=previous=0
    for (actor,star),indices in events['CHART'].items():
        for i in sites.intersection(indices)-scored-proposed:
            if days[-1]-days[i]<370:
                continue
            active=[(j,d,tag) for j,d,tag in linked[actor] if i<j and d-days[i]<370]
            if len(active)!=1 or active[0][2]!='direction':
                continue
            single+=1
            j,day,_=active[0]
            # Same country and a different post are necessary but insufficient.
            # An observed build on the charted site itself ends the window.
            stop=min((receipts[k] for k,name in posts[actor] if name==star and receipts[k]>i),
                     default=len(rows))
            if any(j<k<stop and name!=star and 10<=days[k]-days[i]<370
                   and days[k]-day<353 for k,name in posts[actor]):
                possible+=1
            if stop<=j:
                previous+=1
    need(single==stats['window_direction'],'Direction count diverged')
    print('Historical timing only:',single,'charts with just one incompatible hearing,',
          previous,'had a confirmed station callback by then,',possible,'with another same-country post in time.',
          'Adjacency, the second approach and the next choice cannot be inferred.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mods',nargs='+',type=Path)
    parser.add_argument('--before',type=Path)
    parser.add_argument('--log',action='append',type=Path,default=[])
    args=parser.parse_args()
    if args.before:
        check(args.before,True)
    for mod in args.mods:
        check(mod)
    for path in args.log:
        history(path)
