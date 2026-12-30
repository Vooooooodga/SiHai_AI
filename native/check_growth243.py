"""Synthetic RC43 logs only. Run python3 -IB native/check_growth243.py."""
from io import BytesIO, StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
from read_growth243 import compare, score, EMPTY


RUN = '1234567890123456'
NONE = str(EMPTY)
MATCH = '有一条匹配的 AI 待办'


def fixture(survey=True, trial=True):
    mode = 'once' if trial else 'control'
    arm = ('survey-' if survey else '')+mode
    rows = [(0,'SIHAI COLLECTION 1.1.0 RC43'),(0,f'SIHAI233 RUN {RUN} {arm}'),
            (1,f'SIHAI243 ACTOR {RUN} 0 不明帝国'),(1,f'SIHAI243 ACTOR {RUN} v 不明帝国')]
    actor = dict(tick='5',run=RUN,slot='v',country='17',fleet='6')
    result = '22' if trial else '11'
    sub = result if survey else '318'
    original = NONE if survey and trial else '11'
    events = [
        ('SIHAI BATCH',dict(mode=arm if survey else 'frontier-'+arm,version='9281',schema='6')),
        ('SH_SURVEY' if survey else 'SH_SITE',dict(ready='1',run=RUN,mode=mode)),
        ('SH_SITE',dict(window='2')),
        ('SH_GROW',dict(**actor, option='11',rank='1',own='1',open='3',traits='3',
                        value='9' if survey else '-13')),
        ('SH_GROW',dict(**actor, option='22',rank='2',own='3' if survey else '2',
                        open='2' if survey else '1',traits='0' if survey else '4',
                        value='10' if survey else '13')),
        ('SH_GROW',dict(**actor, choice='rule' if trial else 'control',count='2',persona='6',
                        original=original,leader='22',result=result,subject=sub,total='2',complete='1'))]
    if survey:
        events.append(('SH_SURVEY',dict(**actor,ranked='1',tested='1',**{'return':'1'})))
    events.append(('SH_ACTION',dict(tick='5',run=RUN,domain='frontier',country='17',fleet='6',
                 kind='FleetSurveyDepositHolder' if survey else 'FleetBuildOrbitalStation',
                 subject=sub,after='1')))
    return rows,events


def report(rows,events):
    return '\n'.join(compare(rows,iter(events)))


def control(tick, survey=True, fleet='6', slot='v', country='17', original='11'):
    events = fixture(survey,False)[1][3:]
    for _,row in events:
        row.update(tick=str(tick),fleet=fleet,country=country)
        if 'slot' in row:
            row.update(slot=slot)
    events[2][1].update(original=original,result=original)
    if original not in ('11','22',NONE):
        events[2][1].update(total='3',complete='0')
    if survey or original==NONE:
        events[2][1].update(subject=original)
        events[-1][1].update(subject=original)
    return events


class Growth(unittest.TestCase):
    def test_passage_replay_is_role_and_evidence_specific(self):
        rows,events=fixture(False,False)
        events[3][1].update(open='1',traits='0',value='0')
        events[4][1].update(own='1',open='2',traits='8',value='1')
        events[5][1].update(persona='2')
        self.assertIn('唯一首选改变 1 种',report(rows,events))
        self.assertIn('性格改变首选 1/1',report(rows,events))
        # The direct opportunity has score zero, and is cheaper to reach.
        # Keeping an indirect +3 would incorrectly put the other site first.
        rows2,alt=fixture(False,False)
        alt[3][1].update(open='6',traits='4',value='0')
        alt[4][1].update(own='1',open='2',traits='8',value='-2')
        alt[5][1].update(persona='2',leader='11')
        self.assertIn('唯一首选改变 0 种',report(rows2,alt))
        alt[4][1]['value']='1'
        with self.assertRaises(ValueError):
            report(rows2,alt)
        for persona,expected in [(0,-2),(1,-3),(3,-2),(6,-3),(7,-4)]:
            events[5][1].update(persona=str(persona),leader='11')
            events[4][1].update(value=str(expected))
            self.assertIn('唯一首选改变 0 种',report(rows,events))
        for opened in ('0','3'):
            events[4][1].update(open=opened,value=str(score(False,1,int(opened),8,7)))
            with self.assertRaises(ValueError):
                report(rows,events)
        rows,events=fixture(True,False)
        events[3][1].update(open='1',traits='8')
        with self.assertRaises(ValueError):
            report(rows,events)

    def test_repeated_views_are_one_scene_even_with_another_ship(self):
        rows, events = fixture(True,False)
        events.pop()  # only the second occurrence has a matching request
        events += control(6,fleet='19') + control(7,slot='0',country='42')
        text = report(rows,events)
        self.assertIn('合并后，2 种局面，其中严格不同 2 种',text)
        self.assertIn('有匹配待办 2 种，其中严格不同 2 种',text)
        self.assertIn('单个局面最多重复评估 2 次',text)
        self.assertIn('战败记忆改变首选 2/2',text)

    def test_changed_local_facts_are_new_scenes(self):
        rows, events = fixture(False,False)
        other = control(6,False)
        row = other[0][1]
        row['open'] = '5'
        row['value'] = str(score(False,int(row['own']),5,int(row['traits']),int(other[2][1]['persona'])))
        self.assertIn('合并后，2 种局面',report(rows,events+other))

    def test_two_log_readers(self):
        from read_frontier import analyze as frontier
        from read_survey import analyze as survey

        def log(name,stream):
            f = Mock()
            f.name = name
            f.is_symlink.return_value = False
            f.is_file.return_value = True
            f.open.return_value = stream
            return f

        for analyze in (frontier,survey):
            for trial in (True,False):
                rows,events = fixture(analyze is survey,trial)
                messages = ['SIHAI START 1.1.0 single player',rows[1][1],rows[0][1],
                            'SIHAI147 OBS ready',rows[2][1],rows[3][1]]
                game = ''.join(f'[2200.1.1] Log effect, script.txt:1. {msg}\r\n' for msg in messages)
                plugin = ''.join(kind+' '+' '.join(f'{k}={v}' for k,v in fields.items())+'\n'
                                 for kind,fields in events)
                self.assertEqual(analyze(log('game.log',BytesIO(game.encode())),
                                         log('plugin.log',StringIO(plugin))), compare(rows,events))

    def test_both_policies_and_arms(self):
        for survey in (True,False):
            for trial in (True,False):
                data = report(*fixture(survey,trial))
                self.assertIn('编号 v',data)
                self.assertIn('返回 22' if trial else '返回 11',data)
                self.assertIn('星系编号' if survey else '主星编号 318',data)
                self.assertIn(MATCH,data)
                self.assertEqual('无法判断是否改选' in data,survey and trial)

    def test_defeat_can_change_winner(self):
        self.assertIn('局部信息首选 11，加入性格后 11，计入战败记忆后 22',report(*fixture()))

    def test_rule_edges(self):
        self.assertEqual([score(True,31,31,3,p) for p in range(8)], [8,8,13,13,8,8,13,13])
        self.assertEqual(score(False,1,31,3,7), -130)
        self.assertEqual(score(False,1,1,4,2), 10)
        self.assertEqual(score(False,1,1,5,2), 9)
        self.assertEqual(score(False,31,0,4,5), 134)
        self.assertEqual(score(False,1,1,4,2,legacy=True), 6)

    def test_corridor_cannot_outrank_closing_a_border(self):
        for persona in range(8):
            for traits in range(8):
                self.assertLess(score(False,1,1,traits,persona),score(False,1,0,traits,persona))
                self.assertEqual(score(False,1,1,traits,persona),score(False,2,2,traits,persona))
        self.assertNotIn('最高分并列',report(*fixture(False)))

    def test_tie_keeps_first_even_if_larger_id(self):
        rows,events = fixture(True,False)
        events[3][1].update(option='99',own='3',open='2',traits='0',value='10')
        events[5][1].update(original='99',result='99',subject='99')
        with self.assertRaises(ValueError):
            report(rows,events)
        events[5][1].update(leader='99')
        events[-1][1].update(subject='99')
        result = report(rows,events)
        self.assertIn(MATCH,result)
        self.assertIn('计入战败记忆后的最高分并列',result)
        self.assertIn('不能认定严格优胜',result)

    def test_outside_scope_control(self):
        for survey in (True,False):
            rows,events = fixture(survey,False)
            events[5][1].update(original='88',result='88')
            if survey:
                events[5][1].update(subject='88')
                events[-1][1].update(subject='88')
            with self.assertRaises(ValueError):
                report(rows,events)
            events[5][1].update(total='3',complete='0')
            self.assertIn('不可比',report(rows,events))

    def test_empty_construction_control(self):
        rows,events = fixture(False,False)
        events[5][1].update(original=NONE,result=NONE,subject=NONE)
        events[-1][1]['subject'] = NONE
        self.assertNotIn(MATCH,report(rows,events))

    def test_partial_or_tied_trial_is_not_an_intervention(self):
        for survey in (True,False):
            rows,events = fixture(survey)
            events[5][1].update(total='3',complete='0')
            with self.assertRaises(ValueError):
                report(rows,events)
            rows,events = fixture(survey)
            events[5][1].update(count='3',total='3')
            events.insert(5,('SH_GROW',events[4][1] | dict(option='33',rank='3')))
            with self.assertRaises(ValueError):
                report(rows,events)
            rows,events = fixture(survey)
            events[5][1].update(original='22')
            with self.assertRaises(ValueError):
                report(rows,events)

    def test_denominator_bounds_and_integrity(self):
        for survey,limit in [(False,64),(True,256)]:
            for total,complete in [('1','0'),('0','0'),('02','1'),('2','0'),
                                   ('3','1'),('2','2'),('2','01'),(str(limit+1),'0'),
                                   ('2',None),(None,'1')]:
                with self.subTest(survey=survey,total=total,complete=complete):
                    rows,events = fixture(survey,False)
                    for k,v in dict(total=total,complete=complete).items():
                        if v is None:
                            del events[5][1][k]
                        else:
                            events[5][1][k] = v
                    with self.assertRaises(ValueError):
                        report(rows,events)
            rows,events = fixture(survey,False)
            events[5][1].update(total=str(limit),complete='0')
            self.assertIn(f'可评分 2/{limit} 项',report(rows,events))
            events[5][1].update(count=str(limit),complete='1')
            with self.assertRaises(ValueError):
                report(rows,events)

    def test_wrong_or_ambiguous_action(self):
        for survey in (True,False):
            for key,val in [('country','3'),('fleet','7'),('subject','77'),('tick','6'),
                            ('kind','AddSystemClaim'),('after','0'),('domain','other')]:
                rows,events = fixture(survey)
                events[-1][1][key] = val
                self.assertNotIn(MATCH,report(rows,events))
            rows,events = fixture(survey)
            self.assertNotIn(MATCH,report(rows,events[:-1]))
            self.assertNotIn(MATCH,report(rows,events+events[-1:]))
            self.assertNotIn(MATCH,report(rows,events+[('SH_ACTION',dict(gap='1',tick='5'))]))
            self.assertIn(MATCH,report(rows,events+[('SH_ACTION',dict(gap='1',tick='6'))]))

    def test_survey_needs_actual_return(self):
        for key in ('return','tested','ranked'):
            rows,events = fixture()
            events[6][1][key] = '0'
            self.assertNotIn(MATCH,report(rows,events))
        self.assertNotIn(MATCH,report(rows,events[:6]+events[7:]))
        self.assertNotIn(MATCH,report(rows,events[:6]+events[:5:-1]))

    def test_invalid_run_identity_or_score(self):
        for i,changes in [
                (0,dict(schema='7')),(1,dict(run='9999999999999999')),(2,dict(window='6')),
                (3,dict(option=NONE)),(3,dict(traits='4')),(3,dict(own='0')),(3,dict(open='32')),
                (3,dict(rank='2')),(3,dict(value='10')),(3,dict(slot='0')),(3,dict(fleet='8')),
                (4,dict(option='11')),(4,dict(country='18')),(4,dict(tick='6')),(4,dict(own='03')),
                (5,dict(persona='8')),(5,dict(choice='control')),(5,dict(leader='11')),
                (5,dict(count='1')),(5,dict(subject='318')),(5,dict(result='11')),
                (6,dict(fleet='7')),(7,dict(run='8888888888888888'))]:
            with self.subTest(i=i,changes=changes),self.assertRaises(ValueError):
                rows,events = fixture()
                events[i][1].update(changes)
                report(rows,events)

    def test_truncated_repeated_or_unregistered(self):
        rows,events = fixture()
        for trace in (events[:4], events[:4]+events[5:], events+events[3:],
                      events+events[5:6], events+events[6:7]):
            with self.assertRaises(ValueError):
                report(rows,trace)
        for game in (rows[:-1],rows+rows[-1:],rows+rows[:1],rows+[rows[1]]):
            with self.assertRaises(ValueError):
                report(game,events)

    def test_ordinary_returns_may_precede_the_only_trial(self):
        rows,events = fixture()
        ordinary = events[6][1] | dict(tested='0',ranked='0',tick='3')
        default = events[-1][1] | dict(after='0',tick='3')
        prefix = events[:3]+[('SH_SURVEY',{'pass':'busy'}),('SH_SURVEY',ordinary),('SH_ACTION',default)]
        self.assertNotIn(MATCH,report(rows,prefix))
        self.assertIn(MATCH,report(rows,prefix+events[3:]))
        ordinary['slot']='0'
        with self.assertRaises(ValueError):
            report(rows,prefix+events[3:])


class ControlBatch(unittest.TestCase):
    def compare(self, *parts, survey=True):
        rows,preamble = fixture(survey,False)
        return report(rows,preamble[:3]+[event for part in parts for event in part])

    def test_interleaved_equal_names_and_reversed_receipts(self):
        a,b = control(7), control(7,slot='0',country='23',original='22')
        mixed = [a[0],b[0],b[1],a[1],b[2],a[2],a[3],b[3],b[4],a[4]]
        result = self.compare(mixed)
        self.assertIn('科研船共 2 组，覆盖 2 国、1 个批次',result)
        self.assertIn('原选独占最高 1 组，平分含原选 0 组，严格不同 1 组',result)
        self.assertIn('原选平均已知 ΔE +0.50，风险标记 50.0%，不明出口 50.0%',result)
        self.assertIn('四海重算首选平均已知 ΔE -1.00，风险标记 0.0%，不明出口 0.0%',result)
        self.assertIn('匹配待办 2 组，其中可比 2 组、严格不同 1 组',result)
        self.assertIn('未改选',result)
        # Same names, fleet, batch. Swapping target systems must fail.
        b[4][1]['subject'],a[4][1]['subject'] = '11','22'
        self.assertIn('匹配待办 0 组',self.compare(mixed))

    def test_noncomparable_entries_do_not_change_means(self):
        a,b = control(7,False),control(7,False,fleet='7',slot='0',country='23',original='88')
        mixed = [a[0],b[0],a[1],b[1],b[2],a[2],b[3],a[3]]
        result = self.compare(mixed,control(9,False,original=NONE),survey=False)
        self.assertIn('工程船共 3 组',result)
        self.assertIn('可比 1 组，原选不可比 2 组（空 1 组，集合外 1 组）',result)
        self.assertIn('原选平均已知 ΔE +2.00，风险标记 100.0%，确认宜居 0.0%',result)
        self.assertIn('四海重算首选平均已知 ΔE -1.00，风险标记 0.0%，确认宜居 100.0%',result)
        self.assertIn('匹配待办 2 组，其中可比 1 组、严格不同 1 组',result)
        outside = self.compare(control(9,original='88'),control(12,original='77'))
        self.assertIn('可比 0 组',outside)
        self.assertNotIn('平均已知',outside)

    def test_partial_view_with_original_in_scope_excluded_from_means(self):
        for survey in (True,False):
            a = control(7,survey)
            a[2][1].update(total='5',complete='0')
            partial = self.compare(a,survey=survey)
            self.assertIn('不作直接比较',partial)
            self.assertNotIn('两者不同',partial)
            self.assertNotIn('平均已知',partial)
            b = control(7,survey,slot='0',country='23',original='22')
            mixed = [a[0],*b[:2],a[1],b[2],*a[2:],*b[3:]]
            result = self.compare(mixed,control(9,survey,original='88'),survey=survey)
            self.assertIn('可评分 6/10 项，完整 1 组，视野不全 2 组',result)
            self.assertIn('可比 1 组，原选不可比 1 组（空 0 组，集合外 1 组）',result)
            self.assertIn('原选在内但未证实全覆盖 1 组',result)
            self.assertIn('原选平均已知 ΔE -1.00，风险标记 0.0%',result)
            self.assertIn('匹配待办 3 组，其中可比 1 组、严格不同 0 组',result)

    def test_legacy_scores_only_when_denominator_is_absent(self):
        for survey in (True,False):
            a = control(7,survey)
            del a[2][1]['total'],a[2][1]['complete']
            if not survey:
                with self.assertRaises(ValueError):
                    self.compare(a,survey=False)
                a[1][1]['value'] = '9'
            result = self.compare(a,survey=survey)
            self.assertIn('未记录原候选总数',result)
            self.assertIn('可比 0 组',result)
            self.assertNotIn('平均已知',result)
            for mixed in [(a,control(8,survey)),(control(8,survey),a)]:
                with self.assertRaises(ValueError):
                    self.compare(*mixed,survey=survey)
        a = control(7,False)
        a[1][1]['value'] = '9'
        with self.assertRaises(ValueError):
            self.compare(a,survey=False)

    def test_late_gap_invalidates_batch_only(self):
        a,b = control(7),control(7,fleet='7',slot='0',country='23')
        gap = [('SH_ACTION',dict(gap='1',tick='7'))]
        result = self.compare(a,b,gap,control(10))
        self.assertIn('匹配待办 1 组，其中可比 1 组、严格不同 1 组',result)
        self.assertIn('可比 3 组',result)

    def test_return_or_action_cannot_be_borrowed(self):
        a,b = control(7),control(7,fleet='7',slot='0',country='23')
        for part in (a[:-1], a[:3]+a[4:], a+a[4:], a[:3]+a[3:][::-1]):
            result = self.compare(part,b)
            self.assertIn('匹配待办 1 组',result)
            self.assertIn('可比 2 组',result)
        # Both ships have identical targets, but only A returned and
        # only B submitted. No complete observation chain exists.
        self.assertIn('匹配待办 0 组',self.compare(a[:-1],b[:3]+b[4:]))

    def test_tie_containing_original_is_not_a_strict_change(self):
        a,b = control(7,original='22'),control(10)
        a[0][1].update(own='3',open='2',traits='0',value='10')
        a[2][1].update(leader='11')
        b[2][1].update(count='3',total='3')
        b.insert(2,('SH_GROW',b[1][1] | dict(option='33',rank='3')))
        result = self.compare(a,b)
        self.assertIn('平分含原选 1 组，严格不同 0 组，平分不含原选 1 组',result)
        self.assertIn('不能认定严格优胜',result)

    def test_control_limit_and_duplicate_groups(self):
        turns = [control(tick) for tick in range(5,261)]
        self.assertIn('科研船共 256 组',self.compare(*turns))
        with self.assertRaises(ValueError):
            self.compare(*turns,control(261))
        with self.assertRaises(ValueError):
            self.compare(control(7),control(7))
        with self.assertRaises(ValueError):
            self.compare(control(7),control(7,fleet='7'))
        with self.assertRaises(ValueError):
            self.compare(control(7),control(8)[:1])
        # A second rule trial is forbidden even with a different key.
        rows,events = fixture()
        with self.assertRaises(ValueError):
            report(rows,events+[(kind,row | dict(tick='8')) for kind,row in events[3:]])


if __name__=='__main__':
    unittest.main()
