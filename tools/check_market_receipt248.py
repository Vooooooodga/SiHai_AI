"""Check priority purchases and the two independent clocks in one isolated game."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_colony239 import _chart_rules
from market_receipt248 import report


START = [(0,'SIHAI START example'),(0,'SIHAI248 CHART_DAYS 600'),(0,'SIHAI248 MARKET ready')]


def buy(mode='quote', item='consumer_goods', receipt='rescue', who='Alpha', result='marked'):
    return [(10,'SIHAI133 MARKET '+mode+' '+item),
            (10,'SIHAI248 BUY '+item+' '+receipt+' / '+who),
            (10,'SIHAI133 MARKET '+result+' '+item)]


class Receipts(unittest.TestCase):
    def test_verified_purchase(self):
        verified=buy(mode='signal',receipt='verified')
        tag='粮食仍符合采购条件时优先实付紧急消费品 1 次'
        self.assertIn(tag,report(START+verified)[0])
        for sample in (buy(receipt='verified'),buy('signal','energy','verified'),
                       buy('signal',receipt='paid'),buy('signal',receipt='unconfirmed'),
                       verified[:-1],verified[:2]+[(11,verified[-1][1])],
                       [verified[0],(10,'SIHAI OTHER'),*verified[1:]]):
            self.assertNotIn(tag,report(START+sample)[0])

    def test_local_minerals(self):
        quote, marked, paid, urgent, tight = [(10,'SIHAI133 MARKET '+s+' minerals')
                                              for s in ('quote','marked','settled','urgent','tight')]
        chain = [quote,marked,paid]
        self.assertIn('实付到账及结束报价 1 次', report(START+chain)[-1])
        for rows in [[urgent,marked,paid],[tight,marked,paid],chain[:-1],chain+[paid],
                     [quote,marked,(11,paid[1])],[quote,marked,(10,'SIHAI OTHER'),paid]]:
            self.assertIn('实付到账及结束报价 0 次', report(START+rows)[-1])
        self.assertIn('实付到账及结束报价 0 次', report(chain+START)[-1])
        self.assertEqual(report(START+[urgent,marked]),report(START))

    def test_early_goods(self):
        offer=(1,'SIHAI264 SUPPLY urgent goods Alpha')
        base=START+[offer]
        stamped=lambda day: [(day,msg) for _,msg in buy()]
        def paid(rows,count):
            self.assertIn('32 日内见紧急消费品实付 '+str(count)+' 次',report(rows)[-1])
        paid(base+stamped(32),1)
        paid(base+buy()+buy(),1)
        paid(base+buy()+[(33,offer[1])]+stamped(33),2)
        for wrong in (buy(who='B'),stamped(33),buy()[:-1],buy(receipt='unconfirmed'),
                      buy(receipt='paid'),buy(item='energy'),buy(mode='signal'),
                      buy()+[(16,offer[1])], [offer]+buy()):
            paid(base+wrong,0)
        paid(START+buy()+[(10,offer[1])],0)

    def test_refusal(self):
        quote=(1,'SIHAI257 PRICE after refusal A')
        receipt=(10,'SIHAI257 PAID refusal A')
        proof=[(10,'SIHAI133 MARKET '+name+' minerals') for name in ('quote','marked','settled')]
        start=START+[quote]
        self.assertIn('实际买入矿物 1 次',report(start+proof+[receipt])[-1])
        for wrong in [proof[1:]+[receipt],proof+[(10,'SIHAI257 PAID refusal B')],
                      proof+[receipt,receipt],[(56,msg) for _,msg in proof+[receipt]],
                      proof+[(11,receipt[1])],proof]:
            self.assertIn('实际买入矿物 0 次',report(start+wrong)[-1])

    def test_empty_search_is_local(self):
        start=START+[(1,'SIHAI262 PRICE after search A')]
        paid=(10,'SIHAI262 PAID search A')
        proof=[(10,'SIHAI133 MARKET '+x+' minerals') for x in ('quote','marked','settled')]
        self.assertIn('查无可询对象后本地询价 1 次，同一买方在有效期内实际买入矿物 1 次',report(start+proof+[paid])[-1])
        for wrong in [proof[1:]+[paid],proof+[paid,paid],proof+[(10,'SIHAI257 PAID refusal A')],
                      proof+[(10,'SIHAI262 PAID search B')],[(56,msg) for _,msg in proof+[paid]]]:
            self.assertIn('实际买入矿物 0 次',report(start+wrong)[-1])

    def test_joint_profile(self):
        rows = START+buy()+buy('signal','energy','paid','Beta')+buy(receipt='paid')
        self.assertEqual(_chart_rules(rows),(600,370))
        s, = report(rows)
        for text in ('优先采购 3 次','本地报价 2 次','紧急消费品 1 次','供应信号 1 次',
                     '未配对 0 次','孤立记录 0 条'):
            self.assertIn(text,s)
        with self.assertRaises(ValueError):
            _chart_rules(START[:1]+START[2:])

    def test_old_profile_and_wrong_start(self):
        self.assertEqual(report(START[:2]+buy()[::2]),[])
        for rows in [START[:2]+buy(), START+START[-1:]+buy(), buy()+START]:
            self.assertIn('不归因',report(rows)[0])

    def test_missing_measurements(self):
        for result in ('marked','unconfirmed'):
            s, = report(START+buy(receipt='unconfirmed',result=result))
            self.assertIn('余额或标记不足 1 次',s)
            self.assertIn('本地报价 0 次',s)

    def test_do_not_reconstruct(self):
        a = buy()
        b = buy('signal','energy','paid')
        for rows in [buy(mode='signal'),buy(item='energy'),buy(who='<gone>'),buy(who='[Root.GetName]'),
                     buy(who='A / B'),buy(who=''),buy(result='unconfirmed'),a[:2],a[::2],
                     [a[0],b[1],a[2]],a[:2]+b[-1:],a[:2]+[(11,a[2][1])],
                     [a[0],a[1],a[1],a[2]],a[:1]+[(10,'SIHAI OTHER')]+a[1:]]:
            s, = report(START+rows)
            self.assertIn('未配对 1 次',s)
            self.assertIn('本地报价 0 次',s)
            self.assertIn('供应信号 0 次',s)


if __name__=='__main__':
    unittest.main()
