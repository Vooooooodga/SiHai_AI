"""Inventory vanilla Stellaris 4.6.2 difficulty rules and literal one-hop references."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from check_difficulty import MOD, VALUE, blocks, code as script_code, files

# Review labels for this version, not inferred semantics or instructions to patch files.
BY_NAME = {
    'ideological_strength_difficulty_bonus': '玩家补助 / 意识形态',
    'ai_habitat_cap': 'AI 行为 / 栖居站上限',
    'buildings_difficulty': 'AI 行为 / 建筑条件',
    'blocks_disruptive_gameplay': '内容限制 / 最低难度保护',
    'gh_crisis_difficulty_value': '危机 / 地狱危机数值',
    'systems_available_for_sabotage': '剧情 / 破坏目标数',
    'aborted_contract_penalty': '玩法数值 / 中止合同惩罚',
    'heirs_difficulty_modifier': '剧情 / 猎手舰队规模',
    'situation_passenger_satisfaction': '玩法数值 / 乘客满意度进度',
    'situation_machine_uprising': '玩家缓冲 / 机械起义进度',
    'situations/revolt_monthly_progress': '玩家缓冲 / 叛乱进度',
    'synth_queen_debuff': '危机 / 合成女王护甲与船体削弱',
    'create_voidworms_country': '特殊势力 / 虚空虫修正选择',
    'unplugged_origin_spawn_machine_fleet_effect': '剧情 / 起源机械舰队',
}
BY_FILE = {
    '02_deficit_situations': '玩家缓冲 / 赤字进度',
    '04_projects_machine_age': 'AI 行为 / 女王调查等待时间',
    '08_script_values_fallen_empires': '特殊势力 / 堕落帝国开局与觉醒',
    'gray_goo_effects': '特殊势力 / 灰蛊舰队',
    'ancient_relics_arcsite_events_2': '内容限制 / 天选者生成',
    'infernals_crisis_events': '危机 / 堕落帝国参战',
    'machine_age_events_2': '玩法数值 / 回形针配额',
    'marauder_events': '特殊势力 / 掠夺者舰力阈值',
    'origin_events_grand_archive': '剧情 / 破坏目标选择',
    **{f'crisis_events_{i}': '危机 / 舰队生成与增援' for i in range(1, 4)},
}
TOKEN = re.compile(r'\bis_difficulty\b', re.I)
HEADER = re.compile(r'^(\w+)\s*=\s*\{')
LEX = re.compile(r'"(?:[^"\\\n]|\\.)*"|#[^\n]*')
INLINE = re.compile(r'\b(?:inline_script|script)\s*=\s*"?([\w/.-]+)"?', re.I)

# Separate these from is_difficulty reads. Encryption affects spy operations.
DEFINES = {
    'NAI.VOIDWORMS_MAXIMUM_POPS_TO_KILL': ('300', '虚空虫单次攻击人口损失上限'),
    'NAI.VOIDWORMS_MAXIMUM_POPS_TO_KILL_CIVILIAN': ('100', '平民档单次攻击人口损失上限'),
    'NGameplay.TECH_COST_DIFFICULTY_SCALE_MULT': ('0.025', '科技成本缩放'),
    'NGameplay.SCALED_DIFFICULTY_MAX_GALAXY_SIZE': ('1000', '星系规模缩放上限'),
    'NGameplay.SCALED_DIFFICULTY_GALAXY_SIZE_MULT': ('0.75', '星系规模缩放系数'),
    'NGameplay.SCALED_DIFFICULTY_HABITABLE_PLANETS_MULT': ('0.5', '宜居星球缩放系数'),
    'NGameplay.SPY_NETWORK_RELATIVE_ENCRYPTION_DIFFICULTY_MULT': ('1', '间谍行动难度系数'),
    'NGameplay.SPY_NETWORK_RELATIVE_ENCRYPTION_DIFFICULTY_MIN': ('-4', '间谍行动难度下限'),
    'NGameplay.SPY_NETWORK_RELATIVE_ENCRYPTION_DIFFICULTY_MAX': ('4', '间谍行动难度上限'),
}
LOCAL_RULES = {
    'script_values/09_script_values_forceofwill.txt': (2, '意识形态玩家补助 +0.5、+0.25 归零'),
    'situations/02_deficit_situations.txt': (16, '撤去八种赤字的两档进度折扣'),
    'situations/02_strategic_situations.txt': (2, '撤去机械起义的两档进度折扣'),
    'inline_scripts/situations/revolt_monthly_progress.txt': (2, '撤去叛乱的两档进度折扣'),
}


def selected_defines(common):
    found = {}
    for path in files(common / 'defines'):
        section = ''
        for number, line in enumerate(script_code(path).splitlines(), 1):
            header = HEADER.match(line.lstrip())
            if header and header[1].startswith('N'):
                section = header[1]
            field = re.match(r'\s*(\w+)\s*=\s*(\S+)', line)
            if field and (key := section + '.' + field[1]) in DEFINES:
                where = f'{path.relative_to(common.parent)}:{number}'
                if key in found:
                    raise ValueError(f'重复难度常量 {key} {where}')
                found[key] = field[2], where
    return found


def inspect_numeric_rules(common, details):
    vanilla = selected_defines(common)
    mod = selected_defines(MOD)
    print('原版常量单列，不计入 is_difficulty 次数。虚空虫人口上限与舰队战斗修正分列。')
    for key, (expected, label) in DEFINES.items():
        value, where = vanilla.get(key, (None, '未找到'))
        if value != expected:
            raise ValueError(f'须复查 {key} 期望 {expected}，读取 {value} {where}')
        print(f'  {label} {value}  {key}', where if details else '')
        if key in mod:
            print('    四海源码同名常量', *mod[key])
    cap = 'NAI.VOIDWORMS_MAXIMUM_POPS_TO_KILL'
    if mod.get(cap + '_CIVILIAN', (None,))[0] != vanilla[cap][0]:
        raise ValueError('须复查四海虚空虫平民档人口损失上限')
    print('四海源码中上述同名常量', len(mod), '项。引擎最终取值待实测。')
    queen = blocks(files(common / 'static_modifiers'), 'synth_queen_regen_debuff')
    if ' '.join(queen.get('synth_queen_regen_debuff', '').split()) != (
            'ship_armor_mult = -0.1 ship_hull_mult = -0.1'):
        raise ValueError('须复查合成女王危机修正')
    print('合成女王危机修正基础值为护甲、船体各 −10%，另受事件倍率影响。')


def inspect_buffers(game, inventory):
    """Confirm ten pairs of low-tier buffers only where the 4.6.2 form is present."""
    pairs = Counter()
    pattern = re.compile(
        r'\bmodifier\s*=\s*\{\s*desc\s*=\s*(\w+)\s+mult\s*=\s*(\S+)'
        r'\s+situation_monthly_progress\s*>\s*0\s+is_difficulty\s*=\s*(\d+)'
        r'\s+owner\s*=\s*\{\s*is_ai\s*=\s*no\s*\}\s*\}')
    rows = [(rel, num, key) for label, entries in inventory.items() if label.startswith('玩家缓冲 /')
            for rel, num, key, _ in entries]
    for rel in sorted({r for r, _, _ in rows}):
        code = LEX.sub(' ', (game / rel).read_text(encoding='utf-8-sig'))
        matches = {}
        for m in pattern.finditer(code):
            num = code.count('\n', 0, m.start(3)) + 1
            matches[num] = m.groups()
        for r, num, key in rows:
            if r != rel:
                continue
            data = matches.get(num)
            if data not in {('civilian_difficulty','0.1','0'), ('cadet_difficulty','0.5','1')}:
                raise ValueError(f'须复查玩家进度条件 {r}:{num}')
            pairs[key, data[2]] += 1
    subjects = {key for key, _ in pairs}
    if len(subjects) != 10 or pairs != Counter((key, tier) for key in subjects for tier in '01'):
        raise ValueError('玩家缓冲与 4.6.2 的十对规则不一致')
    print('玩家局势进度为正时的分支', len(subjects), '组，0 档 ×0.1，1 档 ×0.5')


def inspect_local_rules(common):
    sidecar = Path(__file__).resolve().parents[1] / 'sidecar'
    rust = (sidecar / 'local_rules.rs').read_text(encoding='utf-8')
    profile = (sidecar / 'profile.rs').read_text(encoding='utf-8')
    source = blocks(files(MOD / 'script_values'), VALUE)
    legacy = 'mod/sihai/common/script_values/sihai_difficulty.txt'
    if not re.search(r'\brel\s*!=\s*"' + re.escape(legacy) + '"', profile):
        raise ValueError('须复查隔离目录是否排除了旧版意识形态定义')
    print(f'仓库 {legacy} 保留意识形态定义 {source[VALUE]}。Rust 准备隔离目录时跳过此文件。')
    print('Rust 启动时在隔离目录生成的四份规则，以下仅核对源码路径及原版输入。')
    for rel, (count, action) in LOCAL_RULES.items():
        path = common / rel
        if f'"{rel}"' not in rust or len(TOKEN.findall(script_code(path))) != count:
            raise ValueError(f'须复查 Rust 规则路径或原版难度条件数 {rel}')
        if rel.startswith('script_values/'):
            body = blocks([path], VALUE).get(VALUE, '')
            if ' '.join(body.split()) != ('modifier = { add = 0.5 is_difficulty = 0 is_ai = no } '
                                         'modifier = { add = 0.25 is_difficulty = 1 is_ai = no }'):
                raise ValueError(f'须复查玩家意识形态补助 {rel}')
        disk = '有同路径文件，须复查' if (MOD / rel).exists() else '无同路径文件'
        print(f'  common/{rel}  仓库{disk}。本地生成目标为{action}。')
    print('未运行 Rust 或游戏，未检查生成结果、加载顺序和实机效果。')


def scan(game, details):
    paths = list(files(game / 'common')) + list(files(game / 'events'))
    inventory = defaultdict(list)
    reusable = {}
    kinds = Counter()
    for path in paths:
        raw = path.read_text(encoding='utf-8-sig')
        if not TOKEN.search(raw):
            continue
        rel = path.relative_to(game)
        folder = rel.parts[1]
        name = ''
        for number, line in enumerate(LEX.sub(' ', raw).splitlines(), 1):
            header = HEADER.match(line)
            if header:
                name = header[1]
            for match in TOKEN.finditer(line):
                if folder == 'inline_scripts':
                    name = path.relative_to(game / 'common/inline_scripts').with_suffix('').as_posix()
                if folder in ('script_values', 'scripted_effects', 'scripted_triggers', 'inline_scripts'):
                    reusable[name] = folder
                prefix = line[:match.start()].rstrip().lower()
                kind = ('trigger:is_difficulty' if prefix.endswith('trigger:') else
                        'selector' if re.search(r'\btrigger\s*=$', prefix) else
                        'comparison' if re.match(r'\s*[=<>!]', line[match.end():]) else 'other')
                kinds[kind] += 1
                label = BY_NAME.get(name, BY_FILE.get(path.stem, '待核查'))
                inventory[label].append((rel, number, name, kind))

    hits = [row for rows in inventory.values() for row in rows]
    print(f'直接命中 {len(hits)} 次，{len({row[:2] for row in hits})} 行，'
          f'{len({row[0] for row in hits})} 文件', dict(kinds))
    print('按目录', dict(Counter(p.parts[0] for p, *_ in hits)))
    for label, rows in sorted(inventory.items()):
        print(f'{len(rows):3}  {label}')
        if details:
            for rel, number, name, kind in rows:
                print(f'     {rel}:{number}  {name}  {kind}')

    inspect_buffers(game, inventory)
    inspect_local_rules(game / 'common')
    inspect_numeric_rules(game / 'common', details)
    refs = defaultdict(list)
    if reusable:
        names = '|'.join(map(re.escape, reusable))
        candidate = re.compile(r'\b(?:' + names + r')\b', re.I)
        call = re.compile(r'\b(?:value:(' + names + r')\b|(' + names + r')\s*=)', re.I)
        for path in paths:
            raw = path.read_text(encoding='utf-8-sig')
            if not candidate.search(raw):
                continue
            for number, line in enumerate(raw.splitlines(), 1):
                if not candidate.search(line):
                    continue
                loc = (path.relative_to(game), number)
                code = LEX.sub(lambda token: ' ' * len(token[0]), line)
                for m in call.finditer(code):
                    name = (m[1] or m[2]).lower()
                    if m[1] and reusable.get(name) == 'script_values':
                        refs[name].append(loc)
                    elif m[2] and reusable.get(name) in ('scripted_effects', 'scripted_triggers'):
                        if not (loc[0].parts[1] == reusable[name] and HEADER.match(code)):
                            refs[name].append(loc)
                # Retain quoted inline paths only in the argument position.
                for m in INLINE.finditer(line):
                    if code[m.start():].lower().startswith(('inline_script', 'script')):
                        name = m[1].lower()
                        if reusable.get(name) == 'inline_scripts':
                            refs[name].append(loc)
    print(f'一层显式引用 {sum(map(len, refs.values()))} 处（不计入直接命中）')
    for name in sorted(reusable, key=lambda n: (reusable[n], n)):
        print(f'{len(refs[name]):3}  {reusable[name]}/{name}')
        if details:
            for rel, number in refs[name]:
                print(f'     {rel}:{number}')
    print('按 4.6.2 定义名或文件归类。未展开动态参数、传递调用、加载顺序或引擎规则。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True, help='Stellaris installation')
    parser.add_argument('--details', action='store_true', help='Print relative paths and line numbers')
    args = parser.parse_args()
    scan(args.game, args.details)
