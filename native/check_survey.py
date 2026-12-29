"""In-memory unit tests of the attribution rules. No game data, permissions or launches."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from read_survey import compare, IDENTITY, _bonus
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

    def modern(self, options=((44,2,70,3),), persona=1, neutral=22):
        self.rows[0] = (0,'SIHAI COLLECTION 1.1.0 RC42')
        choice = self.stream[3][1]
        actor = {k:choice[k] for k in IDENTITY}
        choice.update(persona=str(persona),locals=str(len(options)),neutral=str(neutral),leader='44')
        for system,rank,score,traits in options:
            if system==44:
                choice.update(rank=str(rank),proposed=str(score))
        self.stream[3:3] = [('SH_SURVEY',dict(**actor,option=str(system),rank=str(rank),
                                             score=str(score),traits=str(traits)))
                            for system,rank,score,traits in options]
        return choice

    def test_previous_policy(self):
        self.rows[0] = (0,'SIHAI COLLECTION 1.1.0 RC41')
        self.assertIn('同次调用提交',self.report())
        self.stream[3][1]['proposed'] = '74'
        with self.assertRaises(ValueError):
            self.report()

    def test_local_ranking(self):
        self.modern()  # 70*12 > 100*8, no longer the RC40/41 fixed 75% cutoff
        self.assertIn('重算时性格改变了首选。试验组已调整一次顺序', self.report())
        self.assertIn('同次调用提交',self.report())
        self.assertEqual([_bonus(3,p) for p in range(8)], [2,4,2,4,4,4,4,4])
        self.assertEqual([_bonus(5,p) for p in range(8)], [1,1,3,3,1,1,1,1])
        self.assertEqual(_bonus(7,3),4)
        self.assertEqual(_bonus(0,7),0)

    def test_local_control(self):
        self.rows[1] = (0,self.rows[1][1].replace('once','control'))
        self.stream[0][1]['mode'] = 'survey-control'
        self.stream[1][1]['mode'] = 'control'
        self.stream[-1][1]['subject'] = '22'
        self.modern(((33,2,95,1),(44,3,90,5)),2,33).update(choice='control',result='22')
        text = self.report()
        self.assertIn('只有地形时首选 33，加入性格后首选 44',text)
        self.assertIn('对照组保留了原版顺序',text)
        self.assertNotIn('试验组已调整',text)

    def test_geography_alone(self):
        self.modern(((22,1,100,1),(44,3,91,3),(33,4,0,7),(66,5,-1,3)),0,44)
        self.assertIn('只看地形也会选中提名',self.report())

    def test_defeat_separate_from_personality(self):
        self.modern(((22,1,100,5),(44,2,85,3)),6,22)
        text = self.report()
        self.assertIn('性格未改变首选',text)
        self.assertIn('去掉战败记忆时首选 22。战败记忆改变了首选',text)
        self.assertNotIn('只看地形也会选中提名',text)

    def test_unpaired_slot_cannot_be_reused(self):
        self.modern()
        self.rows.insert(2,(1,'SIHAI237 UNPAIRED 1234567891234567 b'))
        self.assertIn('未配对 1 个',self.report())
        self.rows[2] = (1,'SIHAI237 UNPAIRED 1234567891234567 a')
        with self.assertRaises(ValueError):
            self.report()

    def test_non_winners(self):
        for options in [((44,2,66,3),),                       # 66*12 == 99*8
                        ((33,2,98,3),(44,3,90,3)),          # another local wins
                        ((33,2,90,3),(44,3,90,3)),          # equal weighted scores
                        ((22,1,99,3),(44,2,90,3)),          # original also receives the bonus
                        ((44,2,0,3),), ((44,2,-1,3),)]:
            with self.subTest(options=options):
                self.setUp()
                self.modern(options,neutral=33 if options[0][0]==33 else 22)['score']='99'
                with self.assertRaises(ValueError):
                    self.report()

    def test_reject_malformed_evidence(self):
        choice = self.modern(((33,2,75,1),(44,3,70,3)))
        line = self.stream[3][1]
        for row,key,invalid in ((choice,'locals','0'),(choice,'locals','3'),(choice,'persona','8'),
                                (choice,'leader','22'),(choice,'neutral','44'),(choice,'rank','4'),
                                (choice,'proposed','68'),(line,'option','44'),(line,'rank','3'),
                                (line,'score','69'),(line,'rank','1'),(line,'traits','0'),
                                (line,'traits','2'),(line,'fleet','5'),(line,'country','6'),
                                (line,'tick','4'),(line,'run','7'),(line,'slot','1')):
            with self.subTest(key=key,invalid=invalid):
                old,row[key] = row[key],invalid
                with self.assertRaises(ValueError):
                    self.report()
                row[key] = old
        self.stream.insert(4,('SH_SURVEY',dict(**{'pass':'context'})))
        with self.assertRaises(ValueError):
            self.report()
        del self.stream[4:]
        with self.assertRaises(ValueError):
            self.report()

    def test_rc42_skip(self):
        self.rows[0] = (0,'SIHAI COLLECTION 1.1.0 RC42')
        self.stream.pop()
        self.stream[-1][1]['tested']='0'
        for reason in ('other_local','missing_map','local_tie'):
            self.stream[3][1].update(choice=reason,result='22')
            self.assertIn('不能判为已改选',self.report())

    def test_same_run_different_sequence(self):
        self.modern()
        self.stream[-2],self.stream[-1] = self.stream[-1],self.stream[-2]
        with self.assertRaises(ValueError):
            self.report()
        self.stream[-2],self.stream[-1] = self.stream[-1],self.stream[-2]
        self.stream[3][1]['tick']='03'
        with self.assertRaises(ValueError):
            self.report()

    def test_changed(self):
        self.assertIn('同次调用提交',self.report())
        self.assertIn('提名船完成',self.report())

    def test_unobserved_comparison(self):
        self.stream.pop(3)
        self.stream[-2][1].update(ranked='0',tested='0')
        self.stream[-1][1]['after']='0'
        self.assertIn('其中 1 次同批次',self.report())
        self.stream[-1][1]['fleet']='7'
        self.assertIn('其中 0 次同批次',self.report())

    def test_released_before_completion(self):
        self.rows.insert(5,(55,'SIHAI234 RELEASEidle$ A / S'))
        self.assertIn('提名已释放',self.report())
        self.assertNotIn('提名船完成',self.report())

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
