"""Controlled receipts and optional historical 50-year probe visibility comparison."""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_inquiry import report
from review_decisions import read_campaign
from prepare_dpe46 import need


def snapshot(day, stage, topic='probe', pair='A / B', state='00', watch=False):
    entries = [(day, f'SIHAI122 OP {stage}_{topic} {pair}')]
    if watch:
        entries.append((day,'SIHAI166 PROBE country='+pair.replace(' / ', ' target=')))
    for tag, flag in zip(('relative_fleet','diplomatic_pacts'), state):
        entries.append((day,f'SIHAI122 VIEW {stage}_{tag}_'+('fresh ' if flag=='1' else 'unknown ')+pair))
    return entries


def summary(rows):
    return '\n'.join(x for x in report(rows) if x.startswith('收集情报'))


def controls():
    start = snapshot(1,'created',watch=True)
    end = snapshot(2,'finished',state='11')
    second = snapshot(2,'created',state='11')
    close = snapshot(3,'finished',state='10')
    normal = summary(start+end+second+close)
    for detail in ('2 次结案可比较','均有效 1 次','至少一项由缺报转为有效 1 次','军力补齐 1/1',
                   '协定补齐 1/1','失效分别为 0、1 次'):
        need(detail in normal, detail)
    for bad in (end[:-1], end+[end[-1]], end[:1]+end[2:]+end[1:2],
                snapshot(2,'finished',pair='B / A'), snapshot(2,'finished',topic='tech'),
                end[:-1]+[(3,end[-1][1])], end[:-1]+[(2,end[-1][1].replace('A / B','A / C'))],
                snapshot(2,'cancelled',state='11'),snapshot(2,'chapter',state='11'),
                start+end+end):
        need('次结案可比较' not in summary(start+bad), 'Ambiguous, partial or non-probe comparison')
    need('均有效 1 次' in summary(second+close) and '/0' not in summary(second+close),
         'Missing denominator')
    # Detect a previous miss consumed on the same pair and review day only.
    opened = [(1,'SIHAI92 CREATE outside A / B'),(1,'SIHAI211 TERMS opened A / B'),
              (8,'SIHAI211 TERMS scheduled A / B')]
    cleared = (9,'SIHAI280 DEBT cleared A / B')
    current = (9,'SIHAI130 TERMS current A / B')
    def consumed(trace):
        return '解除对该国' in '\n'.join(report(opened+trace))
    need(consumed([cleared,current]), 'Visible debt receipt dropped')
    for bad in ([current], [current,cleared], [cleared,current,current], [cleared,cleared,current],
                [cleared,(9,'SIHAI130 TERMS still_unknown A / B')], [(8,cleared[1]),current],
                [(9,cleared[1].replace('A / B','B / A')),current]):
        need(not consumed(bad),'Unproven debt removal')
    print('Paired snapshots, overlap, timing, cancellation, other actions and debt checks passed.')


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--joint',type=Path,help='Historical engineering comparison game.log only')
    args=parser.parse_args()
    controls()
    if args.joint:
        _,rows,_=read_campaign(args.joint,require_new_trial=True)
        history=summary([(day,msg) for day,msg in rows if 2200*360 <= day < 2250*360])
        for detail in ('30 次结案可比较','均有效 17 次','至少一项由缺报转为有效 4 次','军力补齐 2/8',
                       '协定补齐 2/12','取消 1 次','未见结案 1 次'):
            need(detail in history,detail)
        print(history)
