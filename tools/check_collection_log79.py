"""Inspect an isolated multi-mod or flattened collection run. Never infer launch success from a clean exit."""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import json
import re


# A trigger is never evidence of a completed effect. Only accept the
# dedicated read marker from a trigger, not a general event or receipt.
EFFECT = re.compile(r'\[(\d+)\.(\d+)\.(\d+)\] Log (?:effect, .*?\. (?!SIHAI155 READ front_)(?!SIHAI(?:97 READ|166 (?:READ|WEIGH|BID)|197 READ|199 EXEMPT|211 BID|223 READ|(?:230|239) (?:VISIT|READ)|232 RULE|(?:257|262|268) READ|282 (?:CHECK|FUND|PROGRESS|REPORT)|283 REPEAT|289 READ|290 (?:DEFER|LOCAL)|291 (?:CHECK|START|ORE)|292 RESOLVED|293 HOLD) )|'
                    r'effect, common/scripted_effects/sihai_warning166\.txt:\d+ @ scripted effect sh166_report at .*? line: \d+\. (?=SIHAI290 LOCAL report country=)|'
                    r'effect, common/scripted_effects/sihai_warning166\.txt:\d+ @ scripted effect sh202_annual_alert at .*? line: \d+\. (?=SIHAI290 LOCAL annual country=)|'
                    r'effect, common/scripted_effects/stellarai_market_strategy_effects\.txt:\d+ @ scripted effect stellarai_ship_resource_market_purchase at .*? line: \d+\. (?=SIHAI(?:290 DEFER topup|293 HOLD (?:yard|foundation|upkeep|recovery|rare|unknown)) country=)|'
                    r'trigger, file: common/espionage_operation_types/operations\.txt line: \d+\. (?=SIHAI291 CHECK wait )|'
                    r'effect, common/scripted_effects/sihai_covert78\.txt:\d+ @ scripted effect sh292_resolved at file: events/sihai_operation92\.txt line: \d+\. (?=SIHAI292 RESOLVED sh222_(?:fleet|terms) )|'
                    r'effect, file: events/sihai\.txt line: \d+\. (?=SIHAI291 ORE authorized )|'
                    r'effect, common/scripted_effects/stellarai_market_effects\.txt:\d+ @ scripted effect stellarai_market_cover_deficits at .*? line: \d+\. (?=SIHAI291 ORE paid )|'
                    r'effect, file: events/sihai_operation92\.txt line: \d+\. (?=SIHAI291 START (?:same|changed) )|'
                    r'effect, file: events/sihai_covert78\.txt line: \d+\. (?=SIHAI283 REPEAT )|'
                    r'effect, file: events/!nemesis_operations_diplo_events\.txt line: \d+\. (?=SIHAI282 REPORT )|'
                    r'effect, file: events/first_contact_dlc_events\.txt line: \d+\. (?=SIHAI282 PROGRESS fircon\.26(?:25|30) )|'
                    r'effect, file: events/diplo_primitive_events\.txt line: \d+\. (?=SIHAI282 PROGRESS primitivesexpanded\.224 )|'
                    r'effect, file: common/situations/03_AI_empire_situations\.txt line: \d+\. (?=SIHAI282 PROGRESS upstream fail )|'
                    r'trigger, file: common/ai_espionage/operations/sihai_gather106\.txt line: \d+\. (?=SIHAI282 (?:CHECK (?:shared|special)_(?:entry|live)|FUND policy) )|'
                    r'trigger, file: common/ai_espionage/operations/sihai_covert78\.txt line: \d+\. (?=SIHAI282 CHECK dedicated_(?:entry|live) )|'
                    r'trigger, file: common/ai_budget/01_alloys_budget\.txt line: \d+\. (?=SIHAI289 READ alloys country=)|'
                    r'trigger, file: common/ai_budget/00_minerals_budget\.txt line: \d+\. (?=SIHAI289 READ minerals country=)|'
                    r'trigger, file: common/ai_budget/00_food_budget\.txt line: \d+\. (?=SIHAI289 READ food_base country=)|'
                    r'trigger, file: common/ai_budget/stellarai_strategy_budgets\.txt line: \d+\. (?=SIHAI289 READ food country=)|'
                    r'trigger, file: common/ai_budget/04_influence_budget\.txt line: \d+\. (?=SIHAI282 FUND min(?:4[5-9]|5[0-7]) )|'
                    r'trigger, file: common/ai_espionage/operations/sihai_gather106\.txt line: \d+\. (?=SIHAI257 READ (?:shared|special) )|'
                    r'trigger, file: common/ai_espionage/operations/sihai_covert78\.txt line: \d+\. (?=SIHAI257 READ dedicated )|'
                    r'trigger, file: common/ai_espionage/spynetworks/00_base_strategies\.txt line: \d+\. (?=SIHAI268 READ net_(?:default|agro|corp|diplo|crisis)_empire )|'
                    r'trigger, file: common/ai_espionage/spynetworks/01_federation_members\.txt line: \d+\. (?=SIHAI268 READ net_(?:(?:agro|corp|diplo)_)?federation_empire )|'
                    r'trigger, file: common/ai_espionage/spynetworks/00_empire_strategies\.txt line: \d+\. (?=SIHAI268 READ net_(?:emperor|insurrectionist)_empire )|'
                    r'trigger, file: common/ai_espionage/spynetworks/sihai_covert78\.txt line: \d+\. (?=SIHAI268 READ net_sh78_cold_rivalry )|'
                    r'trigger, file: common/ai_budget/04_influence_budget\.txt line: \d+\. (?=SIHAI268 READ (?:budget|min2[1-5]) )|'
                    r'trigger, file: common/ai_budget/sihai_funding\.txt line: \d+\. (?=SIHAI268 READ supplement )|'
                    r'trigger, file: common/ai_espionage/operations/sihai_gather106\.txt line: \d+\. (?=SIHAI268 READ (?:repeat|special_repeat) )|'
                    r'trigger, file: common/game_rules/00_rules\.txt line: \d+\. (?=SIHAI232 RULE )|'
                    r'trigger, file: common/ai_budget/01_alloys_budget\.txt line: \d+\. (?=SIHAI(?:223 READ floor country=|(?:230|239) (?:VISIT|READ) |262 READ ))|'
                    r'trigger, .*?\. (?=SIHAI(?:(?:97|155|166|197) READ|166 (?:WEIGH|BID)|199 EXEMPT|211 BID) ))(SIHAI(?:\d+)? .+)$')
WORKSHOP = re.compile(
    r'\[dlc\.cpp:1847\]: Could not find files for mod:\s+.*[/\\]steamapps[/\\]workshop'
    r'[/\\]content[/\\]281990[/\\]\d+[/\\]?\s*$', re.I)
MASTER = re.compile(r'^SIHAI MASTER (?:develop|mobilize|war|recover|emergency)\b')


# Keep descriptor recognition and the casting requirement in sync.
CURRENT_VERSIONS = ('1.0.0', '1.1.0')
CAST_VERSIONS = tuple(f'0.80.{patch}' for patch in range(2, 18)) + CURRENT_VERSIONS
VERSIONS = ('0.79.0','0.80.0','0.80.1') + CAST_VERSIONS


def date_text(stamp):
    return '%d.%02d.%02d' % stamp if stamp else '未记录'


def ship_targets(messages):
    """Report observations independently. Sample windows can cross a reload."""
    seen = Counter()
    reads = Counter()
    exemptions = Counter()
    for msg in messages:
        if msg.startswith('SIHAI199 EXEMPT '):
            mark = re.fullmatch(r'SIHAI199 EXEMPT (ordinary|machine|militant) country=([^\[\]=\x00-\x1f]+)', msg)
            if mark and mark[2].strip() == mark[2] and mark[2] not in ('不明帝国','Unknown Empire','<gone>'):
                exemptions[mark[1]] += 1
            continue
        read = re.fullmatch(r'SIHAI155 READ (intel|commit|refit|share|min|patrol|ports|front)_([a-z0-9_]+) country=.+', msg)
        if read:
            reads[read[1]] += 1
        elif re.fullmatch(r'SIHAI155 READ min_(colonizer|titan|bio_titan|cosmo_crisis_titan) source=ship_minimum', msg):
            reads['min'] += 1
        m = re.fullmatch(r'SIHAI(?:152 (REFIT [a-z0-9_]+)|153 ((?:BUILT|TARGET) [a-z0-9_]+)) country=.+',msg)
        if m:
            seen[m[1] or m[2]] += 1
    lines = []
    if reads:
        detail = ('配置求值记录，军情预算 %d、动员或停战预算 %d、补舰预算 %d、舰种比例 %d、数量基数 %d'
                  % tuple(reads[k] for k in ('intel','commit','refit','share','min')))
        if reads['patrol'] or reads['ports']:
            detail += '、机动防御 %d、星堡防御 %d' % (reads['patrol'],reads['ports'])
        if reads['front']:
            detail += '、战时补舰 %d' % reads['front']
        lines.append(detail+'。同一国家可以反复求值，可能包含预览，不计为下单。')
    if seen['REFIT paid_partial'] or seen['REFIT paid_missing']:
        lines.append('已付费补料中，战损两艘只补回一艘 %d 次，之前交付的舰已不在役 %d 次。'
                     % (seen['REFIT paid_partial'],seen['REFIT paid_missing']))
    if any(key.startswith('REFIT ') for key in seen):
        lines.append('后段再损，按一艘复查 %d，按两艘复查 %d。复查前付费补料，合金 %d，食物 %d。'
                     '后续选择补造 %d、升级 %d、未追加 %d、中断 %d。'
                     % tuple(seen['REFIT '+k] for k in ('late_single','late_pair','paid_alloys','paid_food',
                                                        'replacement','upgrade','no_bid','interrupted')))
    for kind,label in (('colonizer','殖民舰'),('titan','泰坦'),('bio_titan','生体泰坦'),
                       ('cosmo_crisis_titan','宇宙创生泰坦')):
        samples, deliveries = seen['TARGET '+kind], seen['BUILT '+kind]
        if samples or deliveries or (kind=='colonizer' and seen['BUILT two_present']):
            detail = ('，完工时至少两艘在役 %d 次' % seen['BUILT two_present']) if kind=='colonizer' else ''
            lines.append(f'{label}，读到目标基数为二 {samples} 次，在观察期内首次看到完工 {deliveries} 次{detail}。')
    if lines:
        lines.append('数量目标是当时的取值。观察可能跨读档或尚未结束，完工可能来自旧订单，无法据此断定由四海下单。')
    if exemptions:
        lines.append('动员期间免除扩张期合金造舰折扣的求值记录，普通 %d 行、机械 %d 行、激进 %d 行。'
                     '可能重复或来自预览，不能证明实际支出。'
                     % tuple(exemptions[k] for k in ('ordinary','machine','militant')))
    return lines


def report_war_windows(records, start, last):
    # Count callbacks, never infer distinct wars from a country's master mode.
    # Activity after the 100th anniversary does not enter either window.
    # Keep a cross-window receipt in the full-run count, even when a
    # purchase on one side of the 50-year boundary delivers on the other.
    evidence = Counter(m[1] for stamp,msg in records if stamp < (start[0]+100,*start[1:])
                       and (m := re.fullmatch(r'SIHAI143 NAVY (funded alloys|funded food|received) country=.+',msg)))
    if evidence:
        print('观察期内补舰扣费与入账已确认，合金',evidence['funded alloys'],'食物',evidence['funded food'],
              '同一国家在本次优先期内随后收到同类新舰',evidence['received'],
              '次。每笔最多记一次，可能来自更早的订单。')
    for line in ship_targets(msg for day,msg in records if day < (start[0]+100,*start[1:])):
        print(line)
    for offset in (0, 50):
        lower = (start[0]+offset, *start[1:])
        upper = (lower[0]+50, *lower[1:])
        if not last or last < lower:
            continue
        segment = [msg for day,msg in records if lower <= day < upper]
        def count(prefix):
            return sum(msg.startswith(prefix) for msg in segment)
        names = {msg.split(' ', 4)[4] for msg in segment
                 if msg.startswith(('SIHAI FRONT entered attack ', 'SIHAI FRONT entered defence '))}
        print(date_text(lower), '至', date_text(upper), '不含结束日',
              '日志已越过分界' if last >= upper else '尚未满期',
              '开战回调进攻方', count('SIHAI FRONT entered attack '),
              '防守方', count('SIHAI FRONT entered defence '), '不同国名', len(names),
              '议和主角派发', count('SIHAI85 PEACE war principals dispatched')
              + count('SIHAI85 PEACE country pair dispatched'),
              '胜方记录', count('SIHAI PEACE won recorded'),
              '败方记录', count('SIHAI PEACE lost recorded'),
              '受限战损信号', count('SIHAI FRONT national hull lost '),
              '本土重复损失', count('SIHAI WAR repeated home loss '))
        retry = Counter(m[1] for msg in segment if (m := re.fullmatch(
            r'SIHAI139 REFIT (scheduled|admitted|exhausted|cancelled) country=.*',msg)))
        if retry:
            print('战后复核暂缓 30 天',retry['scheduled'],'再查通过',retry['admitted'],
                  '仍未通过',retry['exhausted'],'中断',retry['cancelled'],'按发生日期计，跨期可有差额')
        refits=Counter(m[1] for msg in segment if (m:=re.fullmatch(
            r'SIHAI141 REFIT (interrupted before decision|new loss after interruption|two losses|one of two at review|two at review|pair priority|partial in priority|two in priority|alternate yard) country=.*',msg)))
        if refits:
            print('复战中断待审',refits['interrupted before decision'],'提前受理新战损',refits['new loss after interruption'],
                  '仅凭轨道环或巨型船坞进入补造优先',refits['alternate yard'])
            print('至少两次同型战损',refits['two losses'],'复查仅一艘在役',refits['one of two at review'],
                  '至少两艘在役',refits['two at review'],'选择补造',refits['pair priority'],
                  '优先期部分交付',refits['partial in priority'],'优先期凑齐两艘',refits['two in priority'],
                  '按事件计，包含先前订单，不推算实际造舰订单数。')
        parallel=count('SIHAI156 REFIT concurrent priority country=')
        if parallel:
            print('其他舰型升级期间仍选择补造',parallel,'次，未确认船坞开工。')
        joins=Counter(m[1] for msg in segment if (m:=re.fullmatch(
            r'SIHAI156 JOIN (delivery|already|unavailable|incompatible|interrupted|request|order|returned|unconfirmed) country=.+',msg)))
        if joins:
            print('单舰战损交付记录',joins['delivery'],'请求前已归队',joins['already'],
                  '对象或时机不符',joins['unavailable'],'合编条件不符',joins['incompatible'],
                  '发令前撤销',joins['interrupted'])
            print('同星系合编请求',joins['request'],'观察到合并命令',joins['order'],
                  '30 天后在原舰队',joins['returned'],'未确认',joins['unconfirmed'],
                  '各项按发生日期计，合并命令不含目标，不能据此认定归队原因。')
        stations=Counter(m[1] for msg in segment if (m:=re.fullmatch(
            r'SIHAI141 STATION (blocked|no_witness|issued|new_part|unconfirmed) weapon=weapon_type_(?:energy|kinetic|explosive) country=.*',msg)))
        if stations:
            print('星堡配装，安全条件未满足',stations['blocked'],'无可核对星堡',stations['no_witness'],
                  '请求重选',stations['issued'],'同站首次读到该类部件',stations['new_part'],
                  '未确认',stations['unconfirmed'],'缺回读',stations['issued']-stations['new_part']-stations['unconfirmed'])
        if count('SIHAI157 MUSTER '):
            print('动员取样时符合取消扩张期合金造舰降权条件', count('SIHAI157 MUSTER '), '次，未据此确认预算重算。')
        if count('SIHAI149 NAVY refresh truce country='):
            print('战后戒备请求本国战略重算', count('SIHAI149 NAVY refresh truce country='), '次，未确认造舰下单。')
        if count('SIHAI149 PURCHASE '):
            print('付费采购时目标唯一，战前动员',count('SIHAI149 PURCHASE muster '),
                  '战后戒备',count('SIHAI149 PURCHASE truce '),'目标未确认',count('SIHAI149 PURCHASE unbound '),
                  '。已计入下方成交，不能重复相加。')
        choices = Counter(m.groups() for msg in segment if (m := re.fullmatch(
            r'SIHAI149 NAVY (muster|truce) (gated|other|overlap|additional|inconsistent) (base|factor) country=.+',msg)))
        for kind,label,receipt in (('muster','战前动员','SIHAI MUSTER own launch observed '),
                                   ('truce','战后戒备','SIHAI ARM own launch during watch ')):
            states = Counter()
            for (source,state,weight),n in choices.items():
                if source == kind:
                    states[state] += n
            if states:
                factor = sum(choices[kind,key,'factor'] for key in ('overlap','additional'))
                print(label,'决定时取样',sum(states.values()),'本项不符合且无其他战备依据',states['gated'],
                      '仅其他依据成立',states['other'],'本项符合且已有其他依据',states['overlap'],
                      '仅本项使战备成立',states['additional'],'选择器不一致',states['inconsistent'],
                      '另满足造舰权重 ×1.45 的国家条件',factor,'同期窗口内下水事件',count(receipt),
                      '。乘数还需匹配舰材，取样不证明预算重算或下单，完工可能来自旧订单。')
        relief = Counter(msg.split()[2] for msg in segment if msg.startswith('SIHAI151 RELIEF ') and len(msg.split()) >= 4)
        if relief:
            print('防御援军，本段战损记录',relief['loss'],'申请',relief['request'],'已发布',relief['issued'],
                  '发布未确认',relief['issue_unknown'],'即时贸易库存减少一万',relief['trade_delta_minus_10000'],
                  '费用未确认',relief['cost_unknown'],'受雇并在原战防守方',relief['hired_and_joined'],
                  '结束未确认',relief['ended_unconfirmed'],'本土目击受雇舰队接战',relief['home_battle'],
                  '。各步按发生时间计数，可能跨段。未目击不等于未出兵。')
        extra, existing = (count('SIHAI150 FRONTIER '+key+' ') for key in ('additional','existing'))
        if extra or existing:
            print('已选中的邻国依靠边疆利益才合格',extra,'次，原条件已合格',existing,'次。选中后仍需表决。')
        advance = Counter(msg.split()[2] for msg in segment if msg.startswith('SIHAI150 PREFLIGHT ') and len(msg.split())>=3)
        if advance:
            print('推迟动员期间的付款记录，按材料及复查结果分别统计',dict(advance),'。同一笔交易只计入一次采购。')
        for kind,label in (('muster','动员'),('truce','停战戒备')):
            delivered = Counter(msg.split()[3] for msg in segment if msg.startswith('SIHAI150 DELIVERY '+kind+' ') and len(msg.split())>=4)
            if delivered:
                print(label,'期内同目标、付费采购后的首次交付',delivered['after_payment'],
                      '未见对应付款',delivered['no_receipt'],'状态存疑',delivered['uncertain'],
                      '不能绑定目标',delivered['unbound'],'。仍可能来自旧订单。')
        navy = Counter(m[1] for msg in segment if (m := re.fullmatch(
            r'SIHAI142 NAVY (refresh requested|reason (?:refit|muster|warning|truce|secret|alarm|intel|preflight|recovery|reserve)|'
            r'reserve (?:reached|short|no_deal|no_snapshot)|blocked [a-z_]+|'
            r'waiting (?:no_deal|no_snapshot)|(?:paid|unconfirmed) (?:food|minerals|alloys|unknown))(?: country=.*)?', msg)))
        if navy:
            print('战后请求重算战略',navy['refresh requested'],'次。每次采购只记最终原因，'
                  '补舰、动员、玩家预警、战后戒备、潜伏者、警报、常规军情、动员待审、战后复核前、储备补缺',
                  *(navy['reason '+k] for k in ('refit','muster','warning','truce','secret','alarm','intel','preflight','recovery','reserve')))
            if any(k.startswith('reserve ') for k in navy):
                print('储备补缺，确认收支后达标、确认收支后仍缺、未成交、无采购前记录',
                      *(navy['reserve '+k] for k in ('reached','short','no_deal','no_snapshot')), '库存达标不能证明已转入动员。')
            skipped = {k[8:]: v for k, v in navy.items() if k.startswith('blocked ')}
            if skipped:
                print('进入舰材采购流程但未选中补缺，各轮首个未满足条件', skipped)
            print('贸易减少且材料增加，合金、食物、矿物',
                  *(navy['paid '+k] for k in ('alloys','food','minerals')),
                  '成交标志未证实收支', sum(v for k,v in navy.items() if k.startswith('unconfirmed ')),
                  '仅观察版，未取得采购前库存、进入采购但未成交',
                  navy['waiting no_snapshot'],navy['waiting no_deal'],'均不能证明已下单造舰。')
            reasons = ('yard','foundation','upkeep','recovery','rare','unknown')
            holds = [count('SIHAI293 HOLD '+key+' country=') for key in reasons]
            if any(holds):
                print('常规军情申请未进入采购，首项未通过为船坞、经济基础、战时收支、民生恢复、稀有资源、未能确认',
                      *holds, '。各项按发生次数统计。')
        deferred=count('SIHAI REFIT postwar review deferred country=')
        if deferred or count('SIHAI REFIT '):
            reasons=Counter(s.split()[2] for s in segment if re.fullmatch(
                r'SIHAI137 DEFER [a-z_]+ country=.*',s))
            print('战后暂缓',deferred,'首个未满足条件',dict(reasons) if reasons else '无分项记录',
                  '战时同类下水',count('SIHAI REFIT same family launched during war country='),
                  '选择补造',count('SIHAI REFIT postwar replacement priority country='),
                  '选择升级',count('SIHAI REFIT postwar upgrade priority country='))
        samples=Counter(msg.split(' ',2)[2] for msg in segment if re.fullmatch(
            r'SIHAI137 REFIT (build|upgrade) (food|alloys) (eligible|signal_closed|budget_closed)',msg))
        if samples:
            print('生物舰补造使用基础食物预算的候选', count('SIHAI139 FOOD basic'))
            for action,label in (('build','补造'),('upgrade','升级')):
                for resource,material in (('alloys','合金'),('food','食物')):
                    key=action+' '+resource+' '
                    if any(s.startswith(key) for s in samples):
                        print('战后选择',label,material,'四海条件未满足',samples[key+'signal_closed'],
                              '原预算未开放',samples[key+'budget_closed'],'两项均满足',samples[key+'eligible'])
            print('仅记录作出选择时的条件。实际预算重算、下单、扣费和交付另计。')
        still=count('SIHAI REFIT current launch still in service country=')
        missing=count('SIHAI REFIT no current launch in service country=')
        late=count('SIHAI FRONT late launch cleared warning ')
        if still or missing or late:
            print('同类新舰复查仍在役',still,'未找到合格新舰',missing,'新舰完工清除全国缺舰警告',late)
    print('参战回调按参与国记录，国名可能重名或改变。战损仅覆盖满足观察条件的舰船，有冷却和难度限制。不能换算成战争数、沉船总量或损失比例。')


def report_intents(records, last):
    # Engine flags are authoritative. Pair names and timing only show leads.
    def day(d):
        return d[0]*360+(d[1]-1)*30+d[2]-1
    bids=[]
    anonymous=0
    active=None
    kind=None
    for stamp,msg in records:
        if msg.startswith('SIHAI117 BID '):
            mode,_,pair=msg[len('SIHAI117 BID '):].partition(' ')
            active=dict(mode=mode, pair=pair, stamp=stamp, evidence=[], events=[])
            bids.append(active)
        elif msg.startswith('SIHAI117 BASIS ') and active and stamp==active['stamp']:
            active['evidence'].append(msg.split()[-1])
        elif msg.startswith('SIHAI85 COVERT candidate ') and active and stamp==active['stamp']:
            active['evidence'].append(msg.split()[-1])
        elif msg.startswith('SIHAI117 TYPE '):
            kind=(stamp,msg.split()[-1])
        elif msg.startswith(('SIHAI92 CREATE ','SIHAI117 REVIEW ','SIHAI117 RESULT ',
                             'SIHAI158 POST ', 'SIHAI158 POSTCHECK ', 'SIHAI158 NETWORK ',
                             'SIHAI101 VERIFY posted ','SIHAI101 VERIFY superseded ')):
            label=' '.join(msg.split()[1:3])
            pair=msg.split(' ',3)[-1]
            if label=='VERIFY posted':
                status,_,pair=pair.partition(' ')
                label+=' '+status
            if label.startswith('CREATE'):
                if kind and kind[0]==stamp:
                    label+=' '+kind[1]
                kind=None
            for b in reversed(bids):
                if pair!=b['pair'] or ' / ' not in pair or '[' in pair:
                    continue
                delta=day(stamp)-day(b['stamp'])
                window={'post':300,'operation':240,'hostile':120,'staffed':120}.get(b['mode'],120)
                if 0<=delta<=window+360:
                    after='（超过提名期限）' if b['mode']=='hostile' and delta>=window else ''
                    b['events'].append(f'+{delta}天 {label}'+after)
                break
        elif msg.startswith(('SIHAI79 PARTNER proposed','SIHAI79 PARTNER watched player proposed',
                             'SIHAI78 COVERT nominated')):
            anonymous+=1
    if anonymous!=len(bids):
        print('提名记录',anonymous,'带配对字段的记录',len(bids),'缺少配对信息时不推定对象。')
    if bids:
        scope='建网300天、行动240天、驻员120天'
        if any(b['mode']=='hostile' for b in bids):
            scope='建网300天、含调查240天、仅敌对与已有驻员120天'
        print('按国名列举最近提名及同名后续，检索范围按'+scope+'，另观察360天。这不延长旧局提名。'
              '同名、改名、提前撤回或后续提名都可能影响关联，只有游戏标记认定匹配，均不能证明因果。')
        for b in bids:
            print(date_text(b['stamp']),b['mode'],b['pair'],','.join(b['evidence']),
                  '；'.join(b['events']) or '未见同名后续',
                  '已观察天数',day(last)-day(b['stamp']))


def report_views123(records):
    """Pair both directions on the same day. Missing reverse records are not missing intel."""
    rows, matched, singles = {}, Counter(), Counter()
    invalid = 0
    for stamp,msg in records:
        if not msg.startswith(('SIHAI123 EDGE ', 'SIHAI123 relative_fleet ', 'SIHAI123 diplomatic_pacts ')):
            continue
        bits=msg.split(' ',3)
        if len(bits)!=4 or bits[3].count(' / ')!=1 or '[' in bits[3]:
            invalid+=1
            continue
        a,b=bits[3].split(' / ')
        if not a or not b or a==b:
            invalid+=1
            continue
        row=rows.setdefault((stamp,a,b),{})
        row[bits[1]]=bits[2] if bits[1] not in row else None
    for (stamp,a,b),row in rows.items():
        reverse=rows.get((stamp,b,a),{})
        edge=row.get('EDGE')
        for axis in ('relative_fleet','diplomatic_pacts'):
            val,other=row.get(axis),reverse.get(axis)
            if not edge or not val:
                invalid+=1
            elif not other or reverse.get('EDGE')!=edge:
                singles[axis,edge,val]+=1
            elif a<b:
                n=int(val=='fresh')+int(other=='fresh')
                matched[axis,edge,('双方均缺新情报','单方有新情报','双方有新情报')[n]]+=1
    if rows or invalid:
        print('同日双向关系快照',dict(matched),'单向未配对',dict(singles),'无效或重名',invalid)


def report_links128(records):
    counts=Counter()
    contexts=Counter()
    recent={}
    builds=Counter()
    for stamp,msg in records:
        day=stamp[0]*360+stamp[1]*30+stamp[2]
        if msg.startswith(('SIHAI128 ', 'SIHAI129 ', 'SIHAI124 CONTEXT ', 'SIHAI123 CALL ')):
            counts[' '.join(msg.split()[:3])]+=1
        if not msg.startswith('SIHAI123 NAVY '):
            continue
        fields=msg.split(' ',3)
        if len(fields)!=4 or '[' in msg or ']' in msg:
            contexts['invalid_name']+=1
            continue
        tag,name=fields[2:]
        if tag=='built':
            prev=recent.get(name.split(' / ')[0])
            builds[prev[1] if prev and 0<=day-prev[0]<=30 else 'unpaired']+=1
        else:
            contexts[tag]+=1
            recent[name]=(day,tag)
    if counts:
        print('联动检查与储备（按日志次数）',dict(counts))
    if contexts or builds:
        print('月度战备条件',dict(contexts),'30天内同名国家完工记录',dict(builds),
              '仅为时间相邻，既有订单也可能完工。')


def report_windows122(records):
    """Use actual dated records only. No inferred decision when an outcome is missing."""
    accounts, delays, pressure = {}, Counter(), Counter()
    views, flips = {}, Counter()
    for (y,m,d),msg in records:
        day = y*360 + m*30 + d
        if msg.startswith('SIHAI ACCOUNT '):
            parts = msg.split(' ',4)
            if len(parts)!=5 or '[' in parts[4]:
                continue
            key = tuple(parts[3:])
            if parts[2]=='observe':
                accounts[key] = day if key not in accounts else None
            elif parts[2]=='compare':
                start = accounts.pop(key,None)
                delays[day-start if start is not None else 'unmatched'] += 1
        elif msg.startswith('SIHAI CONTAINMENT '):
            tag=msg.removeprefix('SIHAI CONTAINMENT ')
            if tag in ('pressure alert only','declined','pressure deferred without roll'):
                pressure[tag]+=1
        elif msg.startswith('SIHAI122 VIEW '):
            match=re.fullmatch(r'SIHAI122 VIEW (created|finished|cancelled)_(relative_fleet|diplomatic_pacts)_(fresh|unknown) (.+ / .+)',msg)
            if not match or '[' in msg:
                continue
            phase,axis,state,pair=match.groups()
            key=(pair,axis)
            if phase=='created':
                views[key]=state if key not in views else None
            else:
                before=views.pop(key,None)
                flips[axis,phase,before or 'ambiguous',state]+=1
    print('同名同资源观察至复核天数',dict(delays),'遏制抽选与延后',dict(pressure))
    print('同向双方情报变化（不归因于行动）',dict(flips))


def report_lots195(records):
    if __package__:
        from .evidence_coverage import reserve_lots
    else:
        from evidence_coverage import reserve_lots
    for line in reserve_lots(records):
        print(line)


def report_probes122(records):
    # The operation flag in the game binds creation to the terminal callback.
    # Names alone cannot resolve concurrent runs or countries with identical names.
    if __package__:
        from .evidence_inquiry import probe_followups
    else:
        from evidence_inquiry import probe_followups
    phases, results = Counter(), Counter()
    bids = set()
    starts, finishes, examples = {}, {}, []
    def day(t):
        return t[0]*360 + (t[1]-1)*30 + t[2]-1
    followups = probe_followups([(day(stamp),msg) for stamp,msg in records])
    for i,(stamp,msg) in enumerate(records):
        if msg.startswith('SIHAI166 BID '):
            match = re.fullmatch(r'SIHAI166 BID (security|inquiry) country=([^=]+) target=([^=]+)', msg)
            if match and match[2] != match[3] and all(
                    name.strip() == name and name not in ('不明帝国','Unknown Empire','<gone>')
                    and not re.search(r'[\[\]\x00-\x1f]', name) for name in match.groups()[1:]):
                bids.add((stamp, *match.groups()))
            continue
        if msg.startswith('SIHAI122 OP '):
            phases[msg.split(' ',3)[2]]+=1
        if not msg.startswith('SIHAI120 PROBE '):
            continue
        phase,_,pair = msg[len('SIHAI120 PROBE '):].partition(' ')
        if pair.count(' / ') != 1 or '[' in pair:
            results['invalid_name']+=1
            continue
        if phase=='opened':
            starts[pair]=None if pair in starts else (stamp,i)
        elif phase in ('finished','cancelled'):
            begin=starts.pop(pair,None)
            if not begin:
                results['unpaired_or_ambiguous']+=1
            elif phase=='finished':
                key=(pair,day(stamp)+2)
                finishes[key]=None if key in finishes else (begin,stamp)
            else:
                results['cancelled']+=1
        else:
            earlier=finishes.pop((pair,day(stamp)),None)
            if not earlier:
                results['unpaired_review']+=1
                continue
            results[phase]+=1
            (begin,index),end=earlier
            examples.append((date_text(begin),date_text(end),date_text(stamp),pair,phase+followups.get(index,'')))
    if bids:
        by_branch = Counter(key for _,key,_,_ in bids)
        print('关注对象的搜集情报权重读取，安全分支 %d，调查分支 %d。按同日、同一方向双方及分支去重，不代表已发起行动。'
              % (by_branch['security'], by_branch['inquiry']))
    if phases or starts or finishes or results:
        print('行动阶段',dict(phases),'缺军情调查复核',dict(results),
              '缺结案记录的双方',len(starts),'未见两日复查',len(finishes))
        print('调查起止、复查、双方及结果',examples[:4],
              '仅同名同日关联。复查时的军情可能来自其他渠道，预算决定也不能证明已下单。')


def coverage118(records):
    """Single campaign. Count events; never promote matching names to causal proof."""
    samples = Counter()
    previous = {}
    short = Counter()
    transitions = Counter()
    pairs = {}
    broken = 0
    for stamp,msg in records:
        day = stamp[0]*360 + stamp[1]*30 + stamp[2]
        if MASTER.match(msg):
            _,_,mode,name = msg.split(' ',3)
            prior = previous.get(name)
            if prior and prior[0] != mode:
                transitions[prior[0],mode] += 1
                if prior[0]=='recover' and mode=='emergency' and day-prior[1]<=90:
                    short[name] += 1
            previous[name] = mode,day
        if not msg.startswith(('SIHAI117 ','SIHAI118 ','SIHAI119 ','SIHAI120 ','SIHAI121 ','SIHAI122 ')):
            continue
        bits = msg.split(' ',3)
        if len(bits)<3:
            continue
        _,topic,tag = bits[:3]
        samples[topic,tag] += 1
        if topic in ('GATE','WEIGHT','RESULT','BLOCK','BID','VER','DPE','FSM'):
            if len(bits)<4 or '[' in bits[3] or ']' in bits[3]:
                broken += 1
                continue
            if topic in ('GATE','WEIGHT','RESULT','BLOCK') and ' / ' in bits[3]:
                key = (stamp,bits[3])
                pairs.setdefault(key,[]).append((topic,tag))
    print('同名连续休整转应急',transitions['recover','emergency'],
          '其中90天内',sum(short.values()),'集中度',short.most_common(3),
          '按日志日期计算，重名或改名会影响计数。')
    if not samples:
        print('本段没有新版观测记录，不可补判历史行为。')
        return
    for topic in ('FSM','GATE','WEIGHT','RESULT','BLOCK','DPE','VER','POST','REVIEW',
                  'BID','TYPE','CREATE','GEO','FOG','WAIT','FRONTIER','PROBE','NAVY','SUBJECT','RESERVE','REVEAL','OPEN','OATH','PATH','COUNCIL'):
        print(topic,dict(sorted((k,n) for (t,k),n in samples.items() if t==topic)) or '未观察到')
    print('格式异常或缺少主体的诊断记录',broken)
    for dimension in ('persona','memory'):
        for channel in ('GATE','WEIGHT'):
            examples = [(date_text(stamp),name,items) for (stamp,name),items in pairs.items()
                        if any(t==channel and dimension in tag.split('_') for t,tag in items)]
            print(dimension,channel,'不同日期与双方组合',len(examples),'首例',examples[:1])
    print('GATE 记录选项资格或程序。WEIGHT 记录加权条件。RESULT 有选择和执行两类，'
          '同日同名仅供定位，不能推断特定权重改变了随机结果。')


EVIDENCE_PREFIXES=('SIHAI WAR ', 'SIHAI CAMPAIGN ', 'SIHAI PORT ', 'SIHAI ARSENAL ',
                   'SIHAI PASS ', 'SIHAI ACCORD ', 'SIHAI RECIPROCITY ', 'SIHAI131 ',
                   'SIHAI130 WAR ', 'SIHAI132 ', 'SIHAI133 MARKET ', 'SIHAI MEMORY ',
                   'SIHAI134 MINE ', 'SIHAI134 WAR subject ', 'SIHAI JOURNAL field ',
                   'SIHAI140 TIGHT ', 'SIHAI130 FOLLOW public_only ')


def report_execution(records):
    """Count observations, not inferred causation or completed fleet orders."""
    observations=Counter()
    snapshots=Counter()
    for _,msg in records:
        if not msg.startswith(EVIDENCE_PREFIXES):
            continue
        if msg.startswith('SIHAI134 WAR subject '):
            result=re.match(r'SIHAI134 WAR subject (bound|won|lost)(?: |$)', msg)
            if result:
                observations['subject '+result[1]]+=1
            continue
        if msg.startswith('SIHAI140 TIGHT '):
            result=re.match(r'SIHAI140 TIGHT (market|wait|ineligible|consumed)(?: |$)', msg)
            if result:
                observations['tight '+result[1]]+=1
            continue
        if msg.startswith('SIHAI130 FOLLOW public_only '):
            observations['public_only']+=1
            continue
        if msg.startswith('SIHAI131 '):
            sample=re.fullmatch(r'SIHAI131 (PROBE d(?:30|120|225)|REFIT) ([a-z_]+) country=.*',msg)
            if sample:
                snapshots[sample[1],sample[2]]+=1
            continue
        # Some script parameters in old logs are joined to the preceding
        # fixed label. Only match the known policy suffix or a separate word.
        if re.fullmatch(r'SIHAI ACCORD stance immediate\s*diplo_stance_\w+\$?',msg):
            observations['stance']+=1
        if re.match(r'SIHAI ARSENAL policy \w+ locked(?: |$)',msg):
            observations['refit']+=1
        if re.match(r'SIHAI ARSENAL \w+ recognized component(?: |$)',msg):
            observations['component']+=1
        observations[msg.split(' country=',1)[0]]+=1
    def n(label):
        return observations['SIHAI '+label]
    def prefix(label):
        return sum(v for k,v in observations.items() if k.startswith('SIHAI '+label+' '))
    print('战局重算请求，参战',prefix('WAR strategic review requested'),
          '局部变化',prefix('WAR local change reviewed'),'已绑定进攻对象',prefix('WAR planned offensive bound'))
    print('防御平台加强回读',n('PORT reinforced'),'战后配装复查排期',n('ARSENAL evidence review queued'),
          '复查未通过',n('ARSENAL decision lapsed'),'偏好与冷却回读',observations['refit'],
          '识别到相应部件',observations['component'])
    print('外交姿态即时回读',observations['stance'],'复查仍相同',n('ACCORD same stance at review'),
          '开境后确认',n('ACCORD own border open')+n('PASS opened'),
          '此前已开境',n('ACCORD already open, no new grant'),'撤回后确认',n('RECIPROCITY ended own grant'))
    print('重算请求不证明舰队调动，配装偏好不证明下单。原已开放与复查不计作新开境。')
    if any(k.startswith('subject ') for k in observations):
        print('附庸主攻绑定',observations['subject bound'],'胜',observations['subject won'],
              '负',observations['subject lost'],'胜负已计入计划进攻，绑定不代表战果。')
    for label, heading, keys in (
        ('SIHAI134 MINE ', '本国矿业复查',
         ('capital','colony','no_sample','missing','invalid','no_hire','local_flat',
          'national_flat','no_shortage','improved','waited','external')),
        ('SIHAI JOURNAL field ', '玩家科研船考察',
         ('selected','arrival','continuity lost','interrupted at half year',
          'completed','no arrival','interrupted at year end'))):
        counts={k:observations[label+k] for k in keys if observations[label+k]}
        if counts:
            print(heading,counts)
    if observations['public_only']:
        print('同一邻国仅复查可见军情，未取得新判断',observations['public_only'])
    if any(k.startswith('tight ') or k.startswith('SIHAI133 MARKET tight ') for k in observations):
        print('矿物答复后，申请提序、等待、条件不足、已复核',
              *(observations['tight '+key] for key in ('market','wait','ineligible','consumed')))
        print('答复引起提序后，隔离观察贸易减少且矿物增加、未证实、读取不全',
              *(observations['SIHAI133 MARKET '+key+' minerals'] for key in ('exchanged','unproven','unreadable')))
    if observations['SIHAI133 MARKET ticket']:
        print('月度采购看到提议', observations['SIHAI133 MARKET ticket'],
              '本国状态允许', observations['SIHAI133 MARKET permitted'],
              '允许后沿用原顺序', observations['SIHAI133 MARKET original'])
    for good in ('consumer_goods', 'energy', 'minerals'):
        signal, quote, urgent, tight, marked, unconfirmed = (
            observations['SIHAI133 MARKET '+kind+' '+good]
            for kind in ('signal', 'quote', 'urgent', 'tight', 'marked', 'unconfirmed'))
        if signal+quote+urgent+tight+marked+unconfirmed:
            print('采购提前',good,'伙伴消息',signal,'本地报价',quote,'矿物告急',urgent,'供应紧张答复',tight,
                  '读到购买标志',marked,'未确认',unconfirmed,
                  '提序数减回读数',signal+quote+urgent+tight-marked-unconfirmed)
    if any(k.startswith(('SIHAI130 WAR ', 'SIHAI132 ')) for k in observations):
        def cases(prefix, values):
            return [observations[prefix+key] for key in values.split()]
        print('胜败回执按防守方、进攻方、身份不明、战争对象失效统计',
              cases('SIHAI130 WAR ', 'defender attacker unresolved no_war'))
        print('战后评价回读，依次为戒备、抵抗、多次遇袭、进攻受挫',
              cases('SIHAI132 OP applied ', 'wary resolve again pride'),
              '沿用原版、保留原反应、缓和、未确认写入、未确认撤销',
              cases('SIHAI132 OP ', 'stock retained reconciled missing clear_failed'))
        print('盟友预警采纳、未过条件、已有战备、单独触发、结果矛盾',
              cases('SIHAI132 DISPATCH ', 'granted gated overlap additional inconsistent'),
              '首次交舰在决定前、授权期间',
              cases('SIHAI132 DISPATCH ', 'first_before first_during'))
        print('战后评价包括议和，不能用胜败回执作分母。预警采纳之后的预算和交舰拆分只在隔离观察版记录，'
              '交舰仅检查准将及以上，可能来自旧订单。')
    if snapshots:
        for group in ('PROBE d30','PROBE d120','PROBE d225','REFIT'):
            print(group,{reason:v for (stage,reason),v in sorted(snapshots.items()) if stage==group})
        print('复核只列当日首项。closed 表示跟踪结束，eligible 只确认提名有效。native、supplement、dual 分别表示通过原版、常规补充和双问题预算条件，均不能证明已经拨款或启动。')


def report_outcomes130(records, last):
    """Aggregate one timeline. Never expose names or treat a same-pair sighting as a match."""
    def day(stamp):
        y,m,d=stamp
        return y*360+(m-1)*30+d-1

    def valid_pair(pair):
        names=pair.split(' / ')
        return (len(names)==2 and names[0]!=names[1] and not re.search(r'[\[\]\x00-\x1f]',pair)
                and all(n.strip()==n and n not in ('','不明帝国','Unknown Empire','<gone>') for n in names))

    totals=Counter()
    bids=Counter()
    pending={}
    ambiguity=0
    expired=0
    confirmed=0
    carry=0
    wait=0
    for stamp,msg in records:
        if msg.startswith('SIHAI130 RETRY'):
            # Older builds printed the question before any readback and
            # sometimes joined it to RETRY. Never group by a raw name.
            receipt=re.fullmatch(r'SIHAI130 RETRY (fleet|treaties) confirmed (.+)',msg)
            missing=re.fullmatch(r'SIHAI130 RETRY_MISSING (fleet|treaties) (.+)',msg)
            cancelled=re.fullmatch(r'SIHAI130 RETRY (cancelled_fleet|cancelled_treaties) (.+)',msg)
            if receipt and valid_pair(receipt[2]):
                label=receipt[1]
            elif missing and valid_pair(missing[2]):
                label='missing_'+missing[1]
            elif cancelled and valid_pair(cancelled[2]):
                label=cancelled[1]
            else:
                label='legacy_or_invalid'
            totals['SIHAI130 RETRY '+label]+=1
            continue
        parts=msg.split()
        if len(parts)<3:
            continue
        depth=4 if msg.startswith(('SIHAI130 MUSTER blocked ', 'SIHAI BORDER130 ', 'SIHAI FRONT entered ')) else 3
        totals[' '.join(parts[:depth])]+=1
        if not msg.startswith(('SIHAI117 BID operation ', 'SIHAI117 BID hostile ', 'SIHAI92 CREATE nominated ')):
            continue
        pair=msg.split(' ',3)[3]
        if not valid_pair(pair):
            ambiguity+=1
            continue
        today=day(stamp)
        if parts[1]=='BID':
            bids[pair]+=1
            pending.setdefault(pair,[]).append((today,120 if parts[2]=='hostile' else 240))
        else:
            # The CREATE stamp already carries a game-verified match. Only
            # attribute it to a specific dated BID if the window is unique.
            dates=pending.pop(pair,[])
            relevant=[t for t,window in dates if 0<=today-t<window]
            expired+=len(dates)-len(relevant)
            if len(relevant)==1:
                confirmed+=1
            elif relevant:
                ambiguity+=len(relevant)
            else:
                carry+=1
    for dates in pending.values():
        for t,window in dates:
            if day(last)-t>=window:
                expired+=1
            else:
                wait+=1

    def groups(prefix):
        return {k[len(prefix):]:v for k,v in sorted(totals.items()) if k.startswith(prefix)}
    hostile=totals['SIHAI117 BID hostile']
    if hostile:
        print('仅敌对行动提名',hostile,'次，按120天查找。含调查的提名仍按240天查找。')
    print('普通行动提名', totals['SIHAI117 BID operation']+hostile, '不同有向国名组合', len(bids),
          '单组最多', max(bids.values(),default=0), '窗口内唯一同名匹配', confirmed,
          '到期未见匹配' if hostile else '查满240天未见匹配', expired,
          '未到期' if hostile else '观察不足240天',wait,'名称或配对歧义',ambiguity,'未见同期提名的匹配',carry)
    print('行动创建时的游戏标记',groups('SIHAI92 CREATE '),'创建时提名状态',groups('SIHAI118 CREATE '),
          '匹配行动回执（含伙伴）',groups('SIHAI117 RESULT '))
    print('提名时缺项',groups('SIHAI129 NEED '),'缺少军情的独立调查',groups('SIHAI120 PROBE '))
    if groups('SIHAI144 BID ') or groups('SIHAI144 START '):
        print('普通调查提名时的预算条件', groups('SIHAI144 BID '),
              '同网同题创建时回读提名标记', groups('SIHAI144 START '),
              '仅资格，不能确认拨款。跨读档可能含上段提名。')
    print('动员初筛',totals['SIHAI89 MUSTER eligible'],'选定',totals['SIHAI MUSTER objective'],
          '延后',totals['SIHAI98 MUSTER deferred'],'放弃',totals['SIHAI MUSTER declined'])
    passed='SIHAI89 MUSTER eligible '
    names=Counter(msg[len(passed):].strip() for _,msg in records
                  if msg.startswith(passed) and msg[len(passed):].strip() and '[' not in msg)
    if names:
        print('初筛通过的不同显示名',len(names),'单一显示名最多通过',max(names.values()))
    if groups('SIHAI145 HEARING '):
        print('年度动员初筛未通过的首个原因',groups('SIHAI145 HEARING '))
    if groups('SIHAI290 LOCAL '):
        print('仅近境舰队足以解释的警报，按触发入口统计',groups('SIHAI290 LOCAL '))
    if groups('SIHAI290 DEFER '):
        print('暂缓军情追加采购提议，未据此推算节省金额',groups('SIHAI290 DEFER '))
    if groups('SIHAI289 READ '):
        print('远处交战使军力劣势附加权重失效，按预算读取次数统计',groups('SIHAI289 READ '))
    if groups('SIHAI285 CHECK '):
        print('确定年度方向后，尚未宣称且近期未受宣称的邻国逐对复查',groups('SIHAI285 CHECK '))
    if groups('SIHAI285 CLAIM '):
        print('舰力领先一档且未见防务支援的首次宣称，方案阶段',groups('SIHAI285 CLAIM '))
    if groups('SIHAI129 POOL '):
        print('通过后按相邻国家逐对检查',groups('SIHAI129 POOL '))
    if groups('SIHAI145 MUSTER ') or groups('SIHAI145 ARM '):
        print('动员时近期宣称及战略重算',groups('SIHAI145 MUSTER '),
              '新和约重启复核',totals['SIHAI145 ARM new'])
    if any(k.startswith('SIHAI146 ') for k in totals):
        print('已有线人派遣检查',groups('SIHAI146 ASSET '),'实际派遣来源',groups('SIHAI146 ROUTE '))
        print('派遣请求',groups('SIHAI146 TRY '),'同一行动回读类型与数量',groups('SIHAI146 VERIFIED '))
        print('空缺登记与窗口内招募行动',groups('SIHAI146 HIRE '),'未证明招募成功或由四海促成。')
        print('结案或取消',groups('SIHAI146 END '),'结束时是否仍有线人',groups('SIHAI146 SLOT '),
              '行动结束时的报告标记',groups('SIHAI146 REPORT '))
        print('独立派遣后复查',groups('SIHAI146 REVIEW '),'按事件计。创建后未回调、跨读档和线人损失均可能造成缺项。报告标记不能证明情报已更新。')
    print('优先方向',groups('SIHAI PRIORITY '),'参战回调',groups('SIHAI FRONT entered '))
    print('玩家互动入口记录', {k:n for k,n in totals.items() if k in
          ('SIHAI ROUTE human','SIHAI MINERALS human','SIHAI SUPPLY human','SIHAI APPEAL explanation',
           'SIHAI DISPATCH player','SIHAI AID player')})
    if any(k.startswith(('SIHAI130 ','SIHAI BORDER130 ')) for k in totals):
        for namespace in ('WINDOW','RETRY','TERMS','MUSTER blocked','PREP','FOLLOW','EDGE','CLAIM'):
            print(namespace,groups('SIHAI130 '+namespace+' '))
        if groups('SIHAI130 RETRY '):
            print('RETRY 仅 fleet 和 treaties 表示在原目标上回读到对应暂停标记。'
                  'missing 为回读未确认，cancelled 为取消记录，legacy_or_invalid 为旧格式或无法核对的记录。')
        print('玩家边境来函',groups('SIHAI BORDER130 '))
    print('按日志条数统计。国名可重复或变更，未满期单列。行动匹配不能证明由四海促成。动员障碍按邻国记录，参战回调不等于战争数。')
    report_execution(records)


def review_log(path):
    """An explicit game.log is enough for investigation, never for release acceptance."""
    if path.name!='game.log' or path.is_symlink() or not path.is_file():
        raise ValueError('请指定本轮普通文件 game.log')
    segment=[]
    marker=''
    with path.open(encoding='utf-8-sig', errors='replace') as source:
        for line in source:
            m=EFFECT.search(line)
            if not m:
                continue
            date=tuple(map(int,m.groups()[:3]))
            if m[4].startswith(('SIHAI START ','SIHAI NATIVE RESUME ')):
                segment=[]
                marker=m[4]
            if marker:
                segment.append((date,m[4].strip()))
    if not segment or not re.fullmatch(r'SIHAI (START [0-9.]+ single player|NATIVE RESUME [0-9.]+)',marker):
        raise ValueError('无有效启动或读档标记')
    if any(a[0]>b[0] for a,b in zip(segment,segment[1:])):
        raise ValueError('同一段内日期倒退，停止配对')
    print('仅分析最近一段四海事件，不验收安装或退出。',marker,
          date_text(segment[0][0]),'至',date_text(segment[-1][0]))
    editions=[msg.removeprefix('SIHAI COLLECTION ') for _,msg in segment if msg.startswith('SIHAI COLLECTION ')]
    print('合集标识',editions[0] if len(editions)==1 else '未记录或不唯一，无法确认候选编号')
    report_war_windows(segment,segment[0][0],segment[-1][0])
    report_lots195(segment)
    report_outcomes130(segment,segment[-1][0])
    report_probes122(segment)


def last_campaign(game, version, edition=None):
    # The game process may host several campaigns. A reload, even into
    # the same date, discards all earlier evidence for this assessment.
    start = last = first_master = last_master = None
    marker = ''
    segments = 0
    counts = Counter()
    intent_records = []
    war_records = []
    probe_records = []
    reversal = False
    for line in game.splitlines():
        match = EFFECT.search(line)
        if not match:
            continue
        date = tuple(map(int, match.groups()[:3]))
        message = match[4].strip()
        if message.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')):
            segments += 1
            marker, start = message, date
            last = first_master = last_master = None
            counts.clear()
            intent_records.clear()
            war_records.clear()
            probe_records.clear()
            reversal = False
            continue
        if not start:
            continue
        if date < (last or start):
            reversal = True
        last = date
        if MASTER.match(message):
            first_master = first_master or date
            last_master = date
        # Preserve breaks between callback lines. The intent filter drops
        # intervening messages, which could falsely join separate decisions.
        if message.startswith(('SIHAI120 PROBE ', 'SIHAI122 OP ', 'SIHAI166 ', 'SIHAI169 ', 'SIHAI170 ', 'SIHAI NATIVE ',
                               'SIHAI142 NAVY ', 'SIHAI147 OBS ready', 'SIHAI195 LOT ', 'SIHAI195 HOLD ', 'SIHAI197 ',
                               'SIHAI204 ', 'SIHAI205 ', 'SIHAI START ')):
            probe_records.append((date,message))
        elif probe_records and probe_records[-1][1]:
            probe_records.append((date,''))
        if message.startswith(('SIHAI156 JOIN ', 'SIHAI156 REFIT ', 'SIHAI FRONT entered ', 'SIHAI FRONT national hull lost ', 'SIHAI142 NAVY ', 'SIHAI293 HOLD ', 'SIHAI143 NAVY ',
                               'SIHAI157 MUSTER ', 'SIHAI155 READ ', 'SIHAI199 EXEMPT ', 'SIHAI152 REFIT ', 'SIHAI153 ', 'SIHAI151 RELIEF ', 'SIHAI149 NAVY ', 'SIHAI149 PURCHASE ', 'SIHAI150 DELIVERY ', 'SIHAI150 PREFLIGHT ', 'SIHAI150 FRONTIER ', 'SIHAI ARM own launch during watch ', 'SIHAI MUSTER own launch observed ',
                               'SIHAI141 STATION ', 'SIHAI141 REFIT ', 'SIHAI139 FOOD ', 'SIHAI139 REFIT ', 'SIHAI137 REFIT ', 'SIHAI137 DEFER ', 'SIHAI REFIT ', 'SIHAI FRONT late launch cleared warning ',
                               'SIHAI85 PEACE ', 'SIHAI PEACE ', 'SIHAI WAR repeated home loss ')):
            war_records.append((date, message))
        if MASTER.match(message) or message.startswith(('SIHAI117 ', 'SIHAI118 ', 'SIHAI119 ','SIHAI120 ','SIHAI121 ','SIHAI122 ', 'SIHAI158 ', 'SIHAI85 COVERT candidate ', 'SIHAI92 CREATE ',
                               'SIHAI123 ', 'SIHAI124 ', 'SIHAI128 ', 'SIHAI129 ', 'SIHAI ACCOUNT ', 'SIHAI CONTAINMENT ', 'SIHAI101 VERIFY ', 'SIHAI79 PARTNER ', 'SIHAI78 COVERT nominated')):
            intent_records.append((date,message))
        elif message.startswith(EVIDENCE_PREFIXES+('SIHAI290 LOCAL ', 'SIHAI290 DEFER ', 'SIHAI289 READ ', 'SIHAI282 CHECK ', 'SIHAI282 OPEN ', 'SIHAI282 FUND ', 'SIHAI282 SWITCH ', 'SIHAI282 PROGRESS ', 'SIHAI282 REPORT ', 'SIHAI268 READ ', 'SIHAI257 OPEN ', 'SIHAI257 READ ', 'SIHAI146 ', 'SIHAI145 ', 'SIHAI144 ', 'SIHAI130 ', 'SIHAI BORDER130 ', 'SIHAI89 MUSTER ', 'SIHAI98 MUSTER ',
                                 'SIHAI MUSTER ', 'SIHAI PRIORITY ', 'SIHAI FRONT entered ', 'SIHAI ROUTE human ',
                                 'SIHAI MINERALS human ', 'SIHAI SUPPLY human ', 'SIHAI APPEAL explanation ',
                                 'SIHAI DISPATCH player ', 'SIHAI AID player ')):
            intent_records.append((date,message))
        counts[message] += 1

    aid=Counter()
    for msg,n in counts.items():
        if msg.startswith('SIHAI119 AID '):
            aid[msg.split(' ',3)[2]]+=n
    print('CCO 全体资助方，扣款指令、后勤回读及受援方有舰船的舰队分别计数',
          dict(aid) or '未观察到，需同时确认是否使用全体资助观测包')
    print('潜伏者专属援军观察', {msg:n for msg,n in counts.items() if msg.startswith('SIHAI109 AID ')} or '未观察到')
    print('扣款指令不证明净余额，后勤回读不证明持续时长或最终参战。')
    if segments > 1:
        print('同一进程出现多个战局起点。只描述最近一段，不作为独立新局验收。')
    fresh = marker == f'SIHAI START {version} single player'
    matched = fresh or marker == f'SIHAI NATIVE RESUME {version}'
    observed = {msg:n for msg,n in counts.items() if msg.startswith('SIHAI COLLECTION ')}
    if edition or observed:
        agrees = bool(edition and observed == {'SIHAI COLLECTION '+edition:1})
        print('脚本中的合集标识',edition,'最近一局',observed,'一致' if agrees else '未能确认')
        matched = matched and agrees
    print('最近一局', marker or '缺少带日期的开局或读档记录', date_text(start),
          '描述符版本', version, '匹配' if matched else '无法确认匹配')
    if not start:
        print('本局身份、抽签和 50 年主状态活动均无从核实。')
        return False

    def total(prefix):
        return sum(n for message,n in counts.items()
                   if message == prefix or message.startswith(prefix+' '))

    print('以下仅统计上述开局或读档后的记录，数量为日志条数。')
    print('首个 AI 注册', total(f'SIHAI REGISTER {version} first eligible AI'),
          '（可能先于开局记录，读档不重新注册）')
    draws = counts['SIHAI80 CAST new game draw completed']
    assigned = counts['SIHAI80 CAST assigned']
    print('秘密身份抽签完成', draws, '选中', assigned, '（读档不重抽）')
    draw_ok = True
    if fresh and version in CAST_VERSIONS:
        draw_ok = draws == 1 and (assigned == 1 if version in ('0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS) else assigned in (1, 2))
        if version in CURRENT_VERSIONS:
            route = [counts['SIHAI113 CAST '+key] for key in ('preferred','reserve','no eligible empire')]
            compatible = counts['SIHAI121 CAST compatible']
            draw_ok = draw_ok and sum(route[:2])+compatible == 1 and route[2] == 0 and counts['SIHAI86 CAST scheduled once'] == 1
            print('选角记录（优先、后备、无合格帝国、天灾兼容）', *route, compatible)
        if not draw_ok:
            print('缺少可验收的身份分配证据。抽签完成也可能没有合格候选。')
    print('Stellar 首次或中断后刷新', total('SIHAI79 STELLAR planning active'),
          '附庸条款签后 90 天复核通过', counts['SIHAI VASSALS80 verified clause for 180 days'])
    print('建网提名（AI / 玩家）', counts['SIHAI79 PARTNER proposed'],
          counts['SIHAI79 PARTNER watched player proposed'],
          '已有人员提名（AI / 玩家）', counts['SIHAI79 PARTNER proposed staffed'],
          counts['SIHAI79 PARTNER watched player proposed staffed'])
    for tag in ('SIHAI84 VER domestic priority considered','SIHAI84 DPE interspecies crisis observed','SIHAI78 COVERT nominated',
                'SIHAI78 COVERT observed finished','SIHAI78 COVERT observed cancelled',
                'SIHAI83 TRANSIT new pledge blocked','SIHAI VASSALS80 amendment reversed',
                'SIHAI79 ANCHOR verify','SIHAI79 ANCHOR unchanged','SIHAI79 PARTNER staffed at review',
                'SIHAI79 COUNCIL','SIHAI79 DPE domestic shock','SIHAI VASSALS79','SIHAI VASSALS80',
                'SIHAI MASK80','SIHAI80','SIHAI80 RATIFY democracy queued 75d',
                'SIHAI80 RATIFY democracy approved after review','SIHAI80 MASK preparation window opened',
                'SIHAI80 INTEL qualified network sampled','SIHAI MASK80 preparations exposed',
                'SIHAI79 PARTNER observed matching chapter','SIHAI79 PARTNER observed matching finished',
                'SIHAI79 PARTNER observed matching cancelled'):
        print(tag, total(tag))
    # Never infer an outcome from another stage or assign an observed
    # third-party operation to us without a matching acknowledgement.
    if version in ('0.80.6','0.80.7','0.80.8','0.80.9','0.80.10','0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
        stages = {
            '边疆': ('86 EDGE admitted','86 EDGE scored',' PRIORITY frontier'),
            '谍报': ('78 COVERT nominated','86 COVERT matched chapter','86 COVERT matched finished'),
            '潜伏': ('80 CAST assigned','80 MASK preparation window opened','99 MASK own launch observed',' MASK80 preparations exposed'),
            '潜伏意向与复查分支': ('88 MASK public pact intent','99 MASK interrupted','99 MASK partner lost',
                               '99 MASK preempted','99 MASK unready','99 MASK approved'),
            '外交情报核实': ('103 VERIFY terms','103 START terms','103 TERMS current','103 TERMS still_unknown','103 TERMS deferred'),
            '现役待命': ('99 MASK standby selected','99 MASK standby line observed','99 MASK standby line unavailable',
                         '99 MASK standby conditions changed','99 MASK standby interrupted'),
            '复议': ('80 RATIFY democracy queued 75d','80 RATIFY democracy approved after review'),
        }
        if version in ('0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            stages['调查受阻，可重叠'] = ('93 BLOCK state','105 BLOCK hold','105 BLOCK inputs','105 BLOCK deficit','105 BLOCK runway')
            stages['项目期间通过初筛、宿敌获核实提名'] = ('105 CHECK project','105 CHECK rival')
        print('阶段分别计数，缺记录不能判定执行失败，非同一对象的因果追踪。')
        if version in ('0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            stages['双向通行初见、商业复核、科研复核、中断、协议失效'] = tuple('106 ASSEMBLY '+x for x in ('mutual access observed','retained trade and access','retained research and access','interrupted','treaty lost'))
            stages['仅动用现役舰队'] = ('106 MASK existing fleet only',)
            stages['邻国首个限制或合格，按次统计'] = tuple('107 FRONTIER '+x for x in ('unclaimed','treaty','missing_intel','insufficient_power','motive_cost_or_law','eligible'))
        for label,tags in stages.items():
            values=[total('SIHAI'+tag) for tag in tags]
            absent=[tag.strip() for tag,n in zip(tags,values) if not n]
            print(label,values,'缺少记录',absent or '无')
        if version in ('0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            print('谍报定向复核、公开曝光、AI 收到警戒、玩家通知记录',
                  [total(k) for k in ('SIHAI81 MASK targeted review','SIHAI MASK80 preparations exposed',
                                     'SIHAI81 MASK caution received','SIHAI MASK80 player report')])
        if version in CURRENT_VERSIONS or total('SIHAI85 MASK stock') or total('SIHAI81 MASK'):
            if total('SIHAI115 PREP'):
                print('秘密备战首项不满足条件', {key:total('SIHAI115 PREP '+key) for key in
                      ('status','reserves','busy','commitment','direction','neighbour','economy','shipyard')})
            if total('SIHAI116 CAST path affinity'):
                print('潜伏者符合开局天灾倾向，实际选择另计')
            if total('SIHAI115 NEMESIS hidden selection'):
                print('未曝光时选中星海天罚，不能归因于加权',total('SIHAI115 NEMESIS hidden selection'))
            print('潜伏者建网补贴、援军付款后补贴',total('SIHAI112 NETWORK grant'),total('SIHAI112 AID reimbursement'))
            if total('SIHAI113 SLOT'):
                print('年度让位原因', {key:total('SIHAI113 SLOT '+key) for key in ('state','front','commitment or cooldown')})
            print('潜伏者年度让位、独占本轮议程',total('SIHAI81 MASK annual preempted'),total('SIHAI81 MASK annual exclusive'))
            if total('SIHAI85 MASK stock'):
                print('储备检查未满足项，可重叠', {k:total('SIHAI85 MASK stock '+k) for k in
                  ('danger','rebuild','stage','capacity','income','energy','consumption','other','hulls')})
        if total('SIHAI85 RATIFY'):
            print('民主制收到履约记录及通过资格检查',total('SIHAI85 RATIFY democratic recipient'),total('SIHAI85 RATIFY democratic eligible'))
        if total('SIHAI81 RATIFY'):
            print('民主复议受理、延期和未批准原因', {reason:total('SIHAI81 RATIFY '+reason)
                  for reason in ('regime changed', 'ineligible', 'evidence lost', 'uncorroborated', 'election deferred', 'election unresolved')})
        skips='budget subject busy war safety no_candidate cooldown dlc'.split()
        print('年度谍报未提名原因（日志条数，旧记录同日可能合并）',
              {key:total('SIHAI86 COVERT skipped '+key) for key in skips})
        if total('SIHAI87 POST') or total('SIHAI87 BUDGET') or total('SIHAI93'):
            print('建网受限（首个原因）', {k:total('SIHAI87 POST '+k) for k in
                  ('occupied','unavailable','reserve','no_matching_relation')})
            print('资源不足（可重叠）',{k:total('SIHAI87 BUDGET '+k) for k in ('influence','energy','income')})
        if total('SIHAI93'):
            for key,label in [('posting','申请派人'),('staffed','已有人员')]:
                print(label,'调查依据（边境或警戒、隐蔽计划、一般往来）',
                      [total('SIHAI93 INQUIRY '+key+' '+k) for k in ('security','cover','partner')])
            print('安全限制中的观察、召回、本体调查、主状态（可重叠）',
                  [total('SIHAI93 BLOCK '+k) for k in ('observing','recall','watch','state')])
        if total('SIHAI92 CREATE') or total('SIHAI92 LEGACY'):
            if total('SIHAI114 CONTEXT'):
                print('调查启动时的处境，不能证明评分生效',
                      {key:total('SIHAI114 CONTEXT '+key) for key in ('security','market','current','neutral','excluded')})
            if total('SIHAI116 GAP'):
                print('中性调查缺有效情报，可重叠', {k:total('SIHAI116 GAP '+k) for k in ('fleet','pacts')})
            print('行动创建时核对。提名相符、伙伴调查相符、仅对象相同、无对应提名、对象未确认',
                  [total('SIHAI92 CREATE '+key) for key in
                   ('nominated','partner','pair_only','outside','unresolved')])
            for tag,label in (('MATCH','创建时相符'),('UNKNOWN','创建时关系未确认'),
                              ('LEGACY','缺少创建标记，按旧逻辑观察')):
                print(label,'首个阶段、结案、取消（各自计数）',
                      [total('SIHAI92 '+tag+' '+phase) for phase in ('chapter','finished','cancelled')])
            print('军情缺口、安排复核、复核时有效、仍未知、新增暂缓',
                  [total('SIHAI92 GAP '+key) for key in ('recorded','scheduled','current','still_unknown','deferred')])
            print('相符只代表同一行动创建时符合提名。无法确认由哪个模组选中，结案也不保证取得情报。')
        elif version in ('0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            print('未见行动创建记录，不能确认创建时匹配或该补丁已加载。')
        if version in ('0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            print('候选邻国变化撤销附庸偏好',total('SIHAI81 SUBJECT peer interrupted'))
            print('谍报撤回、中断复查、撤回前匹配进行中行动',
                  [total('SIHAI81 COVERT '+key) for key in ('withdrawn','review interrupted','running match')])
            print('谍报年度复查，等待结案、收到结束通知、恢复、条件失效',
                  [total('SIHAI96 REVIEW '+key) for key in ('waiting','released','resumed','closed')])
            print('含己方边疆宣称的请求',total('SIHAI101 VERIFY frontier request'))
            print('所有待派驻请求复查，事由失效、已派驻达标、已派驻未达标、未见派驻暂缓',
                  [total('SIHAI101 VERIFY '+key) for key in ('superseded','posted ready','posted blocked')]
                  + [total('SIHAI79 PARTNER no posting observed deferred')])
            print('已派驻提名时符合调查条件，未核实引擎选择',total('SIHAI95 VERIFY ready'))
            if version in CURRENT_VERSIONS:
                print('要求臣服的接受与拒绝', [total('SIHAI91 SUBJECT demand '+k+' scopes') for k in ('accept','decline')])
                print('实际成立的附庸关系，含战争等其他成因',total('SIHAI91 SUBJECT established '))
            else:
                for name in ('commercial shortlist','patron shortlist','wartime withdrawal','demand accept scopes','demand decline scopes','same pair established'):
                    print('SIHAI91 SUBJECT '+name,total('SIHAI91 SUBJECT '+name))
                print('提议国失去独立、期后已有关系、仍符合条件未成约、无法继续评估',
                      [total('SIHAI100 SUBJECT '+key) for key in ('independence lost','relation at review','still eligible','unavailable')])
                print('附庸意向、原版应答与同一对成立分别计数。未接受可能是超时，成立也可能来自战争。')
        if version in ('0.80.10','0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            print('年度经济管理范围，按次统计', {k:total('SIHAI90 OWNER '+k) for k in ('stellar','local')})
            reasons='alarm defence forecast busy restricted mandate readiness diplomacy task yard cooldown search'.split()
            print('年度备战首个阻断原因，search 表示进入目标筛选', {k:total('SIHAI90 CHECK '+k) for k in reasons})
            print('提名时符合调查补充预算条件，未核实拨款',total('SIHAI90 INQUIRY eligible at nomination'))
            print('年度仅动员',total('SIHAI90 MUSTER annual exclusive'))
        if version in ('0.80.9','0.80.10','0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            for name in ('98 MUSTER deferred','98 MUSTER interrupted','98 MUSTER preempted','98 MUSTER target invalid','98 MUSTER unready','98 MUSTER resumed','89 SUBJECT established','89 MUSTER eligible','89 MUSTER independent',' MUSTER objective',' MUSTER declined',' MUSTER pause','81 MUSTER paused launch','81 MUSTER resumed','81 MUSTER interrupted','81 MUSTER expired',' MUSTER eligibility lost',' MUSTER own launch observed',' WAR planned offensive bound',' WAR planned offensive won',' WAR planned offensive lost'):
                print('SIHAI'+name,total('SIHAI'+name))
        if version in ('0.80.8','0.80.9','0.80.10','0.80.11','0.80.12','0.80.13','0.80.14','0.80.15','0.80.16','0.80.17',*CURRENT_VERSIONS):
            for name in ('MASK public pact intent','MASK deferred domestic approved','COVERT inquiry budget only',
                         'RATIFY reciprocal passage submitted','RATIFY outbound use unconfirmed'):
                print(name, total('SIHAI88 '+name))
        print('无匹配的谍报结案单列',total('SIHAI86 COVERT unmatched finished'))
    if fresh and not reversal:
        report_war_windows(war_records, start, last)
        report_intents(intent_records, last)
    if not reversal:
        report_outcomes130(intent_records,last)
        coverage118(intent_records)
        report_lots195(probe_records)
        report_probes122(probe_records)
        report_windows122(intent_records)
        report_views123(intent_records)
        report_links128(intent_records)
        if any(k.startswith('SIHAI117 MASK ') for k in counts):
            print('备战方向未通过时的伴随条件，可重叠',
                  {key:counts['SIHAI117 MASK '+key] for key in ('below85','at85','home','lab','intent','bound')})
    deadline = (start[0]+50, *start[1:])
    span = bool(fresh and not reversal and last_master and last_master >= deadline)
    print('最后四海记录', date_text(last), 'MASTER 首末状态记录',
          date_text(first_master), date_text(last_master))
    if not fresh:
        print('读档或版本不符，不能验收新局 50 年。')
    elif reversal:
        print('本局日期发生倒退，不能验收新局 50 年。')
    else:
        print('开局满 50 年后仍有 MASTER 记录', '是' if span else '未证实',
              '（所需日期至少为 '+date_text(deadline)+'）')
    print('MASTER 只记录状态切换，不能证明持续观察或连续运行。提名和备战也不证明行动完成。')
    return segments == 1 and matched and span and draw_ok


def report(user):
    mt_ok=True
    if (user.parent/'requested-mt.txt').exists():
        for filename,expected in [('loaded-mt.txt','distance-only threads=6'),('verified-mt.txt','distance-only clean')]:
            item=user.parent/filename
            if item.is_symlink() or not item.is_file() or item.read_text().strip()!=expected:
                print('多线程证据缺少或不符', filename)
                mt_ok=False
    exit_path = user.parent/'exit.txt'
    if exit_path.is_file() and not exit_path.is_symlink():
        with exit_path.open(encoding='utf-8-sig') as f:
            code = f.readline().strip()
    else:
        code = ''
    if code != '0':
        print('未通过。游戏退出码', code if re.fullmatch(r'-?\d+', code) else '尚未记录或无效')
    else:
        print('游戏退出码 0，仍需核对日志。')
    text={}
    absent=[]
    for name in ('setup','error','game'):
        p=user/'logs'/(name+'.log')
        if p.is_symlink() or not p.resolve().is_relative_to(user) or not p.is_file():
            absent.append(p.name)
            continue
        text[name]=p.read_text(encoding='utf-8-sig',errors='replace')
    if absent:
        print('未通过。缺少或无法安全读取隔离日志', '、'.join(absent))
        print('无法确认合集加载、本局身份或 50 年主状态活动。')
        return 1
    markers=('sihai45_online','stellarai_diplomatic_capacity','cco_support_logistics_low')
    missing=[]
    for tag in markers:
        seen=bool(re.search(r'\btag = '+tag+r'\b',text['setup']))
        print('Registered static modifier',tag,seen)
        if not seen:
            missing.append(tag)
    errors=text['error']
    workshop = sum(bool(WORKSHOP.search(line)) for line in errors.splitlines())
    issues=Counter({
        'Workshop path not found':workshop,
        'Other mod path not found':errors.count('Could not find files for mod:')-workshop,
        'unavailable building in zone':errors.count('section contains unknown building type key'),
        'unavailable holding':errors.count('has_holding trigger uses inexistent holding'),
        'empty conditional':errors.count('Empty if/else_if'),
        'unused economic table':errors.count('is never used from script.'),
        'missing inline':errors.count('Unknown inline_script'),
        'unknown trigger':errors.count('Error in scripted trigger, cannot find:'),
        'duplicate event':errors.count('an event with id ['),
        'invalid effect':errors.count('Invalid scripted effect:'),
        'missing on-action event':errors.count('is referencing an invalid event:'),
        'invalid policy':errors.count('Invalid policy ['),
        'missing policy flag':errors.count('referencing an inexistent policy flag'),
        'missing trait':errors.count('cannot find trait with key:'),
        'unavailable government':errors.count('is referencing invalid government '),
        'invalid modifier':errors.count('Invalid modifier '),
        'script error':errors.count('Script Error:'),
        'no country for living standard':sum(
            'Failed to find country for current scope (pop_group ' in line and 'in has_living_standard trigger' in line
            for line in errors.splitlines()),
        'unresolved text scope':errors.count('Unknown promotion '),
        'invalid migration pop':errors.count("habitability trigger: 'event_target:greater_than_ourselves_target_pop' is invalid"),
        'invalid colony age':errors.count('No valid colonization date for colony_age trigger'),
        'missing capital zone':errors.count('Failed to find a government zone for capital building'),
        'first contact coordinate failure':sum('could not get a coordinate from scope' in line and
            'events/diplo_first_contact_events.txt' in line for line in errors.splitlines()),
        'rejected technology':errors.count('give_technology: Attempting to give invalid technology'),
        'rejected scripted building':errors.count('add_building: cannot add building'),
        'building placement failed':errors.count('Failed to add building '),
        'zero population transfer':errors.count('transfer_pop_amount: the amount of pops to transfer should be more than 0 (got 0)'),
        'all diagnostic headers excluding Workshop hints':sum(
            bool(re.match(r'^\[\d\d:\d\d:\d\d\]\[',line)) and not WORKSHOP.search(line)
            for line in errors.splitlines()),
        'missing direct reference':errors.count('Failed to read key reference'),
        'unknown event':errors.count('could not find event:'),
        'unexpected token':errors.count('Unexpected token:'),
        'including BOM at token start':errors.count('Unexpected token: \ufeff'),
        'unresolved key':errors.count('Failed to deferred read key reference'),
        'invalid zone':errors.count('num_zones trigger uses inexistent zone:'),
        'scripted NOT collision':errors.count('scripted trigger NOT is overwriting'),
    })
    print('Log lines',len(errors.splitlines()),'counts may overlap',dict(issues))
    # The player kit loads one flattened descriptor. The development
    # profile loads core + adapters. Never infer the active layout from
    # a descriptor that merely happens to be present on disk.
    profile = user/'dlc_load.json'
    if profile.is_symlink() or not profile.is_file() or not profile.resolve().is_relative_to(user):
        raise ValueError('无法验证隔离播放集')
    config=json.loads(profile.read_text(encoding='utf-8-sig'))
    active=config.get('enabled_mods') if isinstance(config,dict) else None
    flat='mod/sihai_collection_462.mod'
    core='mod/sihai.mod'
    if active == [flat]:
        path=user/flat
        inner=path.with_suffix('')/'descriptor.mod'
        if inner.is_symlink() or not inner.is_file() or not inner.resolve().is_relative_to(user):
            raise ValueError('合集内层描述文件缺失或路径不安全')
        print('独立本地合集')
    elif isinstance(active,list) and active.count(core)==1 and flat not in active:
        path=user/core
        print('多模组测试目录')
    else:
        raise ValueError('无法确定唯一的四海加载入口')
    if path.is_symlink() or not path.resolve().is_relative_to(user) or not path.is_file():
        raise ValueError('四海版本描述文件缺失或路径不安全')
    descriptor=path.read_text(encoding='utf-8-sig')
    if path == user/flat and descriptor != inner.read_text(encoding='utf-8-sig')+'path="mod/sihai_collection_462"\n':
        raise ValueError('合集内外描述文件不一致')
    version=re.findall(r'(?m)^version="([^"]+)"',descriptor)
    if len(version)!=1 or version[0] not in VERSIONS:
        raise ValueError('Unknown test version')
    edition = None
    if path == user/flat and version[0]=='1.1.0':
        entry = inner.parent/'events/sihai_start.txt'
        if entry.is_symlink() or not entry.is_file() or not entry.resolve().is_relative_to(inner.parent.resolve()):
            raise ValueError('无法核对合集开局和读档入口')
        ids = re.findall(r'(?m)^\s*log\s*=\s*"SIHAI COLLECTION ([^"]+)"',entry.read_text(encoding='utf-8-sig'))
        if ids:
            if len(ids)!=2 or ids[0]!=ids[1] or not ids[0].startswith(version[0]+' '):
                raise ValueError('开局、读档与描述符中的合集编号不一致')
            edition = ids[0]
        else:
            print('此版没有候选编号，不可用作带编号版本的验收。')
    verified = last_campaign(text['game'],version[0],edition)
    if path == user/flat and version[0]=='1.1.0' and not edition:
        verified = False
    if errors.strip():
        print('未通过。错误日志非空，工坊路径提示也计入。')
    if missing:
        print('未通过。缺少注册记录', '、'.join(missing))
    return int(bool(not mt_ok or code != '0' or missing or not verified or errors.strip()))


if __name__=='__main__':
    # Isolated Python omits this directory, including the sibling evidence modules.
    import sys
    if sys.flags.isolated:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    ap=ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('isolated_user',type=Path,nargs='?')
    mode.add_argument('--game-log',type=Path,help='只读最近一段四海记录，汇总不含国名，不作实机验收')
    try:
        opt=ap.parse_args()
        if opt.game_log:
            review_log(opt.game_log)
        else:
            raise SystemExit(report(opt.isolated_user.resolve(strict=True)))
    except (ValueError,OSError,RuntimeError) as exc:
        print('未通过。无法核实本轮隔离记录。',exc)
        raise SystemExit(1)
