"""Build the local searchable index from metadata. No game text or images included."""
import csv
import json
import sys
from pathlib import Path

base=Path(__file__).resolve().parents[1]/'research'
folder=Path(sys.argv[1])
def read(p,sep=','):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.reader(f,delimiter=sep))
actions=read(base/'actions.psv','|')
raw=read(folder/'definitions.csv')
labels=json.loads((base/'glossary.json').read_text(encoding='utf8'))
assert all(len(row)==6 for row in actions)
assert len(read(folder/'exceptions.csv'))==1
assert all(len(row)==8 for row in raw)
assert set(g for row in actions[1:] for g in row[-1].split())<=set(row[1] for row in raw)
def impact(key):
    if key=='action_open_borders': return '部分行动 · 危机预警后可开本方边境'
    if key=='action_build_spy_network': return '权重 · 建网目标与策略'
    if key=='operation_gather_information': return '权重 · 特定疑问触发额外偏好'
    if key in ('action_form_commercial_pact','action_break_commercial_pact'): return '判读 · 记录商业协定变化'
    if key=='action_declare_war': return '判读 · 观察战争，不代宣战'
    if key=='action_offer_trade_deal': return '原版报价 · 四海问询另行处理'
    return '原版执行 · 未专门接管此项'
dip=[['类型','目录','功能释义','原版标识','四海分工','显式字段','文件与行号']]
for kind,g,k,p,n,f,extra,parent in raw[1:]:
    if kind=='定义' and g in ('diplomatic_actions','espionage_operation_types'):
        dip.append(['外交' if g=='diplomatic_actions' else '谍报',g,labels.get(k,k),k,impact(k),f,p+' · '+n])
assert {r[3] for r in dip[1:]}==set(labels)
blob=json.dumps(dict(actions=actions,dip=dip,index=raw),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
template=(base/'atlas.template.html').read_text(encoding='utf-8')
(folder/'atlas.html').write_text(template.replace('__DATA__',blob),encoding='utf-8')
for key,rows in [('actions',actions),('diplomacy',dip)]:
    with (folder/(key+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows(rows)
print('actions, diplomacy, index',len(actions)-1,len(dip)-1,len(raw)-1)
