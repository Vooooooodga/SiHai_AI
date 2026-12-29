"""In-memory checks for 4.6.2's joined scripted-effect argument in survey logs."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_borders import normalize_survey, survey
from review_decisions import read_campaign


START = 'SIHAI START 1.1.0 single player'
COLLECTION = 'SIHAI COLLECTION 1.1.0 RC42'
PREFIX = [(0,START),(0,COLLECTION)]


def summary(*steps):
    return '\n'.join(survey(PREFIX+[(d,'SIHAI234 '+msg) for d,msg in steps]))


class Release234(unittest.TestCase):
    def test_campaign_reader_and_direct_report(self):
        # Exercise the same stream reader as downstream reports, entirely in memory.
        items = [START, COLLECTION, 'SIHAI147 OBS ready', 'SIHAI234 PICK A / X',
                 'SIHAI234 RELEASEidle$ A / X', 'SIHAI234 PICK A / Y']
        blob = ''.join(f'[2200.1.1] Log effect, script.txt:1. {item}\r\n' for item in items)
        log = Mock()
        log.name = 'game.log'
        log.is_symlink.return_value = False
        log.is_file.return_value = True
        log.open.return_value = BytesIO(blob.encode())
        _,rows,_ = read_campaign(log,require_new_trial=True)
        self.assertEqual(rows[4],(792000,'SIHAI234 RELEASE idle A / X'))
        self.assertEqual(survey(rows),survey([(792000,msg) for msg in items]))

    def test_joined_and_plain(self):
        for code in ('idle','missing','vessel','site','policy','diverted','no_scan','timeout'):
            star = '<gone>' if code=='missing' else 'X'
            day = 360 if code=='timeout' else 90
            def trace(reason):
                return summary((0,'PICK A / X'),(day,f'RELEASE{reason} A / {star}'),
                               (day,'PICK A / Y'),(day+30,'SCAN A / Y'),
                               (day+45,'DONE assigned A / Y'))
            with self.subTest(code=code):
                text = trace(code+'$')
                self.assertEqual(text,trace(' '+code))
                self.assertIn('提名船完成整星 1 次',text)
                self.assertIn('未归因 0 条',text)
                self.assertIn('提前释放或到期',text)

    def test_ambiguous_names_not_recovered_by_star(self):
        for unknown in ('不明帝国','Unknown Empire'):
            text = summary((0,f'PICK {unknown} / X'),(90,'SCAN A / X'),
                           (360,'RELEASEtimeout$ A / X'),(360,'PICK A / X'),
                           (390,'DONE assigned A / X'))
            self.assertIn('未归因 3 条',text)
            self.assertIn('帝国名未显示的提名 1',text)
            self.assertIn('无具名起点的到场 1',text)
            self.assertIn('无具名起点的释放 1',text)
            self.assertIn('其中同时见到命令 0 次',text)
            self.assertNotIn('期限届满',text)

    def test_do_not_expand_free_text_or_malformed_events(self):
        for fragment in ('PICK RELEASEidle$ A / X','RELEASEidle A / X',
                         'RELEASE idle$ A / X','RELEASEunexpected$ A / X',
                         'RELEASEidle$ A / X / Y','RELEASEidle$ A / '):
            line = 'SIHAI234 '+fragment
            self.assertEqual(normalize_survey(line),line)
        line = 'SIHAI234 RELEASEidle$ A B / X $Y'
        self.assertEqual(normalize_survey(line),'SIHAI234 RELEASE idle A B / X $Y')

    def test_same_campaign_country_star_and_timing(self):
        for day,release in [(359,'timeout$ A / X'),(360,'idle$ A / X'),
                            (60,'idle$ B / X'),(60,'idle$ A / Y')]:
            text = summary((0,'PICK A / X'),(day,'RELEASE'+release))
            self.assertIn('未归因 1 条',text)
            self.assertNotIn('提前释放或到期',text)
        rows = PREFIX+[(1,'SIHAI234 PICK A / X'),(2,'SIHAI NATIVE RESUME 1.1.0'),
                      (61,'SIHAI234 RELEASEidle$ A / X')]
        self.assertIn('未跨时间线',''.join(survey(rows)))

    def test_retry_binds_only_next_same_pair(self):
        rows = [(1,'PICK A / X'),(61,'RELEASEidle$ A / X'),
                (181,'PICK B / X'),(182,'DONE assigned B / X')]
        self.assertNotIn('再次提名',summary(*rows))
        self.assertIn('再次提名 1 次，其中本次提名船完成整星 1 次',
                      summary(*rows[:2],(181,'PICK A / X'),(193,'DONE assigned A / X')))
        self.assertNotIn('再次提名',summary(*rows[:2],(180,'PICK A / X')))


class OrdinaryCompletion(unittest.TestCase):
    def show(self,*steps):
        rows=[(0,START),(0,'SIHAI COLLECTION 1.1.0 RC43')]
        return '\n'.join(survey(rows+[(1,x) for x in steps]))

    def test_chart_is_not_a_nominated_order(self):
        report=self.show('SIHAI234 CHART A / X','SIHAI234 COMPARE changed A / X / Y',
                         'SIHAI234 COMPARE same A / X / X','SIHAI234 CHART 不明帝国 / Y')
        self.assertIn('候选 1 次',report)
        self.assertIn('名称异常 1 条',report)
        self.assertIn('比较 2 次',report)
        self.assertIn('内部首选 1 次',report)
        self.assertNotIn('提名船',report)

    def test_retired_binding_is_not_ordinary(self):
        for msg in ('SIHAI234 PICK A / X','SIHAI234 DONE assigned A / X',
                    'SIHAI234 RELEASEidle$ A / Y','SIHAI242 RETRY same A / X / X'):
            text=self.show('SIHAI234 CHART A / X',msg)
            self.assertIn('旧派船流程',text)
            self.assertNotIn('登记前哨候选',text)


if __name__ == '__main__':
    unittest.main()
