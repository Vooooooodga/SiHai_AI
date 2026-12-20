"""Counterfactuals from own day-99 accounts. This file never loads a game."""
from decimal import Decimal as D
import json
from replay import audit, report

ZERO = D(0)
DAYS = (121, 164, 194, 224, 254)
HORIZONS = (6, 12, 24, 36, 48)
RISES = (0, 5, 10, 15, 20)


def depletion(stock, net):
    """Fractional months to zero. None denotes no depletion on constant flows."""
    if stock < 0:
        raise ValueError('negative stock')
    return stock / -net if net < 0 else None


def screen(stock, net, spending, trade_energy, unity, rise, horizon, alternative):
    """Only a stricter filter for a pre-existing forecast. No new authority to act."""
    if min(stock, spending, trade_energy, rise) < 0 or horizon <= 0:
        raise ValueError('invalid accounts')
    under_stress = net - spending * rise / 100
    after = under_stress + trade_energy / 2
    # At the original conversion rates: .5 energy, .25 goods or .125 unity.
    gain = trade_energy / 4 if alternative else ZERO
    # With non-positive monthly unity, time to a milestone cannot be scaled.
    if gain > 0 and unity <= 0:
        return 'unknown'
    if after <= 0:
        return 'insufficient'
    if under_stress >= 0:
        return 'wait'
    window = horizon * unity / (unity + gain) if gain else horizon
    return 'retain' if stock + window * under_stress <= 0 else 'wait'


def inputs(row):
    return dict(stock=row['stocks'][0], net=row['net'][0], spending=row['outside'][0],
                trade_energy=row['policy'][1], unity=row['outside'][2])


def profile(row):
    assert {'default','free','legal','tradition','queued','need','confirm'} <= set(row['flags'])
    x = inputs(row)
    net10 = x['net'] - x['spending'] / 10
    gain = x['trade_energy'] / 4
    assert x['unity'] > 0
    return dict(accounts=x, emergency_branch=x['net'] < -1,
                no_production_months=depletion(x['stock'], -x['spending']),
                current_months=depletion(x['stock'], x['net']),
                stress_months=depletion(x['stock'], net10),
                stress_net=net10, unity_if_legal_increment=gain,
                horizon_fraction_if_legal=x['unity'] / (x['unity'] + gain),
                # The real-deficit rule is not a forecast. Do not change it here.
                sensitivity=None if x['net'] < -1 else {
                    str(r): {str(h): [screen(**x, rise=D(r), horizon=D(h), alternative=c)
                                     for c in (False, True)] for h in HORIZONS} for r in RISES})


def replay_spending(rows, rise):
    """Arithmetic sensitivity only. Use realized flows after the decision, never for the decision."""
    balance=rows[99][4]['stocks'][0]
    check=balance
    out=[]
    for d in DAYS:
        q=rows[d][4]
        check += q['net'][0]
        assert check == q['stocks'][0]
        balance += q['net'][0] - q['outside'][0] * rise / 100
        out.append([d,balance])
    return out


def tests():
    assert depletion(D('8'),ZERO) is None and depletion(ZERO,D('-1'))==0
    def check(stock, net=0, spending=10, trade=12, unity=6, rise=10, h=12, alt=True):
        return screen(*map(D,(stock,net,spending,trade,unity,rise,h)),alt)
    assert check(8)=='retain' and check('8.001')=='wait'
    assert check(12,alt=False)=='retain' and check('12.001',alt=False)=='wait'
    assert check(1,unity=0)=='unknown' and check(1,unity=-1)=='unknown'
    assert check(1,unity=0,alt=False)=='retain'
    assert check(1,rise=0)=='wait' and check(1,trade=2)=='insufficient'
    for args in [(-1,), (1,0,-1), (1,0,10,-1)]:
        try:
            check(*args)
        except ValueError:
            continue
        raise AssertionError(args)
    for stock in [0,1,8,16,50,100,150]:
        for rise in RISES:
            for u in (1,10,100):
                for t in (2,10,20,80):
                    a=[check(stock,unity=u,trade=t,rise=rise,h=h)=='retain' for h in HORIZONS]
                    b=[check(stock,unity=u,trade=t,rise=rise,h=h,alt=False)=='retain' for h in HORIZONS]
                    assert a==sorted(a) and b==sorted(b)
                    assert all(not value or b[j] for j,value in enumerate(a))


def main():
    tests()
    report()  # Gate analysis on the original paired receipts.
    names,v4,*_=audit('V4')
    _,v5,*_=audit('V5')
    _,v6,*_=audit('V6')
    p={i:dict(country=names[i], run=n, **profile(rows[99][i]))
       for i,n,rows in [(3,'V4',v4),(4,'V4',v4),(5,'V6',v6)]}
    assert p[3]['emergency_branch'] and p[3]['sensitivity'] is None
    assert p[4]['accounts']==inputs(v5[99][4])==inputs(v6[99][4])
    assert p[4]['current_months'] is None and D('34.86') < p[4]['stress_months'] < D('34.88')
    assert p[4]['sensitivity']['10']['36']==['retain','wait']
    assert p[4]['sensitivity']['10']['24']==['wait','wait']
    assert p[5]['sensitivity']['10']['36']==['retain','retain']
    # Despite similar exposure, V6 country 4 had too little projected energy.
    # No signal from this screen may override that veto.
    assert (99,4,'reserve') in audit('V6')[3]
    pressure={str(r):replay_spending(v5,D(r)) for r in RISES}
    assert pressure['0'][-1][1]==D('116.67153')
    assert pressure['10'][-1][1]==D('99.263105') and min(b for _,b in pressure['10'])>0
    return dict(scope='offline only, logged pre-switch accounts, no causal outcome claim',
                order=['unity option unavailable','unity option available at base conversion'],
                profiles=p, fixed_path_V5_country4=pressure)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    print(json.dumps(main(),ensure_ascii=False,default=str,indent=2))
