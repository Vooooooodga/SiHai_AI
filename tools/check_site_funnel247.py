"""Deterministic RC43 outpost audit cases. No user files or game process."""
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from evidence_frontier231 import report as replay
from frontier231 import _ballot, _check_rules, _clock
from site_funnel247 import _CAUSES, funnel, report


T = '101 202 303 404'
LIFE = (0,'SIHAI248 CHART_DAYS 600')


def campaign(new=True):
    records = [(0,'SIHAI START 1.1.0 single player'),(0,'SIHAI COLLECTION 1.1.0 RC43'),
               (0,'SIHAI147 OBS ready'),(0,'SIHAI231 OBS ready')]
    return records+([(0,'SIHAI247 OBS ready')] if new else [])


def case(new=True):
    rank = 'N=1 ' if new else ''
    return campaign(new)+[
        (1,'SIHAI234 CHART Alpha / Starlight'),
        (2,f'SIHAI71 PROPOSAL {T}')
    ]+([(2,f'SIHAI247 HEARING {T} / Alpha')] if new else [])+[
        (2,f'SIHAI231 SCORES {T} {rank}1 1 1 1 / Alpha / Starlight'),
        (2,f'SIHAI231 POST {T} 250 250 1 / Alpha / Starlight / Starlight')
    ]+([(2,f'SIHAI247 GATE scored {T} / Alpha')] if new else [])+[
        (2,f'SIHAI231 PROJECT {T} 2 2 250 250 / Alpha'),
        (2,f'SIHAI231 AXIS {T} 3 3 / Alpha'),
        (2,f'SIHAI39 ADVICE edge {T}'),
        (2,f'SIHAI230 BID {T} 250 / Alpha / Starlight'),
        (2,f'SIHAI44 PROJECT post {T}'),
        (3,f'SIHAI232 SELECT {T} / Alpha / Starlight'),
        (3,f'SIHAI230 POST open short {T}'),
        (3,f'SIHAI230 POST open material_alloys {T}'),
        (3,f'SIHAI230 POST open below_200 {T}'),
        (3,f'SIHAI44 STEP input_wait {T}'),
        (4,f'SIHAI230 VISIT advance {T} / Alpha'),
        (4,f'SIHAI230 READ advance {T} / Alpha'),
        (5,f'SIHAI44 ENACT site {T}'),
        (155,f'SIHAI44 CHECKPOINT no_tracked_signal {T}'),
        (199,'SIHAI239 CHECK open Alpha / Starlight'),
        (200,f'SIHAI230 BUILT {T} / Alpha / Starlight'),
        (200,'SIHAI239 POST Alpha / Starlight'),
        (500,'SIHAI TEST end')]


def change(rows, focus, old, new):
    return [(d,m.replace(old,new) if focus in m else m) for d,m in rows]


class Outposts(unittest.TestCase):
    def test_concentration_cost_requires_adjacent_confirmed_scores(self):
        rows = change(case(),'231 POST','250 250 1','250 250 2')
        rows.insert(len(campaign()),(0,'SIHAI257 OBS ready'))
        i = next(i for i,(_,m) in enumerate(rows) if '231 SCORES' in m)
        rows[i:i+1] = [(2,f'SIHAI257 WIDTH {T} 3 yes / Alpha / Hub'),
                       (2,f'SIHAI231 SCORES {T} N=1 1 0 1 0 / Alpha / Hub'),
                       (2,f'SIHAI257 WIDTH {T} 2 no / Alpha / Starlight'),
                       (2,f'SIHAI231 SCORES {T} N=2 1 1 1 1 / Alpha / Starlight')]
        text = ''.join(replay(rows))
        self.assertIn('打破并列 1 轮',text)
        self.assertIn('按原遍历顺序首选变化 1 轮',text)
        for bad in (rows[:i]+rows[i+1:],change(rows,'257 WIDTH','3 yes','2 yes'),
                    change(rows,'257 WIDTH','Hub','Other'),rows[:i]+[rows[i]]+rows[i:],
                    [(d+int('257 WIDTH' in m),m) for d,m in rows]):
            self.assertIn('枢纽守备记录缺失或不一致',''.join(replay(bad)))
        self.assertNotIn('枢纽守备',''.join(replay(case())))

    def test_via_requires_declaration_and_adjacent_matching_ticket(self):
        rows = case()
        self.assertNotIn('两跳机会',''.join(report(rows)))
        via = (2,f'SIHAI249 VIA {T} / Alpha / Starlight')
        bid = next(i for i,(_,m) in enumerate(rows) if 'SIHAI230 BID' in m)
        rows.insert(bid,via)
        with self.assertRaises(ValueError):
            funnel(rows)
        rows.insert(len(campaign()),(0,'SIHAI249 OBS ready'))
        c,_,_ = funnel(rows)
        for k in ('via','via_selected','via_read','via_built','via_read_built'):
            self.assertEqual(c[k],1,k)
        for bad in (change(rows,'VIA','Alpha','Beta'),change(rows,'VIA','Starlight','Other'),
                    change(rows,'VIA',T,'102 202 303 404'),change(rows,'BID','250','500'),
                    rows[:bid+1]+[via]+rows[bid+1:],rows[:bid+1]+rows[bid+2:bid+3]+[via]+rows[bid+3:]):
            c,_,_ = funnel(bad)
            self.assertEqual((c['via'],c['via_read_built']),(0,0))
        c,_,_ = funnel([(d,m) for d,m in rows if 'SIHAI230 READ' not in m])
        self.assertEqual((c['via'],c['via_built'],c['via_read_built']),(1,1,0))

    def test_clock_is_per_log_not_per_release(self):
        # Old and new observers use the same package version. Compare both
        # in one process and then read the unmarked capture again.
        source = case()
        chart = source[len(campaign())]
        for age in (279,280,359,360,369,370,600):
            vote = [(d+age-1,m) for d,m in source if d>=2]
            for updated in (False,True,False):
                head = campaign()+([LIFE] if updated else [])+[chart]
                tick = 'shifted' if updated else 'blocked'
                head.append((1,f'SIHAI247 CLOCK {tick} Alpha / Starlight'))
                c,w,_ = funnel(head+vote)
                limit = 370 if updated else 280
                self.assertEqual((c['life'],c['window']),(limit+230,limit))
                for tag in ('proposed','tickets','selected','scored','read_rows'):
                    self.assertEqual(c[tag],int(age<limit),(tag,age,updated))
                extra = int(280<=age<limit)
                self.assertEqual((c['extended'],c['shifted_proposed'],c['shifted_hearing']),(extra,extra,extra))
                if age<limit:
                    self.assertEqual(w['selected'][0][1],min(358,limit+230-age-1))
                pending = funnel(head+[(age+1,'SIHAI TEST end')])[0]
                self.assertEqual(pending['pending'],int(age<limit))
                self.assertEqual(pending['rest_missing'],int(not updated and age>=limit))

    def test_border_recovery_shares_window_and_names(self):
        base = campaign()+[LIFE,(0,'SIHAI239 CHECK ready Alpha / Start'),
                 (1,'SIHAI239 POST Alpha / Start'),(1,'SIHAI247 BORDER Alpha / Starlight / Start'),
                 (1,'SIHAI238 PROSPECT also Alpha / Starlight'),(1,'SIHAI234 CHART Alpha / Starlight'),
                 (1,'SIHAI247 CLOCK shifted Alpha / Starlight')]
        for age in (359,360,369,370):
            rows = base+[(d+age-1,m) for d,m in case() if d>=2]
            self.assertIn(f'补登已有勘测 1 处，后续提案 {int(age<370)} 处',''.join(report(rows)))
        for age in (279,280,359,360,369,370,510,599,600):
            c = funnel(base+[(age+1,base[-2][1])])[0]
            self.assertEqual(c['unique'],2*int(age==600))
            self.assertEqual(c['rest_shifted'],int(age==600))
        other = change(base[-2:-1],'CHART','Alpha','Beta')[0]
        self.assertEqual(funnel(base+[other])[0]['unique'],2)

    def test_build_deadline_caps_extended_bids(self):
        for updated,age,last in ((False,279,510),(True,369,600)):
            head = campaign()+([LIFE] if updated else [])+[(1,'SIHAI234 CHART Alpha / Starlight')]
            head += [(d+age-1,m) for d,m in case() if 2<=d<=5]
            for day in (last-1,last,last+1):
                c = funnel(head+[(day,'SIHAI TEST end')])[0]
                self.assertEqual(c['awaiting'],int(day<=last))
                end = [(day-1 if d==199 else day,m) for d,m in case() if 199<=d<=200]
                self.assertEqual(funnel(head+end)[0]['built'],int(day<=last))
        # A new chart lifetime must never extend the 359-day ticket itself.
        for delta in (358,359,360):
            rows = [(d,m) for d,m in case() if d<=5]
            rows.insert(len(campaign()),LIFE)
            end = [(delta+1 if d==199 else delta+2,m) for d,m in case() if 199<=d<=200]
            self.assertEqual(funnel(rows+end)[0]['built'],int(delta<359))

    def test_mixed_or_late_clock_rejected(self):
        head,tail = campaign(),case()[len(campaign()):]
        for marks in ([LIFE,LIFE],[(1,LIFE[1])],[(0,'SIHAI248 CHART_DAYS 510')],
                      [(0,LIFE[1]+'0')],[(0,LIFE[1]+' / invalid')]):
            with self.assertRaises(ValueError):
                funnel(head+marks+tail)
        for rows in ([LIFE]+head+tail,head+tail+[(500,LIFE[1])],
                     head+[LIFE]+tail+[(500,'SIHAI NATIVE RESUME 1.1.0')],
                     head+tail[:1]+[(1,'SIHAI247 CLOCK shifted Alpha / Starlight')]+tail[1:]):
            with self.assertRaises(ValueError):
                funnel(rows)

    def test_current_and_archived(self):
        for new in (True,False):
            rows = case(new)
            c,w,_ = funnel(rows)
            for key in ('unique','scored','replayed','verified','tickets','selected','short','alloy200',
                        'wait','read_rows','wait_read','no_signal','built','read_built'):
                self.assertEqual(c[key],1,key)
            self.assertEqual(c['gate_scored'],int(new))
            self.assertEqual(w['read'],[(496,357)])
            self.assertEqual(c['approved_read'],0)
            self.assertIn('核实 1 轮',replay(rows)[0])
            summary = '\n'.join(report(rows))
            for private in ('Alpha','Starlight',T):
                self.assertNotIn(private,summary)
            self.assertEqual('旧日志无具名评议入口' in summary,not new)

    def test_ordinal_cannot_hide_gaps_or_duplicate_a_candidate(self):
        rows = case()
        idx = next(i for i,(_,m) in enumerate(rows) if 'SCORES ' in m)
        rows = change(rows,'231 POST','250 250 1','250 250 2')
        for ordinal in ('N=2','N=1','N=3','N=02',''):
            duplicate = (2,rows[idx][1].replace('N=1',ordinal))
            data = rows[:idx+1]+[duplicate]+rows[idx+1:]
            c = funnel(data)[0]
            self.assertEqual(c['replayed'],int(ordinal=='N=2'))
            self.assertEqual(c['verified'],int(ordinal=='N=2'))
            self.assertIn(f"核实 {c['replayed']} 轮",replay(data)[0])
        c = funnel(rows)[0]
        self.assertEqual((c['short_record'],c['verified']),(1,0))
        self.assertFalse(funnel(change(case(False),'SCORES',T,T+' N=1'))[0]['replayed'])

    def test_unknowns_and_ticket_reuse(self):
        for target in ('247 HEARING','247 GATE','231 SCORES','231 POST'):
            c = funnel(change(case(),target,'Alpha','Other'))[0]
            self.assertEqual((c['bad_gate'],c['replayed']),(1,0))
        for marker in ('247 HEARING','247 GATE','71 PROPOSAL','232 SELECT','230 BID'):
            rows = [row for row in case() for _ in range(1+int(marker in row[1]))]
            c = funnel(rows)[0]
            if marker.startswith('247'):
                self.assertFalse(c['gate_scored'])
            else:
                self.assertFalse(c['read_rows'])
        with self.assertRaises(ValueError):
            funnel(case()+[(500,'SIHAI START 1.1.0 single player')])
        with self.assertRaises(ValueError):
            funnel(case()+[(500,'SIHAI247 OBS ready')])
        with self.assertRaises(ValueError):
            funnel(case()+[(499,'SIHAI TEST end')])

    def test_prior_visit_cannot_prove_read(self):
        for ref in ('VISIT','READ'):
            for src,dst in (('Alpha','Other'),('advance','caution')):
                self.assertFalse(funnel(change(case(),ref,src,dst))[0]['read_rows'])
        rows = [(2 if 'VISIT' in m or 'READ' in m else d,m) for d,m in case()]
        rows.sort(key=lambda pair:pair[0])
        c = funnel(rows)[0]
        self.assertEqual((c['before_selection'],c['ambiguous_budget'],c['read_rows']),(1,1,0))
        rows = [(92 if 'VISIT' in m or 'READ' in m else d,m) for d,m in case()]
        self.assertFalse(funnel(sorted(rows,key=lambda pair:pair[0]))[0]['read_rows'])

    def test_next_day_confirmation_and_deadline(self):
        for day,ok in ((360,1),(361,0)):
            rows = [(day-1 if d==199 else day if d==200 else d,m) for d,m in case()]
            self.assertEqual(funnel(rows)[0]['built'],ok)
            self.assertFalse(funnel(change(rows,'239 POST','Alpha','Other'))[0]['built'])
        self.assertEqual(funnel(case()[:-4])[0]['awaiting'],1)
        rows = case()[:-4]+[(200,'SIHAI SURVEY outpost observed in recorded system')]
        self.assertIn('实际建成数量未知',''.join(report(rows)))
        self.assertFalse(funnel([p for p in case() if '239 CHECK' not in p[1]])[0]['built'])

    def test_shortage_and_recheck_are_not_debits(self):
        rows = [p for p in case() if p[0]<=3]
        rows += [(3,f'SIHAI230 POST open below_150 {T}')]
        rows += [(35,f'SIHAI230 POST check {tag} {T}') for tag in ('short','material_alloys','below_200')]
        c = funnel(rows+[(78,f'SIHAI230 POST close expired {T}')])[0]
        self.assertEqual((c['check_alloy'],c['early_close'],c['below150'],c['margin'],c['read_rows']),(1,1,1,0,0))
        rows = [p for p in case() if p[0]<=3 and '230 POST' not in p[1] and '44 STEP' not in p[1]]
        rows += [(3,f'SIHAI230 POST open {tag} {T}') for tag in ('not_short','below_200','margin_used')]
        c = funnel(rows)[0]
        self.assertEqual((c['short'],c['clear'],c['margin'],c['alloy200'],c['read_rows']),(0,1,1,0,0))
        approved = (4,f'SIHAI44 ENACT site {T}')
        c = funnel(rows+[approved])[0]
        self.assertEqual((c['relieved'],c['relieved_approved']),(1,1))
        blocked = change(rows,'230 POST open','not_short','short')
        c = funnel(blocked+[approved])[0]
        self.assertEqual((c['margin'],c['relieved'],c['relieved_approved']),(1,0,0))
        for bad in (rows[:-1]+[(4,rows[-1][1])],rows+[rows[-1]],rows[:-2]+rows[-1:],
                    rows+[(3,f'SIHAI230 POST open below_150 {T}')],
                    change(rows,'230 BID','250','-250')):
            c = funnel(bad+[approved])[0]
            self.assertEqual((c['margin'],c['bad_margin']),(0,1))

    def test_cooldown_covers_only_its_own_chart(self):
        tick = (1,'SIHAI247 CLOCK blocked Alpha / Starlight')
        head = campaign()+[(1,'SIHAI234 CHART Alpha / Starlight')]
        tail = [(281,'SIHAI TEST end')]
        c = funnel(head+[tick]+tail)[0]
        self.assertEqual((c['rest_blocked'],c['rest_missing'],c['clock_missing']),(1,1,0))
        for bad in ([],[tick,tick],[(2,tick[1])],[(1,tick[1]+' II')]):
            c = funnel(head+bad+tail)[0]
            self.assertEqual((c['rest_blocked'],c['clock_missing']),(0,1))
        c = funnel(head+[tick]+case()[len(head):])[0]
        self.assertEqual((c['rest_reopened'],c['rest_missing']),(1,0))
        c = funnel(head+[tick,(280,'SIHAI TEST end')])[0]
        self.assertEqual((c['rest_blocked'],c['rest_missing']),(1,0))

    def test_country_reason_requires_same_ticket_and_window(self):
        def branch(day,actor='Alpha'):
            return [(day,f'SIHAI71 PROPOSAL {T}'),(day,f'SIHAI247 HEARING {T} / {actor}'),
                    (day,f'SIHAI247 GATE no_route {T} / {actor}')]
        rows = campaign()+[(1,'SIHAI234 CHART Alpha / Starlight')]
        self.assertEqual(funnel(rows+branch(280))[0]['pending'],1)
        tail = [(281,'SIHAI TEST end')]
        for day,actor,ok in ((280,'Alpha',1),(281,'Alpha',0),(100,'Other',0)):
            c = funnel(rows+branch(day,actor)+tail)[0]
            self.assertEqual((c['window_no_route'],c['no_window']),(ok,1-ok))
        again = [(d,m.replace(T,'102 202 303 404')) for d,m in branch(200)]
        self.assertEqual(funnel(rows+branch(10)+again+tail)[0]['many_windows'],1)

    def test_new_border_does_not_count_as_a_second_survey(self):
        rows = case()[:-1]+[(200,'SIHAI247 BORDER Alpha / Other / Starlight'),
                           (200,'SIHAI238 PROSPECT only Alpha / Other'),
                           (200,'SIHAI234 CHART Alpha / Other')]
        self.assertIn('补登已有勘测 1 处',''.join(report(rows)))
        self.assertNotIn('补登已有勘测 1 处',''.join(report(change(rows,'247 BORDER','Alpha','Other'))))

    def test_observer_reuses_live_branches(self):
        src = Path(__file__).resolve().parents[1]/'mod/sihai/common/scripted_effects/sihai_civil71.txt'
        original = src.read_text(encoding='utf-8-sig')
        survey = src.with_name('sihai_survey.txt').read_text(encoding='utf-8-sig')
        observed = _clock(survey)
        self.assertEqual(observed.count('SIHAI247 CLOCK'),3)
        self.assertEqual([observed.count(f'sh_consult39_rest value > {k}') for k in (279,369)],[1,1])
        self.assertLess(observed.index('CLOCK blocked'),observed.index('CLOCK shifted'))
        self.assertEqual(observed.count('set_timed_'),survey.count('set_timed_'))
        _check_rules(src.parents[2],original)
        observer = _ballot(original)
        self.assertNotIn('SIHAI257 WIDTH', original)
        self.assertEqual(observer.count('SIHAI257 WIDTH'),2)
        self.assertLess(observer.rindex('SIHAI257 WIDTH'),observer.index('SIHAI231 SCORES'))
        self.assertEqual(observer.count('which = sh257_exits'),original.count('which = sh257_exits'))
        self.assertEqual(set(re.findall(r'SIHAI247 GATE (\w+)',observer)),set(_CAUSES))
        self.assertEqual(observer.count('SIHAI247 HEARING '),1)
        self.assertEqual(observer.count('{'),observer.count('}'))
        for key in ('any_','every_','random_','sh_chart28_witness','sh_risk46','sh_claim87_independent',
                    'set_timed_','country_event =','sh_c71_submit =','sh229_rank ='):
            self.assertEqual(observer.count(key),original.count(key),key)


if __name__=='__main__':
    unittest.main()
