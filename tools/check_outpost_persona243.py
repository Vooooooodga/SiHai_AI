"""Offline signal isolation and end-to-end parser tests. No real files needed."""
from io import BytesIO, StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
from outpost_persona243 import _effect, _habitat_test, report
from check_growth243 import control, fixture, RUN, NONE


def logs(*parts, trial=False, survey=False):
    rows,events = fixture(survey,trial)
    if parts:
        events = events[:3]+[item for part in parts for item in part]
    script = ['SIHAI START 1.1.0 single player',rows[1][1],rows[0][1],
              'SIHAI147 OBS ready',rows[2][1],rows[3][1]]
    game = ''.join(f'[2200.1.1] Log effect, script.txt:1. {line}\n' for line in script)
    native = ''.join(tag+' '+' '.join(k+'='+v for k,v in data.items())+'\n' for tag,data in events)
    def stream(name,data):
        f = Mock()
        f.name = name
        f.is_file.return_value = True
        f.is_symlink.return_value = False
        f.open.return_value = data
        return f
    return stream('game.log',BytesIO(game.encode())),stream('plugin.log',StringIO(native))


def summary(*parts):
    return '\n'.join(report(*logs(*parts)))


class Effects(unittest.TestCase):
    def test_habitat_only_when_supported_by_local_evidence(self):
        infill,wide,narrow = (2,0,0),(1,5,4),(1,2,4)
        self.assertEqual(_habitat_test([infill,wide],2)[1],'flip')
        for mask in (1,4,6):
            self.assertEqual(_habitat_test([infill,narrow],mask)[1],'flip')
        self.assertEqual(_habitat_test([infill,wide],3),('zero','same'))
        for mask in range(8):
            self.assertEqual(_habitat_test([infill,(1,2,0)],mask),('zero','same'))
            self.assertEqual(_habitat_test([narrow,wide],mask)[1],'same')

    def test_score_vector_categories(self):
        for before,after,category in [
                ([0,0],[0,0],'zero'),([-1,2],[2,5],'plus'),([2,2],[1,1],'minus'),
                ([0,-2,4],[0,-3,6],'scale'),([2,4],[1,2],'scale'),
                ([1,2],[3,5],'margin'),([0,0],[0,1],'margin'),
                ([1,2],[-2,-4],'margin'),([1,2],[0,0],'margin')]:
            with self.subTest(before=before,after=after):
                self.assertEqual(_effect(before,after)[0],category)

    def test_unique_maxima_and_ties(self):
        for before,after,category in [
                ([1,2],[1,3],'same'),([1,2],[1,0],'flip'),([1,1],[1,2],'break'),
                ([1,2],[1,1],'make'),([1,1,0],[2,2,-1],'tie'),([1,1,0],[0,1,1],'retie')]:
            with self.subTest(before=before,after=after):
                self.assertEqual(_effect(before,after)[1],category)

    def test_remove_one_preserves_all_other_flags(self):
        # With both traits, scores are [3,-1]. Removing caution alone
        # yields [2,3]. Removing both instead would leave [2,1].
        one = control(4,False)
        one[0][1].update(open='0',traits='0',value='3')
        one[1][1].update(own='1',open='2',traits='7',value='-1')
        one[2][1].update(persona='3',leader='11')
        data = summary(one)
        self.assertIn('谨慎有标记 1 种',data)
        self.assertIn('唯一首选翻转 1/1',data.split('进取有标记')[0])
        self.assertIn('唯一首选翻转 0/1',data.split('进取有标记')[1])
        self.assertIn('战败记忆有标记 0 种',data)
        self.assertIn('只移除该项，没有可比局面，证据不足',data)
        self.assertNotIn(RUN,data)
        self.assertNotIn('不明帝国',data)

    def test_missing_flag_can_be_toggled_but_not_counted_as_observed(self):
        one = control(4,False)
        one[0][1].update(open='0',traits='0',value='2')
        one[1][1].update(own='1',open='2',traits='7',value='1')
        one[2][1].update(persona='0',leader='11')
        section = summary(one).split('进取有标记')[1].split('战败记忆有标记')[0]
        self.assertIn('0 种，缺该标记 1 种',section)
        self.assertIn('假设只添加该项，共 1 种局面',section)
        self.assertIn('唯一首选翻转 1/1',section)

    def test_tied_before_or_after_stays_out_of_unique_denominator(self):
        one = control(4,False)
        one[0][1].update(open='0',traits='0',value='3')
        one[1][1].update(own='1',open='0',traits='7',value='3')
        one[2][1].update(persona='1',leader='11')
        section = summary(one).split('进取有标记')[0]
        self.assertIn('无双方唯一首选，证据不足',section)
        self.assertIn('打破并列 1',section)
        one[0][1]['value'] = '2'
        one[1][1]['value'] = '5'
        one[2][1].update(persona='0',leader='22')
        self.assertIn('造成并列 1',summary(one).split('进取有标记')[0])

    def test_duplicate_frames_and_late_gaps(self):
        a,b = control(4,False),control(5,False,fleet='7')
        # Reverse the order of equal observations, with a new fleet and tick.
        b[0],b[1] = b[1],b[0]
        b[0][1]['rank'],b[1][1]['rank'] = '1','2'
        text = summary(a[:-1],b)
        self.assertIn('去重后 1 种局面，其中原选有待办回执 1 种',text)
        self.assertIn('战败记忆有标记 1 种',text)
        self.assertIn('原选有待办回执 0 种',summary(a[:-1],b,[('SH_ACTION',dict(tick='5',gap='1'))]))
        other = control(6,False,original='22')
        self.assertIn('去重后 2 种局面',summary(a,other))
        other = control(4,False,slot='0',country='23')
        self.assertIn('去重后 2 种局面',summary(a,other))

    def test_missing_partial_or_historical_does_not_create_evidence(self):
        outside = control(5,False,original='99')
        partial = control(7,False)
        partial[2][1].update(total='4',complete='0')
        text = summary(outside,control(6,False,original=NONE),partial)
        self.assertIn('原选可比 0 组',text)
        self.assertIn('证据不足',text)
        self.assertNotIn('唯一首选翻转',text)
        old = control(5,False)
        old[1][1]['value'] = '9'
        del old[2][1]['total'],old[2][1]['complete']
        self.assertIn('证据不足',summary(old))

    def test_no_wrong_arm_or_partial_data_on_parse_error(self):
        for mode in [dict(trial=True),dict(survey=True)]:
            with self.assertRaises(ValueError):
                report(*logs(**mode))
        for field,bad in [('value','999'),('run','9999999999999999')]:
            broken = control(8,False)
            broken[1][1][field] = bad
            with self.assertRaises(ValueError):
                summary(control(5,False),broken)


if __name__=='__main__':
    unittest.main()
