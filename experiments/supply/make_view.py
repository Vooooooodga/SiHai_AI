"""Build the self-contained comparison page from the verified receipts."""
from replay import audit, report, at
from decimal import Decimal
import json
from pathlib import Path

data=report()
_,x,*_=audit('V4')
_,y,*_=audit('V5')
points=[]
for day in (99,121,164,194,224,254):
    a,b=x[day][4],y[day][4]
    assert a['outside'][0]==b['outside'][0]
    points.append(dict(day=day,spend=a['outside'][0],A=at(a),B=at(b)))
assert all(points[i]['A']['goods_stock']-points[i-1]['A']['goods_stock']==points[i]['A']['civil'] and
           points[i]['B']['goods_stock']-points[i-1]['B']['goods_stock']==points[i]['B']['civil'] for i in range(1,6))
assert sum(p['B']['from_unity'] for p in points[1:])==Decimal('50.18870')
template=Path(__file__).with_name('viewer.template').read_text(encoding='utf-8')
print(template.replace('DATA_POINTS',json.dumps(points,default=float,ensure_ascii=False)).rstrip())
