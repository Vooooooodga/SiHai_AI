"""Unit checks with in-memory rows only. No game or claimant evidence."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_colony239 import report


class ColonyAttribution(unittest.TestCase):
    def setUp(self):
        ticket = '101 202 303 404'
        self.rows = [
            (0, 'SIHAI START 1.1.0 single player'),
            (0, 'SIHAI COLLECTION 1.1.0 RC41'),
            (1, 'SIHAI238 PROSPECT only A / S'),
            (1, 'SIHAI234 CHART A / S'),
            (2, 'SIHAI71 PROPOSAL '+ticket),
            (2, 'SIHAI39 ADVICE edge '+ticket),
            (2, 'SIHAI230 BID '+ticket+' -250 / A / S'),
            (2, 'SIHAI44 PROJECT post '+ticket),
            (3, 'SIHAI232 SELECT '+ticket+' / A / S'),
            (4, 'SIHAI44 ENACT site '+ticket),
            (5, 'SIHAI230 BUILT '+ticket+' / A / S'),
            (5, 'SIHAI239 POST A / S'),
            (6, 'SIHAI239 OPTION A / S / W'),
            (6, 'SIHAI SETTLE colony priority'),
            (6, 'SIHAI239 BID A / S / W'),
            (7, 'SIHAI239 READ A'),
            (10, 'SIHAI239 LAND A / S / W'),
            (20, 'SIHAI239 SETTLED A / S / W')]

    def check(self,rows,*labels):
        text = '\n'.join(report(rows))
        for label in labels:
            self.assertIn(label,text)

    def test_full(self):
        self.check(self.rows,'仅靠适居入选 1','同票提案 1','国家选中 1','获准建设 1','同星建成回执 1',
                   '同日新站记录 1','出现殖民选项 1','殖民类获批 1 处','预算读取 1 个','完成 1 处',
                   '已记录适居机会 1 处，合格提案 1，同票选中 1，同票同星建成回执 1')

    def test_chart_without_prospect_is_in_denominator_even_without_colony_events(self):
        self.check(self.rows[:2]+self.rows[3:4], '全部可核对勘测 1 处，合格提案 0',
                   '未见有效适居记录 1 处','未见适居记录不能证明没有宜居行星')
        self.check(self.rows[:2]+self.rows[3:11], '适居前景勘测 0 处',
                   '未见有效适居记录 1 处，合格提案 1，同票选中 1，同票同星建成回执 1',
                   '普通勘测和自然建站不计为四海发令')

    def test_engine_trigger_to_report(self):
        # Exercise the raw engine record parser, not just the extracted strings.
        from tempfile import TemporaryDirectory
        from review_decisions import read_campaign
        def line(source,msg):
            return '[08:00:00][sample.cpp:1]: [2200.1.5] Log '+source+'. '+msg+'\r\n'
        effect='effect, file: events/sihai.txt line: 7'
        budget='trigger, file: common/ai_budget/01_alloys_budget.txt line: 677'
        data=''.join(line(effect,msg) for _,msg in self.rows[:2])+line(effect,'SIHAI147 OBS ready')
        reads=['SIHAI239 VISIT A','SIHAI239 READ A','SIHAI262 READ B']
        for msg in reads:
            data+=line(budget,msg)+line(effect,msg+' wrong')+line(budget.replace('01_alloys','other'),msg+' wrong')
        data+=line(budget,'SIHAI262 PAID search B')+line(budget,'SIHAI262 SOURCE offered_fleet B / C')
        with TemporaryDirectory() as d:
            path=Path(d)/'game.log'
            path.write_bytes(data.encode())
            _,rows,_=read_campaign(path,require_new_trial=True)
        self.assertEqual([s for _,s in rows[3:]],reads)
        self.check(rows,'普通殖民预算读取 1 次','预算读取 0 个','未能唯一绑定的读取 1 条')

    def test_ordinary_reads_have_no_plan_or_planet_key(self):
        reads = [(7,'SIHAI262 READ A')]*3 + [(7,'SIHAI262 READ B'), (7,'SIHAI262 READ A / S'),
                                          (7,'SIHAI262 READ <gone>'), (8,'SIHAI262 READ A')]
        self.check(self.rows[:2]+reads, '普通殖民预算读取 5 次，按显示国名和日期去重 3 个国家日，排除异常 2 条',
                   '预算读取 0 个','同球开始殖民 0 处')
        self.check(self.rows[:2]+reads+[(0,'SIHAI262 READ A')],'未跨局')

    def test_mixed_cohorts_and_natural_construction(self):
        rows = self.rows[:4]+[(1,'SIHAI234 CHART B / S'),(1,'SIHAI234 CHART A / T')]
        rows += self.rows[4:12]+[(5,'SIHAI239 POST B / S'),(5,'SIHAI239 POST A / T')]
        rows += self.rows[12:]
        self.check(rows,'全部可核对勘测 3 处，合格提案 1，同票选中 1，同票同星建成回执 1',
                   '未见有效适居记录 2 处，合格提案 0，同票选中 0，同票同星建成回执 0',
                   '未提案在窗 2、过窗 0','完成 1 处')
        # Same-day prospect for a different pair does not mark the next chart.
        rows[2] = (1,'SIHAI238 PROSPECT only A / T')
        self.check(rows,'未见有效适居记录 3 处，合格提案 1，同票选中 1，同票同星建成回执 1',
                   '适居前景勘测 0','完成 0 处','格式或配对异常 1 条')

    def test_chart_names_and_repeated_stars(self):
        plain = self.rows[:2]+self.rows[3:11]
        for day in (1,510):
            rows = sorted(plain+[(day,plain[2][1])],key=lambda t:t[0])
            self.check(rows,'剔除同国同星记忆重叠 2 条','全部可核对勘测 0 处，合格提案 0')
        self.check(plain+[(511,plain[2][1])],'全部可核对勘测 2 处，合格提案 1','未提案在窗 1、过窗 0')
        for name in ('A / T','B / S','不明帝国 / S','A / A','A / S / W','A / [From.GetName]'):
            rows = plain[:2]+[(1,'SIHAI234 CHART '+name)]+plain[3:]
            self.check(rows,'合格提案 0，同票选中 0，同票同星建成回执 0')
        before = plain[:2]+plain[3:7]+[(2,plain[2][1])]+plain[7:]
        self.check(before,'全部可核对勘测 1 处，合格提案 0')

    def test_proposal_clock_and_open_windows(self):
        for end,last,word in [(4,281,'未提案'),(8,92,'未选中'),(9,361,'未收建成回执')]:
            for delta,expected in [(-1,'在窗 1、过窗 0'),(0,'在窗 0、过窗 1')]:
                self.check(self.rows[:end]+[(last+delta,'SIHAI239 REVIEW A')],word+expected)
        for delta,expected in [(278,'合格提案 1'),(279,'合格提案 0')]:
            late = self.rows[:4]+[(day+delta,msg) for day,msg in self.rows[4:9]]
            self.check(late,expected)
        # With a late bid, the chart expires before the ticket does.
        for day,expected in [(510,'未收建成回执在窗 1、过窗 0'),(511,'未收建成回执在窗 0、过窗 1')]:
            late = self.rows[:4]+[(d+278,msg) for d,msg in self.rows[4:9]]
            self.check(late+[(day,'SIHAI239 REVIEW A')],expected)
            self.check(late+[(day,self.rows[10][1])],f'同票同星建成回执 {int(day<511)}')

    def test_ages_follow_only_the_chart_marker(self):
        marker = (0,'SIHAI248 CHART_DAYS 600')
        for active in (False,True,False):
            head = self.rows[:2]+([marker] if active else [])+self.rows[2:4]
            life = 600 if active else 510
            window = life-230
            for age in (279,280,359,360,369,370,510,599,600):
                vote = [(d+age-1,s) for d,s in self.rows[4:9]]
                self.check(head+vote,f'合格提案 {int(age<window)}，同票选中 {int(age<window)}',
                           f'提案距勘测须不足 {window} 天',f'距勘测不足 {life} 天')
                self.check(head+[(1+age,'SIHAI239 REVIEW A')],f'未提案在窗 {int(age<window)}、过窗 {int(age>=window)}')
                self.check(head+[(1+age,self.rows[3][1])],f'全部可核对勘测 {2*int(age>=life)} 处')
            late = head+[(d+window-2,m) for d,m in self.rows[4:9]]
            for age in (life-1,life):
                self.check(late+[(1+age,self.rows[10][1])],f'同票同星建成回执 {int(age<life)}')
        # The new lifetime does not renew a selected ticket.
        for age in (358,359,360):
            vote = self.rows[:2]+[marker]+self.rows[2:9]
            self.check(vote+[(2+age,self.rows[10][1])],f'同票同星建成回执 {int(age<359)}')

    def test_late_ambiguous_and_mixed_markers_are_rejected(self):
        marker = (0,'SIHAI248 CHART_DAYS 600')
        for marks in ([marker,marker],[(1,marker[1])],[(0,'SIHAI248 CHART_DAYS 510')],
                      [(0,marker[1]+'1')],[(0,'SIHAI248 CHART_DAYS')]):
            self.check(self.rows[:2]+marks+self.rows[2:],'勘测时限标记错误')
        self.check([marker]+self.rows,'勘测时限标记错误')
        self.check(self.rows+[(20,marker[1])],'勘测时限标记错误')
        self.check(self.rows[:4]+[(1,'SIHAI247 CLOCK shifted A / S')],'勘测时限标记缺失')
        fresh = self.rows[:2]+[marker]+self.rows[2:]
        for tail in (self.rows[:2],[(20,'SIHAI NATIVE RESUME 1.1.0')],[(0,marker[1])]):
            self.check(fresh+tail,'未跨局')

    def test_repeat_proposals_do_not_extend_an_older_selection(self):
        again = [(day+200,msg.replace('101 ','111 ')) for day,msg in self.rows[4:9]]
        end = [(370,'SIHAI239 REVIEW A')]
        self.check(self.rows[:9]+again[:-1]+end,'全部可核对勘测 1 处，合格提案 1，同票选中 1',
                   '未收建成回执在窗 0、过窗 1')
        self.check(self.rows[:9]+again+end,'未收建成回执在窗 1、过窗 0')
        unselected = self.rows[:8]+again[:-1]+[(204,'SIHAI239 REVIEW A')]
        self.check(unselected,'未选中在窗 1、过窗 0')

    def test_plain_charts_reject_invalid_tickets_and_mixed_runs(self):
        plain = self.rows[:2]+self.rows[3:11]
        for i,expected in [(5,'合格提案 0'),(7,'同票选中 0'),(9,'同票同星建成回执 0')]:
            self.check(plain[:i]+plain[i:i+1]+plain[i:],expected)
        for tail in [[(6,'SIHAI NATIVE RESUME 1.1.0')],[(1,'SIHAI234 CHART A / T')],
                     [(6,self.rows[0][1])],[(6,self.rows[1][1])]]:
            self.check(plain+tail,'未跨局')

    def test_domestic_review_can_defer(self):
        before = self.rows[:12]+[(6,'SIHAI239 REVIEW A'),self.rows[12]]
        self.check(before+[(6,'SIHAI SETTLE defer to frontier')], '优先复核 1 次',
                   '出现殖民选项 1 处','殖民类获批 0 处','预算读取 0 个','格式或配对异常 0 条')
        self.check(before+[(6,'SIHAI SETTLEcolony$ priority')]+self.rows[14:],
                   '优先复核 1 次','预算读取 1 个','完成 1 处')

    def test_receipts_are_independent(self):
        rows = self.rows[:9]+self.rows[10:]
        rows[2] = (1,'SIHAI238 PROSPECT also A / S')
        rows[14] = (7,'SIHAI239 VISIT A')
        self.check(rows,'兼有矿区或补缺 1','获准建设 0','同星建成回执 1','入口访问 1','预算读取 0','完成 1 处')
        self.check(rows[:4],'未关联前哨提案 1','同星建成回执 0','完成 0 处')
        self.check(rows[0:2]+rows[10:],'同星建成回执 0','完成 0 处','按同名链关联完成 1 条')

    def test_identity_or_duplicate(self):
        for i,old,new in [(3,' / S',' / T'),(6,'-250','-125'),(8,'101','999'),
                          (10,' / A /',' / B /'),(11,' / S',' / T'),(12,' / W',' / Q'),
                          (14,' / W',' / Q'),(16,' / S',' / T'),(17,' / W',' / New W')]:
            with self.subTest(i=i):
                rows = self.rows.copy()
                day,line = rows[i]
                rows[i] = (day,line.replace(old,new))
                self.check(rows,'完成 0 处')
        for i in (3,6,8,10,11,12,14,16,17):
            with self.subTest(duplicate=i):
                self.check(self.rows[:i+1]+self.rows[i:],'完成 0 处')

    def test_window(self):
        rows = self.rows[:12]+[(6,'SIHAI239 OPTION A / S / V')]+self.rows[12:15]
        rows += [(6,'SIHAI239 BID A / S / V')]+self.rows[15:16]*3+self.rows[16:]
        self.check(rows,'获批 1 个本国窗口','预算读取 1 个','完成 1 处')
        self.check(rows[:17]+[(116,'SIHAI239 READ A')],'预算读取 0 个')
        overlap = self.rows[:15]+[(7,x) for _,x in self.rows[12:15]]+self.rows[15:]
        self.check(overlap,'预算读取 0 个','未能唯一绑定的读取 1','完成 0 处')
        self.check(self.rows[:13]+self.rows[14:],'预算读取 0 个','完成 0 处')

    def test_expiry(self):
        for i,day in ((4,281),(8,92),(10,361),(12,1085),(16,501),(17,1810)):
            with self.subTest(i=i):
                shift = day-self.rows[i][0]
                rows = self.rows[:i]+[(d+shift,s) for d,s in self.rows[i:]]
                self.check(rows,'完成 0 处')

    def test_reject_reloads_and_old_versions(self):
        self.check(self.rows+[(21,'SIHAI NATIVE RESUME 1.1.0')],'未跨局')
        self.check(self.rows+[(0,'SIHAI239 READ A')],'未跨局')
        self.assertEqual(report(self.rows[:2]),[])

    def test_legacy_callback_gap_is_not_zero_stations(self):
        callback = (5,'SIHAI SURVEY outpost observed in recorded system')
        for prefix in [self.rows[:2],self.rows[:10]]:
            rows = prefix+[callback]*40
            self.check(rows,'匿名建站回调 40 次','POST 0 条','BUILT 0 条','建站观测覆盖异常',
                       '实际建成数量未知','旧日志未区分初次归属检查和次日复核')
            text = '\n'.join(report(rows))
            for claim in ('同星建成 0','未建成在窗','建成 0 站'):
                self.assertNotIn(claim,text)
        # An anonymous old callback cannot prove a ticket even if a POST
        # appears on this date for the same country.
        self.check(self.rows[:10]+[callback]+self.rows[11:], 'POST 1 条','同票同星建成回执 0',
                   '同日新站记录 0','完成 0 处')

    def test_next_day_checks_confirm_ownership(self):
        rows = self.rows[:10]+[(4,'SIHAI239 CHECK ready B / S'),(4,'SIHAI239 CHECK open A / S')]
        rows += [(5,'SIHAI239 POST B / S'),self.rows[10],
                 (5,'SIHAI SURVEY outpost observed in recorded system')]+self.rows[11:]
        self.check(rows,'初次检查已归属 1 次、尚未归属 1 次','复核通过 2 次（其中初次未归属后确认 1 次）',
                   '复核未通过 0 次','未唯一关联的具名复核结果 0 条','同日新站记录 1','完成 1 处')

    def test_check_needs_one_next_day_receipt_per_named_pair(self):
        check = (4,'SIHAI239 CHECK open A / S')
        for extra,diagnosis in [
                ([(4,'SIHAI239 CHECK ready A / S')],'重复歧义 2 次'),
                ([(5,'SIHAI239 SKIP no_base A / S')],'重复歧义 1 次'),
                ([self.rows[11]],'重复歧义 1 次')]:
            rows = self.rows[:10]+[check]+extra+self.rows[10:]
            self.check(rows,'复核通过 0 次',diagnosis,'同票同星建成回执 0','同日新站记录 0','完成 0 处')
        for bad in [(3,check[1]),(5,check[1]),(4,'SIHAI239 CHECK open A / T'),
                    (4,'SIHAI239 CHECK open B / S')]:
            rows = self.rows[:9]+sorted([self.rows[9],bad])+self.rows[10:]
            self.check(rows,'复核通过 0 次','到期缺记录 1 次','未唯一关联的具名复核结果 1 条',
                       '同日新站记录 0','完成 0 处')
        self.check(self.rows[:10]+[check],'待次日 1 次，到期缺记录 0 次')
        # A ticket selected after the callback cannot claim a matched POST.
        late = self.rows[:8]+[check,(4,self.rows[8][1])]+self.rows[9:]
        self.check(late,'复核通过 1 次','同票同星建成回执 0','同日新站记录 0','完成 0 处')
        self.check(self.rows[:10]+[check,self.rows[11],self.rows[10]],
                   '复核通过 1 次','同票同星建成回执 0','同日新站记录 0')

    def test_observation_outlives_approval_without_renewal(self):
        watch=(154,'SIHAI245 WATCH open 101 202 303 404 / A / S')
        def finish(when):
            return [(when-1,'SIHAI239 CHECK open A / S'),(when,'SIHAI239 POST A / S'),
                    (when,'SIHAI245 LATE open A / S')]
        rows=self.rows[:10]+[watch]
        for when in (365,513):
            self.check(rows+finish(when),'同国同星复核并记入经验 1 份','同票同星建成回执 0')
        old=rows[:-1]+[(154,watch[1].replace('WATCH open','WATCHopen$'))]
        receipt=(365,'SIHAI246 POST a_1234567890123456 3 / S')
        self.check(old+finish(365)[:-1]+[receipt,finish(365)[-1]],'同国同星复核并记入经验 1 份')
        self.check(rows,'窗口内未见结果 1')
        self.check(rows+[(514,'SIHAI239 REVIEW A')],'过窗缺结果 1')
        for bad in (rows+finish(514),rows+[watch]+finish(365),rows+finish(365)+finish(365)[-1:],
                    rows+finish(365)[1:],rows+finish(365)[:-1]+[(365,'SIHAI245 LATE risk A / S')],
                    rows+[(210,'SIHAI245 DROP renewed A / S')]+finish(365),
                    rows[:-1]+[(154,watch[1].replace('404','405'))]+finish(365),
                    rows[:-1]+[(154,watch[1].replace('A / S','A / T'))]+finish(365),
                    rows[:-1]+[(155,watch[1])]+finish(365)):
            self.check(bad,'同国同星复核并记入经验 0 份')

    def test_border_registration_is_not_a_second_survey(self):
        records=[(0,'SIHAI239 CHECK open A / B'),(1,'SIHAI239 POST A / B'),
                 (1,'SIHAI247 BORDER A / S / B')]
        self.check(self.rows[:2]+records+self.rows[2:],'新站邻接后补登已有勘测 1 处，后续提案 1 处，选中 1 处')
        for wrong in ((1,'SIHAI238 PROSPECT also B / S'),(1,'SIHAI238 PROSPECT only A / T')):
            self.check(self.rows[:2]+records+[wrong]+self.rows[3:],'新站邻接后补登已有勘测 0 处','未能配对 1 条')
        for bad in (records[1:],records[:-1]+[(1,'SIHAI247 BORDER A / T / B')],
                    records[:-1]+[(1,'SIHAI247 BORDER A / S / C')]):
            self.check(self.rows[:2]+bad+self.rows[2:],'新站邻接后补登已有勘测 0 处','未能配对 1 条')

    def test_site_feedback_requires_matching_approval_and_receipt(self):
        rows = self.rows[:10]+[(4,'SIHAI239 CHECK open A / S')]+self.rows[10:]
        learned = (154,'SIHAI245 LEARN 101 202 303 404 / A')
        self.check(rows+[learned],'前哨经验与同票建成核对通过 1 次')
        self.check(rows[:2]+rows[3:]+[learned],'前哨经验与同票建成核对通过 1 次')
        for bad in (self.rows+[learned],rows+[learned,learned],rows+[(154,learned[1][:-1]+'B')],
                    rows+[(153,learned[1])],rows+[(155,learned[1])],
                    rows[:9]+rows[10:]+[learned],rows+[(500,learned[1])]):
            self.check(bad,'前哨经验与同票建成核对通过 0 次')

    def test_site_replay_floor_margin_and_ties(self):
        def vote(fields):
            return (21,'SIHAI245 REUSE '+fields+' / A')
        rows = self.rows + [
            vote('101400 100600 0 101400 0 3'),   # home would win
            vote('100400 100200 0 101400 0 3'),   # qualification floor
            vote('101400 100400 0 101400 0 3'),   # home wins tie
            vote('101400 0 0 101400 100400 3'),   # post wins tie
            vote('0 100600 0 0 0 1'),             # failed to qualify
            vote('101400 100600 0 101400 0 1'),   # recorded choice inconsistent
            vote('101400 100600 0 101450 0 3')]   # invalid margin
        self.check(rows,'后续应用经验的国家比较 5 次','撤去经验会改变首选 3 次','格式异常 2 条')

    def test_skip_reasons_and_missing_system(self):
        reasons = ('inactive','no_base','control','no_ship','owner','system','duplicate')
        rows = self.rows[:2]+[(1,f'SIHAI239 CHECK open A / S{i}') for i in range(8)]
        rows += [(2,f'SIHAI239 SKIP {tag} A / S{i}') for i,tag in enumerate(reasons)]
        rows.append((2,'SIHAI239 SKIP no_system A'))
        self.check(rows,'复核未通过 7 次','到期缺记录 1 次','无法定位星系 1 次','控制权不符 1',
                   '星系归属未确认 1','船主或所在星系不符 1','格式或配对异常 0 条')
        invalid = [(2,'SIHAI239 '+tag) for tag in ('CHECK lost A / S','CHECK open A',
                  'SKIP no_system A / S','SKIP system A','SKIP owner A / [This.GetName]')]
        self.check(rows+invalid,'格式或配对异常 5 条','复核未通过 7 次')


if __name__ == '__main__':
    unittest.main()
