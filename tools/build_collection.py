"""Assemble one private launcher entry from installed 4.6.2 inputs, never install."""
import argparse
import json
import re
import tempfile
from pathlib import Path, PureWindowsPath

from check_collection79 import WORKSHOP
from check_collection_zh86 import audit
from check_espionage_stack import check_final_menus, check_cast, check_receipts, check_inquiry_budget, read as definitions, rows
from check_stellar79 import BUDGET, CORE, PLANS
from package import ROOT, ordinary, sources
from package_integrations import ADDONS
from prepare_dpe46 import need, read
from stage_collection79 import stage

NAME = 'sihai_collection_462'
LABEL = '四海 AI · 本地合集（单机）'
EDITION = '1.1.0 RC43'


def custodian_room(rel, raw):
    """Match the 4.6.2 scripted wrapper's ROOM parameter in imported event calls."""
    if rel not in ('events/diplo_events.txt','events/!nemesis_custodian_diplo_events.txt'):
        return raw
    # Limit the change to complete, single-argument calls. The built-in
    # store_country_backup_data uses lowercase room and must not change.
    return re.sub(rb'(?m)^([ \t]*store_galactic_community_leader_backup_data[ \t]*=[ \t]*'
                  rb'\{[ \t]*\r?\n[ \t]*)room(?=[ \t]*=[ \t]*yes[ \t]*\r?\n[ \t]*\})',
                  rb'\g<1>ROOM', raw)


def mark_collection(rel, raw, version):
    """Only the merged mod carries this identifier. Leave save keys intact."""
    if rel == 'events/sihai_start.txt':
        for text in ('START '+version+' single player', 'NATIVE RESUME '+version):
            start = ('log = "SIHAI '+text+'"').encode()
            need(raw.count(start) == 1, '请检查开局和读档入口')
            raw = raw.replace(start, start+('\n        log = "SIHAI COLLECTION '+EDITION+'"').encode())
    elif rel.startswith('localisation/') and rel.endswith('.yml'):
        lang = rel.split('/')[1]
        if rel == f'localisation/{lang}/sihai_l_{lang}.yml':
            need(raw.count(version.encode()) == 5, '请核对候选版显示位置 '+lang)
            label = EDITION+' 合集' if lang == 'simp_chinese' else EDITION
            raw = raw.replace(version.encode(), label.encode())
    return raw


def collect(profile):
    # Match stage_collection79.effective: later providers win the same path.
    # Preserve all distinct filenames, including localisation/replace.
    order = json.loads(read(profile, 'dlc_load.json'))['enabled_mods']
    stack = ('Base', 'Stellar', 'EED', 'CCO', 'Patch', 'DPE', 'DPEFix', 'FunEFork')
    roles = ['local_'+WORKSHOP[k] for k in stack] + ['sihai', *ADDONS.values(), 'sihai_local80']
    need(order == ['mod/'+k+'.mod' for k in roles], '组合顺序变化，需重新核对')
    files, spelling = {}, {}
    for name in roles:
        base = profile/'mod'/name
        ordinary(base, directory=True)
        for p in sorted(base.rglob('*')):
            if p.is_dir():
                continue
            ordinary(p)
            rel = p.relative_to(base)
            key = rel.as_posix()
            if key == 'descriptor.mod':
                continue
            need(rel.parts[0] in ('common','events','gfx','interface','localisation')
                 and p.suffix in ('.txt','.yml','.dds','.gfx','.gui','.png')
                 and not any(PureWindowsPath(x).is_reserved() or x.endswith((' ','.'))
                             or set(x).intersection('<>:"|?*\\') for x in rel.parts),
                 '非通用文件名 '+key)
            need(spelling.setdefault(key.casefold(),key)==key, '文件名大小写冲突 '+key)
            files[key] = p
    return files


def check_owners(base):
    """Check the winning scripts, including collisions under different filenames."""
    networks = 'common/ai_espionage/spynetworks'
    inquiries = [body for name, body in rows(definitions(base, networks))
                 if name == 'sihai_border_inquiry']
    need(len(inquiries) == 1 and inquiries == [body for name, body in rows(definitions(CORE, networks))
                                               if name == 'sihai_border_inquiry'],
         '四海调查策略缺失、重复或已被其他来源替换')
    diplomatic = rows(definitions(CORE, BUDGET))
    delivered = [(key, body) for key, body in rows(definitions(base, BUDGET))
                 if key.startswith('sihai_')]
    need(len(diplomatic) == 4 and sorted(delivered) == sorted(diplomatic)
         and not any((base/PLANS).glob('sihai*.txt')), '四海外交预算被覆盖或经济计划重新进入合集')
    triggers = {}
    for key, body in rows(definitions(base, 'common/scripted_triggers')):
        triggers.setdefault(key, []).append(''.join(body.split()))

    def unique(key):
        bodies = triggers.get(key, [])
        need(len(bodies) == 1, '职责定义缺失或重复 '+key)
        return bodies[0]

    need('sh_envoy_recall_allowed' not in triggers
         and 'sh_envoy28_room' not in triggers, '四海不应接管特使')
    need('sh_stellar_owner89' not in triggers
         and unique('sh_policy36_production').startswith('always=no')
         and unique('sh_industry_room').startswith('always=no')
         and all(name+'=yes' in unique('stellarai_fleet_readiness_focus')
                 and 'stellarai_managed_empire=yes' in unique(name)
                 and 'sh_mask80_route=yes' in unique(name)
                 for name in ('sh149_muster','sh149_after_truce'))
         and 'sh_arm43_budget=yes' in unique('sh149_after_truce')
         and 'sh_w30_target_valid=yes' in unique('sh149_muster')
         and 'OR={sh149_muster=yessh149_after_truce=yes}' in unique('sh149_commit')
         and 'stellarai_war_economy_sustainable=yes' in unique('sh_mask80_route'),
         '经济或秘密备战接口异常')
    need(unique('shv91_route') == 'always=yes', '附庸接口异常')
    interest = unique('sh79_interest')
    need('shv91_route=yeshas_country_flag=sh_mode30_validcheck_variable={which=sh_mode30value=0}' in interest
         and 'has_stale_intel={who=$PEER$intel=relative_fleet}$PEER$={sh_028_active=yes}' in interest
         and 'shv91_patron=yesshv91_market={PEER=$PEER$}' in interest
         and 'relative_power=' not in interest
         and 'shv91_pair={PEER=from}' in unique('shv91_bid')
         and 'relative_power={who=$PEER$category=fleetvalue>equivalent}' in unique('shv91_pair'),
         '附庸前置调查与正式提案的军力条件不匹配')
    terms = unique('sh103_verify_terms')
    original=('has_country_flag=sh103_terms@$PEER$'
              'sh_trend_fresh={PEER=$PEER$INTEL=relative_fleet}')
    need('sh103_verify_terms={PEER=$PEER$}AND={NOT={has_country_flag=sh130_pause_fleet@$PEER$}' in interest
         and 'NOT={has_country_flag=sh130_pause_treaties@$PEER$}' in terms
         and ('OR={AND={'+original+'}NOR={'+original+'}}sh79_interest={PEER=$PEER$}') in unique('sh79_same'),
         '伙伴调查须分别核对军力和条约的暂停期，并且沿用提名时的问题')
    need('sh_sensitive_link={PEER=$PEER$}}OR={sh103_verify_terms={PEER=$PEER$}AND={' in interest
         and 'sh_trend_fresh={PEER=$PEER$INTEL=relative_fleet}relative_power={who=$PEER$category=fleetvalue>equivalent}' in terms
         and 'trust=' not in terms and 'shv91_bid=' not in terms
         and 'has_stale_intel={who=$PEER$intel=diplomatic_pacts}' in terms
         and '$PEER$={sh_028_active=yes}' in terms
         and 'trust=' not in unique('shv91_pair') and 'shv91_window' not in unique('shv91_bid'),
         '外交调查或附庸信任检查不一致')
    context=unique('sh114_context')
    need('NOT={has_spynetwork_flag=sh78_nominated}' in context
         and 'sh78_focus={PEER=prev.target}' in context
         and all('has_country_flag='+k in context for k in ('sh78_window','sh79_partner','sh79_defer@prev.target'))
         and 'sh114_context=yessh_probe28_station=yesis_running_espionage_operation=no' in unique('sh114_can_probe')
         and 'has_country_flag=sh166_blind@prev.target' in unique('sh166_blind_bid')
         and 'sh166_verify=yes' in unique('sh166_blind_bid')
         and 'NOT={sh_trend_fresh={PEER=prev.targetINTEL=relative_fleet}}' in unique('sh114_security')
         and 'sh_attribution={PEER=prev.target}' in unique('sh114_security')
         and 'is_neighbor_of=prev.targethas_claim=prev.targetNOR={has_country_flag=sh130_pause_treaties@prev.target' in unique('sh211_pact_interest')
         and 'NOT={sh_trend_fresh={PEER=prev.targetINTEL=diplomatic_pacts}}sh_trend_fresh={PEER=prev.targetINTEL=relative_fleet}' in unique('sh211_pact_interest')
         and 'sh211_pact_interest=yesowner={sh_observer28_pair={PEER=prev.target}' in unique('sh211_pact_bid')
         and 'NOT={sh_trend_fresh={PEER=prev.targetINTEL=diplomatic_pacts}}' in unique('sh114_market')
         and unique('sh114_current').count('sh_trend_fresh=')==2,
         '调查评分缺少提名互斥或情报时效条件')
    # Verify the flattened player files, independently of observer traces.
    direction = unique('sh_mask87_direction')
    need('has_country_flag=sh_mask80_castused_naval_capacity_percent>=0.85' in direction
         and 'NOR={has_country_flag=sh_mask80_ordershas_country_flag=sh_mask88_boundhas_country_flag=sh_mask80_exposed}' in direction,
         '潜伏待命条件被覆盖')
    contact = unique('sh_w30_contact')
    need('is_fanatic_militarist=yesAND={is_authoritarian=yesis_militarist=yes}' in contact
         and 'has_claim=prev' in contact and 'has_truce=prev' in contact
         and 'can_declare_war={target=prevattacker_war_goal=wg_conquest}' in contact,
         '动员与战争规则不一致')
    from prepare_eed80 import event_spans
    from prepare_dpe46 import compact
    for file, event, required in (
        ('sihai_bonds','sihaiwater.428',('sh_bond28_record=yes', 'sh_assembly106_note=yes')),
        ('sihai_bonds','sihaiwater.430',('sh_bond28_read=yes', 'sh_assembly106_review=yes')),
        ('origin_events_3','origin.5730',('every_system_within_border={limit={is_capital_system=no',
            'any_system_planet={is_colony=yesis_owned_by=root}',
            'root={save_event_target_as=current_splinter}', 'random_system_planet={limit={is_colony=yesis_owned_by=root}')),
    ):
        text = read(base,'events/'+file+'.txt')
        candidates = [compact(text[i:j]) for k,t,i,j in event_spans(text) if k == event and t == 'country_event']
        need(len(candidates) == 1 and all(piece in candidates[0] for piece in required),
             '本地合集事件被覆盖 '+event)
        if event == 'origin.5730':
            need('random_system_within_border=' not in candidates[0], '附庸分裂仍可选中空星系')
    check_cast(base)
    check_receipts(base, creation=True)


def check_player_fixes(base):
    """Check the delivered definitions, not the optional diagnostic profile."""
    from prepare_dpe46 import block, compact
    from prepare_holding_queue87 import KINDS, REL, guard, EMPIRE_LIMITED
    from prepare_residence82 import BUILDINGS, ADMISSION
    from prepare_eed80 import event_spans
    colony = read(base, 'events/on_action_events_1.txt')
    cities = [compact(colony[i:j]) for name, kind, i, j in event_spans(colony)
              if name == 'action.361' and kind == 'colony_event']
    need(len(cities) == 1 and cities[0].count(
        'count=owner.modifier:colony_start_urban_districts_add'
        'if={limit={free_district_slots>0}add_district={district_type=district_city'
        'type_conversion=yes}}') == 1, '核对新殖民地城市区划容量条件')
    # Keep the native session and recess lengths by leaving them untouched.
    for path in (base / 'common/defines').glob('*.txt'):
        rules = read(base, 'common/defines/' + path.name)
        need(not re.search(r'\b(?:RESOLUTION_VOTE_(?:PREMATURE_)?TIMER|SENATE_RECESS_TIMER)\s*=',
                           re.sub(r'#[^\n]*', '', rules)),
             '检查议会时长覆盖 ' + path.name)
    amenities = read(base, BUILDINGS)
    threshold = 'free_amenities<@amenity_ai_limit'
    for kind in ADMISSION:
        obj = block(amenities, kind)
        need(compact(obj).count(threshold) == 1
             and threshold in compact(block(obj, 'allow'))
             and threshold not in compact(block(obj, 'potential')),
             '玩家合集未保留舒适度开工检查 '+kind)
    holdings = read(base, REL)
    for kind in KINDS:
        allow = compact(block(block(holdings, kind), 'allow'))
        need(allow.count(compact(guard(kind))) == 1 and 'has_building_construction=' not in allow,
             '玩家合集未保留地产在建检查 '+kind)
        peers = re.findall(r'num_buildings=\{type=(\w+)owner_type=subject_holding'
                           r'in_construction=yesvalue>0\}', allow)
        need(len(peers)==29 and set(peers)==set(KINDS)-{kind},
             '同地在建查询有重复、遗漏或检查了自身 '+kind)
        if kind in EMPIRE_LIMITED:
            subject = 'bulwark' if kind == 'holding_overlord_vigil_command' else 'scholarium'
            need('is_capital=yes' in allow and 'is_specialist_subject_type={TYPE='+subject+'}' in allow
                 and 'empire_limit=1' in compact(block(holdings,kind)),
                 '特化附庸地产缺少原有建造限制 '+kind)
    marauders = compact(read(base, 'events/marauder_events.txt'))
    need('if={limit={exists=leader}leader={remove_leader_flag=marauder_merc_leader'
         'kill_leader={show_notification=no}}}delete_fleet=this' in marauders,
         '佣兵合同结束时缺少领袖检查，需核对事件来源')


def workshop_for(game):
    """Infer only the sibling Steam Workshop content root, never search user data."""
    game = game.resolve(strict=True)
    need(game.parent.name.casefold() == 'common' and game.parent.parent.name.casefold() == 'steamapps',
         '无法从此位置推断订阅目录，请指定 281990 文件夹')
    return game.parent.parent/'workshop'/'content'/'281990'


def missing(ws):
    return [f'{name} ({ident})' for name,ident in WORKSHOP.items()
            if not (ws/ident/'descriptor.mod').is_file()]


def build(game, ws, out):
    game, ws = (p.resolve(strict=True) for p in (game,ws))
    parent = out.parent.resolve(strict=True)
    dest = parent/out.name
    protected = [ROOT,game,ws]
    protected.extend(p for root in (game,ws) for p in root.parents if p.name.casefold()=='steamapps')
    need(parent.is_dir() and out.name not in ('','.','..') and not dest.exists()
         and not dest.is_symlink() and not any(r.samefile(p) for r in protected
                                                for p in (parent,*parent.parents)),
         '输出必须是工具、游戏、Steam 库之外的新目录')
    info = json.loads(read(game,'launcher-settings.json'))
    need(info.get('rawVersion')=='v4.6.2' and '(9281)' in info.get('version',''),
         '仅核对过《群星》4.6.2 (9281)')
    absent = missing(ws)
    need(not absent, "缺少订阅或描述文件，请确认 Steam 下载已完成。"+", ".join(absent))
    for ident in WORKSHOP.values():
        ordinary(ws/ident,directory=True)
    version, _ = sources()
    need(EDITION.startswith(version+' '), '生成器与四海版本不一致')
    # Only our temporary profile is removed. No personal userdir or playset.
    with tempfile.TemporaryDirectory(prefix='sh-',dir=parent) as tmp:
        profile = Path(tmp)/'inputs'
        stage(game,ws,profile,political=True,dpe_fix=True)
        files = collect(profile)
        wrapper = 'common/scripted_effects/galactic_community_effects.txt'
        align_room = wrapper in files and b'room = $ROOM|no$' in files[wrapper].read_bytes()
        dest.mkdir()
        base = dest/'mod'/NAME
        for rel,src in files.items():
            target = base/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            need(target.resolve().is_relative_to(base),'输出路径异常')
            data = mark_collection(rel, src.read_bytes(), version)
            if align_room:
                data = custodian_room(rel, data)
            with target.open('xb') as f:
                f.write(data)
            need(target.read_bytes()==data, '文件读回失败 '+rel)
        need(read(base,'events/sihai_start.txt').count('SIHAI COLLECTION '+EDITION) == 2 and
             EDITION+' 合集' in read(base,'localisation/simp_chinese/sihai_l_simp_chinese.yml'),
             '合集版本提示未写入')
        # Recheck the actual flattened files. Keep the launcher descriptor
        # absent until every check passes. No dlc_load.json in player output.
        key = 'mod/'+NAME+'.mod'
        # Stage-specific greeting may be requested for a non-staged portrait.
        # Reference the installed female voice bank. Never copy audio.
        voices=game/'sound/humanoids/humanoid_species.asset'
        alias='humanoid_portrait_f_female_stage_2'
        if voices.is_file():
            bank=voices.read_text(encoding='utf-8-sig')
            sounds=['humanoid_portrait_f_female_%02d' % i for i in range(1,22)]
            if alias not in bank and all('sound = '+v in bank and (voices.parent/(v+'.wav')).is_file() for v in sounds):
                sound=base/'sound/sihai_humanoid.asset'
                sound.parent.mkdir(exist_ok=True)
                content=('category = {\n name = "Effects"\n soundeffects = { '+alias+' }\n}\n'
                         +'soundeffect = {\n name = '+alias+'\n volume = 0.15\n sounds = {\n'
                         +''.join('  sound = '+v+'\n' for v in sounds)
                         +' }\n max_audible = 1\n max_audible_behaviour = fail\n}\n')
                with sound.open('x',encoding='utf-8',newline='') as f:
                    f.write(content)
                need(sound.read_text()==content, '语音引用读回失败')
                files['sound/sihai_humanoid.asset']=sound
        check_owners(base)
        # Keep stock hull definitions on the player's machine. Changes are
        # applied only to this new profile, never to installed or Workshop data.
        from prepare_hull138 import apply_hulls, verify_hulls
        size_dir = base/'common/ship_sizes'
        prior = set(size_dir.glob('*.txt'))
        apply_hulls(game,base)
        for path in set(size_dir.glob('*.txt'))-prior:
            ordinary(path)
            files[path.relative_to(base).as_posix()] = path
        # Apply the progress floor only to effective events in this fresh copy.
        from prepare_progress282 import prepare as protect_progress
        protect_progress(game, base)
        from prepare_trust283 import prepare as protect_trust, REL as trust_event
        protect_trust(game, base)
        ordinary(base / trust_event)
        files[trust_event] = base / trust_event
        from prepare_market133 import verify as verify_market
        verify_market(base, ws/WORKSHOP['Stellar'])
        check_player_fixes(base)
        from prepare_nemesis115 import PERK, STOCK, verify
        need(sum(key == PERK for key,_ in rows(definitions(base, 'common/ascension_perks'))) == 1,
             '星海天罚定义缺失或重复')
        verify(game, (base/STOCK).read_text(encoding='utf-8-sig'))
        check_final_menus(game,dest,[key])
        from prepare_war94 import check_viable, check_renunciation
        check_renunciation(base)
        check_viable(read(base,'common/scripted_triggers/sihai_plan.txt'))
        check_inquiry_budget(game,base,base)
        verify_hulls(game,base)
        from prepare_reserve166 import prepare as reserve_budgets
        reserve_budgets(base, game)
        need(audit(game,dest,mod_order=[key]), '中文或决议引用不一致，未生成启动器入口')
        desc = f'version="{version}"\nname="{LABEL}"\nsupported_version="v4.6.*"\n'
        for p,data in ((base/'descriptor.mod',desc),(dest/key,desc+f'path="mod/{NAME}"\n')):
            with p.open('xb') as f:
                f.write(data.encode('utf-8'))
            need(p.read_bytes()==data.encode('utf-8'),'描述文件读回失败')
    print(f'四海 AI {EDITION} 已生成 {len(files)} 个资源文件。仅限本机自用，请勿上传或转发。')
    print('请复制以下目录内的两项到游戏用户目录的 mod 文件夹')
    print(dest/'mod')
    print('在独立播放集中只启用「'+LABEL+'」。尚未经实机验证。')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path,nargs='?',help='默认使用游戏所在 Steam 库的订阅')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    try:
        build(args.game,args.workshop or workshop_for(args.game),args.out)
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        parser.exit(1, '生成失败，请勿安装本次输出。'+str(exc)+'\n')
