"""Join local site tags only in the same isolated game, actor and candidate lifetime."""
from collections import defaultdict
import re

STAMP = re.compile(r'SIHAI246 (SEEN|CHECK|POST) ([0-9a-v])_([1-9][0-9]{15}) '
                   r'([1-9][0-9]{0,3}) / ([^\[\]\x00-\x1f]+)')
# The engine sometimes joins a macro argument to its label and keeps the
# closing delimiter. Accept that spelling only for one complete slot/run.
JOINED = re.compile(r'^(SIHAI246 (?:SEEN|CHECK|POST))([0-9a-v]_[1-9][0-9]{15})\$ ')


def check_site(rows, run, survey, ballots):
    tagged = [b for b in ballots if 'site' in b.choice]
    if tagged and len(tagged)!=len(ballots):
        raise ValueError('同一局混入两种站点编号格式')
    ready = False
    stamps = defaultdict(dict)
    ambiguous = set()
    actors = {}
    for i,(day,line) in enumerate(rows):
        if line.startswith('SIHAI243 ACTOR '):
            _,_,_,actor_slot,label = line.split(' ',4)
            actors[actor_slot] = label
        if not line.startswith('SIHAI246 '):
            continue
        if survey:
            raise ValueError('勘测场景意外出现建站编号')
        if line == 'SIHAI246 READY '+run and not ready:
            ready=True
            continue
        m = STAMP.fullmatch(JOINED.sub(r'\1 \2 ',line))
        if not (ready and m and m[3]==run and m[2] in actors and int(m[4])<=1023):
            raise ValueError('前哨编号、国家或测试局不符')
        phase,slot,_,code,name = m.groups()
        key = slot,code
        if phase!='SEEN' and 'SEEN' not in stamps[key]:
            ambiguous.add(key)
        if phase in stamps[key]:
            if phase=='SEEN':
                raise ValueError('同一观察国的星系编号被重复分配')
            ambiguous.add(key)
        # The main event emits its observation immediately before the stamp.
        # The ID is authoritative. A display name alone never joins two records.
        if phase!='SEEN':
            prev_day,prev=rows[i-1]
            prefixes = (('SIHAI239 CHECK ready ','SIHAI239 CHECK open ')
                        if phase=='CHECK' else ('SIHAI239 POST ',))
            # Labels are vetoes only. A rename or ambiguous separator must
            # not turn someone else's adjacent confirmation into a receipt.
            label = actors[slot]
            if (prev_day!=day or ' / ' in label or ' / ' in name or
                    not any(prev==p+label+' / '+name for p in prefixes) or
                    name!=stamps[key].get('SEEN',(None,None,None))[2]):
                ambiguous.add(key)
        stamps[key][phase] = (i,day,name)
    if survey or not ready:
        if not survey and tagged:
            raise ValueError('未经初始化的站点编号')
        return []
    if ballots and not tagged:
        raise ValueError('新建站试验缺少对应的原生编号，不能使用旧试验库')
    systems, reverse, outcomes = {}, {}, defaultdict(list)
    for b in tagged:
        f=b.choice
        if f['site']=='0':
            continue
        key = f['slot'],f['site']
        target = f['slot'],f['result']
        if (systems.setdefault(key,target)!=target or
                reverse.setdefault(target,key)!=key or 'SEEN' not in stamps[key]):
            raise ValueError('星系或观察编号重复、缺失或不一致')
        outcomes[key].append(b)
    posts = matched = unclear = waiting = 0
    for key, events in outcomes.items():
        marks = stamps[key]
        if key in ambiguous:
            unclear+=1
            continue
        if 'POST' not in marks:
            waiting+=1
            continue
        if 'CHECK' not in marks:
            unclear+=1
            continue
        a, first, _ = marks['SEEN']
        b, start, _ = marks['CHECK']
        c, finish, _ = marks['POST']
        if not (a<b<c and first<=start and finish==start+1):
            unclear+=1
            continue
        posts+=1
        matched+=int(any(v.matched for v in events))
    return [
        f'返回目标按国家和星系编号去重 {len(outcomes)} 处，次日同国同星确认 {posts} 处，'
        f'其中有匹配工程待办 {matched} 处。未见确认 {waiting} 处，回执有歧义 {unclear} 处。',
        f'未能绑定星系编号的比较 {sum(b.choice["site"]=="0" for b in tagged)} 组。'
        '目标一致不证明同一订单扣费或由同一艘工程船完工。未见回执不能判成建设失败。'
    ]
