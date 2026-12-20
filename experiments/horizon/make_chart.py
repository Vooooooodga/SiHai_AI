"""Generate a portable, offline dashboard from checked in-game observations."""
import json
from compare import ROOT, read, run, picks

if not __debug__:
    raise SystemExit('Assertions required')
result=run()
series=[]
for left,right,last in [('W1','W2',1259),('W4','W5',599)]:
    _,a,c,_=read(left,last)
    _,b,k,_=read(right,last)
    def sample(q):
        return [q['unitybank'][0],q['stocks'][0],q['stocks'][2],q['outside'][2],q['net'][0],q['net'][2]]
    series.append(dict(ids=[left,right],picks=[picks(c),picks(k)],
                       observations=[[d,sample(a[d][4]),sample(b[d][4])] for d in a if 99<=d<=last]))
assert len(series[0]['observations'])==111 and len(series[1]['observations'])==67
template=(ROOT/'chart.template').read_text(encoding='utf-8')
assert template.count('__SERIES__')==1
print(template.replace('__SERIES__',json.dumps(series,default=float,ensure_ascii=False,separators=(',',':'))).rstrip())
