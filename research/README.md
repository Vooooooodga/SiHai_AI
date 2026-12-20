# 《群星》4.6.2 的 AI 操作与四海 0.24.0

> 最新[需求与缺口](REQUIREMENTS.zh.md)和[整合验证](../experiments/mandate/README.md)提供当前状态。生成的离线交互表通过 action-links.json 将每类历史操作关联到一条现行需求。关联仅按主题，不表明全面接管该操作。

> 下文按 0.24.0 归档。0.25.0 增加了有限条件下的舰队学说变更，见[战损与造舰实测](../experiments/combat/README.md)。

**四海目前改变的是部分战略选择。** 单机实验已观测到原生政策变化、开放边境和谍报活动。预算和情报策略的改变只提供偏好，具体选址、派船、出价、投票与大部分内政仍由原版决定。[实机证据范围](../COVERAGE.zh.md)　·　[七个社区项目](PEERS.zh.md)　·　[建设对照](../experiments/colony/README.md)

## 先看几个常见问题

- **AI 怎么知道造什么？** 国家经济计划设目标，预算与供需限制可选项目。星球的住房、空岗、地块与既有建筑，舰队的可用科技、船体角色和舰容都会改变候选。原版 `common/defines/00_defines.txt` 第 2227–2256 行有空岗与建设评分参数，第 2365–2388 行覆盖舰队行动和目标，第 2729 行起有市场储备规则。最终排序与调度部分在引擎内。[原版决策详解](../DECISIONS.zh.md)
- **四海实际做了哪些选择？** 在 `mod/sihai/` 下可查到合作姿态（common/scripted_effects/sihai.txt 第 144 行）、军工转产（sihai_industry.txt 第 3 行）、恢复平衡（events/sihai_security.txt 第 138 行）、平台防护切换（events/sihai_line.txt 第 76、123 行）、难民政策（common/scripted_effects/sihai_shelter.txt 第 60 行）与开边境（sihai_passage.txt 第 20 行）。common/ai_budget 增补八项，common/ai_espionage 为建网与搜集情报提供偏好。四海没有给 AI 增发资源、复制全套舰船设计或替玩家操作。
- **为什么没有全部接管？** 贸易报价和舰队具体命令的底层执行无法从明文完整复原。接管玩家自动化、全套派系和特殊剧情也不符合本项目的保留范围。谍报后果、战后恢复、真实援军可达性、经济与科技协同属于应补的能力。治理、科研与组舰尚缺跨阶段的实际行动验证。

## 操作分工

按每行中四海最直接的影响分类。行动限于特定条件下可执行的动作。权重表示影响优先级。判读表示只观察或响应。原版表示未接入专门决策。保留表示设计上沿用原版。各行范围不同，不可换算成完成率。下表既含可见选项，也包含需要验证的引擎行为和本项目自建动作。

|领域|原版可见操作和判断|四海 0.24|四海负责什么或主动保留什么|下一项可证伪测试|原版索引|
|---|---|---|---|---|---|
|国家|评估性格、态度、敌意、威胁、外交倾向与长期竞争|判读|文化、体制、对手履约、双方能力与感知分开。原版人格仍生效|同一文化交换敌情，弱邻守约与强邻守约分别测|personalities attitudes opinion_modifiers|
|国家|选政体、思潮、国民理念，政体改革后重估|判读|响应政府与思潮变动，按合法性取消过时意向|改变政府时已有特使、军工与接待承诺能否收回|governments ethics|
|国家|领导人招聘、任命、解雇、升级与特质选择|原版|未指派领袖，特质还包含物种和剧情用定义|验证科研船、议会和前线争用同一名科学家|leader_classes leader_tiers traits|
|国家|议会岗位、议程筹备与发动、治理重心|原版|不强制通过议程|测战争爆发是否使高维护费议程失去价值|council_agendas country_focus|
|国家|切换外交、经济、难民、国防与其他政策|行动|特定条件下合作姿态、军工或平衡、准入难民、加固或恢复标准。保留原生冷却|测试同年遭劫与难民同时出现，冷却和预算冲突谁先|policies|
|国家|颁行与撤回法令，处理维护成本|原版|不覆盖原版法令权重|在凝聚力吃紧时检查长期成本|edicts|
|国家|派系支持、镇压、接纳思潮、意识形态传播和内乱|保留|沿用派系、稳定、幸福与叛乱。四海只读部分后果|同资源、不同内政压力下比较外援负担|pop_faction_types ideologies|
|国家|修改物种模板、公民权、迁徙、兵役、生活标准与净化规则|保留|不代替原版权利选择，政策合法性限制接收难民|排他、蜂群、机械与同化类型负例|species_rights pop_categories mutations|
|国家|国家类型对应 AI 模块、可用动作和开局资格|判读|普通开局 AI 登记，跳过玩家、多人和其他国家类型|测中途接管、释放附庸、游牧、灭绝者及失落帝国|country_types country_limits|
|国家|传统树、传统具体节点、飞升与长期互斥选择|原版|不更换传统权重|评估切换路线的沉没成本与最晚收益期|tradition_categories traditions ascension_perks|
|国家|科研抽选、学科、前置科技、重复科技与逆向进展|原版|探索意图尚未绑定科研选项或科研船航线|同船型短板下比较新船体与配件研究|technology technology_category technology_tier technology_ages|
|国家|事件多选、任务、局势路线、特殊项目与限时应对|保留|原版随机和特殊剧情照常执行。四海另有隐藏事件|测事件挤占舰船与科研时间，记录失效分支|events situations missions special_projects|
|经济|按国情进入各档经济计划，计算产出、人口、舰容和发展重心|原版|四海阶段看本局中期和终局边界，未重写六档计划|同收入不同存量，比较缺口能否在工程完成前缓解|economic_plans|
|经济|分资源预留与分配开支，权衡行星、站点、舰队与行动经费|权重|新增八个预算条目，受外患、阶段、履约、战争和民需约束|移除单个权重，比较支出、入队和完工，不能用权重折算实付款|ai_budget economic_categories|
|经济|国内市场与银河市场买卖，短缺救急、溢出、交易限额与汇率|判读|矿物供应风险与缓冲影响选择，不直接设订单|分清收入、交易、返款和库存变化|strategic_resources resource_converters defines|
|经济|双边报价、月供、条款捆绑、接受拒绝、取消与交易投票|判读|矿荒可发起有限问询并改变姿态，未直接签约|核对来源报告与实际履约，识别可用但不承诺的供货方|tradable_actions diplomatic_actions diplomacy_economy|
|经济|分部、地产与跨国投资，企业和犯罪组织的选址|原版|对企业按制度区分，没有接管分部|增加停战、被驱逐和市场容量成本|buildings governments|
|经济|领土、殖民与前哨站扩张，选址、施工与补给|权重|本土和边疆争夺预算，原版选系统、派船与殖民地|测扩张是否抢走首都所需矿物和特使|ai_budget ship_sizes defines|
|经济|工程船采矿站与研究站，目标选择、建成、重建|权重|影响站点预算并监听两类完工。无法指定每艘工程船|同缺口比较安全近矿、危险远矿与本土开采|ai_budget deposits|
|行星|首都与殖民地定位，矿业、工业、研究、能源、农业和堡垒专精|原版|不强制改定位|比较星球禀赋、既有投资、通勤与改造机会成本|colony_types|
|行星|星域重心、自动化开关和模板、例外与优先级|保留|玩家勾选的自动化与普通帝国 AI 分开|隔离验证二者是否复用同一判断|sector_focuses colony_automation colony_automation_categories colony_automation_exceptions|
|行星|住宅、舒适度、治安、稳定度、空岗与就业压力|判读|以国内民需与可承受性限制动员，首都岗位读数尚在 QA|劳力错配、负住房与资源赤字分组|pop_jobs defines|
|行星|岗位分配、阶层转换、迁居、迁移、增长与组装|保留|不强制转岗、移民或凭空加人口|看新岗位能否吸收合适阶层，不能把空岗都当缺工|pop_jobs pop_categories species_rights|
|行星|区划建造、升级、拆除、取消与项目改选|权重|改变行星矿物预算，记录部分区划的下单、撤单、完工和换主|同种子跟踪反复排队，比较 90 天实际完工率|districts|
|行星|区域规划、槽位解锁、专业化变更|原版|区域完工仅在本轮 QA 记录|测相同区划数量但区域类型不同的岗位回报|zones zone_slots|
|行星|建筑建造、升级、替换、关闭、重启与拆除|权重|原版选建筑，四海追踪部分订单，冲突时放弃归因|检查耗材不足、能源赤字与高额维护|buildings|
|行星|清理障碍、利用稀有矿藏、行星决议与星球改造|原版|未选改造路径或执行决议|估算回本期、可住性及所需科技|deposits decisions terraform|
|行星|巨构选址、多期建造、维修、模块与超频|原版|未指派巨构|长期合金、受袭与舰队补员互斥|megastructures megastructure_modules megastructure_overclock_types|
|探索|科研船指派、勘探、调查、异常、碎片、考古和星界裂隙|判读|边疆机会和研究站可影响预算，未接管扫描和移动|季节性边境关闭与科研船绕路导致情报过期|anomalies archaeological_site_types astral_rifts special_projects|
|探索|首次接触、译解、预超光速观察、启蒙、暴露与渗透|原版|使用已建立通讯等可见前提，不替代首次接触|未通讯与仅发现舰影时禁止直接指认|first_contact observation_station_missions diplomatic_actions|
|探索|文物、遗珍激活、藏品、星界行动与发现奖励|原版|没有直接花费文物或操纵展览|优先记录行动给持续行动带来的资源挤占|artifact_actions relics specimens astral_actions|
|外交|建使馆、召回、改善或恶化关系、侮辱、竞争与解除竞争|判读|受特使、关系、来源、地缘与冷却限制选择问询对象，未接管所有提议|控制被动通知与主动提议的独立频率|diplomatic_actions attitudes|
|外交|开关边境、通行权、绕行援助|行动|危机预警后复核，可对发信方开放本国边境，无保证会自动恢复关闭|核对可达航路和援军是否实际到达|diplomatic_actions bypass|
|外交|商业、互不侵犯、防御、科研、移民与驿站协议的签订及终止|判读|记录商业协议与断约，可信度和信息影响姿态。尚未代签条约|区分主动失信、战争阻断和第三方压力|diplomatic_actions|
|外交|保证或支持独立、秘密效忠、背叛、保护国与代理冲突|原版|缺少正式承诺违约模型，暗中意图保持未知|多方重复博弈测试，区分可疑线索和可归责证据|diplomatic_actions agreement_presets|
|外交|臣服、协商附庸、调整税贡、特化、整合、取消整合与释放|原版|部分路径排除附庸，合同履约尚未估值|按真实负担估值，不把附庸舰容当可调兵力|agreement_terms agreement_term_values agreement_resources specialist_subject_perks specialist_subject_types|
|外交|联邦创立、加入、关联、逐出、离开、法律与类型表决|原版|协作实验尚不含完整联邦决策|测共同威胁消失后盟约能否延续|federation_laws federation_types federation_perks|
|外交|共同体议案、提案、投票、焦点、理事会、帝国与制裁|原版|未代投票|在公共品问题中测搭便车和可信惩罚|galactic_community_actions resolutions galactic_focuses|
|情报|辨别接触、传感器、来源可靠性，处理矛盾和过期|判读|有限记忆、重复消息去重、复查、特使与同一方退避|固定可见输入改变隐藏库存，要求行动不变|intel_categories intel_levels|
|情报|主动问询与答复、拒绝、沉默、试探、后续更正|行动|四海自建 AI 间问询，不占用玩家弹窗。已能影响外交姿态|失败与恶意分开，测误报后恢复信任|events|
|情报|选择建网目标、谍报策略、行动与退出时机|权重|增加选择性建网和搜集情报权重，监听完成与取消|在低预期价值、特使被占、过期案件时撤回额外偏好|ai_espionage espionage_operation_types|
|情报|资产招募、渗透、窃取、诋毁、离间、破坏、叛乱与反制|原版|没有新增高风险行动。完成、暴露与证实归属仍有缺口|对照未察觉、被发现、归属坐实与误判后果|espionage_assets espionage_operation_types|
|战争|索取宣称、战争理由、目标、参战方、宣战与时机|判读|可因已知战争和多线负担转为防卫，未替原版宣战|测强国威吓与弱国抱团，情报不足不自动认定必胜|casus_belli war_goals diplomatic_actions|
|战争|军事动员、合金与消费品调配、战后复产|行动|依据受袭、船厂和实际损失，按政策合法性转产或回调|跟踪战后民需短缺、复产时间与额外造船|policies ai_budget|
|战争|补员、新建与升级舰艇，生物舰与常规舰竞争资源|权重|食品与合金军舰预算、升级预算和部分实际完工回调|测可用泊位、前线距离、舰容、维护费与补员时延|ai_budget ship_sizes|
|战争|舰种与舰容分配，军舰、民船、平台、巨舰及特殊船只上限|判读|跟踪部分损失与产出，原版决定型号数量|固定敌人可见数据，研究编成而不窥探完整设计|ship_sizes ship_categories|
|战争|舰船角色、舰段、武器、护盾、装甲、辅助件与电脑|原版|不修改自动设计器和组件权重|离线比较同成本舰队在版本变化下的交战区间|section_templates component_sets component_templates global_ship_designs|
|战争|舰队编组、目标、路径、封锁、追击、集结、支援、维修、撤退|原版|读取可见敌情与损失，未接管寻路和舰队命令|跟踪出港到抵达，不把通行权当援军|ship_behaviors bypass defines|
|战争|星基地位置、级别、建筑、锚地、船厂和防御模块|判读|检查已知失守、船厂可替代性，不直接指派升级|测港口维修、造舰排队和边境防区覆盖|starbase_levels starbase_buildings starbase_modules starbase_types|
|战争|防御平台、离子炮与基地防护协议|行动|条件允许时设置加固或恢复标准，尚未直接下单造平台|比较同样威胁下军舰和平台机会成本|policies starbase_modules ship_sizes|
|战争|陆军招募、运兵、登陆、轰炸姿态和占领|判读|可响应本土轰炸和失地，原版执行陆战|区分守军、运输风险与占领后果|armies bombardment_stances|
|战争|投降、维持现状、和平提议、战后重建与复仇|判读|记录损失和民需代价，不直接议和|测伤亡上升但战争目标不再可达时的退出|war_goals diplomatic_actions defines|
|特殊|失落与觉醒帝国、掠夺者、大汗、灰蛊、天灾与流浪舰群|判读|普通 AI 只响应特定已知威胁，未改写这些势力本身。不同对象覆盖不齐|分别测不明舰影、通信、真实入侵与撤军|country_types fallen_empires events defines|
|特殊|成为危机、分阶段危机目标、危机奖励与终局项目|保留|没有接管危机本体的成长路线|以预警和协防为主，测试误判与延迟|crisis_paths crisis_levels crisis_objectives menace_perks|
|特殊|雇佣兵、飞地、契约、代打、赞助者与限时服务|原版|不会从劫掠事件反推幕后雇主|区分可靠可用合同和传闻，计算租金到期与维护|patrons defines events|
|特殊|难民收容、援助与危机边境协调|行动|复查收容能力及身份，按条件修改原生政策|对照接收后短缺、错误警报和玩家移交|policies events|
|特殊|蜂群、机械、有机舰、游牧、排外灭绝与特殊起源的替代规则|判读|资格和部分资源路径有区分，普通政策不适用于所有类型|按体制和起源做交叉测试，禁止默认都有固定首都|country_types governments ship_sizes|
|执行|时间脉冲、特殊事件、行动触发、冷却、排队、并发与所有权交接|判读|有年度和月度事件、单一订单归因、超时、换主与失效检查|测试反复撤单、恢复、负面结果去重、帧耗与大地图|on_actions scripted_triggers game_rules script_values inline_scripts scripted_actions|
|执行|难度、原版资源加成与决策能力|判读|沿用原版难度，增加分档记忆与复核能力，无四海资源赠送|同档原版开关对照，不能用跨难度胜率单独证明机制|defines static_modifiers|

## 索引证据和边界

对本机 common、events 的 2,355 个 txt 文本做词法与结构扫描，识别到 102 组目录下的 14,910 条定义、665 项 NAI 参数、10,433 个事件、13,374 个事件选项、233 个政策选项、255 个局势方案、63 个直接经济子计划，以及部分辅助规则和内联结构。共 40,119 行索引，包含模板、同义入口、无法由普通帝国使用的特殊项和非操作型数据。扫描未见编码或花括号错误。未展开脚本模板、未加载 DLC 以穷举可执行性，未检查闭源引擎。不能把条目数理解为独立动作数或全部 AI 行为。

- [按目录统计](groups.csv)与[全部 72 个外交入口和 31 种谍报类型](diplomacy.csv)提供原版标识和人工释义。外交有 16 个定义显式列出 should_ai_propose，11 个列出 ai_acceptance，6 个兼有。仅有界面入口、静态权重为零、硬编码原因或部分资格均可能影响实局。
- 政策选项中 220 项有识别到的显式字段，事件选项中 1,132 项有 ai_chance。通用 weight、触发器、决策权限与上层调用分开记录。例如 ai_budget 下 208 项的 AI 身份来自目录用途，不能因未见 ai_weight 就断言不生效。
- 本机索引生成器仅需 Python 3.9 以上的标准库。以仓库根为工作目录，替换下面的路径，指定独立的输出目录。完整原版索引仅在本地生成，勿提交原版文件或个人数据。

```sh
python3 tools/vanilla_inventory.py "/path/to/Stellaris" "work/inventory"
python3 tools/atlas.py "work/inventory"
node tools/atlas-check.cjs "work/inventory/atlas.html"
```

最后一步为可选的页面逻辑回归，锁定本次 4.6.2 数据规模。直接打开 atlas.html 即可离线筛选。definitions.csv 列出标识、父项、路径和起始行。显式字段列用星号标注嵌套次数。原版相对路径随补丁可能变化。
