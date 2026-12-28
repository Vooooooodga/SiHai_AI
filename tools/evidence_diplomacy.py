"""Pair named diplomatic records within one supplied Stellaris timeline."""

from collections import Counter, defaultdict
from pathlib import Path
import re


_RECORD = re.compile(r'SIHAI118 (GATE|WEIGHT|BLOCK|RESULT) (\w+) (.+)')
_PACT_READ = re.compile(r'SIHAI97 READ (trade|research) (.+)')
_FOLLOW = re.compile(
    r'SIHAI (?:ARM (earlier pressure|earlier contact|no early signal|review|reciprocal access)'
    r'|BOND (observation opened)) (.+)')
_SUBMIT = {'memory_trade_submit': '贸易', 'memory_research_submit': '科研'}
_HEARING = {
    'hearing_democracy_approved_after_review': '内部批准',
    'hearing_regime_changed': '政体已变',
    'hearing_ineligible': '条件失效',
    'hearing_evidence_lost': '证据失效',
    'hearing_uncorroborated': '缺少佐证',
    'hearing_election_unresolved': '选举仍未结束',
}
_DEFER = 'hearing_election_deferred'
_EARLY = {'earlier pressure': '感到压力', 'earlier contact': '已接触', 'no early signal': '未见早期信号'}
_BLOCK = {'prepare_state': '国家状态', 'prepare_danger': '威胁判断',
          'prepare_funds': '储备', 'prepare_yard': '船坞'}
_TRACE = re.compile(r'SIHAI147 CIVIL (\w+) (.+)')
# Only .498's existing failed check. The caller has already ruled out
# war, nomads and countries without sh_campaign_028. Log the first match.
_CIVIL = {
    'hold': ('sh_d35_hold = yes', '上次纠偏的资源仍短缺'),
    'breach': ('has_country_flag = sh_home_breached', '本土遇袭警报'),
    'ground': ('has_country_flag = sh_ground_alert', '地面战警报'),
    'crisis': ('has_country_flag = sh_hit_crisis', '危机警报'),
    'rebuild': ('has_country_flag = sh_mode30_rebuild', '重建尚未结束'),
    'risk': ('sh_risk46 = { MONTHS = 2 }', '两个月内有资源耗尽风险'),
    'missing': ('NOT = { has_country_flag = sh_mode30_valid }', '尚无有效主状态'),
    'recover': ('check_variable = { which = sh_mode30 value = 3 }', '仍在休整'),
    'mobilize': ('check_variable = { which = sh_mode30 value = 4 }', '仍在动员'),
    'war': ('check_variable = { which = sh_mode30 value = 5 }', '仍保留战争状态'),
    'emergency': ('check_variable = { which = sh_mode30 value = 6 }', '仍在应急'),
    'other': ('NOT = { check_variable = { which = sh_mode30 value = 0 } }', '其他非发展状态'),
    'task': ('sh_task290_live = yes', '已有计划在执行'),
    'inputs': ('has_country_flag = sh_stage48_prepare sh_course48_short = yes', '筹备中的物资不足'),
    'unknown': ('', '未能细分'),
}


def _with_trace(text, plan):
    from prepare_dpe46 import block, compact, need

    # The indented country_event inside .497 schedules .498 and is not its definition.
    event = block(text, r'^country_event(?=\s*=\s*\{\s*id\s*=\s*sihaiwater\.498\b)')
    need(compact(block(event, 'trigger')) == compact(
        'trigger = { has_global_flag = sh_runtime40_ready sh_arm43_pair = yes }')
        and 'is_at_war = no' in event, '战后复核入口已变更')
    need(compact(block(plan, 'sh_mode30_civil')) == compact("""
        sh_mode30_civil = {
            sh_d35_hold = no sh_peace39_clear = yes
            OR = {
                AND = { sh_unmanaged36 = yes NOT = { has_country_flag = sh_mode30_valid } }
                AND = {
                    has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 0 }
                    sh_task290_live = no NOT = { AND = { has_country_flag = sh_stage48_prepare sh_course48_short = yes } }
                }
            }
        }""") and compact(block(plan, 'sh_peace39_clear')) == compact("""
        sh_peace39_clear = {
            is_at_war = no
            NOR = { has_country_flag = sh_home_breached has_country_flag = sh_ground_alert has_country_flag = sh_hit_crisis }
            OR = { sh_unmanaged36 = yes AND = { NOT = { has_country_flag = sh_mode30_rebuild }
                NOT = { sh_risk46 = { MONTHS = 2 } } } }
        }"""), '战后状态限制已变更，请复核观察条件')
    anchor = 'if = { limit = { sh_mode30_civil = no } log = "SIHAI118 BLOCK prepare_state [Root.GetName] / [From.GetName]"'
    lines = []
    for key, (condition, _) in _CIVIL.items():
        control = 'if' if not lines else 'else_if' if condition else 'else'
        limit = 'limit = { '+condition+' } ' if condition else ''
        lines.append('                    '+control+' = { '+limit+
                     'log = "SIHAI147 CIVIL '+key+' [Root.GetName] / [From.GetName]" }')
    traced = anchor+'\n'+'\n'.join(lines)+'\n                }'
    if 'SIHAI147 CIVIL ' in text:
        need(event.count(traced) == 1 and text.count('SIHAI147 CIVIL ') == len(lines),
             '战后状态观察不完整或重复')
        return text
    need(event.count(anchor+' }') == 1 and text.count(anchor) == 1, '未找到唯一的战后复核失败记录')
    return text.replace(anchor+' }', traced, 1)


def _treaty_reads(mod):
    """Witness only the new operand of the two constructive treaty scores."""
    from prepare_dpe46 import block, compact, need, read
    from prepare_treaties97 import FILE, GATES
    text = read(mod, FILE)
    if 'sh97_ratified' not in text:
        return  # Older collection, no complementary preference.
    need(compact(text) == compact(GATES) and 'SIHAI97 READ' not in text,
         '请复核贸易与科研的评分入口')
    updated = text
    for kind, label in (('commercial_pact', 'trade'), ('research_agreement', 'research')):
        rule = block(text, 'sh97_'+kind)
        # Place the diagnostic *after* all conditions in the last AND.
        # Repeat the earlier alternatives as a short circuit, so an
        # ordinary positive disposition does not produce a read receipt.
        _, sep, reasons = rule.partition('    OR = {')
        first, split, last = reasons.partition('        AND = {\n            has_country_flag = sh_ratify89_')
        marker = 'sh97_ratified = yes'
        need(sep and split and first.strip() and last.count(marker) == rule.count(marker) == 1
             and compact(last).endswith('sh97_ratified=yes}}}'), '复核协定偏好 '+kind)
        witness = (' OR = { '+' '.join(first.split())+' log = "SIHAI97 READ '+label
                   +r' \\[This.GetName] / \\[From.GetName]" always = yes }')
        updated = updated.replace(rule, rule.replace(marker, marker+witness), 1)
    need(updated.count('SIHAI97 READ ') == 2, '协定评分记录不完整')
    (mod/FILE).write_text(updated, encoding='utf-8')


def instrument(mod: Path):
    """Add diagnostics only to the isolated observer after trace_conquest."""
    from prepare_dpe46 import need, read

    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and 'SIHAI129 POOL eligible ' in read(mod, 'common/scripted_effects/sihai_plan.txt'),
         '需要已启用阵容和征服观察的隔离副本')
    name = 'events/sihai_peace.txt'
    text = read(mod, name)
    updated = _with_trace(text, read(mod, 'common/scripted_triggers/sihai_plan.txt'))
    if updated != text:
        (mod/name).write_text(updated, encoding='utf-8')
    _treaty_reads(mod)


_GATES = {
    'persona_security_veto_sincere': ('access', '安全偏好排除真诚承诺'),
    'memory_veto_sincere': ('access', '过往记录排除真诚承诺'),
    'persona_xenophile_border': ('border', '亲外倾向允许无条约接触'),
    'memory_rival_prepare': ('prepare', '宿敌与过往警告或积怨允许备战评估'),
    'memory_claim_prepare': ('prepare', '重复宣称允许备战评估'),
}
# These are vetoes of one option in a draw. They never imply that the
# recipient rejected all access or that both borders are closed.
_VETOES = {
    'access_transit': ('access', '通行限制排除真诚承诺'),
    'access_renew': ('access', '未满足续约条件，排除真诚承诺'),
    'border_transit': ('border', '通行限制排除主动开境'),
}
_RESULT = {
    'access_sincere': '选择真诚承诺', 'access_private': '答应通行但打算保留拒绝权',
    'access_decline': '拒绝请求', 'access_silent': '保持沉默',
    'border_open': '实际开放本方边境', 'border_unconfirmed': '尝试开放但未确认',
    'border_unchanged': '维持原边境状态', 'prepare_priority': '给出补舰优先',
    'prepare_conserve': '保留储备',
}
_ACTIONS = {'access': '真诚承诺', 'border': '开放边境', 'prepare': '备战'}
_FACTORS = {
    'persona_xenophile': '亲外', 'persona_xenophobe': '排外', 'persona_democracy': '民主制',
    'persona_empire': '帝制', 'persona_corp': '企业制', 'persona_military': '军国',
    'persona_service': '公民兵役', 'persona_peace': '和平',
    'memory_uncertain': '通行记录存疑', 'memory_late': '反复迟复', 'memory_unresolved': '积怨未解',
    'memory_wary': '条约戒心', 'memory_lost': '战败', 'memory_hardline': '强硬积怨',
    'memory_repeat': '重复施压', 'memory_won': '曾获胜', 'memory_costly': '战争代价',
}


def _date(day):
    year, offset = divmod(day, 360)
    month, date = divmod(offset, 30)
    return f'{year}.{month + 1:02}.{date + 1:02}'


def _names(pair):
    return '对'.join(pair).translate(str.maketrans(':;：；', '，，，，'))


def _hearings(events, last):
    # .428 replaces the previous observation. .430 uses a 180-day wait
    # and a 600-day lifetime. .7901 permits one election deferral.
    observed, due = {}, defaultdict(list)
    stats, reasons = Counter(), Counter()
    examples = {}
    other = {(day, pair[::-1]) for day, pair, kind, key in events
             if kind == 'BLOCK' and key == 'review_other_authority'}
    contrast = ''
    for day, pair, kind, key in events:
        if key == 'observation opened' or (kind == 'BLOCK' and key.startswith('review_')):
            if pair in observed and day - observed.pop(pair) < 600:
                stats['renewed'] += 1
        elif kind == 'GATE' and key == 'persona_democracy_review':
            if pair in observed and day - observed[pair] < 600:
                stats['renewed'] += 1
            observed[pair] = day
            stats['observed'] += 1
            if not contrast and (day, pair) in other:
                contrast = (f'{_date(day)} {_names(pair)}启动民主制观察。同日反向记录显示，'
                            '对方因政体不同未走这项程序，不能据此判为拒绝。')
        elif kind == 'RESULT' and key == 'review_interrupted':
            observed.pop(pair, None)
            stats['interrupted'] += 1
        elif kind == 'GATE' and key in _SUBMIT:
            start = observed.pop(pair, None)
            if start is None or not 180 <= day - start < 600:
                start = None
                stats['no_start'] += 1
            due[day + 75, pair].append((start, day, key))
            stats[key] += 1
    results = defaultdict(list)
    for day, pair, kind, key in events:
        if kind == 'RESULT' and (key in _HEARING or key == _DEFER):
            results[day, pair].append(key)
    for (day, pair), outcomes in results.items():
        pending = due.pop((day, pair), [])
        if len(pending) != 1 or len(outcomes) != 1:
            stats['unmatched'] += len(outcomes)
            stats['missing'] += len(pending)
            continue
        start, submitted, source = pending[0]
        outcome = outcomes[0]
        if outcome == _DEFER:
            if day == submitted + 75:
                due[day + 75, pair].extend(pending)
                stats['deferred'] += 1
            else:
                stats['unmatched'] += 1
            continue
        label = _HEARING[outcome]
        reasons[label] += 1
        if start is None:
            continue
        stats['linked'] += 1
        prefix = '选举延期后' if day == submitted + 150 else ''
        examples.setdefault((source, label),
            f'{_names(pair)}，{_date(start)} 观察到双方通行，{_date(submitted)} 凭仍有效的'
            f'{_SUBMIT[source]}协定送审，{_date(day)} {prefix}{label}。')
    for (day, _), pending in due.items():
        stats['pending' if day > last else 'missing'] += len(pending)
    if not stats and not reasons:
        return []
    summary = '、'.join(f'{k} {n} 次' for k, n in reasons.items()) or '未配到最终结果'
    lines = [
        f"民主制复议有 {stats['observed']} 次通行观察，贸易送审 {stats['memory_trade_submit']} 次，"
        f"科研送审 {stats['memory_research_submit']} 次。按同一方向和 75 天期限配对，{summary}，"
        f"其中可追到最初观察的有 {stats['linked']} 次。内部批准不等于签约。"
    ]
    stats['early'] = sum(last - start < 180 for start in observed.values())
    stats['unresolved'] = len(observed) - stats['early']
    incomplete = [('renewed','旧观察被后续记录替换'), ('early','未满 180 天观察期'),
                  ('unresolved','观察后未见送审或中断'), ('interrupted','复核中断'),
                  ('no_start','送审缺对应观察'), ('deferred','选举延期'),
                  ('pending','未到复议日'), ('missing','到期缺唯一答复'), ('unmatched','答复无法归属')]
    detail = '、'.join(f'{label} {stats[k]} 次' for k, label in incomplete if stats[k])
    if detail:
        lines.append(detail+'。')
    return lines + ([contrast] if contrast else []) + list(examples.values())[:2]


def _draws(events):
    # These factors and their draw are synchronous. The first label in
    # sincere_* denotes the weighted option, not the eventual response.
    choices, reciprocal = defaultdict(list), Counter()
    stats, examples = Counter(), {}
    for day, pair, kind, key in events:
        if kind == 'WEIGHT':
            match = re.fullmatch(r'(sincere|border|prepare)_(\w+)_(\d{3})', key)
            if match and match[2] in _FACTORS:
                action = 'access' if match[1] == 'sincere' else match[1]
                choices[day, pair, action].append((kind, key, _FACTORS[match[2]]+' × '+f'{int(match[3])/100:g}'))
        elif kind == 'GATE' and key in _GATES:
            action, reason = _GATES[key]
            choices[day, pair, action].append((kind, key, reason))
        elif kind == 'BLOCK' and key in _VETOES:
            action, reason = _VETOES[key]
            choices[day, pair, action].append((kind, key, reason))
        elif kind == 'GATE' and key == 'memory_veto_access_draw':
            stats['veto'] += 1
            examples.setdefault('veto', f'{_date(day)} {_names(pair)}，积怨直接阻止了通行承诺的选择。')
        elif kind == 'RESULT' and key in _RESULT:
            choices[day, pair, key.split('_')[0]].append((kind, key, _RESULT[key]))
        elif key == 'reciprocal access':
            reciprocal[day - 120, pair] += 1
    for (day, pair, action), items in choices.items():
        keys = [item[1] for item in items]
        if (items[-1][0] != 'RESULT' or sum(k == 'RESULT' for k, _, _ in items) != 1
                or ('access_sincere' in keys and any(k in ('GATE','BLOCK') for k, _, _ in items))
                or ('border_transit' in keys and 'border_unchanged' not in keys)
                or (any(k == 'BLOCK' for k, _, _ in items) and any(k == 'WEIGHT' for k, _, _ in items))
                or len(keys) != len(set(keys))):
            stats['ambiguous'] += 1
            continue
        _, result, label = items[-1]
        stats[result] += 1
        matched = len(items) > 1
        stats['matched' if matched else 'no_context'] += 1
        weighted = any(k == 'WEIGHT' for k, _, _ in items)
        stats['weighted'] += weighted
        stats['gated'] += any(k in ('GATE','BLOCK') for k, _, _ in items)
        stats['persona'] += any('persona' in key for key in keys)
        stats['memory'] += any('memory' in key for key in keys)
        if result == 'border_open' and reciprocal[day, pair] == 1:
            label += f'，{_date(day+120)} 复查时双方均已开放'
        if matched or result == 'border_open':
            detail = [text for k, _, text in items[:-1] if k in ('GATE','BLOCK')]
            if weighted:
                factors = '、'.join(text for k, _, text in items[:-1] if k == 'WEIGHT')
                detail.append(_ACTIONS[action]+'的已记录乘数有'+factors)
            examples.setdefault(action, f'{_date(day)} {_names(pair)}，'+'，'.join([*detail,label])+'。')
    if not stats:
        return ['未见可配对的通行或战后选择记录，无法判断性格和记忆对这些选择的影响。']
    lines = [
        f"通行与战后选择中，{stats['matched']} 次配到同日条件或权重，涉及性格 {stats['persona']} 次、"
        f"记忆 {stats['memory']} 次，两项可重叠。积怨直接阻止选择 {stats['veto']} 次，"
        f"缺条件记录的结果 {stats['no_context']} 次，缺结果或配对不唯一 {stats['ambiguous']} 组。",
        f"实际确认开放本方边境 {stats['border_open']} 次。通行承诺不代表已开放，"
        f"补舰优先 {stats['prepare_priority']} 次也不能据此认定舰船已下单。"
    ]
    if stats['weighted'] or stats['gated']:
        lines.append(f"其中 {stats['gated']} 次记录了选项资格，{stats['weighted']} 次记录了权重乘数，"
                     "同一选择可同时有两类记录。资格决定能否选择，乘数不能直接换算成选择概率。")
    return lines + list(examples.values())[:4]


def _complementary(events):
    """Pair the specific follow-up, never a generic vote or anonymous signature."""
    approved = 'hearing_democracy_approved_after_review'
    terms = {'trade':'商约', 'research':'科研协定'}
    gates = Counter((d,p) for d,p,k,v in events if k == 'GATE' and v in ('eligible_trade','eligible_research'))
    votes = Counter((d,p) for d,p,k,v in events if k == 'RESULT' and v == approved)
    pending, live, samples = {}, {}, {}
    stats = Counter()
    first_read, reads = {}, set()
    for day, pair, kind, key in events:
        if kind == 'GATE' and key in ('eligible_trade','eligible_research'):
            pending.pop(pair,None)
            live.pop(pair,None)
            if gates[day,pair] == votes[day,pair] == 1:
                pending[pair] = day, key[9:]
            else:
                stats['uncertain'] += 1
        elif kind == 'RESULT' and key == approved:
            grant = pending.pop(pair,None)
            if grant and grant[0] == day:
                live[pair] = grant
                stats['granted'] += 1
        elif kind == 'READ' or (kind == 'RESULT' and key in ('signed_trade','signed_research')):
            term = key if kind == 'READ' else key[7:]
            grant = live.get(pair)
            if not grant or grant[1] != term or not 0 <= day-grant[0] < 285:
                stats['uncertain'] += 1
                continue
            token = pair,grant
            if kind == 'READ':
                reads.add((token,day))
                first_read.setdefault(token,day)
                continue
            del live[pair]
            stats['signed'] += 1
            earlier = first_read.get(token)
            if earlier is not None:
                stats['both'] += 1
            step = f'，{_date(earlier)} 读到偏好' if earlier is not None else '，未见此前评分记录'
            samples.setdefault(term, f'{_names(pair)}，{_date(grant[0])} 通过后可考虑{terms[term]}'
                                +step+f'，{_date(day)} 收到签约回调。')
    if not stats and not pending:
        return []
    lines = [f"同一伙伴的后续协议　获准考虑 {stats['granted']} 次，读到新增偏好 {len(reads)} 次（同向同日去重），"
             f"有效期内签约 {stats['signed']} 对次，其中此前也读到偏好 {stats['both']} 对次。"
             "评分可能来自预览。双方各有批准时可各计一次，不能据此确定谁提议或是哪一项促成。"]
    if stats['uncertain'] or pending:
        lines.append(f"另有 {stats['uncertain']+len(pending)} 条缺少唯一同向批准记录，未归属。")
    return lines + list(samples.values())


def _reviews(events):
    first, reviews, blocked = defaultdict(list), Counter(), defaultdict(list)
    detail = defaultdict(list)
    for day, pair, kind, key in events:
        if key in _EARLY:
            first[day + 810, pair].append(key)
        elif key == 'review':
            reviews[day, pair] += 1
        elif kind == 'BLOCK' and key in _BLOCK:
            blocked[day, pair].append(key)
        elif kind == 'CIVIL':
            detail[day, pair].append(key)
    linked, reasons, sample = 0, Counter(), ''
    specifics, civil = Counter(), ''
    for (day, pair), count in reviews.items():
        if count != 1:
            continue
        if blocked[day, pair] == ['prepare_state'] and len(detail[day, pair]) == 1:
            code = detail[day, pair][0]
            if code in _CIVIL:
                label = _CIVIL[code][1]
                specifics[label] += 1
                if not civil:
                    civil = f'{_date(day)} {_names(pair)}，{label}。'
        if len(first[day, pair]) != 1:
            continue
        linked += 1
        if len(blocked[day, pair]) == 1:
            reason = _BLOCK[blocked[day, pair][0]]
            reasons[reason] += 1
            if not sample:
                sample = (f'{_names(pair)}，{_date(day-810)} {_EARLY[first[day, pair][0]]}，'
                          f'{_date(day)} 首项未过的备战条件是{reason}。')
    if not first and not reviews and not detail:
        return []
    summary = f'战后复核 {sum(reviews.values())} 次，其中 {linked} 次可追到同一对手 810 天前的观察。'
    if reasons:
        summary += '最先未过的备战条件中，'+'、'.join(f'{k} {n} 次' for k,n in reasons.items())+'。'
    lines = [summary]
    if specifics:
        lines.append('国家状态按首个命中条件细分，'+'、'.join(f'{k} {n} 次' for k,n in specifics.items())+'。')
    unmatched = sum(map(len, detail.values())) - sum(specifics.values())
    if unmatched:
        lines.append(f'另有 {unmatched} 条状态细节无法与同日同方向的唯一复核和受阻记录配对。')
    if civil or sample:
        lines.append(civil or sample)
    return lines


def report(rows: list[tuple[int, str]]) -> list[str]:
    """Read only named records. The caller supplies the most recent session."""
    if any(rows[i-1][0] > rows[i][0] for i in range(1, len(rows))):
        return ['游戏日期发生倒退，已停止配对外交记录，避免混入其他时间线。']
    events, invalid = [], 0
    for day, msg in rows:
        entry = _RECORD.fullmatch(msg)
        if entry:
            kind, key, names = entry.groups()
        elif (entry := _PACT_READ.fullmatch(msg)):
            kind, key, names = 'READ', entry[1], entry[2]
        elif (entry := _TRACE.fullmatch(msg)):
            kind, key, names = 'CIVIL', entry[1], entry[2]
        else:
            entry = _FOLLOW.fullmatch(msg)
            if not entry:
                continue
            kind, key, names = 'FOLLOW', entry[1] or entry[2], entry[3]
        pair = tuple(x.strip() for x in names.split(' / '))
        if (len(pair) != 2 or not all(pair) or pair[0] == pair[1] or
                any(s in ('不明帝国','Unknown Empire','<gone>') or re.search(r'[\[\]\x00-\x1f]', s)
                    for s in pair)):
            invalid += 1
            continue
        events.append((day, pair, kind, key))
    if not events:
        return ['没有可辨认双方的外交事件，无法核对性格与记忆对行动的影响。']
    lines = _hearings(events, rows[-1][0]) + _complementary(events) + _reviews(events) + _draws(events)
    if invalid:
        lines.append(f'另有 {invalid} 条记录缺少可区分的双方，未参与配对。')
    lines.append('仅按国名、方向、事项和游戏日期配对。无法识别同名或改名，匿名记录不归给具体国家。')
    return lines
