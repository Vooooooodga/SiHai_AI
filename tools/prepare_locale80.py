"""Private profile only. Fill missing Simplified Chinese keys with reviewed Chinese, then local English.
No network, source edits, shared replacement layer, or redistribution. Call
after staging ALL packages. The archive-free 4.6.2 profile has loose locale
files. Recheck if the installed game moves translations into DLC archives.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re

from prepare_dpe46 import need

OUTPUT = 'mod/sihai_local80/localisation/simp_chinese/sihai_fallback80_l_simp_chinese.yml'
HEADER = re.compile(r'(?m)^[ \t]*l_(\w+)[ \t]*:[ \t]*(?:#.*)?\r?$')
KEY = re.compile(r'(?m)^[ \t]*([^\s:#]+)[ \t]*:')
ROW = re.compile(r'[ \t]*([A-Za-z0-9_.-]+):[ \t]*[0-9]*[ \t]*("(?:[^"\\]|\\.)+")[ \t]*(?:#.*)?')
SUB = re.compile(r'\$([A-Za-z0-9_.-]+)(?:\|[^$\n]*)?\$')
TOKEN = re.compile(r'[A-Za-z0-9_.-]+')
# Localisations the engine derives from the ID of a loaded rule.
DERIVED = re.compile(r'^(?:job_|pop_cat_|mod_|policy_)?(.+?)(?:_title|_name|_desc|_plural|_effect|_effects|_tooltip|_add|_mult)?$')


def language(data, name):
    text=data.decode('utf-8-sig')
    headers=HEADER.findall(text)
    need(len(headers)==1, 'Review locale language: '+str(name))
    return headers[0],text


def candidates(roots,entries,stock_keys=None):
    game,*mods=map(Path,roots)
    selected={'local_'+p.name for p in mods}
    need(len(selected)==len(mods) and all(p.name.isdecimal() for p in mods),
         'Expected selected Workshop folders in load order')
    stock=game/'localisation'
    need(stock.is_dir() and not stock.is_symlink() and (stock/'simp_chinese').is_dir(),
         'Missing base Simplified Chinese')
    protected=set()
    aliases = {'resolution_galactic_threats_commitee':'resolution_galactic_threats_committee',
               'resolution_category_term_limits_vote':'resolution_category_term_limits'}
    broken = set()
    # Use a permissive key extractor even on rows we would not copy. Retain
    # Chinese keys from every layer, including replace/ and flat legacy files.
    for f in sorted(stock.rglob('*.yml')):
        need(not f.is_symlink() and f.resolve().is_relative_to(stock.resolve()),'Linked base locale')
        if 'simp_chinese' in f.parts or 'simp_chinese' in f.name or f.parent==stock:
            if f.name=='languages.yml':
                continue
            lang,body=language(f.read_bytes(),f)
            if lang=='simp_chinese':
                protected.update(KEY.findall(body))
                broken.update(key for key in aliases if '$'+key+'$' in body)
    if stock_keys is not None:
        stock_keys.update(protected)
    need(len(protected)>100000,'Incomplete 4.6.2 Chinese inventory')
    english=defaultdict(set)
    ambiguous=set()
    references=set()
    layers=defaultdict(dict)
    order=['local_'+p.name for p in mods]
    for name,data in entries.items():
        if not name.startswith('mod/') or name.count('/')<2:
            continue
        _,package,path=name.split('/',2)
        if package not in order:
            order.append(package)
        if path.startswith('localisation/') and path.endswith('.yml'):
            lang,body=language(data,name)
            if lang=='simp_chinese':
                protected.update(KEY.findall(body))
                references.update(SUB.findall(body))
            elif lang=='english' and package in selected:
                for line in body.splitlines():
                    row=ROW.fullmatch(line)
                    if row:
                        english[row[1]].add(row[2])
                    elif (key:=KEY.match(line)):
                        ambiguous.add(key[1])
        elif path.startswith(('common/','events/','interface/')) and path.endswith(('.txt','.gui')):
            layers[package][path]=data
    # Stage must include every selected locale. In particular never rely
    # on the absence of a subscription's unstaged translation.
    for root in mods:
        folder=root/'localisation'
        need(not folder.is_symlink(),'Linked localisation folder')
        for f in folder.rglob('*.yml'):
            path='mod/local_'+root.name+'/'+f.relative_to(root).as_posix()
            need(not f.is_symlink() and f.resolve().is_relative_to(root.resolve()) and
                 path in entries and entries[path].decode('utf-8-sig')==f.read_bytes().decode('utf-8-sig'),'Locale changed: '+path)
    effective={}
    for layer in order:
        effective.update(layers[layer])
    for data in effective.values():
        code=re.sub(r'(?m)#.*$','',data.decode('utf-8-sig'))
        references.update(TOKEN.findall(code))
    if 'random_war_participant' in references:
        references.add('effect_random_war_participant')
    # The UI synthesizes these labels. They need not appear in event text.
    for rel,data in effective.items():
        if not rel.startswith('common/espionage_operation_types/'):
            continue
        for action in re.findall(r'(?m)^(operation_\w+)\s*=\s*\{',data.decode('utf-8-sig')):
            for suffix in ('','_desc','_on_success'):
                key = action + suffix
                references.add(key)
                if action.endswith('_ai') and key not in protected and key not in english:
                    base = action[:-3] + suffix
                    if base in protected or base in english:
                        english[key].add('"$'+base+'$"')
    references.update(k for k in english if k.startswith(('mod_operation_', 'mod_hostile_operation_', 'diplospy.', 'cco_ekf_')))
    options={key:next(iter(rows)) for key,rows in english.items()
             if len(rows)==1 and key not in protected and key not in ambiguous}
    # Reviewed Chinese may repair a broken upstream English link or
    # ambiguous English key. It never replaces another Chinese provider.
    options.update({key:'"'+label+'"' for key,label in reviewed_chinese().items()
                    if key not in protected})
    for key in broken - protected:
        if aliases[key] in protected:
            options[key] = '"$'+aliases[key]+'$"'
            references.add(key)
    pending=[k for k in options if k in references or DERIVED.fullmatch(k)[1] in references
             or (k in {'situation_cold_war_type','situation_cold_war_monthly_change_tooltip'}
                 and 'situation_cold_war' in references)
             or (k.startswith('mod_') and k[4:] in references)
             or (k.startswith('mod_job_') and k.endswith('_add') and k[8:-4] in references)]
    result={}
    while pending:
        key=pending.pop()
        if key in result:
            continue
        result[key]=options[key]
        pending.extend(x for x in SUB.findall(result[key]) if x in options)
    # Keep runtime placeholders. Drop dangling links to untranslated
    # optional mods transitively, including cycles of localization keys.
    valid=set(protected)
    waiting=dict(result)
    result={}
    while waiting:
        ready={key for key,value in waiting.items()
               if all(ref=='VARIABLE' or ref in valid for ref in SUB.findall(value))}
        if not ready:
            break
        valid.update(ready)
        for key in ready:
            result[key]=waiting.pop(key)
    need(not protected.intersection(result),'Unexpected Chinese override')
    return result


def cco_final_brief(entries):
    # The operation target can already be gone when the final report renders.
    # Earlier stages retain the live name. Change only the three closing texts.
    key = 'mod/local_3496262792/localisation/simp_chinese/undermine_central_control_l_simp_chinese.yml'
    data = entries[key]
    lang, text = language(data, key)
    need(lang == 'simp_chinese', 'Review CCO final report language')
    corrections = []
    for suffix, label in (('std','目标帝国'), ('hive','目标蜂群'), ('mach','目标智械帝国')):
        name = 'undermine_central_control.3.desc_'+suffix
        rows = [line for line in text.splitlines() if (m := ROW.fullmatch(line)) and m[1] == name]
        need(len(rows)==1, 'Review CCO closing report '+name)
        line = rows[0]
        if '[Target.GetName]' in line:
            corrections.append(line.replace('[Target.GetName]',label))
    if corrections:
        out='mod/sihai_local80/localisation/replace/sihai_cco_final_l_simp_chinese.yml'
        need(out not in entries, 'Duplicate CCO final brief')
        entries[out] = ('l_simp_chinese:\n'+'\n'.join(corrections)+'\n').encode('utf-8-sig')


def prepare(roots,entries):
    need(not any(k.endswith('/'+OUTPUT.split('/',2)[-1]) for k in entries),
         'Fallback path already staged')
    stock_keys=set()
    rows=candidates(roots,entries,stock_keys)
    if rows:
        body='l_simp_chinese:\n'+''.join(f' {key}:0 {rows[key]}\n' for key in sorted(rows))
        # Round-trip the complete file. A stray quote or a second header
        # can make subsequent keys disappear despite a valid Python dict.
        payload=body.encode('utf-8-sig')
        lang,rendered=language(payload,OUTPUT)
        parsed=[ROW.fullmatch(line) for line in rendered.splitlines()[1:]]
        need(lang=='simp_chinese' and len(parsed)==len(rows) and all(parsed)
             and {m[1]:m[2] for m in parsed}==rows,'Malformed generated locale')
        entries[OUTPUT]=payload
    from translate86 import prepare as translate, is_english
    translate(entries, stock_keys)
    cco_final_brief(entries)
    collar_text(Path(roots[0]),entries)
    nomad_text(Path(roots[0]),entries)
    relic_text(Path(roots[0]),entries)
    surfboard_text(Path(roots[0]),entries)
    rendered=entries.get(OUTPUT,b'').decode('utf-8-sig')
    remaining=sum(bool(is_english(m[2])) for line in rendered.splitlines() if (m:=ROW.fullmatch(line)))
    print('Private missing keys:',len(rows),'rows, possible English remaining:',remaining)


# Optional, read-only comparison with a previous local engine log. Never
# trust the log to supply strings, choose inputs or change staged content.
MESSAGE = re.compile(
    r'Missing localization key \[([^\]]+)\]|'
    r'(?:missing [^:]*?localization(?: key| for resolution)?|missing localization key):\s*([\w.-]+)|'
    r'is missing localization for "([^"]+)"|Missing localization ([\w.-]+) for tradition|'
    r'([\w.-]+) modifier is used but not localized!', re.I)


def coverage(log,entries):
    found=Counter()
    for line in log.read_text(encoding='utf-8-sig').splitlines():
        if (m:=MESSAGE.search(line)):
            found[next(x for x in m.groups() if x)]+=1
    keys=set(KEY.findall(entries.get(OUTPUT,b'').decode('utf-8-sig')))-{'l_simp_chinese'}
    hits=keys.intersection(found)
    print('Prior log, static matches only:',sum(found[k] for k in hits),'of',sum(found.values()),
          'lines;',len(hits),'of',len(found),'distinct missing keys.')
    return found.keys()-hits


def reviewed_chinese():
    """Original, short labels for confirmed gaps. Do not export this table
    wholesale: candidates() requires both a consumer and a missing zh key.
    No foreign event bodies, translated source files or versioned job numbers.
    """
    rows={
        # GetCustodianOrEmperorShort uses a distinct key for the republic.
        # The English providers disagree about the imperial branch.
        'gal_emperor_short':'皇帝',
        'tr_subterfuge_shadow_recruits_effects':'解锁“$policy_espionage_focus$”政策选项§Y$espionage_balanced_subterfuge$§!。',
        'spe_energy_thrall':'$job_spe_energy_thrall$',
        'subject_ver_blood':'人口贡赋',
        'civic_adoptive_dynasties':'收养继承制',
        'effect_random_war_participant':'随机参战国',
        'opinion_changed_vassal':'变更了附庸关系',
        'opinion_released_vassal':'解除了附庸关系',
        'tech_vassals_mod':'附庸治理',
        'tech_vassals_feudal_mod':'封建附庸治理',
        'espionage_balanced_name':'攻守均衡',
        'diplospy.1.desc.a':'安全屋附近出现了星海警察的巡逻队。他们正在走访附近居民，打听近期的异常活动。特工请求指示。',
        'diplospy.1.desc.b':'当地内务安全人员正在安全屋附近逐户走访，询问是否有陌生人出入。特工请求指示。',
        'diplospy.234.desc.messy':'我们利用市场波动取得了收益，但撤离时未能清除全部交易记录。当地调查人员已找到指向我国的线索。',
        'diplocontact.1.desc':'研究人员正在核对截获的测绘资料。能确认位置的星系将标入星图。',
        'diplospy.171.desc.hack':'特工发现了一台存有防御设施资料的军用服务器。获得访问权限后，我们就能进一步评估对方的防御能力。',
        'onactiondiplo.21.desc.no_headquarter':'原议会驻地已不复存在。议会决定重新选址，各成员国可参与新驻地的竞选。',
        'fedel.15.10.desc':'我方代表试图以灵能预判对手的动作，却没能避开致命的一击。我们失去了本次角逐联邦领导权的机会。',
        'fedel.16.hive_1.desc':'$fedel.16.intro$“竞技场里只有一个躯体，我们却始终一同作战。”',
        'fedel.16.hive_2.desc':'$fedel.16.intro$“它听到了每一个子个体的判断。”',
        'fedel.16.hive_3.desc':'$fedel.16.intro$“他们各自为战，我们共享每一次观察。”',
        'mem_hive_encounter.12.desc':'前往蜂群的志愿者已经归来。他们表示，亲身体验集体意识改变了自己看待个体与群体的方式。',
        'primitivesexpanded.207.auth':'这种主张只会动摇现有秩序。',
        'primitivesexpanded.207.egal':'他们正在重新思考个人与社会的关系。',
        'PREFTL_IS_MATERIALIST':'当地文明重视物质科学',
        'PREFTL_IS_XENOPHILE':'当地文明愿意接触外星社会',
        'PREFTL_IS_COMPETETIVE':'当地文明鼓励商业竞争',
        'hotline':'双方已开通危机热线',
        'situation_escalation':'冲突升级',
        'situation_deescalation':'冲突降温',
        'situation_cold_war_type':'核对峙',
        'situation_cold_war_monthly_change_tooltip':'紧张程度随危机阶段和双方的应对而变化。局势越紧张，核战争的风险越高。',
        'has_antagonistic_ethics':'双方的主流思潮相互对立',
        'federation_acceptance_empire':'以附庸身份加入',
        'civic_plant_organic':'$origin_wilderness$',
        'UNIT04CHILDREN_FORCE_DECLINE':'当地无法维持四号单元子代的生存，人口将逐渐减少。',
        'resolution_healthcare_xenomedical_research_tooltip_pops':'异种医学研究合作将提高医疗设施对当地宜居性的改善效果。',
        'auth_authoritarian':'威权主义政体',
        'personality_type_attack_neutrals':'倾向攻击中立目标',
        'personality_type_multispecies':'接纳多个物种',
        'diploevent.10.tooltip':'难民政策将改为仅接收符合公民资格的难民。',
        'diploevent.12.tooltip':'允许未开智物种在境内生存。',
        'diploevent.22.tooltip':'医疗政策将改为公私合办。',
        'diploevent.22.tooltip_gestalt':'将为子个体提供基础医疗。',
        'diploevent.23.tooltip':'医疗政策将改为全民医疗。',
        'diploevent.23.tooltip_gestalt':'扩大子个体医疗服务的覆盖范围。',
        'diploevent.26.a':'记录对方拒绝加入共和国的决定。',
        'resolution_custodian_form_republic':'成立星海共和国',
        'resolution_healthcare_clonal_medicine_tooltip_pops':'解锁促进有机人口组装的行星决议。禁止营利性医疗和不提供医疗服务的政策。',
        'resolution_healthcare_universal_healthcare_tooltip':'要求扩大医疗保障。部分妨碍人口增长、宜居性或领袖寿命的特质将受到限制，违规成员可接受基因治疗。',
        'resolution_lawandorder_informed_governance_tooltip_starbase':'强化恒星基地的深空黑狱设施。禁止民主政体和禁止人口控制的政策。',
        'resolution_lawandorder_informed_governance_tooltip_pops_starbase':'强化深空黑狱设施。禁止民主及合作社政体，要求允许人口控制并限制新闻自由。',
        'resolution_ecology_environmental_control_board_tooltip_2':'禁止将殖民地用作垃圾倾倒场，也不允许解除环境监管。',
        'resolution_ecology_natural_sanctuaries_tooltip':'城市公园与国家公园将进一步减少废弃物。禁止放任产业自行监管或过度开发环境。',
        'resolution_ecology_paradise_initiative_tooltip_2':'自然保护星球将产出额外凝聚力。成员国须调整默认环境政策。',
        'spacecreatures.17.a.tooltip':'使虚空之云对我国转为中立。',
        'spacecreatures.18.a.tooltip':'使采矿无人机对我国转为中立。',
        'pacified_cutholoids':'已安抚岩居兽',
        'TREEFOLK_FORCE_DECLINE':'星球上没有生命之树，照料者的数量将逐渐减少。',
        'caretaker_refuse':'生命之树的照料者不能离开其照料的树木。',
        'no_treefolk_assimilation':'无法同化生命之树的照料者。',
        'too_stupid_indentured':'契约劳工必须具备独立思考能力。',
        'must_be_citizens':'必须为这一物种提供公民身份。',
        'no_mistreating_friends':'不得对友好物种采取这种待遇。',
        'is_free_pop_gestalt_tooltip':'已开智，未受奴役且未被净化',
        'wrong_outsider_policy':'当前的外来物种政策不允许这种待遇。',
        'decision_arcology_industrial_sector_effects':'改造现有工业区可回收易爆微粒、稀有水晶和异星天然气各1000单位。',
        'decision_arcology_project_no_subterranean':'改造理想城前，须先移除地下农场、矿场和发电设施。',
        'decision_resort_colony_no_exploited_minerals':'需先停止开采当地矿藏。',
        'artisan_prison_worker':'监狱工匠',
        'catalytic_technician_prison_worker':'监狱催化技师',
        'job_venerable_shroud_noble':'尊贵的虚境贵族',
        'venerable_noble_desc':'这些长寿的贵族长老负责管理家族领地，将历代积累的经验传给后辈。',
        'job_logistics_officer_desc':'后勤官协调物资采购、储运和分发，保障驻军与舰队的补给。',
        'job_job_scrap_miner_drone_ship':'舰载拆解采矿子个体',
        'job_job_scrap_miner_drone_ship_desc':'这些子个体在舰上拆解残骸，回收可再利用的矿物。',
        'job_shroud_being':'虚境实体',
        'job_shroud_being_desc':'这些实体起源于虚境，在物质世界中以不同于常规居民的方式存在。',
        'job_spe_energy_thrall':'能量奴仆',
        'job_spe_energy_thrall_desc':'这些受控个体被安置在生命密室中，作为抽取能量的来源。',
        'job_xeno_zoo_animal_infernal_nascent':'异星动物园的新生狱火生物',
        'job_xeno_zoo_animal_infernal_nascent_desc':'园方为这些幼体维持特殊的高温环境，游客可在隔离区外观察它们。',
        'building_ranger_lodge_mach_desc':'巡护单元从这里出发，监控保护区的生态状况。',
        'city_crime_1_desc':'地下团伙利用市区密集的交通网转移赃物，避开检查。',
        'city_fortress_logistics_1_desc':'军用仓库与运输站沿防线分布，负责向各处要塞补给。',
        'city_research_education_1_desc':'教学设施与实验室集中在同一城区，便于学生参与研究。',
        'zone_generator_urban':'城市供电区',
        'zone_generator_urban_desc':'发电设施接入城区电网，为附近的住宅与工厂供电。',
        'zone_replicator':'复制生产区',
        'zone_replicator_desc':'成排的复制设备在这里集中运行，配套设施负责供能与维护。',
        'zone_dianite':'迪亚晶矿区',
        'zone_dianite_desc':'当地矿场与加工设施负责开采和处理迪亚晶。',
        'zone_engos':'恩吉欧斯加工区',
        'zone_engos_desc':'专用生产线负责提取并处理恩吉欧斯物质。',
        'eco_trait_clean':'注重清洁的物种',
        'eco_trait_dirty':'容易污染环境的物种',
        'origin_amoeba':'太空变形虫起源',
        'origin_iron_despot':'钢铁专制起源',
        'origin_natural_hunters':'天生猎手起源',
        'origin_shroud_pact':'虚境契约起源',
        'origin_syncretic_livestock':'共生家畜起源',
    }
    for key,label in [('reg_pre_ftl','各国'),('hive_pre_ftl','各蜂群')]:
        base='primitivesexpanded.105.'+key
        start='全面战争爆发后，我们先前对核武库的破坏阻止了核打击。'
        rows[base+'.desc']=start+label+'相互指责，认为对方派遣间谍破坏了武器。'
        rows[base+'.high.desc']=start+label+'最初相互指责，随后意识到外部文明可能干预了这场战争。'
    for key,label in {'closed_hive_mind':'封闭蜂群','closed_machine_intelligence':'封闭机械智能',
                      'decadent_technocracy':'颓废技术官僚','egalitarian_imperialists':'平等派帝国主义者',
                      'infested_hive_mind':'寄生蜂群','knowledge_seekers':'求知者','machine_acolyte':'机械信徒',
                      'mechanical_zealots':'机械狂热者','open_machine_intelligence':'开放机械智能',
                      'technological_warriors':'技术战士','vb_ambitious_unifiers':'野心勃勃的统一者',
                      'vb_keepers_of_peace':'和平守护者','vb_sneering_technocrats':'傲慢的技术官僚'}.items():
        rows['federation_acceptance_'+key]=label+'的联邦偏好'
        if key in ('egalitarian_imperialists','vb_keepers_of_peace'):
            rows['personality_'+key]=label
    for role,who in [('actor','我方'),('recipient','对方')]:
        for kind,label in [('collective','蜂群'),('network','机械网络')]:
            rows[f'requires_{role}_not_closed_{kind}']=who+'的'+label+'处于封闭状态，无法开展此项外交活动。'
    # Real, existing game labels keep the player's current job naming.
    for name in ('fe_guardian_bot fe_protector fe_xeno_keeper gestation_drone overlord_breeder '
                 'overlord_breeder_drone overlord_healthcare overlord_knight overlord_knight_drone '
                 'overlord_necromancer overlord_necromancer_drone overlord_recruiter '
                 'overlord_recruiter_drone overlord_replicator overlord_spawning_drone '
                 'overlord_spawning_drone_lithoid').split():
        rows['mod_pop_'+name+'_bonus_workforce_mult']='$job_'+name+'$的岗位效率'
    for name in ('clerk','resort_worker'):
        rows['mod_pop_'+name+'_workforce_mult']='$job_'+name+'$的劳动力'
    rows.update({
        'operation_evolutionary_predator_procure_dna_preftl_desc':'$operation_evolutionary_predator_procure_dna_desc$',
        'mod_hostile_operation_acquire_asset_difficulty_add':'抵御敌对行动（$operation_acquire_asset$）',
        'mod_operation_arm_privateers_difficulty_add':'$operation_arm_privateers$行动难度',
        'diplospy.105.tooltip.encryption':'我们发现[target_country.GetName]入侵了安全系统，现已更换加密方式。',
        'diplospy.153.desc.hive.begin':'驻[fromfrom.target.GetName]的特工已向[fromfrom.target.GetAdj]突触节点注入化学制剂。药效缓慢，受感染的节点会逐渐扭曲蜂群对战况的判断。',
        'diplospy.214.b.tooltip':r'\n§H[fromfrom.target.GetName]§!：\n失去 1 点 L-星门认知\n\n',
        'diplospy.214.name':'已取得 L-星门研究资料',
        'diplospy.235.name':'市场崩盘',
    })
    for action, outcome in {
        'anti_war':'目标的厌战度将加速上升，稳定度降低。',
        'change_ethics':'未来 20 年，[root.target.GetName]对我方某一思潮的吸引力提高。',
        'counter_spy':r'干扰[root.target.GetAdj]针对我们的行动。\n若未发现[root.target.GetAdj]间谍，$role_spymaster$将检查内部安全措施，暂时提高加密能力。',
        'deescalate':r'缓和冷战局势，降低核毁灭风险。\n\n[owner.GetDisguiseState]',
        'disarm_nukes':r'解除该文明的核武装，避免其在核战中自毁。\n\n[owner.GetDisguiseState]',
        'expel_corp':'驱逐目标的一家分部。',
        'foment_rebellion':'目标的一颗星球稳定度大幅降低，动乱可能蔓延到其他邻近星球。',
        'hack_communications':'与目标已接触的一个帝国建立联系。',
        'hostile_takeover':'接管目标的一家分部。',
        'industrial_sabotage':'破坏一颗[root.target.GetAdj]星球，提高破坏度并降低工业产出。',
        'insights':r'从该文明获取更多认知。\n\n[owner.GetDisguiseState]',
        'market_manipulation':'获得一笔能量币，目标的贸易额降低 6 年。',
        'robot_sabotage':'入侵目标的机械和义体人口，降低产出或组装速度。',
        'steal_galatron':'夺取银河之星。',
        'steal_l_gate':'窃取 L-星门认知。',
        'study_defenses':'查清目标的防线，在轰炸和入侵其星球时造成额外伤害。',
    }.items():
        rows['operation_'+action+'_on_success'] = r'$IF_SUCCESSFUL|E$\n' + outcome
    return rows

def collar_text(game, entries):
    """Only the Mac 4.6.2 private profile, never edit the installed locale."""
    key='pet_collar_desc_details'
    source=game/'localisation/simp_chinese/grand_archive_specimens_l_simp_chinese.yml'
    if not source.is_file() or source.is_symlink():
        return
    rows=[m[2] for line in source.read_text(encoding='utf-8-sig').splitlines()
          if (m:=ROW.fullmatch(line)) and m[1]==key]
    if len(rows)!=1 or rows[0].count('用[EVENT_TARGET_0.Species.GetHandName]抚摸')!=1:
        return
    for name,data in entries.items():
        if '/localisation/' in name and name.endswith('.yml') and key.encode() in data:
            lang,body=language(data,name)
            if lang=='simp_chinese' and key in KEY.findall(body):
                print('Keeping existing Chinese pet collar provider:',name)
                return
    out='mod/sihai_local80/localisation/replace/sihai_collar87_l_simp_chinese.yml'
    need(out not in entries,'Duplicate collar locale')
    text=rows[0].replace('用[EVENT_TARGET_0.Species.GetHandName]抚摸','轻抚')
    need(ROW.fullmatch(' '+key+':0 '+text) and 'GetHandName' not in text,'Invalid collar text')
    entries[out]=('l_simp_chinese:\n '+key+':0 '+text+'\n').encode('utf-8-sig')
    print('Private collar description: omitted invalid species lookup')


def nomad_text(game, entries):
    """The nomad notification can be displayed without object scopes."""
    key = 'MESSAGE_ASTRAL_RIFT_STAGE_FINISHED_NOMAD_PERMISSION_TITLE'
    source = game/'localisation/simp_chinese/nomads_1_l_simp_chinese.yml'
    if not source.is_file() or source.is_symlink():
        return
    rows = [m[2] for line in source.read_text(encoding='utf-8-sig').splitlines()
            if (m := ROW.fullmatch(line)) and m[1] == key]
    if len(rows) != 1 or not all(t in rows[0] for t in (
            '[owner.GetName]', '[fromfrom.solar_system.GetName]', '$ASTRAL_RIFT$')):
        return
    for name, data in entries.items():
        if '/localisation/' in name and name.endswith('.yml') and key.encode() in data:
            lang, body = language(data, name)
            if lang == 'simp_chinese' and key in KEY.findall(body):
                return
    out = 'mod/sihai_local80/localisation/replace/sihai_nomad_l_simp_chinese.yml'
    row = ' ' + key + ':0 "游牧民探索了一处$ASTRAL_RIFT$，向我们送来了研究数据和星界丝缕。"'
    need(out not in entries and ROW.fullmatch(row), 'Invalid nomad notification')
    entries[out] = ('l_simp_chinese:\n' + row + '\n').encode('utf-8-sig')
    print('Private Chinese nomad notification: scope-free wording')


def relic_text(game, entries):
    """The archive tooltip can lack a system when opened later."""
    key = 'rudari_death_laser_prototype_desc_short'
    source = game/'localisation/simp_chinese/grand_archive_specimens_l_simp_chinese.yml'
    if not source.is_file() or source.is_symlink():
        return
    rows = [m[2] for line in source.read_text(encoding='utf-8-sig').splitlines()
            if (m := ROW.fullmatch(line)) and m[1] == key]
    if len(rows) != 1 or '[EVENT_TARGET_0.solar_system.GetName]' not in rows[0]:
        return
    for name, data in entries.items():
        if '/localisation/' in name and name.endswith('.yml') and key.encode() in data:
            lang, body = language(data, name)
            if lang == 'simp_chinese' and key in KEY.findall(body):
                return
    out = 'mod/sihai_local80/localisation/replace/sihai_relic_l_simp_chinese.yml'
    row = ' ' + key + ':0 "一把由早已消亡的鲁达里仓促拼装的武器化激光器，发现于一座空间站上。"'
    need(out not in entries and ROW.fullmatch(row), 'Invalid relic description')
    entries[out] = ('l_simp_chinese:\n' + row + '\n').encode('utf-8-sig')
    print('Private Chinese archive tooltip: scope-free wording')

def surfboard_text(game, entries):
    """The archive tooltip can lack an event planet when opened later."""
    key = 'lava_surfboard_desc_details'
    source = game/'localisation/simp_chinese/infernals_events_l_simp_chinese.yml'
    if not source.is_file() or source.is_symlink():
        return
    rows = [m[2] for line in source.read_text(encoding='utf-8-sig').splitlines()
            if (m := ROW.fullmatch(line)) and m[1] == key]
    if len(rows) != 1 or '[Event.Planet.GetName]' not in rows[0]:
        return
    for name, data in entries.items():
        if '/localisation/' in name and name.endswith('.yml') and key.encode() in data:
            lang, body = language(data, name)
            if lang == 'simp_chinese' and key in KEY.findall(body):
                return
    out = 'mod/sihai_local80/localisation/replace/sihai_surfboard_l_simp_chinese.yml'
    row = ' ' + key + ':0 ' + rows[0].replace('[Event.Planet.GetName]', '一颗行星的')
    need(out not in entries and ROW.fullmatch(row), 'Invalid relic description')
    entries[out] = ('l_simp_chinese:\n' + row + '\n').encode('utf-8-sig')
    print('Private Chinese archive tooltip: scope-free wording')
