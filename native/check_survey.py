"""In-memory unit tests of the attribution rules. No game data, permissions or launches."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from read_survey import compare
from evidence_borders import survey


class Attribution(unittest.TestCase):
    def setUp(self):
        run = '1234567891234567'
        self.rows = [
            (0, 'SIHAI COLLECTION 1.1.0 RC40'),
            (0, 'SIHAI233 RUN '+run+' survey-once'),
            (1, 'SIHAI237 PAIR '+run+' a A / S'),
            (1, 'SIHAI234 PICK A / S'),
            (31,'SIHAI234 SCAN A / S'),
            (71,'SIHAI234 DONE assigned A / S')]
        actor = dict(tick='3',run=run,country='5',fleet='9')
        self.stream = [
            ('SIHAI BATCH',dict(mode='survey-once',version='9281',schema='6')),
            ('SH_SURVEY',dict(ready='1',run=run,mode='once')),
            ('SH_SITE',dict(window='1')),
            ('SH_SURVEY',dict(**actor,slot='a',choice='changed',count='5',rank='2',
                              original='22',target='44',result='44',score='100',proposed='75')),
            ('SH_SURVEY',dict(**actor,slot='a',tested='1',ranked='1',**{'return':'1'})),
            ('SH_ACTION',dict(**actor,subject='44',kind='FleetSurveyDepositHolder',after='1'))]

    def report(self):
        return '\n'.join(compare(self.rows,self.stream))

    def test_changed(self):
        self.assertIn('同次调用提交',self.report())
        self.assertIn('提名船完成',self.report())

    def test_control(self):
        self.rows[1] = (0,self.rows[1][1].replace('once','control'))
        self.stream[0][1]['mode'] = 'survey-control'
        self.stream[1][1]['mode'] = 'control'
        self.stream[3][1].update(choice='control',result='22')
        self.stream[-1][1]['subject'] = '22'
        self.assertIn('排序后首选 22',self.report())
        self.stream[3][1]['result'] = '44'
        with self.assertRaises(ValueError):
            self.report()

    def test_non_matching_identity_and_threshold(self):
        for i,field,new in [(3,'original','44'),(3,'proposed','74'),(3,'rank','1'),
                            (3,'slot','b'),(4,'tick','4'),(4,'ranked','0'),(5,'country','6'),
                            (5,'run','2'),(5,'fleet','8')]:
            with self.subTest(field=field):
                obj = self.stream[i][1]
                old, obj[field] = obj[field], new
                with self.assertRaises(ValueError):
                    self.report()
                obj[field] = old

    def test_ambiguous_or_other(self):
        self.stream.append(self.stream[-1])
        self.assertNotIn('同次调用提交',self.report())
        self.stream.pop()
        self.stream[-1][1]['subject'] = '22'
        self.assertIn('首选不符',self.report())
        self.stream[-1][1]['after'] = '0'
        self.assertNotIn('同次调用提交',self.report())
        self.rows[5] = (71,'SIHAI234 DONE other A / S')
        self.assertNotIn('提名船完成',self.report())

    def test_gap(self):
        self.stream.append(('SH_ACTION',dict(tick='3',gap='1')))
        self.assertNotIn('同次调用提交',self.report())

    def test_pending_release(self):
        rows = self.rows[:4]+[(61,'SIHAI234 RELEASE idle A / S'),
                              (61,'SIHAI234 WAIT no_body A'),
                              (91,'SIHAI234 PICK A / T'),(151,'SIHAI234 DONE assigned A / T')]
        result = ''.join(survey(rows))
        for text in ('仍空闲 1','无可见待查天体 1','未归因 0','提名船完成整星 1'):
            self.assertIn(text,result)
        self.assertNotIn('提名船完成',''.join(compare(rows,self.stream)))


if __name__ == '__main__':
    unittest.main()
