"""In-memory tests for matching decisions. No game launches or evidence files."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_alert240 import report


def mark(day, event, suffix=' country=A target=B'):
    return day,'SIHAI'+event+suffix


class AlertProof(unittest.TestCase):
    def setUp(self):
        self.start = [(0,'SIHAI START 1.1.0 single player'),(0,'SIHAI COLLECTION 1.1.0 RC42')]
        self.watch = self.start+[mark(1,'166 CLUE unknown'),mark(1,'166 WATCH')]
        self.paid = [mark(121,'166 LOOK unknown'),(125,'SIHAI120 PROBE opened A / B'),
                     mark(125,'166 INQUIRY'),(515,'SIHAI120 PROBE finished A / B'),
                     mark(517,'166 REVIEW insufficient'),(517,'SIHAI120 PROBE hold A / B')]

    def check(self,rows,*expected):
        text = '\n'.join(report(rows))
        for label in expected:
            self.assertIn(label,text)

    def test_reversal(self):
        prior = self.start+[mark(10,'240 ASSESS defend'),mark(10,'281 BORDER first')]
        recovery = [mark(370,'240 ASSESS hold')]
        repeat = [mark(730,'240 ASSESS defend'),mark(730,'281 BORDER repeat')]
        alert = [mark(730,'166 ALERT'),mark(730,'166 REVIEW rest')]
        self.check(prior+recovery+repeat+alert, '中间追平 1', '有效警报 1')
        for body in (repeat+alert, recovery+repeat+repeat+alert, recovery+alert+repeat,
                     recovery+repeat+alert+alert, recovery+repeat+[mark(730,'166 ALERT',' country=B target=A')],
                     recovery+repeat+[mark(730,'166 ALERT'),mark(730,'166 REVIEW expired')],
                     recovery+[mark(1090,'240 ASSESS defend'),mark(1090,'281 BORDER repeat'),
                               mark(1090,'166 ALERT'),mark(1090,'166 REVIEW rest')],
                     recovery+[(371,'SIHAI243 ACTOR 101 1 B'),(371,'SIHAI243 ACTOR 101 2 B')]+repeat+alert):
            self.check(prior+body,'有效警报 0')

    def test_direct(self):
        reading = [mark(121,'240 LOOK fresh'),mark(121,'240 ASSESS defend'),mark(121,'166 SIGHT')]
        verdict = [mark(121,'166 ALERT'),mark(121,'166 REVIEW referred')]
        self.check(self.watch+reading+verdict, '可比较 1','具名防御判断 1','初核的警戒 1')
        self.check(self.watch+reading+verdict[:1]+[mark(121,'166 REVIEW station')],'初核的警戒 1')
        self.check(self.watch+reading+[mark(121,'166 CLUE contest')]+verdict,'初核的警戒 1')
        self.check(self.watch+reading+[(121,'SIHAI HOLD')]+verdict,'初核的警戒 0')
        self.check(self.watch+reading+verdict[1:], '初核的警戒 0','明确暂不追加警戒 0')
        self.check(self.watch+reading+[mark(121,'166 REVIEW insufficient')],
                   '具名防御判断 1','初核的警戒 0','证据不足 1')

    def test_recheck(self):
        pending = [mark(121,'166 LOOK unknown'),mark(121,'240 RECHECK pending')]
        later = [mark(301,'240 RECHECK fresh'),mark(301,'240 ASSESS hold'),
                 mark(301,'166 SIGHT'), mark(301,'166 REVIEW insufficient')]
        self.check(self.watch+pending+pending[-1:]+later, '等待 1','仍缺军情 1','持平或占优 1','证据不足 1')
        self.check(self.watch+pending+[mark(301,'240 RECHECK unknown')]*2,'等待 1','仍未知 1','证据不足 0')
        self.check(self.watch+pending+[mark(242,'240 LOOK fresh'),mark(300,'240 RECHECK fresh')],
                   '等待 1，可比较 0')
        self.check(self.watch+pending+later+[mark(301,'240 RECHECK unknown')],
                   '等待 1，可比较 0，仍未知 0','冲突记录 1')
        self.assertNotIn('登记等待',''.join(report(self.watch+pending[:1]+later)))

    def test_long_question(self):
        self.check(self.watch+self.paid,'实际启动 1','唯一复查 1','持平或占优 1','证据不足 1')
        self.check(self.watch+self.paid[:4]+[(517,'SIHAI120 PROBE unknown A / B')],
                   '仍无军情 1','明确暂不追加警戒 0')
        self.check(self.watch+self.paid[:4]+[(518,'SIHAI120 PROBE hold A / B')],
                   '实际启动 1','唯一复查 0')

    def test_unrelated_or_ambiguous(self):
        for events in (self.paid[:2]+self.paid[3:],
                       self.paid[:1]+[(125,'SIHAI120 PROBE opened B / A')]+self.paid[2:],
                       self.paid[:1]+self.paid[1:2]+self.paid[1:],
                       self.paid[:3]+self.paid[2:]):
            self.check(self.watch+events,'实际启动 0','唯一复查 0','证据不足 0')
        self.check(self.start+[(0,'SIHAI120 PROBE opened A / B')]+self.watch[2:]+self.paid[3:],
                   '实际启动 0','唯一复查 0','证据不足 0')

    def test_expired_or_new_target(self):
        self.check(self.watch+[(386,'SIHAI120 PROBE opened A / B'),mark(386,'166 INQUIRY')],
                   '实际启动 0')
        self.check(self.watch+[mark(121,'166 WATCH',' country=A target=C')]+self.paid,
                   '实际启动 0','无唯一复查记录 1')
        self.check(self.watch+[(120,'SIHAI DEFEND'),(120,'SIHAI HOLD')],
                   '满 120 天 0','具名防御判断 0','初核的警戒 0')

    def test_single_timeline(self):
        self.check(self.watch+[(2,'SIHAI NATIVE RESUME 1.1.0')],'不跨读档')
        self.check(self.watch+self.watch,'不跨读档')
        self.check(self.watch+[(0,'SIHAI HOLD')],'不跨读档')


class NavyReads(unittest.TestCase):
    def test_budget_timing(self):
        from evidence_personality import navy_reads
        view=[(100,'SIHAI162 VIEW '+info+' A / B') for info in (
            'tier even','ethic fanatic_military','authority other','civic other',
            'eligible shared','threat yes','free yes','country none')]
        ready=[(50,'SIHAI162 OBS ready')]
        read='SIHAI155 READ intel_alloys country=A'
        logged=[(131,read)]*2
        result=navy_reads(ready+view+logged)
        self.assertEqual(len(result),2)
        self.assertIn('间隔 31 天',result[-1])
        self.assertIn('军力持平',result[-1])
        for bad in (view+view+logged,view[:-1]+logged,view+[(132,read)],
                    view+[(120,read.replace('=A','=Z'))],[(100,read)]+view,
                    view+[(114,'SIHAI NATIVE RESUME 1.1.0')]+logged,
                    [(50,'SIHAI243 ACTOR 123 0 A'),(50,'SIHAI243 ACTOR 123 1 A')]+view+logged,
                    view+[(110,view[0][1].replace(' / B',' / C'))]+logged):
            self.assertNotIn('间隔',' '.join(navy_reads(ready+bad)))


if __name__ == '__main__':
    unittest.main()
