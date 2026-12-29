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
        self.check(self.rows,'仅靠适居入选 1','同票提案 1','国家选中 1','获准建设 1','同星建成 1',
                   '同日新站记录 1','出现殖民选项 1','殖民类获批 1 处','预算读取 1 个','完成 1 处')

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
        self.check(rows,'兼有矿区或补缺 1','获准建设 0','同星建成 1','入口访问 1','预算读取 0','完成 1 处')
        self.check(rows[:4],'未关联前哨提案 1','同星建成 0','完成 0 处')
        self.check(rows[0:2]+rows[10:],'同星建成 0','完成 0 处','按同名链关联完成 1 条')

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


if __name__ == '__main__':
    unittest.main()
