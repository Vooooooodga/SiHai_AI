"""Offline cross-checks of isolated receipts. No game process or installed mods needed."""
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'tools')]
from check_growth243 import fixture, report, control, RUN
from site_receipts246 import effects


def sample(trial=True):
    rows,events = fixture(False,trial)
    rows.insert(1,(0,f'SIHAI246 READY {RUN}'))
    events[-2][1]['site']='3'
    rows += [
        (2,f'SIHAI246 SEEN v_{RUN} 3 / 甲'),
        (7,'SIHAI239 CHECK open 不明帝国 / 甲'),
        (7,f'SIHAI246 CHECK v_{RUN} 3 / 甲'),
        (8,'SIHAI239 POST 不明帝国 / 甲'),
        (8,f'SIHAI246 POST v_{RUN} 3 / 甲')]
    return rows,events


class Receipts(unittest.TestCase):
    def test_joint_handles_incomplete_native_log(self):
        from tempfile import TemporaryDirectory
        from read_frontier import analyze, joint_failed
        rows,events=sample()
        messages=['SIHAI START 1.1.0 single player','SIHAI147 OBS ready','SIHAI231 OBS ready',
                  'SIHAI228 SUITE','SIHAI247 OBS ready','SIHAI248 MARKET ready',
                  'SIHAI248 CHART_DAYS 600','SIHAI249 OBS ready']
        messages.extend('SIHAI228 MEMORY '+step for step in (
            'begin Alpha','step first','step second','step partial','step restored','pass','end'))
        messages.extend(s.replace('不明帝国','Alpha') for _,s in rows)
        with TemporaryDirectory() as d:
            game,plugin=Path(d,'game.log'),Path(d,'plugin.log')
            game.write_text(''.join(f'[2200.1.1] Log effect, script.txt:1. {s}\n'
                                    for s in messages),encoding='utf-8')
            line=events[0][0]+' '+' '.join(f'{k}={v}' for k,v in events[0][1].items())
            plugin.write_text(line+'\nSH_SITE ready=1 run=',encoding='utf-8')
            validated=[]
            result=analyze(game,plugin,joint=True,validated=validated)
            self.assertTrue(joint_failed(result))
            self.assertEqual(validated,[])
            self.assertIn('MEMORY　检查通过',result)
            self.assertIn('本项无法验收。插件记录第 2 行不完整',result)
            with self.assertRaises(ValueError):
                analyze(game,plugin)
        for kind in ('MEMORY','INTEL','PERSONA'):
            self.assertTrue(joint_failed([kind+'　未通过 fail']))
            self.assertFalse(joint_failed([kind+'　检查通过']))

    def test_joint_keeps_no_evidence_separate(self):
        from read_frontier import joint_report
        rows, events = sample()
        rows = [(d,s.replace('不明帝国','Alpha')) for d,s in rows]
        engineering = report(rows, events)
        rows[0:0] = [(0, 'SIHAI START 1.1.0 single player'), (0, 'SIHAI147 OBS ready'),
                     (0, 'SIHAI231 OBS ready')]
        lines = joint_report(rows, None, RUN, [engineering])
        self.assertIn('SIHAI248 MARKET', lines[1])
        self.assertNotIn('SIHAI246 READY', lines[1])
        self.assertIn('次日同国同星确认 1 处', '\n'.join(lines))
        self.assertNotIn('PERSONA　检查通过', lines)
        rows[2:2] = [(0,s) for s in ('SIHAI228 SUITE','SIHAI247 OBS ready',
                        'SIHAI248 MARKET ready','SIHAI248 CHART_DAYS 600','SIHAI249 OBS ready')]
        lines = joint_report(rows, None, RUN, [engineering])
        self.assertNotIn('标记缺失或重复', lines[1])
        self.assertNotIn('PERSONA　检查通过', lines)
        self.assertIn('未覆盖或记录不完整','\n'.join(lines))
        self.assertNotIn('本项无法验收。','\n'.join(lines))
        hidden = [(d,s.replace('Alpha','不明帝国')) for d,s in rows]
        text = '\n'.join(joint_report(hidden,None,RUN,[engineering]))
        self.assertIn('前哨评议与预算\n本项无法验收。',text)
        self.assertIn('次日同国同星确认 1 处',text)

    def test_generated_tags(self):
        register,check = effects().split('sh246_check =')
        check,post = check.split('sh246_post =')
        self.assertEqual(check.replace('CHECK','POST').strip(),post.strip())
        enc = re.findall(r'value >= (\d+) .*?\n\s*set_timed_star_flag = \{ flag = shz([a-j]).*?'
                         r'\n\s*subtract_variable = \{ which = sh246_tmp value = (\d+)',register)
        dec = dict(re.findall(r'has_star_flag = shz([a-j]).*?\n\s*change_variable = '
                              r'\{ which = sh246_tmp value = (\d+)',check))
        self.assertEqual(len(enc),10)
        self.assertEqual(len(dec),10)
        self.assertIn('which = sh246_next value < 1023',register)
        for n in range(1,1024):
            left=n
            flags=set()
            for threshold,key,cost in enc:
                if left>=int(threshold):
                    left-=int(cost)
                    flags.add(key)
            self.assertEqual(left,0)
            self.assertEqual(sum(int(dec[k]) for k in flags),n)
            self.assertEqual(sum(1<<(ord(k)-97) for k in flags),n)

    def test_same_site(self):
        for once in (True,False):
            rows,ev = sample(once)
            self.assertIn('次日同国同星确认 1 处，其中有匹配工程待办 1 处',report(rows,ev))
            rows[-1]=(8,f'SIHAI246 POSTv_{RUN}$ 3 / 甲')
            self.assertIn('次日同国同星确认 1 处',report(rows,ev))

    def test_late_gap_or_duplicate_request(self):
        for gap in (True,False):
            rows,ev = sample()
            ev.append(('SH_ACTION',dict(tick='5',gap='1')) if gap else ev[-1])
            self.assertIn('次日同国同星确认 1 处，其中有匹配工程待办 0 处',report(rows,ev))

    def test_duplicates_and_untimely_completion(self):
        for case in range(5):
            rows,ev = sample()
            if case==0:
                rows.extend(rows[-2:])
            elif case==1:
                rows[-2:]=[(9,line) for _,line in rows[-2:]]
            elif case==2:
                del rows[-3]
            elif case==3:
                rows[-2]=(8,'SIHAI239 POST 不明帝国 / 乙')
            else:
                del rows[-4]
            self.assertIn('回执有歧义 1 处',report(rows,ev))

    def test_conflicting_labels_never_confirm(self):
        for who,where in (("异国","甲"),("不明帝国","乙")):
            rows,ev=sample()
            rows[-2]=(8,f'SIHAI239 POST {who} / {where}')
            rows[-1]=(8,f'SIHAI246 POST v_{RUN} 3 / {where}')
            self.assertIn('回执有歧义 1 处',report(rows,ev))
        rows,ev=sample()
        rows[-4]=(7,'SIHAI239 CHECK open 异国 / 甲')
        self.assertIn('回执有歧义 1 处',report(rows,ev))

    def test_names_do_not_bind(self):
        for new in ('0_'+RUN+' 3','v_'+RUN+' 4'):
            rows,ev = sample()
            rows.insert(-4,(2,'SIHAI246 SEEN '+new+' / 甲'))
            rows[-1]=(8,'SIHAI246 POST '+new+' / 甲')
            self.assertIn('次日同国同星确认 0 处',report(rows,ev))

    def test_wrong_run_or_slot_or_missing_assignment(self):
        for case in range(6):
            rows,ev = sample()
            if case==0:
                del rows[1]
            elif case==1:
                rows.append((8,rows[-1][1].replace(RUN,'3'*16)))
            elif case==2:
                rows.insert(-4,rows[-5])
            elif case==3:
                ev[-2][1]['site']='1024'
            elif case==4:
                rows[-5]=(2,f'SIHAI246 SEEN b_{RUN} 3 / 甲')
            else:
                del ev[-2][1]['site']
            with self.assertRaises(ValueError):
                report(rows,ev)

    def test_not_numbered(self):
        rows,ev = sample()
        ev[-2][1]['site']='0'
        self.assertIn('未能绑定星系编号的比较 1 组',report(rows,ev))

    def test_number_reused_for_another_system(self):
        rows,ev = sample(False)
        more = control(6,False,original='22')
        more[-2][1]['site']='3'
        with self.assertRaises(ValueError):
            report(rows,ev+more)

    def test_old_format_and_survey(self):
        self.assertNotIn('次日同国同星',report(*fixture(False,False)))
        rows,ev = fixture(True,True)
        ev[5][1]['site']='0'
        self.assertNotIn('次日同国同星',report(rows,ev))
        rows.insert(1,(0,f'SIHAI246 READY {RUN}'))
        with self.assertRaises(ValueError):
            report(rows,ev)


if __name__=='__main__':
    unittest.main()
