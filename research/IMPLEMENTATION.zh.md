# 四海 AI 的 65 项需求如何落到《群星》脚本

[65 项验收条件](ACCEPTANCE.zh.md) · [0.38.0 供应复核与外交证据](INTEGRATION-0380.zh.md) · [0.37.0 生产前置条件](INTEGRATION-0370.zh.md) · [0.36.0 三层架构图](INTEGRATION-0360.zh.md) · [0.35.0 七档仲裁](INTEGRATION-0350.zh.md) · [0.34.0 危机优先级](INTEGRATION-0340.zh.md) · [0.33.0 预算与执行](INTEGRATION-0330.zh.md) · [0.32.0 战略复议](INTEGRATION-0320.zh.md) · [0.31.0 执行反馈](INTEGRATION-0310.zh.md) · [0.30.0 五态仲裁](INTEGRATION-0300.zh.md) · [0.29.0 项目保护与复查](INTEGRATION-0290.zh.md) · [0.28.50 战略与行动](INTEGRATION-02850.zh.md) · [0.28.49 情报复核](INTEGRATION-02849.zh.md) · [0.28.48 长期方向与复议](INTEGRATION-02848.zh.md) · [0.28.47 就业、殖民与飞升](INTEGRATION-02847.zh.md) · [0.28.46 财政预警与主力留守](INTEGRATION-02846.zh.md) · [0.28.45 秘密备战与误判](INTEGRATION-02845.zh.md)仅静态检查。

[0.28.44 决策角色](INTEGRATION-02844.zh.md)仅静态检查。

[0.28.43 战后邻国](INTEGRATION-02843.zh.md)仅静态检查。

[0.28.42 岗位复查](INTEGRATION-02842.zh.md)仅静态检查。

[0.28.41 战时开发记录](INTEGRATION-02841.zh.md)仅静态检查。

[0.28.40 记录](INTEGRATION-02840.zh.md)区分方向选择和共同宿敌下的撤使试探。

[0.28.39 实测](INTEGRATION-02839.zh.md)记录上版隔离续局，分离建国、附庸与进入太空的细分行为尚待观察。

[0.28.38 实测](INTEGRATION-02838.zh.md)区分新局实测与通行风险与对象记忆的静态检查。

[0.28.37 实测](INTEGRATION-02837.zh.md)区分新局实测与通行、首次接触规则的静态检查。

[0.28.36 实测](INTEGRATION-02836.zh.md)记录国民理念对应的可选方向、实际选择与勘测核验。

[0.28.35 实测](INTEGRATION-02835.zh.md)记录国家方向、建筑复查与勘测位置判断。

[0.28.34 实测](INTEGRATION-02834.zh.md)记录三类本国条件和建筑失败。未验证连续两轮选择。

[0.28.33 实测](INTEGRATION-02833.zh.md)记录同一批帝国改变方向、贸易政策切换与收支复查。旧局升级仍未验证。

[0.28.32 实测](INTEGRATION-02832.zh.md)记录四种自主方向和勘测报错。[文明差异和开发顺序](CIVILIZATIONS.zh.md)列出验收要求。

[0.28.31 加载未通过](INTEGRATION-02831.zh.md)。涉及国家优先事项、通行权、星球就业与复核。主菜单正常退出，未验收局内表现。

按 [需求原表](requirements.psv) 编号。[M4](LIVE-M4.zh.md)只测了修订前的 `f40001b`。0.26.0 朋友包修正一处旧情报调用，[0.27.0](INTEGRATION-027.zh.md)、[0.27.1](INTELLIGENCE-0271.zh.md) 和 [0.27.2](DEVELOPMENT-0272.zh.md) 的变化尚未进游戏。“实测片段”只代表已观察到的局部现象。参见[改动清单](../CURRENT.zh.md)和[任务书](../GOAL.zh.md)。

## 0.28.30 增补　[仅静态检查]

[调查、保密与通行权](INTEGRATION-02830.zh.md)列出经费条件、观察窗口和限制。下表只记录本版变化。

| 需求 | 可核对的行为 | 仍需验证 |
|---|---|---|
| 05、07、09、13、29、49 | [评估影响力](../mod/sihai/common/scripted_triggers/sihai_funding.txt)，[核对情报和特使](../mod/sihai/common/scripted_triggers/sihai_network.txt)。仅在[行动完成](../mod/sihai/events/sihai_security.txt)且[复查仍看不清](../mod/sihai/events/sihai_field.txt)时新增无果记录 | 区分预算资格、实际行动和报告。比较低渗透上限、未拨款、取消和完成 |
| 25、30、31、32、39、54 | [国内防范](../mod/sihai/common/scripted_triggers/sihai_safeguard.txt)接纳两类旧案。[本方遇到勒索](../mod/sihai/common/scripted_effects/sihai_incident.txt)暂停同一方向调查。[撤回通行权](../mod/sihai/events/sihai_strategy.txt)先考虑商约记录 | 核对双方观点方向、反制、财政和政策，排除错把被勒索当成对方派间谍的证据 |

## 0.28.29 增补　[仅静态检查]

[矿物回信与消费品政策](INTEGRATION-02829.zh.md)区分原版文件依据、四海的决策与后续观察。

| 需求 | 可核对的行为 | 仍需验证 |
|---|---|---|
| 07、09、11、24–27、31、54 | [发信时记录经济实力](../mod/sihai/common/scripted_effects/sihai.txt)，[通信条件](../mod/sihai/common/scripted_triggers/sihai_source.txt)区分双方。[第 62 天](../mod/sihai/events/sihai_choice.txt)按买方判断重看旧消息 | 只改变一方隐藏状态，确认另一方既有消息和决策不受影响。核对更正、延后、缺报和玩家免计 |
| 13、34–37、40、49 | [政策条件](../mod/sihai/common/scripted_triggers/sihai_supply.txt)和[机会成本](../mod/sihai/common/scripted_effects/sihai_supply.txt)允许有来源的电脑在冷却结束后改回默认。确认收入后可重新考虑[工厂分工](../mod/sihai/common/scripted_triggers/sihai_workforce.txt)和[升级](../mod/sihai/common/scripted_triggers/sihai_capacity.txt) | 财政复查、政策持续时间、岗位与实际产量、行动抢占和回退 |

## 0.28.28 增补　[仅静态检查]

[防御战求援与参战观察](INTEGRATION-02828.zh.md)仍需核对原版舰队是否接受移动指令。

| 需求 | 可核对的行为 | 仍需验证 |
|---|---|---|
| 07、12、27、32、33、54 | [来信和发信](../mod/sihai/events/sihai_aid.txt)要求同一场共同防御战。人类可以拒绝和静音。盟友自己检查视野、关系与通行 | 15 天答复、控制权变化与旧约中断时的撤销 |
| 11、42、45、47、53、55 | [电脑选舰](../mod/sihai/common/scripted_triggers/sihai_sortie.txt)核对本土守备和感知到的敌舰实力。[一次移动](../mod/sihai/common/scripted_effects/sihai_aid.txt)不强制战斗 | 调度冲突、移动的实际执行、离开和到达的先后、开销 |
| 12、47、49、60 | [参战证据](../mod/sihai/common/scripted_triggers/sihai_aid.txt)区分应约、出发、抵达和亲见同一敌方的交战 | 游戏中战斗双方的顺序、归因、过期、读档与回退 |

## 0.28.27 增补　[仅静态检查]

[从商业伙伴回答到国内用工](INTEGRATION-02827.zh.md)保留第 37、60 项未通过状态。

| 需求 | 可核对的行为 | 仍需验证 |
|---|---|---|
| 5、13、24–27、54 | [玩家的矿物答复](../mod/sihai/events/sihai_minerals.txt)可进入第 91 天复核。[电脑帝国回信](../mod/sihai/common/scripted_effects/sihai_source.txt)同时核对双方履约机会。最低两档允许依据本轮确认考虑合作 | 旧信、十种语言下的选项、实际信用变化、断约重签 |
| 14、20、35、37、40、49 | [国内处理](../mod/sihai/common/scripted_effects/sihai_extraction.txt)按空岗和扩建可行性筛选。[延后复查](../mod/sihai/events/sihai_extraction.txt)确认同一矿区建成后才考虑安排人手 | 订单、岗位流动、矿物净收入和以后的选择 |

## 0.28.26 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 07、09、23、25、49 | [玩家通报](../mod/sihai/events/sihai_dispatch.txt)由接收者在自己的已知关系中比对交战国。[先遭袭](../mod/sihai/events/sihai_attack.txt)时只保留最多 30 天的核对机会。[本国舰队被毁](../mod/sihai/events/sihai_external.txt)才能更新历史 | 危机方是否出现在收件人的关系列表，舰队销毁时能否读取所有权与控制权 |
| 27、28、31、47、54 | 选出盟友才开始玩家预警冷却。月度检查受询国。转述[送达和回复](../mod/sihai/events/sihai_bulletin.txt)重新检查[原始通道](../mod/sihai/common/scripted_triggers/sihai_bulletin.txt) | 两次检查间短暂断盟又恢复可能漏过。没有传送坐标、舰队编成或玩家视野 |
| 05、11、34、36、43 | 准将起，[战舰完工](../mod/sihai/events/sihai_dispatch.txt)与舰容、净收入决定是否缩减[额外造舰偏好](../mod/sihai/common/scripted_triggers/sihai_dispatch.txt) | 无法判断订单与简报的因果关系，未测实际预算份额 |
| 60 | 对照 29 份历史输入，新增[参数与权重混用检查](../tools/check_loading.py) | 启动、自然事件、不同地图和回退须分项实测 |

[原版依据与验收步骤](INTEGRATION-02826.zh.md)

## 0.28.25 增补　[仅静态检查]

| 需求 | 本次改动 | 尚未核实 |
|---|---|---|
| 05、07、09、11、46 | [主攻战败](../mod/sihai/events/sihai_strategy.txt)核实战役双方、四类目标及进攻方整体厌战度。[后续宣称预算](../mod/sihai/common/scripted_triggers/sihai_mandate.txt)受政策、已知政体、当前经济和船用物资约束 | 战败时可用的战争信息、原版宣称执行、停战后实际选择 |
| 15、18、27、34、49 | [审议资格](../mod/sihai/common/scripted_triggers/sihai_peace.txt)、[本届和后续复议](../mod/sihai/events/sihai_peace.txt)、[政策变更](../mod/sihai/common/scripted_effects/sihai_peace.txt)区分企业与派系授权、近期压力和远期实力 | 政策读回时机、原版自行改变政策、与战后军工安排冲突 |
| 09、31、32、54 | [直接受害](../mod/sihai/common/scripted_effects/sihai_grievance.txt)可认出非主战国。[发信](../mod/sihai/common/scripted_triggers/sihai_player.txt)和[送达](../mod/sihai/events/sihai_player.txt)检查是否仍需开境。[AI 新承诺](../mod/sihai/events/sihai_accord.txt)也要考虑自身积怨 | 连续受害无法逐次区分，玩家提前开境、已承诺及取消时机需实测 |
| 60 | 与 28 份历史输入对照，保留上一版 282 个事件及旧的延迟入口 | 玩家旧局接续、读写、回退及退出未测 |

[原版依据、复议条件及验收办法](INTEGRATION-02825.zh.md)

## 0.28.24 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 05、07、09、13、29 | [年初所选对象](../mod/sihai/common/scripted_effects/sihai_attention.txt)的情报区间与 60 天后的读数比较。[延迟决定](../mod/sihai/events/sihai_security.txt)发生在再过 95 天，届时须有明确的舰力情报才能比较强弱 | 不同来源叠加、缺报、消息变化、等待后改变实际行动 |
| 12、15、18、27 | [审批](../mod/sihai/common/scripted_triggers/sihai_observer.txt)区分议会制度、暗影议会、执政者派系支持和和平主义。延后授权须核对同一统治者，重新检查边境、预算与人手 | 真实换届、派系变化、边境舰队移动和原版特使竞争 |
| 29、30、49、55、60 | [人手判断](../mod/sihai/common/scripted_triggers/sihai_field.txt)与[无收获记录](../mod/sihai/events/sihai_field.txt)分开。[政治暴露](../mod/sihai/common/scripted_effects/sihai_incident.txt)只关闭同对象的调查增量。等待结果按对象保留三年 | 原版行动能否实际发生、双边暴露的覆盖率、大图开销、旧局接续与退出 |

[来源、限制和复核步骤](INTEGRATION-02824.zh.md)

## 0.28.23 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 05、24、25、26 | [矿物报告](../mod/sihai/common/scripted_triggers/sihai_minerals.txt)核对收支、时效、来源和争议。[初次回信](../mod/sihai/events/sihai_strategy.txt)使用本国的[四个月库存估计](../mod/sihai/common/scripted_effects/sihai_quotes.txt) | 同月内收支变化、按资源判断等待、失联和订正 |
| 27、34、35 | [本地市场复查](../mod/sihai/events/sihai_quotes.txt)只在新询价后安排一次。矿物求助冷却不能单独延长[建设侧重](../mod/sihai/common/ai_budget/sihai_context.txt) | 市场是否有可买项目、真实预算分配、年度计划 |
| 49、54、55、60 | [贸易支出](../mod/sihai/common/ai_budget/sihai_strategy.txt)仅参考对应物资的记录。无额外询问，无玩家仓库读取，保留旧复查入口 | 实际成交、长期影响、旧局及退出 |

[逐项复核、已知限制和待测场景](INTEGRATION-02823.zh.md)

## 0.28.22 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 05、20、35、37 | [常规选址](../mod/sihai/common/scripted_effects/sihai_strategy.txt)为第 3–6 档常规非格式塔帝国让出矿业决策。[劳力筛选](../mod/sihai/common/scripted_triggers/sihai_employment.txt)保留同星、适居和能任职的要求，接受少量剩余矿工空岗 | 多资源同时短缺、在职人口变化与原版实际排队 |
| 27、34、40、49 | [第 504 天](../mod/sihai/events/sihai_extraction.txt)核实净增、定位和在建情况。[原版就业重评](../mod/sihai/common/scripted_effects/sihai_employment.txt)沿用全国行动间隔。第 540 天仍统一记录成效。[普通建设](../mod/sihai/common/scripted_effects/sihai_orders.txt)在结算时排除该专项矿区 | 订单移出、建成顺序、岗位异动、首都后续复议及预算取舍 |
| 54、55、60 | 原所有权、控制权、已登记 AI 和同一项目缺一不可。每个新项目多一个定时检查，不添加月度全图遍历 | 战争、接管、转让、长期负担、旧局读写与正常退出 |

[证据与实机验收条件](INTEGRATION-02822.zh.md)

## 0.28.21 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 05、07、09、25、31、54 | [签约后双边观察](../mod/sihai/events/sihai_bonds.txt)按同一对象和协定类型核对本国的[原版评价变化](../mod/sihai/common/scripted_effects/sihai_bonds.txt)，影响询价、答复和通行。按两次分开的合作[重建信用](../mod/sihai/common/scripted_effects/sihai_reputation.txt) | 引擎实际记在哪一方、快速重签、玩家提供消息、跨年检查和时限 |
| 15、24、30、32、33 | [安全协定中止](../mod/sihai/common/scripted_triggers/sihai_bonds.txt)配合额外理由触发[特使复议](../mod/sihai/common/scripted_triggers/sihai_envoy.txt)。沿用原有授权、停战保护和同人复核。受索地者失去对索地方的合作加权 | 议会否决、原版重新派遣、公开通知和实际通行邀请频率 |
| 27、55、60 | 年度抽查只在有观察中的协议时遍历本国关系。商业复核去重。复联和接管清理来源。无旧证据时不推断历史 | 大图长期用时、同日顺序、跨版本读写和回退 |

[实现依据和验收条件](INTEGRATION-02821.zh.md)

## 0.28.20 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 05、07–09、11、14、24、25、49 | [询问选择](../mod/sihai/common/scripted_effects/sihai.txt)按[过期印象](../mod/sihai/common/scripted_triggers/sihai_estimate.txt)微调合法对象的权重。只在安排询问且经济实力可见时[记录新方向](../mod/sihai/common/scripted_effects/sihai_estimate.txt) | 原版过期状态、询问选择改变、旧印象被推翻、企业和亲外帝国的延续 |
| 06、10、12、13、29、42、55 | [边境复查](../mod/sihai/events/sihai_local.txt)核对可见军舰、附近巡逻舰和旧记录，影响[造舰优先级](../mod/sihai/common/ai_budget/sihai_defense.txt)。[425、426](../mod/sihai/events/sihai_vigilance.txt)收回失去依据的偏好 | 不同邻国、跨国签约、实际资源分配、政策冷却、已付订单和复查耗时 |
| 43、45、54、60 | [编队选择](../mod/sihai/events/sihai_strategy.txt)比较同一交战方当前可见的相对舰力。[接管与复联](../mod/sihai/common/scripted_effects/sihai_age.txt)清理双边观察 | 传入对象、编队选择、旧局和接管 |

[证据和验收条件](INTEGRATION-02820.zh.md)

## 0.28.19 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 06、20、35、52、54、55 | [短缺复查](../mod/sihai/events/sihai_strategy.txt)与[采矿复查](../mod/sihai/events/sihai_extraction.txt)共用[一次本地重评](../mod/sihai/common/scripted_effects/sihai_employment.txt)。只在同一颗自有星球有目标空岗和合适人手时让原版重算就业 | 是否增员、损失其他岗位、满员时开销及接管 |
| 37、40、49、60 | [首个矿区条件](../mod/sihai/common/scripted_triggers/sihai_extraction.txt)、[选址](../mod/sihai/common/scripted_effects/sihai_extraction.txt)、[排队](../mod/sihai/events/sihai_orders.txt)与[完工后的经验](../mod/sihai/common/scripted_effects/sihai_development.txt)分别核对 | 付费订单、净增长、经验是否改变下一次选择、旧局和退出 |

[条件和验收反例](INTEGRATION-02819.zh.md)

## 0.28.18 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 05、07、08、14、49 | [421 至 424](../mod/sihai/events/sihai_encounters.txt)只记本方观察的项目。[161](../mod/sihai/events/sihai_frontier.txt)分开一般与接触中遇袭。[199](../mod/sihai/events/sihai_stakes.txt)两位签约国分别处理自己的经验 | 原版项目起止回调、候选时间、反复接触、战争和文明差异 |
| 13、22、27、54、60 | [142](../mod/sihai/events/sihai_accord.txt)在既有审议中比较接触政策、通行或研究。新接触经历只改变 AI 的后续选择，保持其他参与者的决定、旧事件入口和政策冷却 | 原版实际政策、冷却后复议、接管、旧项目读档和行为频率 |

[条件和验收反例](INTEGRATION-02818.zh.md)

## 0.28.17 增补　[仅静态检查]

| 需求 | 实现 | 尚未核实 |
|---|---|---|
| 54、60、62 | [首都星球决议](../mod/sihai/common/decisions/sihai_inbox.txt)通过[身份和原版进度检查](../mod/sihai/common/scripted_triggers/sihai_player.txt)后，打开[通信设置](../mod/sihai/events/sihai_inbox.txt)。420 只解除玩家选择的一类静音 | 显示、点击、转手、旧档、原版时间线 |
| 61、62、63 | [备用内容包与工坊草稿](../tools/package_workshop.py)从当前本地安装包导出。前者不带描述文件，后者只保留内层文件 | Windows 导入、工坊订阅和自动更新、回退、稳定性 |

[实际检查与复测条件](INTEGRATION-02817.zh.md)

## 0.28.16 增补　[仅静态检查]

| 对应需求 | 实际脚本 | 仍需验证 |
|---|---|---|
| 07、35、38、40 | 156 观测已勘测且可到达的星系，157 排除裂隙，419 次日复查目标矿物与归属。40 至 43 同步核对控制权和视野 | 拨款、真实站点、不同资源、转手与失联 |
| 37、56、57、58、60 | 独立观察工具区分初始成员、行星建设和岗位。重读三组既有隔离日志。复核行星和星界裂隙两种来源 | 观察工具尚未实机加载，多种子、晚期性能和旧档未验证 |

[处理顺序和限制](INTEGRATION-02816.zh.md) · [六次旧实机对照](../experiments/observatory/README.md)

## 0.28.15 增补　[仅静态检查]

| 对应需求 | 实际脚本 | 仍需验证 |
|---|---|---|
| 04、05、15 | 原版难度引用核查，盟友评估玩家战报时，按难度和制度区分一般交往、近期预警和以前亲历的战损 | 各档实值、实际预算、低难度保护 |
| 07、09、13、25、27、28 | 33、410、411、417、418 复核消息时效，仅询问一位电脑盟友，收信才考虑。沉默不归责 | 回信是否按期入账、错过、失联和冷却 |
| 43、49、54、60 | 31 在中断前核对已评估的玩家简报，412 仍负责到期清理。没有追溯旧局的战损 | 战损回调的舰队对象、玩家通知、旧档与回退 |

[时间、依据和复核步骤](INTEGRATION-02815.zh.md)

## 0.28.14 增补　[仅静态检查]

| 对应需求 | 实际脚本 | 仍需验证 |
|---|---|---|
| 05、07、09、13、35、37 | 3、6 和 market 按本国收支、等待期限与矿区候选分流。预算重新检查合法性和报价 | 实际预算分配、市场订单、矿区选址 |
| 24–27、31、49 | 4、5、15、120、228、416 与 source 分开历史信誉、本次确认和明确约定。接收方忙时按剩余时间选择一次复查 | 失约的真实发生率、长期信用修复、超时和中断 |
| 54、56、60 | 183、196、197、304、305、311、313 的回执与失效保护。旧记录独立复核 | 游戏内窗口、旧档与退出 |

[计时依据、旧实测和复核步骤](INTEGRATION-02814.zh.md)

## 0.28.13 增补　[仅静态检查]

| 对应需求 | 实际脚本 | 仍需验证 |
|---|---|---|
| 20 | workforce、extraction 条件按岗位核对 9 项矿业、6 项工业和 8 项科研特质 | 同一人口组能否任职，特质是否生效，最终选址和就业 |
| 37、40 | 330、331、332、60、61、394、395、232 区分定位、行星预算、建设和就业 | 采掘首都的两种起点，实际订单与净新增矿工，旧 S 组仍未通过 |
| 60 | 保留旧存档的已切换标记和原事件入口 | 不同阶段的旧档读取与回退 |

[本版改动和历史对照](INTEGRATION-02813.zh.md)

## 0.28.12 增补　[仅静态检查]

| 对应需求 | 实际脚本 | 仍需验证 |
|---|---|---|
| 05、12、29、47 | 11、216–220、340 与新增 calibration 文件处理旧军情、交战和协防观察 | 重新获知情报、战斗对象是否仍存在、真实行动 |
| 13、24、31、35 | 4、10、15、attention 和 account 读取本国过往选择及短缺安排 | 冷却能否允许同一对手再次询问，实际交易是否变化 |
| 33、34、38–41、46、49、50 | 125、127、129–138、243、350、414、415 与 account 记录旧案、进展、本国产出和下次选择 | 产出与计划的关系，政策落实、同局分化及长期代价 |

[对照、边界与验收步骤](INTEGRATION-02812.zh.md)

## 0.28.11 增补　[仅静态检查]

| 对应需求 | 游戏脚本 | 仍待验证 |
|---|---|---|
| 24、26、27、28、32、54 | 238、303、304、305、311、313、408 各自判断撤回，只删除当封待答记录。413 清理新选国家的待答资格。 | 打开时改选、倒计时、旧档已有弹窗、失效与答复同日发生 |
| 29 | 调查经费交回原版时同时复核本国影响力和自有间谍网等级。 | 共享预算的实际分配、原版是否行动 |
| 58、60 | 将原版条件调用纳入深度检查，区分命令用途和执行对象，升级检查新增 0.28.10。 | 脚本加载、原版保留对象、存读档与回退 |

[证据、留项和检查步骤](INTEGRATION-02811.zh.md)

## 0.28.10 增补　[仅静态检查]

| 对应需求 | 游戏脚本 | 仍待验证 |
|---|---|---|
| 07、15、23、25–28、32 | 舰队损毁 407，玩家选择 408，单一盟友接收 409，短期决定 410–411，亲历后更新 412，玩家重选失效 413。 | 舰队被摧毁时的有效对象、通信条件、选择窗口、回复、实际造舰与战时开销 |
| 24–28、35 | 33、203、205、206–207 检查投递链。184–185、196–197、316–317 结束失效报价，材料和民需复用同一预算条件。 | 短时断约又续约、失联、冷却和需求变化 |
| 07–09、29–30 | 取消调查后短期只查曝光。被动等待使用旧军力估计时恢复原有时效判断。 | 外交修正出现时点、延迟事件顺序、军事情报是否自然刷新 |

[证据与实测计划](INTEGRATION-02810.zh.md)

## 0.28.9 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 07、43、44、49 | 186、187 核对交战双方与战争，188、189 看部件。404、405 在交战时确认同一艘船，406 汇总一次双方损失。 | 舰船被击毁后能否读取所有权、舰队、传感器和部件，预算是否改变实际订单 |
| 45、46 | 401 检查改装命令，284 区分同舰完工与其他舰完工。283 在战后补舰预算结束后仍可记录下水。 | 旧设计与目标报价、不同船厂和慢速大舰，转入新战争后的取消时机 |
| 46、60 | 8 和 128 重查原战争的敌方身份，225 出现另一项学说变更时停止归因。保留旧事件入口。 | 多线战争顺序、旧局续跑与回退 |

[文件、依据和限制](INTEGRATION-0289.zh.md)

## 0.28.8 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 05、07、15、27、30、49 | 168 在年度复查中选择本国改善关系特使。396 重新核对双方和同一人，397 查结果并通知玩家，398 观察调任或闲置。 | 特使作用域、冷却、实际派遣、玩家通知、是否改变后续取舍 |
| 09、25、31、32 | 原先已开放的一方也能在 191、192 观察晚到的互惠。237 允许在清洗记录消失又出现后重新认识这一情况。主动战败不会自动取消旧和解。 | 中断、过期与同一对象识别，原版态度的实际持续时间 |
| 33、40、41、48 | 177、178 观察已知伙伴的共同体表决。399 处理否决，400 清理旧会情况，136、138 区分企业专项。 | 提案、表决和预算的时序，改组时的归属，实际成效 |

[原版依据、限制及静态检查](INTEGRATION-0288.zh.md)

## 0.28.7 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 20、35、36 | 工厂与铸造选择实际职业，工匠按当地采珠、催化规则检查原料。261 统计可上岗的待业人口。 | 不同人口组的资格和实际消耗，升级后谁会入职 |
| 22、37、40 | 330–332 检查首都的规模、工人和矿业扩建余地。60、61、394、395 分别跟踪订单。232 复查就业、区划和首都定位。 | 原版是否保留定位，是否出现可归因的订单、就业和产出差异 |
| 60 | 保留旧延迟入口，无入队记录时不推定新矿区由四海促成。 | 旧存档加载、另存、再读及安全回退 |

[原版依据和复核命令](INTEGRATION-0287.zh.md)

## 0.28.6 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 05、07、29、30 | 比较等待与主动行动，区分抓获、栽赃和本方要挟风险。观察到舰力后仍可接收同一行动的后续回执。 | 渗透时效、实际成本、取消、迟到回执及是否调整决策 |
| 15、32、39、40 | 169 边境撤权后通知相关玩家。391–393 考虑“计算技术”研究，按制度复议，核对后续加密进展。 | 挑拨事件选项、政策方向、实际科技和玩家通知 |
| 36、42 | 军工决策来源维持至政策中断。舰力反转时区分其他仍有效的防务来源。 | 长期战后复员、多个对象及实际造舰 |

[事件、原版依据和复核命令](INTEGRATION-0286.zh.md)

## 0.28.5 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 24、25、27、35 | 六类答复复查对象和时限。收到物资来信的确认后，供应方才有资格回访。重复解约仍会清掉旧消息。 | 跨月答复、断联重签、失效选项与自然超时 |
| 31、32、54 | 玩家接管触发 389，保留月检。390 在提议国复核玩家答复，双方兑现及回访按原角色核对。 | 各接管途径是否触发、回访窗口、开境与好感 |
| 43、60 | 学说复查需识别原战争。核对八个历史版本的排队声明、事件类型与对象写法。 | 同一对手多场战争、实际读档、再保存与回退 |

[逐项依据与待验收场景](INTEGRATION-0285.zh.md)

## 0.28.4 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 07、21、38、39、49 | 380–386 派任已有闲置科学家，按同一舰队和科学家复核，已勘测矿藏影响扩张。290–292 增加三项机械飞升议程 | 实际空缺、回调、换人、预算、冷却与议程进度 |
| 22、38、40 | 243、350–354 核对原前哨与原殖民地，用当前民生状态决定是否追加投入 | 建成时机、所有权变化和实际施工 |
| 23、42、43 | 32 区分已知受袭来源，按本土可见性、星门或交战资格决定舰船预算 | 通信可达性、多线战争及补舰结果 |
| 54、55、58、60 | 增加原版接口名称检查，核对 0.28.3 事件与延迟入口 | 游戏加载、实际开销、跨版本读档和回退 |

[本次依据与验收步骤](INTEGRATION-0284.zh.md)

## 0.28.3 增补　[仅静态检查]

| 对应需求 | 进入游戏脚本的改动 | 仍待验证 |
|---|---|---|
| 12、13、24、26、27、35、42 | 10、11 和 165、166 决定年度优先级。183 收到供方肯定答复后才安排 195，拒绝披露只限制矿物再询 | 持续短缺的次年复查、未送达和玩家选择 |
| 20、37、40 | 330–332、232 按岗位及人口选址、申请预算并复核 | 矿工、区划和净收入的真实变化。37 仍未通过 |
| 12、43、47、48 | 340 与 216–218 记录同战场损失。223、224 及后续学说观察核对同一场战争 | 受损舰队在事件中的可见性、同一战争和援军贡献 |
| 01–04、60 | 复核 13 个难度修正及一个脚本值，扩大旧事件检查范围 | 同名定义覆盖顺序和跨版本读档 |

[触发条件、文件和实测计划](INTEGRATION-0283.zh.md)

## 0.28.2 增补　[仅静态检查]

| 对应需求 | 修改 | 仍待验收 |
|---|---|---|
| 07、24–27、31、35、54 | 矿物来信、答复后复核及回执，三种现有物资的来源与预算复核 | 玩家消息、限频、断约、实际政策和交易开支 |
| 06、07、29、30、42、54 | 玩家作为观察对象、特使争用、网络期限、暴露记录 | 原版选人、行动及取消时的真实来源 |
| 05、08、11、14、42、46、49 | 三类相对国力跨期比较，年度提案和紧急防务分别取舍 | 趋势误判、触发频率和实际投资 |
| 58、60、61、62 | 0.26 至 0.28.1 历史入口对照和独立目录打包 | 旧档加载、推进、重载与回退 |

[0.28.2 条件及脚本说明](INTEGRATION-0282.zh.md) · [历史实机问题](STEAM-028.zh.md)

## 0.28.0 新局与旧局追加项

[条件、时限和局限](INTEGRATION-028.zh.md) · [更新保护](../UPDATING.zh.md) · [实机验收清单](ACCEPTANCE-028.zh.md)。以下规则均未实机验证，保留旧版测试结论。新局入口位于 E 的 1，旧局经 307 只接续有效旧标记。

|对应需求|新增文件组|实际作用|
|---|---|---|
|05、08、10–11、14–18、34、48–50|mandate|派系复议、重新估计风险、争夺前复查经济与军力|
|09、42、46、54|peace|同一主要对手 12 年战果，结算消息、停战条件和再观察|
|09、14、16、18、49|grievance|分开受辱、入侵、世界重创、同族遭遇及交涉|
|25、27–32、47、54|player、warning|人类玩家参与通行、询问、更正、预警和协防|
|54、58、60、62|upgrade|已有 0.26.0 用户的旧战役接续及一次通知|
|20、35、37、40|capacity|工业或研究设施二级升级所需的行星类资源倾向|
|25、27、30、31|reputation|重复交往、对等通行、补报信用、恢复和撤权意愿|
|33、41|capital|企业计划中额外影响力取舍|
|22、38|settlement|殖民、前哨、居住站和已有科研枢纽升级|
|39|council|四项原版内阁议程的选择与读回|
|45–46|refit|离战后改装、补舰或暂缓|

## 怎样从需求追到代码

表内文件名可以点击，均在 `mod/sihai/` 下。前缀表示目录，点后为 `sihai_名称.txt` 的名称，单独一个字母表示该目录下的 `sihai.txt`。例如 `T.plan` 指 `common/scripted_triggers/sihai_plan.txt`。事件号统一补上 `sihaiwater.`。同一行列主要入口，其他调用可按符号继续查找。

|前缀|目录|用途|
|---|---|---|
|O、E|`common/on_actions/`、`events/`|将游戏回调接入事件，按国家、对象和时间派发|
|T、F|`common/scripted_triggers/`、`common/scripted_effects/`|判断是否允许，再执行动作、写入记忆或复核|
|B、P|`common/ai_budget/`、`common/economic_plans/`|影响支出权重和生产重点，订单仍由原版选择|
|N、A|`common/ai_espionage/spynetworks/`、`common/ai_espionage/operations/`|调整建网和行动选择权重|
|R|`common/opinion_modifiers/`|履约和单向通行影响提议者的好感|
|M|`common/message_types/`|通知类型。十种语言文本位于 [localisation/](../mod/sihai/localisation/)|
|D、V|`common/static_modifiers/`、`common/script_values/`|全局定义，与开局登记分开生效|

**以缺矿为例。** 看 24 的库存和收入门槛，再看 25 的信源记录。若补报到达时正在冷却，26 会安排稍后复查。验收时要分别核对收到消息、复查时仍缺矿、政策是否改变和实际交易。只有前两项时，无法证明经济结果。文中的标记和日志通常供排查，玩家界面未必可见。研究工具、离线模型和历史报告均不参与游戏执行。

## 难度与公平

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|01 启用四海后取消常规 AI 的原版加成|待实测|[D.difficulty](../mod/sihai/common/static_modifiers/sihai_difficulty.txt)|`difficulty_captain` 至 `difficulty_grand_admiral` 清空四档普通 AI 修正，少尉原已为空|逐档比产出、舰容、维护、稳定，核对缩放、附庸与覆盖顺序|
|02 取消低难度玩家额外优待|待实测|[D.difficulty](../mod/sihai/common/static_modifiers/sihai_difficulty.txt) [V.difficulty](../mod/sihai/common/script_values/sihai_difficulty.txt)|`difficulty_civilian_player` 和 `difficulty_cadet_player` 置空，`ideological_strength_difficulty_bonus` 的 `base` 置零|实测低档玩家数值和首联，复核同名警告|
|03 取消非玩家特殊势力的难度战斗修正|待实测|[D.difficulty](../mod/sihai/common/static_modifiers/sihai_difficulty.txt)|`difficulty_ensign_npc` 起五档及两项 `voidworm_scaling_difficulty_*` 置空，低档虚空虫可能变强|核对受影响对象和舰船数值，危机强度保留独立设置|
|04 排查其他原版难度差异|部分|[D.difficulty](../mod/sihai/common/static_modifiers/sihai_difficulty.txt) [V.difficulty](../mod/sihai/common/script_values/sihai_difficulty.txt)|只处理上述命名项，赤字、叛乱、起源与特殊剧情分支继续走原版|逐项区分难度补偿和剧情规则，低档局势缓冲仍在|
|05 用决策机制区分 0–6 档|部分|[T.accord](../mod/sihai/common/scripted_triggers/sihai_accord.txt) [F.military](../mod/sihai/common/scripted_effects/sihai_military.txt) [F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt) [F.outlook](../mod/sihai/common/scripted_effects/sihai_outlook.txt)|`is_difficulty` > 2 开放更多调查与学习，> 3 可记军力反转，> 4 可记恶化。局势记忆的延续、按产品判断供应稳定性和战报反馈也受难度控制。|同种子逐档比较 0–6 档的判断、误判与代价|
|06 不给额外资源、视野或手速|部分|[T](../mod/sihai/common/scripted_triggers/sihai.txt) [F.source](../mod/sihai/common/scripted_effects/sihai_source.txt) [B](../mod/sihai/common/ai_budget/sihai.txt)|`sh_free` 检查操作间隔，`sh_pace` 限制再次行动，`sihai_buffer` 调节支出，未直接赠资源或视野|统计同日并发和原版自动指令|

## 主观认知

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|07 只用本国可见信息，未知保留未知|部分|[F.military](../mod/sihai/common/scripted_effects/sihai_military.txt) [T.arsenal](../mod/sihai/common/scripted_triggers/sihai_arsenal.txt) [T.landscape](../mod/sihai/common/scripted_triggers/sihai_landscape.txt)|`has_intel` 允许后才读 `relative_fleet`，`sh_arsenal_observable` 和 `sh_known_ore` 限制观察范围|换主、失联、过期和隐藏库存变化仍须逐动作核查|
|08 文明对环境形成不同先验并允许误判|部分|[T.age](../mod/sihai/common/scripted_triggers/sihai_age.txt) [F.age](../mod/sihai/common/scripted_effects/sihai_age.txt) [F.strategy](../mod/sihai/common/scripted_effects/sihai_strategy.txt) [F.outlook](../mod/sihai/common/scripted_effects/sihai_outlook.txt)|`sh_date_assessment` 给旧判断标时，`sh_refresh_outlook` 更新预期，`sh_check_instead` 影响是否重查。现按当下普通、极端和绝对亲外或排外程度修正先验。|观察误判如何纠正、等待错过哪些机会|
|09 用有限记忆代替保存全部历史|实测片段|[E](../mod/sihai/events/sihai.txt) [F.memory](../mod/sihai/common/scripted_effects/sihai_memory.txt) [F.reciprocity](../mod/sihai/common/scripted_effects/sihai_reciprocity.txt) [F.quotes](../mod/sihai/common/scripted_effects/sihai_quotes.txt)|事件 2 以 `sh_repeat@from` 去重 90 天，`sh_late_return` 记录迟到兑现。年度记录每次只使用一遍，供给稳定性按产品与来源保留 1800 天。|检查跨议题、控制权变化和旧消息重放|
|10 隐状态估计与马尔可夫式更新|部分|[F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt) [F.outlook](../mod/sihai/common/scripted_effects/sihai_outlook.txt) [E.strategy](../mod/sihai/events/sihai_strategy.txt)|0.27.0 在原生脚本中维护二状态局势判断。每年按当前思潮预测，按袭击、宣称、协防、通行和协定的新证据更新。矛盾观察合并处理，缺报时只做预测。|仍需验证引擎变量、缺报偏差和跨年行为。转移系数及似然比是设计参数，未实测校准。|
|11 绝对国力、相对国力和趋势|部分|[F.military](../mod/sihai/common/scripted_effects/sihai_military.txt) [F.strategy](../mod/sihai/common/scripted_effects/sihai_strategy.txt) [E.strategy](../mod/sihai/events/sihai_strategy.txt)|`sh_compare_position` 比较经济和科技，`sh_assess_visible` 识别军力转折，结合本国收支调整调查|仍缺前线可用力量、民生韧性和增速联合比较|
|12 地缘、局部军力与盟友兑现能力|部分|[T.landscape](../mod/sihai/common/scripted_triggers/sihai_landscape.txt) [E.plan](../mod/sihai/events/sihai_plan.txt) [E.accord](../mod/sihai/events/sihai_accord.txt)|`sh_known_exits` 与 `sh_known_crowd` 描述地缘，139 记 `sh_ally_seen` 和 `sh_ally_fighting`，另查民船|目击不能证明履约，须关联同场战役、时机与贡献|
|13 比较等待、直接处理、询价和调查|部分|[T](../mod/sihai/common/scripted_triggers/sihai.txt) [T.market](../mod/sihai/common/scripted_triggers/sihai_market.txt) [T.field](../mod/sihai/common/scripted_triggers/sihai_field.txt) [F.market](../mod/sihai/common/scripted_effects/sihai_market.txt) [T.intelligence](../mod/sihai/common/scripted_triggers/sihai_intelligence.txt) [E.security](../mod/sihai/events/sihai_security.txt)|`sh_wait_possible`、`sh_spot_first`、`sh_dispatch_room` 分别检查等待、市场和特使余量。调查前新增本国船厂、调查费用、扩张和军事政策的取舍。|尚无统一的信息价值比较，补无需问询的对照|

## 文明与环境

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|14 文化与环境共同决定行动，不预设敌友|部分|[E.context](../mod/sihai/events/sihai_context.txt) [F.frontier](../mod/sihai/common/scripted_effects/sihai_frontier.txt) [F.strategy](../mod/sihai/common/scripted_effects/sihai_strategy.txt)|20 综合受袭、经营和文化调整年度方向，`sh_home_choice` 可改未来接触政策|比较同文化不同地缘和同信号不同文化|
|15 分开制度、授权、否决、风险、自治和义务|部分|[T.cabinet](../mod/sihai/common/scripted_triggers/sihai_cabinet.txt) [F.cabinet](../mod/sihai/common/scripted_effects/sihai_cabinet.txt) [E.cabinet](../mod/sihai/events/sihai_cabinet.txt) [E.plan](../mod/sihai/events/sihai_plan.txt)|122、123 观察选举，200、201 处理复议与换人，`sh_signoff` 可延后 35 天核准|核实回调顺序，未模拟议席与执政联盟|
|16 八种常规思潮持续影响相关决策|部分|[E.context](../mod/sihai/events/sihai_context.txt) [F.shelter](../mod/sihai/common/scripted_effects/sihai_shelter.txt) [T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt)|八种思潮分散影响年度选择和庇护，`sh_counterclaim` 要求 `is_pacifist` = no|检查冲突思潮组合和跨阶段稳定性|
|17 区分普通和极端思潮的强度|待实测|[E.context](../mod/sihai/events/sihai_context.txt) [F.shelter](../mod/sihai/common/scripted_effects/sihai_shelter.txt)|`is_fanatic_materialist` 等六种极端倾向影响年度权重，另两种以 `is_fanatic_egalitarian` 和 `is_fanatic_authoritarian` 影响庇护|检查改革后重评和各组合实际差异|
|18 国民理念和特殊外交资格|部分|[T](../mod/sihai/common/scripted_triggers/sihai.txt) [T.frontier](../mod/sihai/common/scripted_triggers/sihai_frontier.txt) [T.cabinet](../mod/sihai/common/scripted_triggers/sihai_cabinet.txt) [B.plan](../mod/sihai/common/ai_budget/sihai_plan.txt)|`sh_speaker` 过滤灭绝类、附庸等，`sh_protocol_open` 检查接触限制，`civic_private_prospectors` 影响殖民支出|逐动作核实双方资格、特殊起源与改革例外|
|19 失控机仆、同化斗士等特殊社会的目标|待实测|[T.context](../mod/sihai/common/scripted_triggers/sihai_context.txt) [T.cabinet](../mod/sihai/common/scripted_triggers/sihai_cabinet.txt) [T.collective](../mod/sihai/common/scripted_triggers/sihai_collective.txt) [F.collective](../mod/sihai/common/scripted_effects/sihai_collective.txt)|`sh_society_needs_home` 在同一星球检查机仆安置或同化住房，`sh_operating_reserve` 复查余量。短缺复核覆盖蜂巢、机械和荒野。针对有人口正被同化或拥有有机纪念品的星球放弃本次转型。|核对实际建设、同化和成本|
|20 物种特质、多物种与岗位适配|部分|[T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt) [T.workforce](../mod/sihai/common/scripted_triggers/sihai_workforce.txt) [F.workforce](../mod/sihai/common/scripted_effects/sihai_workforce.txt) [F.collective](../mod/sihai/common/scripted_effects/sihai_collective.txt)|`sh_fit_minerals`、`sh_fitted_group` 按本地人口、岗位和宜居性筛选，`sh_sector_choice` 选择产业方向。区分三种子个体岗位与六项机械或有机特质，人口保护门槛独立于选址权重。|未调动工人，待比较迁移成本和实际就业|
|21 飞升转型和长期路线|部分|[T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt) [T.context](../mod/sihai/common/scripted_triggers/sihai_context.txt) [F.strategy](../mod/sihai/common/scripted_effects/sihai_strategy.txt)|`sh_transition_engineering` 和 `sh_transition_society` 检查 12 组进行中的转型，`sh_research_choice` 可调科研方向|未选天赋或科技卡，补 DLC 和替换传统验证|
|22 前中后期、地图、邻居和资源环境|部分|[T.context](../mod/sihai/common/scripted_triggers/sihai_context.txt) [T.landscape](../mod/sihai/common/scripted_triggers/sihai_landscape.txt) [B.strategy](../mod/sihai/common/ai_budget/sihai_strategy.txt)|`sh_early`、`sh_middle`、`sh_late` 区分阶段，结合可见矿点与出口，中后期可提高 `sihai_relay_reserve`|补五种尺寸与六档资源组合、中后期订单和吞吐|
|23 特殊势力和事件威胁|部分|[T.external](../mod/sihai/common/scripted_triggers/sihai_external.txt) [E.external](../mod/sihai/events/sihai_external.txt) [E.attack](../mod/sihai/events/sihai_attack.txt) [F.incident](../mod/sihai/common/scripted_effects/sihai_incident.txt)|30–32 区分大汗、掠夺者与危机等，`sh_record_raids` 记重复袭扰|历史合并记录难辨具体势力。新增觉醒帝国、守护者和灰蛊等已知袭击分支待实测|

## 信息与外交

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|24 矿物短缺时主动问询、拒绝、隐瞒及纠正|实测片段|[T](../mod/sihai/common/scripted_triggers/sihai.txt) [E](../mod/sihai/events/sihai.txt) [F](../mod/sihai/common/scripted_effects/sihai.txt) [F.market](../mod/sihai/common/scripted_effects/sihai_market.txt) [E.quotes](../mod/sihai/events/sihai_quotes.txt)|`sh_need` 要求矿物少于 1000、月收入低于 −1 且有损失或短缺记录，`sh_can_ask` 再筛选，`sh_consider` 可调整姿态。其他三类商品可补报|核对自然问询率、拒答、真实成交与交付|
|25 来源信誉、误报、失联、违约与宽恕|实测片段|[F.memory](../mod/sihai/common/scripted_effects/sihai_memory.txt) [F.source](../mod/sihai/common/scripted_effects/sihai_source.txt) [F.quotes](../mod/sihai/common/scripted_effects/sihai_quotes.txt) [E.quotes](../mod/sihai/events/sihai_quotes.txt) [T.quotes](../mod/sihai/common/scripted_triggers/sihai_quotes.txt)|`sh_credit`、`sh_debit` 按对象记回应，`sh_send_quote_update` 可更新或撤回，195–197 复核同一来源。同一供应方按能源、食物和消费品分别学习波动。主动更正可提高回应信用，消息时效单独计算。|脱困无法证明来信真实，仍缺故意误导归因和长期修复|
|26 冷却时收信，稍后才行动|实测片段|[F.source](../mod/sihai/common/scripted_effects/sihai_source.txt) [E](../mod/sihai/events/sihai.txt) [E.choice](../mod/sihai/events/sihai_choice.txt) [T.source](../mod/sihai/common/scripted_triggers/sihai_source.txt)|`sh_echo` 收信时若受限则保留 `sh_deferred` 24 天，120 通常在 20 天后复查，0.28.14 按原期限可缩为 10 或 1 天，`sh_update_action` 再决定是否行动。0.27.0 在矿物初次回信与外交承诺之间重新核实 90 天冷却，收到后第 62 天复核。|补战争、过期、重复和中断对照|
|27 限制外交通信频率与并行任务|部分|[T](../mod/sihai/common/scripted_triggers/sihai.txt) [T.accord](../mod/sihai/common/scripted_triggers/sihai_accord.txt) [F.accord](../mod/sihai/common/scripted_effects/sihai_accord.txt) [F.frontier](../mod/sihai/common/scripted_effects/sihai_frontier.txt) [T.quotes](../mod/sihai/common/scripted_triggers/sihai_quotes.txt) [T.strategy](../mod/sihai/common/scripted_triggers/sihai_strategy.txt) [T.campaign](../mod/sihai/common/scripted_triggers/sihai_campaign.txt)|`sh_free`、`sh_access_ready` 和 `sh_wait_for_quote` 限制并行，`sh_start_study` 只调查一国，站点与接触共享节奏。初次收信和战时学说共用决策排他条件。|查抢占、积压和长期等不到行动的议题|
|28 第三国转介、双来源与主动预警|部分|[F.memory](../mod/sihai/common/scripted_effects/sihai_memory.txt) [F.warning](../mod/sihai/common/scripted_effects/sihai_warning.txt) [F.bulletin](../mod/sihai/common/scripted_effects/sihai_bulletin.txt) [E.bulletin](../mod/sihai/events/sihai_bulletin.txt) [T.bulletin](../mod/sihai/common/scripted_triggers/sihai_bulletin.txt)|`sh_introduce` 可转介，202–207 经一国转述再以 `sh_ask_origin` 求证，`sh_verified_front` 检查直接更新|转述不增加独立来源，须验三国作用域、失联和拒答|
|29 比较公开信息和间谍建网|实测片段|[T.network](../mod/sihai/common/scripted_triggers/sihai_network.txt) [T.field](../mod/sihai/common/scripted_triggers/sihai_field.txt) [N](../mod/sihai/common/ai_espionage/spynetworks/sihai.txt) [A](../mod/sihai/common/ai_espionage/operations/sihai.txt) [E.field](../mod/sihai/events/sihai_field.txt) [E.intelligence](../mod/sihai/events/sihai_intelligence.txt) [T.intelligence](../mod/sihai/common/scripted_triggers/sihai_intelligence.txt) [F.intelligence](../mod/sihai/common/scripted_effects/sihai_intelligence.txt) [B.defense](../mod/sihai/common/ai_budget/sihai_defense.txt)|`sh_network_case`、`sh_ready_operation` 影响 `sihai_border_inquiry` 和 `sihai_collect`，16–18 跟踪调查。新增调查期间和行动完成后一日的独立判断。对同一邻国复核新鲜军力，再考虑临时造舰预算及在严格条件下改变经济政策。新增分支未实测。|验证调查收益、实际费用、政策、完工和中断，排除已有排队订单及被动情报的影响。|
|30 间谍曝光、反制与严重外交后果|部分|[F.incident](../mod/sihai/common/scripted_effects/sihai_incident.txt) [T.security](../mod/sihai/common/scripted_triggers/sihai_security.txt) [T.strategy](../mod/sihai/common/scripted_triggers/sihai_strategy.txt) [E.strategy](../mod/sihai/events/sihai_strategy.txt) [F.intelligence](../mod/sihai/common/scripted_effects/sihai_intelligence.txt) [E.age](../mod/sihai/events/sihai_age.txt)|`sh_record_exposure` 记录曝光，`sh_no_reentry` 限制重入，169 复核 `sh_may_close_grant` 后可撤回单方通行。重建联系后清除该对象的旧调查、回执和追加投入资格，保留本国已知的曝光代价。|没有驱逐、主动断交或反间行动|
|31 欺骗、试探、背叛和长期声誉|部分|[T.reciprocity](../mod/sihai/common/scripted_triggers/sihai_reciprocity.txt) [F.accord](../mod/sihai/common/scripted_effects/sihai_accord.txt) [E.reciprocity](../mod/sihai/events/sihai_reciprocity.txt)|`sh_tempted_by_access` 允许答应后暂不兑现，191–193 复看实际通行，可宽恕或撤权|未实现正式毁约、秘密效忠和跨领域造假|
|32 开放边境、危机协作与难民|实测片段|[F.passage](../mod/sihai/common/scripted_effects/sihai_passage.txt) [F.accord](../mod/sihai/common/scripted_effects/sihai_accord.txt) [E.accord](../mod/sihai/events/sihai_accord.txt) [F.shelter](../mod/sihai/common/scripted_effects/sihai_shelter.txt)|`sh_grant_entry`、`sh_open_own_side` 执行通行，`sh_choose_asylum` 处理难民政策。区分同意、已开境与目击|核对双边执行、难民迁入、援军和长期负担|
|33 联盟、联邦、附庸和银河政治|部分|[T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt) [B.plan](../mod/sihai/common/ai_budget/sihai_plan.txt) [O.plan](../mod/sihai/common/on_actions/sihai_plan.txt) [E.plan](../mod/sihai/events/sihai_plan.txt)|`sh_contract`、`sh_assembly` 筛选磋商与提案，136、138 记议案通过和契约变动，调整影响力支出|原版决定缔约、条款、提案和表决|

## 经济与建设

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|34 年度战略和机会成本|部分|[O](../mod/sihai/common/on_actions/sihai.txt) [E.plan](../mod/sihai/events/sihai_plan.txt) [F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt) [E.accord](../mod/sihai/events/sihai_accord.txt)|`on_yearly_pulse_country` 派发 125，`sh_propose` 竞争一个追加方向，可观望。通过后 12 天由 142 再查|比较转向成本、持续性、订单与长期收益|
|35 矿物、能源、食物、民需、合金与市场|部分|[T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt) [P](../mod/sihai/common/economic_plans/sihai.txt) [F.market](../mod/sihai/common/scripted_effects/sihai_market.txt) [B.strategy](../mod/sihai/common/ai_budget/sihai_strategy.txt) [E.materials](../mod/sihai/events/sihai_materials.txt) [P.materials](../mod/sihai/common/economic_plans/sihai_materials.txt) [B.materials](../mod/sihai/common/ai_budget/sihai_materials.txt)|`sh_target_energy` 等激活六档 `subplan` 的 `focus`，`sh_review_quote` 复核报价，另设科研气体及中继器水晶支出。208–210 两次确认稀有资源短缺后调整采购或生产重点|补稀有资源交易和净收益归因|
|36 民需、贸易、军工和战后恢复|实测片段|[F.industry](../mod/sihai/common/scripted_effects/sihai_industry.txt) [E.choice](../mod/sihai/events/sihai_choice.txt) [F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt) [F.workforce](../mod/sihai/common/scripted_effects/sihai_workforce.txt)|`sh_shift_industry` 以 `set_policy` 转军工，72–74 跟踪政策和经营，战后可重选铸造定位。M4 见消费品短缺方向|检查民需成本、复产周期和科研损失|
|37 行星专业化、区划、建筑和工人配置|未通过|[P](../mod/sihai/common/economic_plans/sihai.txt) [F.strategy](../mod/sihai/common/scripted_effects/sihai_strategy.txt) [F.workforce](../mod/sihai/common/scripted_effects/sihai_workforce.txt) [E.workforce](../mod/sihai/events/sihai_workforce.txt) [F.collective](../mod/sihai/common/scripted_effects/sihai_collective.txt) [T.collective](../mod/sihai/common/scripted_triggers/sihai_collective.txt) [T.development](../mod/sihai/common/scripted_triggers/sihai_development.txt) [E.projects](../mod/sihai/events/sihai_projects.txt)|`sh_specialise_world` 与 `sh_redirect_world` 直接 `set_colony_type`，涵盖矿、电、农、工厂、铸造、科研。194 复核后三类。M4 仅见保留原定位。蜂巢、机械和荒野增加三类资源定位与在岗人口回读。0.27.2 排除施工未清和多笔订单重叠的地点，按阶段允许近期建成首个资源区的非首都星球在满足劳力和扩建要求后提前参与选择。|旧对照未见新增矿区或矿工差异，重做首都与非首都对照。无直接建筑或岗位命令|
|38 探索、勘测、扩张、殖民和巨构|部分|[T.frontier](../mod/sihai/common/scripted_triggers/sihai_frontier.txt) [F.frontier](../mod/sihai/common/scripted_effects/sihai_frontier.txt) [E.frontier](../mod/sihai/events/sihai_frontier.txt) [B.frontier](../mod/sihai/common/ai_budget/sihai_frontier.txt)|`sh_orbit_possible` 筛本土已勘测地点，`sh_back_station` 临时调站点预算，`sh_observe_orbit` 回看地点|原版决定航线、异常、前哨、殖民与巨构顺序|
|39 科研、传统、领袖和议程的主动选择|部分|[F.strategy](../mod/sihai/common/scripted_effects/sihai_strategy.txt) [O.plan](../mod/sihai/common/on_actions/sihai_plan.txt) [E.plan](../mod/sihai/events/sihai_plan.txt) [B.strategy](../mod/sihai/common/ai_budget/sihai_strategy.txt)|`sh_research_direction` 用带冷却的 `set_policy` 改研究方向，131–134 记录议程、科技、招募、传统|已加入闲置科学家派任及部分原版议程选择。具体招募、科技卡和传统节点仍由原版决定|
|40 复核建设结果与政策反馈|实测片段|[E.projects](../mod/sihai/events/sihai_projects.txt) [E.orders](../mod/sihai/events/sihai_orders.txt) [E.strategy](../mod/sihai/events/sihai_strategy.txt) [E.workforce](../mod/sihai/events/sihai_workforce.txt) [F.development](../mod/sihai/common/scripted_effects/sihai_development.txt) [E.development](../mod/sihai/events/sihai_development.txt) [B.context](../mod/sihai/common/ai_budget/sihai_context.txt)|40–47 与 60–64 核对工程和订单，基础定位 180 天后、产业与科研定位 240 天后回看。改定位后仅追踪原星球。中期复核通过可短期调整行星预算。第 540 天分开比较劳动力、全国净收支和适用的区划数，控制权变化等会中断。新增部分待实测。|查历史轨道记录和 769 能源差异，不能用标记推算收益|
|41 多线经营和商业投资|部分|[O.plan](../mod/sihai/common/on_actions/sihai_plan.txt) [E.plan](../mod/sihai/events/sihai_plan.txt) [T.choice](../mod/sihai/common/scripted_triggers/sihai_choice.txt) [B.plan](../mod/sihai/common/ai_budget/sihai_plan.txt)|129、130 观察分部开闭，`sh_partnership_live` 复核协约，`sihai_plan_commercial` 与 `sihai_plan_sponsor` 调支出|未选外国星球、开分部或比较全周期回报|

## 军事与安全

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|42 局部威胁、边境观察和警戒|实测片段|[O](../mod/sihai/common/on_actions/sihai.txt) [E.response](../mod/sihai/events/sihai_response.txt) [F.local](../mod/sihai/common/scripted_effects/sihai_local.txt) [T.local](../mod/sihai/common/scripted_triggers/sihai_local.txt) [E.intelligence](../mod/sihai/events/sihai_intelligence.txt) [B.defense](../mod/sihai/common/ai_budget/sihai_defense.txt)|`on_fleet_detected` 触发 34，`sh_sample_edge` 与 `sh_border_review` 复看边境，未证实损失保留匿名。新分支只给同一邻国安排一次复议，最迟在第三次预算复核时收回额外造舰倾向。|补自然冲突、未知雇主和误警解除|
|43 战损影响防御、船厂与军工|实测片段|[E.line](../mod/sihai/events/sihai_line.txt) [E.yard](../mod/sihai/events/sihai_yard.txt) [T.yard](../mod/sihai/common/scripted_triggers/sihai_yard.txt) [F.industry](../mod/sihai/common/scripted_effects/sihai_industry.txt) [B.strategy](../mod/sihai/common/ai_budget/sihai_strategy.txt) [E.campaign](../mod/sihai/events/sihai_campaign.txt)|100–106 观察基地失守，111–113 检查船厂与 `sh_yard_alternative`，可转军工并调整陆军、基地预算。对同一交战方两次失利后可复议战争学说。|验证修理、航线、补给与长期战损反应|
|44 根据战况改变后续舰船|实测片段|[O](../mod/sihai/common/on_actions/sihai.txt) [F.screen](../mod/sihai/common/scripted_effects/sihai_screen.txt) [E.screen](../mod/sihai/events/sihai_screen.txt) [E.arsenal](../mod/sihai/events/sihai_arsenal.txt) [F.arsenal](../mod/sihai/common/scripted_effects/sihai_arsenal.txt)|114、115 复核屏卫需求，186–190 在损失和重复目击后延迟 45 天复查，`sh_inspect_ship` 最多查两艘新造或升级舰|旧护卫舰对照不能证明新增配装有效，补不同敌舰与战果|
|45 全舰种、配装、编队、升级和补员|部分|[T.arsenal](../mod/sihai/common/scripted_triggers/sihai_arsenal.txt) [F.arsenal](../mod/sihai/common/scripted_effects/sihai_arsenal.txt) [B.context](../mod/sihai/common/ai_budget/sihai_context.txt) [B.defense](../mod/sihai/common/ai_budget/sihai_defense.txt)|`sh_has_sizes` 和 `sh_refit_means` 检查舰种与改装能力，`sh_choose_adaptation` 从四类偏好中至多选一类，另分普通舰和生物舰预算|93 个部件模板仅用于识别，编队、升级、补员和集结仍缺联合规划|
|46 战争目标、宣战、停战和战后重建|部分|[T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt) [B.plan](../mod/sihai/common/ai_budget/sihai_plan.txt) [O.strategy](../mod/sihai/common/on_actions/sihai_strategy.txt) [E.strategy](../mod/sihai/events/sihai_strategy.txt) [T.campaign](../mod/sihai/common/scripted_triggers/sihai_campaign.txt) [F.campaign](../mod/sihai/common/scripted_effects/sihai_campaign.txt) [E.campaign](../mod/sihai/events/sihai_campaign.txt)|`sh_counterclaim` 筛选竞争与优势，`sihai_plan_claims` 调索赔支出，175、176 记录战争胜负。跨战斗学习影响纵深防御、游击和快速部署。|预算无法锁定目标，原版决定宣战、目标、投降与和谈|
|47 多国协防和援军兑现|部分|[E.plan](../mod/sihai/events/sihai_plan.txt) [T.plan](../mod/sihai/common/scripted_triggers/sihai_plan.txt) [E.strategy](../mod/sihai/events/sihai_strategy.txt) [B.strategy](../mod/sihai/common/ai_budget/sihai_strategy.txt) [E.solidarity](../mod/sihai/events/sihai_solidarity.txt) [T.solidarity](../mod/sihai/common/scripted_triggers/sihai_solidarity.txt)|139 判断境内可见联邦舰队是否交战，`sh_joint_capacity` 衡量备战能力，盟舰目击可影响中继器预算。216–220 本土损失后复核联邦参战情况，调整本国预算并观察军舰下水|尚未串联承诺、出发、及时抵达和有效救援|

## 博弈与演化

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|48 不同环境产生互利、竞争、安全困境和零和博弈|部分|[F.stakes](../mod/sihai/common/scripted_effects/sihai_stakes.txt) [T.stakes](../mod/sihai/common/scripted_triggers/sihai_stakes.txt) [E.stakes](../mod/sihai/events/sihai_stakes.txt) [F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt)|198、199 接收宣称与安全协定，`sh_weigh_stakes` 抽查一个已知邻国，互利、分配、未知军力、协防和争夺可并存|无完整收益矩阵，待观察分工、竞争和误判|
|49 自组织学习、试探、互惠与修正|部分|[F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt) [E.plan](../mod/sihai/events/sihai_plan.txt) [F.reciprocity](../mod/sihai/common/scripted_effects/sihai_reciprocity.txt) [E.quotes](../mod/sihai/events/sihai_quotes.txt) [F.campaign](../mod/sihai/common/scripted_effects/sihai_campaign.txt) [F.outlook](../mod/sihai/common/scripted_effects/sihai_outlook.txt) [F.development](../mod/sihai/common/scripted_effects/sihai_development.txt) [F.workforce](../mod/sihai/common/scripted_effects/sihai_workforce.txt)|`sh_learn_plan` 在较高档复查授权后 150 天的进展与压力，`sh_late_return` 允许纠正失约判断，补报可修正信用。增加同一对手后续战报、供应稳定性和环境判断的有限学习。按产品分别保留近期复核经验，影响下一次合法选项的相对权重。研究定位额外考虑消费品负担。|同步变化不能证明因果，待查反馈幅度和长期效果|
|50 随机性、多样性与长期连贯|部分|[F.plan](../mod/sihai/common/scripted_effects/sihai_plan.txt) [E.context](../mod/sihai/events/sihai_context.txt) [T.cabinet](../mod/sihai/common/scripted_triggers/sihai_cabinet.txt)|`random_list` 按合法项权重抽选，`sh_retain_project` 可延续既有方向，换届可能复议|比较长局切换率、同局差异、应变和成本|
|51 参考学术研究和其他 AI Mod|已整理|无独立脚本|研究资料与七个社区项目对照，未作为运行依赖|待复核文献、方案取舍和可复现实验|

## 执行边界

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|52 保留原版文明内部运行|保留原版|[F.industry](../mod/sihai/common/scripted_effects/sihai_industry.txt) [F.shelter](../mod/sihai/common/scripted_effects/sihai_shelter.txt)|只举相关政策入口 `sh_shift_industry`、`sh_choose_asylum`，派系、幸福度、叛乱与权利运作保留原版|关注政策和难度调整的间接作用|
|53 保留原版战斗执行与特殊剧情|保留原版|[T.external](../mod/sihai/common/scripted_triggers/sihai_external.txt) [E.response](../mod/sihai/events/sihai_response.txt) [D.difficulty](../mod/sihai/common/static_modifiers/sihai_difficulty.txt)|`sh_special_danger` 让普通 AI 应对特殊威胁，战斗移动、登陆、剧情和特殊势力自身 AI 保留原版|全局 NPC 数值另受第 03 项影响|
|54 保护玩家和限制接管范围|部分|[O](../mod/sihai/common/on_actions/sihai.txt) [E](../mod/sihai/events/sihai.txt) [T](../mod/sihai/common/scripted_triggers/sihai.txt) [E.start](../mod/sihai/events/sihai_start.txt)|普通单机玩家仅收开局版本提示。每月先检查接管状态再处理工程和预警。四海主动策略要求登记且仍为 AI，难度定义独立生效。|中途接管、附庸释放、联机和重载未全面测。全局难度定义不受事件门槛保护|
|55 避免全银河高频遍历和超人操作|部分|[O](../mod/sihai/common/on_actions/sihai.txt) [E.context](../mod/sihai/events/sihai_context.txt) [E.plan](../mod/sihai/events/sihai_plan.txt) [F.outlook](../mod/sihai/common/scripted_effects/sihai_outlook.txt)|年度抽样 20、125，`on_monthly_pulse_country` 复查短期状态，舰队另走探测回调。局势更新每国每年一次，不扫描所有国家对。战斗按事件检查。|测大星系回调次数、经济计划开销和同日峰值|

## 测试与交付

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|56 同种子受控实测与证据分层|实测片段|[M4](LIVE-M4.zh.md)|M2、M3、M4 分别为 200、400、600 星。M4 同生成种子原版至 2205.05.21，四海至 2201.03.14，菜单退出均为 0。|只核对开局和触发。补相同时长、按国标记、实际订单差值和自然触发率。|
|57 多种子、完整阶段、不同难度和平衡|部分|[独立观察工具](../experiments/observatory/README.md)|三组旧对照共用一个世界种子。已编写按阶段和难度的采集与比较工具，新脚本尚无实机读数|补多种子、阶段、难度、30 组地图资源及 45 组其他情形|
|58 原版 4.6.2 和其他 Mod 兼容性|部分|[D.difficulty](../mod/sihai/common/static_modifiers/sihai_difficulty.txt) [V.difficulty](../mod/sihai/common/script_values/sihai_difficulty.txt) [P](../mod/sihai/common/economic_plans/sihai.txt)|重点查难度同名定义及 `basic_economy_plan` 等计划合并。历史 M2、M3 仅覆盖 4.6.2 单机部分条件|补 DLC、其他 Mod、日常播放集和跨版本回归|
|59 Windows、其他 Mac、Linux 与不同 CPU|待实测|无独立脚本|平台兼容由安装及运行验证。纯文本包已有 Apple Silicon 历史片段|补 Windows、Linux、其他 Mac 与不同 CPU 的安装、存读和退出|
|60 无错误、存读档、退出与安全回退|未通过|[M4](LIVE-M4.zh.md)|历史 Z1 退出码 133。M2、M3、M4 各两次菜单退出均为 0。M4 四海有难度同名提示及一处脚本编译错误，后者改后未复测。|Z1 原因未定。需逐档核对、隔离存读和禁用回退，多次复查正常退出。|
|61 完整源码、中文文档、版本和反馈|已整理|[改动说明](../CURRENT.zh.md)|维护 GitHub main、需求到原生脚本索引、实机记录、独立朋友包与回退说明。|持续区分开发代码、朋友包和实际进过游戏的版本。|
|62 朋友方便安装与试玩|部分|[通信设置](../mod/sihai/events/sihai_inbox.txt) [备用安装](../UPDATING.zh.md) [Windows 安装](../playtest/WINDOWS.zh.md) [M.start](../mod/sihai/common/message_types/sihai_start.txt) [E.start](../mod/sihai/events/sihai_start.txt)|用户反馈 Windows 版 0.25.0 在模组库不可见。提供了保留启动器自建描述文件的同版内容包。0.26.0 朋友包另发。0.27.0 增加十种语言的非弹窗通知与独立登记日志，尚未在真实新局验证。|尚需通过 Steam 正常启动，逐步验证模组库可见、播放集启用、游戏实际加载、正常退出和禁用回退。Mac 直启不验证启动器。|
|63 正式稳定版及 Steam 创意工坊|部分|[离线导出](../tools/package_workshop.py) [说明](../WORKSHOP.zh.md)|已生成并核对草稿内容，未上线|补干净安装、订阅更新、内容冲突、跨平台和回退，发布需独立授权|

## 其他讨论

|编号与需求|原表状态|脚本入口|机制与可观察结果|缺口或边界|
|---|---|---|---|---|
|64 Apple Silicon 原生、多线程和 Steam 启动|独立验收|无独立脚本|Apple Silicon、Steam 入口及多线程插件单独交付，四海不替换可执行文件|退出归因另查，包内不附性能插件|
|65 新手引导、叙事和地图扩张以外的玩法|部分|[战时民生](../mod/sihai/events/sihai_campaign.txt)|战时民生提示、选目标和一年后复查。|需补和平期内容并验证玩家选择、跨年和跳过|

## 逐文件索引

下表按文件名分组，列出当前开发包的全部 256 个 TXT。前缀含义见上表。数字只列在该文件定义的事件，不含调用。

|文件名|原生文件|事件编号|
|---|---|---|
| `sihai.txt` | [B](../mod/sihai/common/ai_budget/sihai.txt) · [A](../mod/sihai/common/ai_espionage/operations/sihai.txt) · [N](../mod/sihai/common/ai_espionage/spynetworks/sihai.txt) · [P](../mod/sihai/common/economic_plans/sihai.txt) · [O](../mod/sihai/common/on_actions/sihai.txt) · [F](../mod/sihai/common/scripted_effects/sihai.txt) · [T](../mod/sihai/common/scripted_triggers/sihai.txt) · [E](../mod/sihai/events/sihai.txt) | 1、2、3、4、5、6、8、9、15、120、416 |
| `sihai_accord.txt` | [O](../mod/sihai/common/on_actions/sihai_accord.txt) · [F](../mod/sihai/common/scripted_effects/sihai_accord.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_accord.txt) · [E](../mod/sihai/events/sihai_accord.txt) | 142、143、144、145、153、146、152、147、148、149、150、151、154、155、158、159 |
| `sihai_account.txt` | [F](../mod/sihai/common/scripted_effects/sihai_account.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_account.txt) | — |
| `sihai_age.txt` | [O](../mod/sihai/common/on_actions/sihai_age.txt) · [F](../mod/sihai/common/scripted_effects/sihai_age.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_age.txt) · [E](../mod/sihai/events/sihai_age.txt) | 121 |
| `sihai_aid.txt` | [O](../mod/sihai/common/on_actions/sihai_aid.txt) · [F](../mod/sihai/common/scripted_effects/sihai_aid.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_aid.txt) · [E](../mod/sihai/events/sihai_aid.txt) | 441、442、443、444、445、446、447、448、449、450、451、452、453 |
| `sihai_containment.txt` | [F](../mod/sihai/common/scripted_effects/sihai_containment.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_containment.txt) | — |
| `sihai_arsenal.txt` | [F](../mod/sihai/common/scripted_effects/sihai_arsenal.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_arsenal.txt) · [E](../mod/sihai/events/sihai_arsenal.txt) | 186、187、188、189、190、535、536 |
| `sihai_attention.txt` | [F](../mod/sihai/common/scripted_effects/sihai_attention.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_attention.txt) | — |
| `sihai_attack.txt` | [E](../mod/sihai/events/sihai_attack.txt) | 32 |
| `sihai_bonds.txt` | [O](../mod/sihai/common/on_actions/sihai_bonds.txt) · [F](../mod/sihai/common/scripted_effects/sihai_bonds.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_bonds.txt) · [E](../mod/sihai/events/sihai_bonds.txt) | 427、428、429、430 |
| `sihai_bulletin.txt` | [F](../mod/sihai/common/scripted_effects/sihai_bulletin.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_bulletin.txt) · [E](../mod/sihai/events/sihai_bulletin.txt) | 202、203、204、205、206、207 |
| `sihai_cabinet.txt` | [F](../mod/sihai/common/scripted_effects/sihai_cabinet.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_cabinet.txt) · [E](../mod/sihai/events/sihai_cabinet.txt) | 200、201 |
| `sihai_calibration.txt` | [F](../mod/sihai/common/scripted_effects/sihai_calibration.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_calibration.txt) | — |
| `sihai_campaign.txt` | [O](../mod/sihai/common/on_actions/sihai_campaign.txt) · [F](../mod/sihai/common/scripted_effects/sihai_campaign.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_campaign.txt) · [E](../mod/sihai/events/sihai_campaign.txt) | 223、224、225、226、227、487、488、489、490、491、492、493、494、521、522 |
| `sihai_capacity.txt` | [B](../mod/sihai/common/ai_budget/sihai_capacity.txt) · [O](../mod/sihai/common/on_actions/sihai_capacity.txt) · [F](../mod/sihai/common/scripted_effects/sihai_capacity.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_capacity.txt) · [E](../mod/sihai/events/sihai_capacity.txt) | 260、261、262、263 |
| `sihai_capital.txt` | [B](../mod/sihai/common/ai_budget/sihai_capital.txt) · [F](../mod/sihai/common/scripted_effects/sihai_capital.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_capital.txt) | — |
| `sihai_choice.txt` | [F](../mod/sihai/common/scripted_effects/sihai_choice.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_choice.txt) · [E](../mod/sihai/events/sihai_choice.txt) | 228、72、73、74 |
| `sihai_collective.txt` | [F](../mod/sihai/common/scripted_effects/sihai_collective.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_collective.txt) | — |
| `sihai_context.txt` | [B](../mod/sihai/common/ai_budget/sihai_context.txt) · [F](../mod/sihai/common/scripted_effects/sihai_context.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_context.txt) · [E](../mod/sihai/events/sihai_context.txt) | 20 |
| `sihai_council.txt` | [O](../mod/sihai/common/on_actions/sihai_council.txt) · [F](../mod/sihai/common/scripted_effects/sihai_council.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_council.txt) · [E](../mod/sihai/events/sihai_council.txt) | 290、291、292 |
| `sihai_defense.txt` | [B](../mod/sihai/common/ai_budget/sihai_defense.txt) | — |
| `sihai_development.txt` | [O](../mod/sihai/common/on_actions/sihai_development.txt) · [F](../mod/sihai/common/scripted_effects/sihai_development.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_development.txt) · [E](../mod/sihai/events/sihai_development.txt) | 232、233、234 |
| `sihai_dispatch.txt` | [B](../mod/sihai/common/ai_budget/sihai_dispatch.txt) · [M](../mod/sihai/common/message_types/sihai_dispatch.txt) · [O](../mod/sihai/common/on_actions/sihai_dispatch.txt) · [F](../mod/sihai/common/scripted_effects/sihai_dispatch.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_dispatch.txt) · [E](../mod/sihai/events/sihai_dispatch.txt) | 407、408、409、410、411、412、413、417、418、438 |
| `sihai_concentration.txt` | [全局分兵](../mod/sihai/common/defines/sihai_concentration.txt) | — |
| `sihai_forecast.txt` | [V](../mod/sihai/common/script_values/sihai_forecast.txt) | — |
| `sihai_difficulty.txt` | [V](../mod/sihai/common/script_values/sihai_difficulty.txt) · [D](../mod/sihai/common/static_modifiers/sihai_difficulty.txt) | — |
| `sihai_employment.txt` | [F](../mod/sihai/common/scripted_effects/sihai_employment.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_employment.txt) | — |
| `sihai_encounters.txt` | [O](../mod/sihai/common/on_actions/sihai_encounters.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_encounters.txt) · [F](../mod/sihai/common/scripted_effects/sihai_encounters.txt) · [E](../mod/sihai/events/sihai_encounters.txt) | 421、422、423、424 |
| `sihai_estimate.txt` | [F](../mod/sihai/common/scripted_effects/sihai_estimate.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_estimate.txt) | — |
| `sihai_external.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_external.txt) · [E](../mod/sihai/events/sihai_external.txt) | 30、31、480 |
| `sihai_field.txt` | [F](../mod/sihai/common/scripted_effects/sihai_field.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_field.txt) · [E](../mod/sihai/events/sihai_field.txt) | 16、17、18 |
| `sihai_envoy.txt` | [M](../mod/sihai/common/message_types/sihai_envoy.txt) · [F](../mod/sihai/common/scripted_effects/sihai_envoy.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_envoy.txt) · [E](../mod/sihai/events/sihai_envoy.txt) | 396、397、398、484、485、486 |
| `sihai_extraction.txt` | [F](../mod/sihai/common/scripted_effects/sihai_extraction.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_extraction.txt) · [E](../mod/sihai/events/sihai_extraction.txt) | 330、331、332、394、395、431、439 |
| `sihai_frontier.txt` | [B](../mod/sihai/common/ai_budget/sihai_frontier.txt) · [F](../mod/sihai/common/scripted_effects/sihai_frontier.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_frontier.txt) · [E](../mod/sihai/events/sihai_frontier.txt) | 160、161、162、163、164 |
| `sihai_funding.txt` | [B](../mod/sihai/common/ai_budget/sihai_funding.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_funding.txt) | — |
| `sihai_grievance.txt` | [M](../mod/sihai/common/message_types/sihai_grievance.txt) · [F](../mod/sihai/common/scripted_effects/sihai_grievance.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_grievance.txt) · [E](../mod/sihai/events/sihai_grievance.txt) | 237、238、239 |
| `sihai_inbox.txt` | [决议](../mod/sihai/common/decisions/sihai_inbox.txt) · [E](../mod/sihai/events/sihai_inbox.txt) | 420 |
| `sihai_incident.txt` | [F](../mod/sihai/common/scripted_effects/sihai_incident.txt) | — |
| `sihai_industry.txt` | [F](../mod/sihai/common/scripted_effects/sihai_industry.txt) | — |
| `sihai_hazard.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_hazard.txt) | — |
| `sihai_intelligence.txt` | [F](../mod/sihai/common/scripted_effects/sihai_intelligence.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_intelligence.txt) · [E](../mod/sihai/events/sihai_intelligence.txt) | 229、230、231 |
| `sihai_interrupt.txt` | [F](../mod/sihai/common/scripted_effects/sihai_interrupt.txt) | — |
| `sihai_landscape.txt` | [B](../mod/sihai/common/ai_budget/sihai_landscape.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_landscape.txt) · [E](../mod/sihai/events/sihai_landscape.txt) | 156、157、419 |
| `sihai_ledger.txt` | [F](../mod/sihai/common/scripted_effects/sihai_ledger.txt) | — |
| `sihai_line.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_line.txt) · [E](../mod/sihai/events/sihai_line.txt) | 100、101、102、103、104、105、106 |
| `sihai_local.txt` | [F](../mod/sihai/common/scripted_effects/sihai_local.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_local.txt) · [E](../mod/sihai/events/sihai_local.txt) | 50 |
| `sihai_mandate.txt` | [F](../mod/sihai/common/scripted_effects/sihai_mandate.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_mandate.txt) | — |
| `sihai_market.txt` | [F](../mod/sihai/common/scripted_effects/sihai_market.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_market.txt) | — |
| `sihai_materials.txt` | [B](../mod/sihai/common/ai_budget/sihai_materials.txt) · [P](../mod/sihai/common/economic_plans/sihai_materials.txt) · [O](../mod/sihai/common/on_actions/sihai_materials.txt) · [F](../mod/sihai/common/scripted_effects/sihai_materials.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_materials.txt) · [E](../mod/sihai/events/sihai_materials.txt) | 208、209、210 |
| `sihai_memory.txt` | [F](../mod/sihai/common/scripted_effects/sihai_memory.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_memory.txt) | — |
| `sihai_military.txt` | [F](../mod/sihai/common/scripted_effects/sihai_military.txt) | — |
| `sihai_minerals.txt` | [F](../mod/sihai/common/scripted_effects/sihai_minerals.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_minerals.txt) · [E](../mod/sihai/events/sihai_minerals.txt) | 311、312、313、440 |
| `sihai_network.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_network.txt) | — |
| `sihai_observer.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_observer.txt) | — |
| `sihai_orders.txt` | [O](../mod/sihai/common/on_actions/sihai_orders.txt) · [F](../mod/sihai/common/scripted_effects/sihai_orders.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_orders.txt) · [E](../mod/sihai/events/sihai_orders.txt) | 60、61、62、63、64、495、496、512、513 |
| `sihai_outlook.txt` | [F](../mod/sihai/common/scripted_effects/sihai_outlook.txt) | — |
| `sihai_passage.txt` | [F](../mod/sihai/common/scripted_effects/sihai_passage.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_passage.txt) · [E](../mod/sihai/events/sihai_passage.txt) | 90、91、92 |
| `sihai_peace.txt` | [M](../mod/sihai/common/message_types/sihai_peace.txt) · [O](../mod/sihai/common/on_actions/sihai_peace.txt) · [F](../mod/sihai/common/scripted_effects/sihai_peace.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_peace.txt) · [E](../mod/sihai/events/sihai_peace.txt) | 235、236、434、435、436、437、497、498、499、500 |
| `sihai_plan.txt` | [B](../mod/sihai/common/ai_budget/sihai_plan.txt) · [O](../mod/sihai/common/on_actions/sihai_plan.txt) · [F](../mod/sihai/common/scripted_effects/sihai_plan.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_plan.txt) · [E](../mod/sihai/events/sihai_plan.txt) | 122、123、124、128、129、130、131、132、133、134、139、140、126、127、135、136、399、137、138、141、125、414、415、481、482、483 |
| `sihai_player.txt` | [M](../mod/sihai/common/message_types/sihai_player.txt) · [O](../mod/sihai/common/on_actions/sihai_player.txt) · [R](../mod/sihai/common/opinion_modifiers/sihai_player.txt) · [F](../mod/sihai/common/scripted_effects/sihai_player.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_player.txt) · [E](../mod/sihai/events/sihai_player.txt) | 301、302、303、304、305、514、515、516、517、518、519 |
| `sihai_prerequisites.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_prerequisites.txt) | — |
| `sihai_projects.txt` | [O](../mod/sihai/common/on_actions/sihai_projects.txt) · [F](../mod/sihai/common/scripted_effects/sihai_projects.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_projects.txt) · [E](../mod/sihai/events/sihai_projects.txt) | 40、42、41、43、44、45、46、47 |
| `sihai_quotes.txt` | [F](../mod/sihai/common/scripted_effects/sihai_quotes.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_quotes.txt) · [E](../mod/sihai/events/sihai_quotes.txt) | 195、196、197、316、317、432 |
| `sihai_reciprocity.txt` | [F](../mod/sihai/common/scripted_effects/sihai_reciprocity.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_reciprocity.txt) · [E](../mod/sihai/events/sihai_reciprocity.txt) | 191、192、193、520 |
| `sihai_refit.txt` | [B](../mod/sihai/common/ai_budget/sihai_refit.txt) · [O](../mod/sihai/common/on_actions/sihai_refit.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_refit.txt) · [E](../mod/sihai/events/sihai_refit.txt) | 280、281、282、283、284、285、286、401 |
| `sihai_relief.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_relief.txt) · [E](../mod/sihai/events/sihai_relief.txt) | 107、108、109、110 |
| `sihai_reply.txt` | [E](../mod/sihai/events/sihai_reply.txt) | 390 |
| `sihai_reputation.txt` | [F](../mod/sihai/common/scripted_effects/sihai_reputation.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_reputation.txt) | — |
| `sihai_response.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_response.txt) · [E](../mod/sihai/events/sihai_response.txt) | 34、35、36、37、38、70、71 |
| `sihai_safeguard.txt` | [F](../mod/sihai/common/scripted_effects/sihai_safeguard.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_safeguard.txt) · [E](../mod/sihai/events/sihai_safeguard.txt) | 391、392、393、510、511 |
| `sihai_screen.txt` | [F](../mod/sihai/common/scripted_effects/sihai_screen.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_screen.txt) · [E](../mod/sihai/events/sihai_screen.txt) | 114、115 |
| `sihai_security.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_security.txt) · [E](../mod/sihai/events/sihai_security.txt) | 10、11、12、13、14、433 |
| `sihai_service.txt` | [O](../mod/sihai/common/on_actions/sihai_service.txt) · [F](../mod/sihai/common/scripted_effects/sihai_service.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_service.txt) · [E](../mod/sihai/events/sihai_service.txt) | 404、405、406 |
| `sihai_settlement.txt` | [B](../mod/sihai/common/ai_budget/sihai_settlement.txt) · [O](../mod/sihai/common/on_actions/sihai_settlement.txt) · [F](../mod/sihai/common/scripted_effects/sihai_settlement.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_settlement.txt) · [E](../mod/sihai/events/sihai_settlement.txt) | 240、241、242、243、350、351、352、353、354 |
| `sihai_shelter.txt` | [F](../mod/sihai/common/scripted_effects/sihai_shelter.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_shelter.txt) · [E](../mod/sihai/events/sihai_shelter.txt) | 80、81、82、83、84、85、86、87 |
| `sihai_solidarity.txt` | [O](../mod/sihai/common/on_actions/sihai_solidarity.txt) · [F](../mod/sihai/common/scripted_effects/sihai_solidarity.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_solidarity.txt) · [E](../mod/sihai/events/sihai_solidarity.txt) | 216、217、218、219、220、340 |
| `sihai_sortie.txt` | [F](../mod/sihai/common/scripted_effects/sihai_sortie.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_sortie.txt) | — |
| `sihai_source.txt` | [F](../mod/sihai/common/scripted_effects/sihai_source.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_source.txt) | — |
| `sihai_stakes.txt` | [O](../mod/sihai/common/on_actions/sihai_stakes.txt) · [F](../mod/sihai/common/scripted_effects/sihai_stakes.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_stakes.txt) · [E](../mod/sihai/events/sihai_stakes.txt) | 198、199 |
| `sihai_start.txt` | [M](../mod/sihai/common/message_types/sihai_start.txt) · [E](../mod/sihai/events/sihai_start.txt) | 221、222、550、551 |
| `sihai_strategy.txt` | [B](../mod/sihai/common/ai_budget/sihai_strategy.txt) · [O](../mod/sihai/common/on_actions/sihai_strategy.txt) · [F](../mod/sihai/common/scripted_effects/sihai_strategy.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_strategy.txt) · [E](../mod/sihai/events/sihai_strategy.txt) | 165、166、167、168、169、170、171、172、173、174、175、176、177、178、179、180、181、182、183、184、185、400 |
| `sihai_supply.txt` | [F](../mod/sihai/common/scripted_effects/sihai_supply.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_supply.txt) · [E](../mod/sihai/events/sihai_supply.txt) | 116、117、118、119、454、455 |
| `sihai_survey.txt` | [O](../mod/sihai/common/on_actions/sihai_survey.txt) · [F](../mod/sihai/common/scripted_effects/sihai_survey.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_survey.txt) · [E](../mod/sihai/events/sihai_survey.txt) | 380、381、382、383、384、385、386 |
| `sihai_trend.txt` | [F](../mod/sihai/common/scripted_effects/sihai_trend.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_trend.txt) | — |
| `sihai_upgrade.txt` | [M](../mod/sihai/common/message_types/sihai_upgrade.txt) · [E](../mod/sihai/events/sihai_upgrade.txt) | 307、308、389 |
| `sihai_vigilance.txt` | [F](../mod/sihai/common/scripted_effects/sihai_vigilance.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_vigilance.txt) · [E](../mod/sihai/events/sihai_vigilance.txt) | 425、426 |
| `sihai_warning.txt` | [M](../mod/sihai/common/message_types/sihai_warning.txt) · [F](../mod/sihai/common/scripted_effects/sihai_warning.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_warning.txt) · [E](../mod/sihai/events/sihai_warning.txt) | 33、306 |
| `sihai_workforce.txt` | [F](../mod/sihai/common/scripted_effects/sihai_workforce.txt) · [T](../mod/sihai/common/scripted_triggers/sihai_workforce.txt) · [E](../mod/sihai/events/sihai_workforce.txt) | 194 |
| `sihai_yard.txt` | [T](../mod/sihai/common/scripted_triggers/sihai_yard.txt) · [E](../mod/sihai/events/sihai_yard.txt) | 111、112、113 |
