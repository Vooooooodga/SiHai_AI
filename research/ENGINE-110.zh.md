# 《群星》能把哪些决定交给 Mod

研究基准为《群星》4.6.2（9281）。四海仍使用游戏内脚本和本地生成器。本次对照查阅了公开资料和本机已有订阅脚本，未为此安装或运行外部项目。

## 其他作者的做法

|层次|已有项目及证据|能控制到哪一步|用于四海的限制|
|---|---|---|---|
|改引擎共用的判断参数|[Warmind](https://steamcommunity.com/sharedfiles/filedetails/?id=3759599225) 作者说明改了约 20 个交战与选目标常量|调整何时出击、对首都和瓶颈的重视程度|这是一套共用规则。与已有合集的同名项需要逐条比对，未叠加测试|
|预算、人格和行动选择|[Stellar AI 工坊说明](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307)区分了造舰投入目标与实际舰队规模|在已知军情、经济和战备条件变化后调整军费优先级，也能在脚本中进行有限资源交易|造舰偏好不能证明订单、完工或参战|
|关闭特定势力的默认 AI，接管行动|[Aggressive Crisis Engine](https://steamcommunity.com/sharedfiles/filedetails/?id=2268189539) 说明其接管主要天灾舰队。[舰队事件源码](https://github.com/OldEnt/stellaris-aggressive-crisis-engine/blob/master/events/acemod_fleet_events.txt)提供具体的轰炸目标选择和轨道命令|脚本筛选行星、用限时标记预留目标，再向舰队行动队列追加命令|对象是专用天灾。把同一开关用于普通国家可能连外交、建造都要自行接管。未验证该项目与本合集当前版本兼容|
|由游戏外生成计划或命令|[Overmind 的 AI 模式](https://github.com/Dfintz/Stellaris_Overmind/blob/main/README.md)写明通过人格和修正引导，[另一种 MCP 桥接](https://github.com/megidragon/stellaris-mcp-interface)把指令放入文件|前者沿用引擎队列，后者要由玩家通过控制台执行|主程序在游戏外运行本身不会增加它的执行权限。四海不依赖这类后台工具|
|在游戏进程内优化既有计算|[TrueMultiThreadingStellaris](https://github.com/tom63001/TrueMultiThreadingStellaris) 公开说明列出 4.6.2 的 Mac arm64 和 Windows x64 目标及不同模块|替换或并行计算特定工作，例如距离矩阵，目标是尽量保留原结果|不能据此推断已经提供了替普通国家下单的接口。四海没有把它设为安装前置|
|调用游戏原生命令|[stellaris-mcp v0.8.3](https://github.com/Yidhar/stellaris-mcp/releases/tag/v0.8.3) 限定 Windows x64 4.6.2 特定构建。[同版接口表](https://github.com/Yidhar/stellaris-mcp/blob/v0.8.3/README.md)列出指派科研、按模板增援等命令|能把玩家的一些操作交给外部客户端发起|没有证据表明同一个命令可安全代表任意普通 AI 国家执行，或具有 macOS 支持。命令发起仍需和实际执行分开验收|

编译后的程序通常不能直接解出作者原本的 C++ 工程。了解某个功能的数据、能提交一次操作、可以排他地负责它的后续执行，是三项独立的能力。

要注意 [stellaris-mcp 的启动说明](https://github.com/Yidhar/stellaris-mcp/blob/v0.8.3/README.md#getting-started)中所说的插件接口来自第三方 [Stellaris Launcher](https://github.com/Yidhar/stellaris-launcher)。作者明确指出直接从 Steam 或 Paradox 启动器启动不会加载这个桥接。第三方启动器的项目介绍写的是 Windows 4.5，而桥接的这个发布包注明 4.6.2 的特定构建。本次没有将两者搭配运行，不能据此主张官方支持跨平台 C++ 插件。

### 直接控制舰队有什么前提

ACE 作者说明已关闭主要天灾的原版 AI。其公开代码在[舰队事件的第 2428 至 2436 行](https://github.com/OldEnt/stellaris-aggressive-crisis-engine/blob/master/events/acemod_fleet_events.txt#L2428-L2436)先清除已有任务，再排入攻击命令。[第 6016 至 6021 行](https://github.com/OldEnt/stellaris-aggressive-crisis-engine/blob/master/events/acemod_fleet_events.txt#L6016-L6021)也有合并舰队的命令。它证明脚本能给特定舰队安排任务。若普通帝国仍由原版管理，清空任务可能撤掉它正在执行的防御或增援。四海没有给普通帝国套用这套做法。

多线程项目还说明了[非严格距离模式的差异](https://github.com/tom63001/TrueMultiThreadingStellaris#readme)。两点间距离相同，经过的星系数仍可能不同。计算方式改变可能间接影响扩张与宣称，不能用性能测试替代战略效果验证。

## 已订阅的三个实例

以下位置在本机订阅副本及本次生成的合集内核对。行号对应本机副本。这里只确认脚本的内容，尚未在新版本观察到相应动作。

|模组与位置|谁选择|选中后会执行什么|
|---|---|---|
|[Chris’ Covert Operations](https://steamcommunity.com/sharedfiles/filedetails/?id=3496262792) 的 `events/eliminate_key_figure_events.txt` 第 532 至 581 行|关键人物遇刺后的报复选项先检查宣战资格，电脑按权重选择|选中战争选项时对事件记录的袭击者发出报复战争命令。仅有好感恶化不会自动执行这一段|
|[VER FunEFork](https://steamcommunity.com/sharedfiles/filedetails/?id=2183551683) 的 `events/veru_loyalty_events.txt` 第 366 至 380 行、第 432 至 441 行|宗主回应附庸要求，事件的两个版本条件不同|其中一条维持现状的选项另有 15% 机会由该附庸发出独立战争命令，另一条拒绝选项直接发出命令。15% 不能当作所有附庸的反叛率|
|[Expanded Espionage and Diplomacy](https://steamcommunity.com/sharedfiles/filedetails/?id=2574175110) 的 `events/diplo_events.txt` 第 1233 至 1265 行|事件创建采矿无人机舰队并指定所有者|设置战斗姿态、活动范围和重复等待任务。它控制的是事件自己的特定舰队，不能据此推断可接管普通帝国的全部舰队|

最容易误判的是只统计关键词。比如本机 Stellar 的 `common/country_types/05_country_types_astral_planes.txt` 第 115 行出现了 `declare_war`，它在国家类型中关闭一项能力。上表中前两项才是在事件选项中发出命令。验收时还要查实际开战事件和参战双方。

### 选择行动和交付结果可以分开验证

[CCO](https://steamcommunity.com/workshop/filedetails/?id=3496262792) 的秘密援军提供了更直接的例子。对照订阅的 `events/covert_support_events.txt` 以及本机生成的同名文件，`cco_support.3` 有支付能力、参战关系和资助档次检查。付款时从资助方扣资源，给受援方限时后勤修正，并在受援方首都星系调用 `create_military_fleet`。新舰队属于受援方，初始姿态为被动。这里调用的是创建舰队的效果，没有经过正常船坞排队。用于普通帝国扩军会改变成本和工期。

在 RC5 的本地合集中，扣费分支记录、三档后勤修正和创建命令分别位于该文件约第 268 至 302、320 至 330、342 至 382 行。日志 `SIHAI109 AID fleet` 在创建效果内部。即使看到它，也还需要单独核对舰队有没有参战。不能把提名、行动创建、付款、舰队出现和赢得战斗合成一个成功数字。

## 本机 4.6.2 能验证的部分

- 原版 common/country_types/00_country_types.txt 的常规国家 AI 块包含 declare_war、construction、internal_policies 等开关和部长模块。它们属于国家类型定义。未证明可按单个帝国随时暂停其中一个模块，也未证明关闭模块后还能保留所有其他职责。
- 本机导出的 effects.log 列有舰队范围的 queue_actions、set_fleet_stance，国家范围的 set_policy、set_closed_borders、declare_war。存在脚本命令不能证明调用后原生 AI 不会重排任务，或命令会替 Mod 检查全部前提。
- 四海已有具体动作。[通行逻辑](../mod/sihai/common/scripted_effects/sihai_passage.txt)可开放本国边境并读回开闭状态，[防卫逻辑](../mod/sihai/events/sihai_line.txt)可切换部分政策并启用冷却。针对普通帝国，没有在本版里关闭原生 AI 或强行宣战。

## 具体例子

本机原版参数来自 `common/defines`，对照项来自本次生成的 `9999_stellarai_defines.txt`。表中是文件值，没有测量引擎运行时的最终取值。

|判断|4.6.2 原版|四海合集中的 Stellar 配置|
|---|---:|---:|
|战前准备期上下限（游戏月）|12 至 30|8 至 24|
|进攻战争中转入攻势的敌舰战力乘数|1.2|1.1|
|无法和平扩张时的侵略性乘数|4|6|
|收复敌占己方行星的优先级|5|10|

进攻中的战力乘数适用于已经开战的国家。不能据此断定军力达到 1.1 倍就会宣战。继续降低全局门槛还可能使原本就冒进的国家承担更多损失。

游戏导出的 `effects.log` 对 `run_ai_strategic_war_data` 的描述只涉及攻防数据重算。四海的[参战处理](../mod/sihai/events/sihai.txt)与[战损响应](../mod/sihai/common/scripted_effects/sihai_military.txt)共用 90 天冷却。重算后是否改变舰队任务仍需另查。

同一份接口表列出了设置舰船角色、武器偏好与护盾比例的国家命令。原版舰队政策会调用其中一些。四海沿用政策资格与冷却，以免绕开舰船设计规则。谍报方面，`assign_leader` 支持的对象不包括间谍网，`espionage_operation_event` 要求已有行动。本次未在该表找到给常规帝国直接启动指定间谍行动的通用命令。

### 四海如何接入一次实际购买

本机 Stellar 的月度国家事件在轮到该国处理且仍满足管理条件时调用市场流程。生成器对照该流程，只改普通短缺时四种商品的处理顺序。四海给出尚有效的供应消息，Stellar 仍负责检查能否买、买多少、扣多少贸易资源以及给哪种库存入账。可分别查[生成时的次序和扣费核对](../tools/prepare_market133.py)与[观察记录](CANDIDATE-110.zh.md)。即使优先次序变了，买方财力充裕时最后买到的东西仍可能完全相同。

## 原生接入的首个验收目标

目标是让一个普通 AI 帝国为一支缺编舰队发起一次正常补员。验收需要确定谁发起、船坞排了什么、资源由谁承担，以及舰船是否交付。当前没有接通这个接口。

|检查对象|已有证据|目前的判断|
|---|---|---|
|Mac 上已安装的 arm64 多线程库|本机只读列出已定义的对外符号，结果仅有 `_mts_mac_is_active`。[作者入口](https://github.com/tom63001/TrueMultiThreadingStellaris/blob/c2954c5/mt/src/macos/mac_entry.cpp)同名函数返回是否激活|不能借这个函数提交订单。仅核对公开入口，未证明本机二进制与该提交完全一致|
|4.6.2 的游戏脚本|本机导出的 `effects.log` 中 `set_ship_construction_type` 的参数为基地类型，原版 `00_starbase_modules.txt` 在船坞和兽港模块变更时调用它。`on_ship_built` 的根对象是已建成的舰船|切换生产类型、直接生成舰船和完成造舰的通知均不能证明发起了造舰订单。此次未在导出表找到常规舰队增援入口|
|[stellaris-mcp v0.8.3](https://github.com/Yidhar/stellaris-mcp/releases/tag/v0.8.3)|[增援实现第 282 至 328 行](https://github.com/Yidhar/stellaris-mcp/blob/v0.8.3/stellaris_bridge/src/fleet_manager.cpp#L282-L328)读取本地玩家的舰队模板，并用本地玩家国家编号发出命令。发布说明限定 Windows x64 的特定构建|现有增援接口不提供选择其他 AI 帝国的参数。传入舰队编号不能替代指定发令国家。它的成功提示只表示已派发请求，不能据此认定已入队。未找到该版的 Mac 实现|

这两种成品都不能直接满足四海的要求。下一步应先确认 Mac 端是否存在能区分普通 AI 帝国与玩家、能读出本国待建订单的接口。只有明确支持普通 AI 帝国的入口才进入隔离实测。先记录同一国家、同一舰队的模板缺口、现有队列和可用资源。仅在有缺口、船坞可用、付得起且没有重复订单时发一次请求。核对新订单、扣费、交付及补入哪支舰队，期间同时记录原版自行发起的订单。失败时区分权限拒绝、未排队、取消和无法归因。不得用切换玩家国家、凭空生成舰船或单次出现新船代替验收。

### 战后请求重算与付款的区别

4.6.2 本机导出的 `effects.log` 第 3698 行列出 `run_ai_strategic_data`，原版在启用 `ap_imperial_prerogative` 时使用。四海收到最后一场战争结束后的复查结果，在同一次复查已经选定补造或升级、实际预算条件仍成立时调用一次。这里请求重算的是本国全部战略数据。引擎会更新哪些具体缓存、是否在当日重排造舰计划以及耗时均未实测。不能将 `SIHAI142 NAVY refresh requested` 计为新订单。

RC17 还会在停战期满选定戒备对象且通过备舰检查时请求重算一次。`SIHAI149 NAVY refresh truce` 记录该请求，不能证明船厂接单。

[舰船材料采购](CANDIDATE-110.zh.md#舰船材料如何付费)使用 Stellar 已有脚本，核对本国交易前后的两项库存。它可以在没有新造舰订单的情况下发生。观察时分别保留重算请求、实际材料交换和新舰交付。

### 星堡自动配装

本机 4.6.2 导出的 `effects.log` 第 4042 至 4044 行列出国家效果 `rebuild_owned_starbase_designs`。`common/policies/06_policies_fleets_and_starbases.txt` 的舰船武器偏好与玩家专属的星堡偏好分开处理。四海只沿用已有的 AI 舰船政策入口。能否同步改变星堡的有效偏好，要读回游戏结果。

1. 在已有战损调整中记录舰船与星堡原先一致的武器偏好。调整成功且二者共同转到新的动能或能量偏好时，检查本国主星堡和其他基地。失控、停用、交战、舰队升级或缺少核对对象时跳过全国重选。舰队升级检查无法证明星堡建设队列为空。
2. 查找一座可用、达到星港规模且尚未识别出目标部件的普通星堡。找到后先清除当次许可，再请求游戏重选全国星堡设计。只用一座星堡核验，无法推断其余星堡的结果。
3. 日志中 `SIHAI141 STATION` 的 `blocked` 和 `no_witness` 表示未发请求。`issued` 只证明脚本走到了调用处。`new_part` 表示同一座星堡在调用后立即读到了目标部件，不能证明一定由此次调用引起。`unconfirmed` 包含没有变化、变化延后和未识别部件。若没有这些记录，先核对政策有没有成功切换、星堡偏好有没有随之改变。

此命令不会替普通舰队下单。军舰补员仍须分别核对付款、排队和交付。

### Mac 4.6.2 的补员观察

本机游戏可执行文件的 arm64 和 x86_64 两个架构中，按已定义的外部导出符号核对，仅见 `_main` 和 `__mh_execute_header`。这限定了可直接复用的公开入口，不能据此断言引擎内部没有相关功能。已核对的脚本中，`on_ship_order` 由现役舰船开始执行命令时触发，`starbase_buildable_is_in_queue_before` 比较的是基地模块和建筑在队列中的顺序，两者都无法提供新增军舰订单的记录。

[控制台命令说明](https://stellarisdb.com/console-commands)列有 `dump_ai_build_plan` 和 `save_detail_ai_build_plan`。本机 4.6.2 arm64 中也有对应的帮助文本。简体中文的 `BUILD_PLAN_ENTRY` 列出星球、建设项目和权重，不能证明能读出军舰订单。此次未执行这些命令。`create_ai_build_plan` 会主动重算计划，不能作为只读核验手段。

本机 `interface/fleet_manager_view.gui` 有舰队数量、目标编制、补员按钮和队列控件，`interface/starbase_view.gui` 也有船坞队列。界面占位符需要特定的显示上下文，本机导出的脚本表未给出从普通 AI 的事件作用域取这些值的方法。

[隔离观察工具](../native/README.zh.md)分两部分。日志工具跟踪战损后同一舰体的完工、归队、参战和再次损失。状态工具单独核对某一时刻的编制、名册和船坞记录，尚未用本机实测数据验证。两者均未接入引擎的发令过程。若无法确认发令国家、队列变化及实际扣费，补员接入仍记为未完成。

[4.5.2 的造舰记录](https://github.com/MattMills/stellarstellaris-win/blob/master/docs/shipbuilding.md#L37-L49)和[建造项目关联](https://github.com/MattMills/stellarstellaris-win/blob/master/docs/construction.md#L7-L15)给出了候选字段。RC9 的离线读取器只在项目回指同一队列、建造地点吻合、存在明确的舰船设计且没有识别到升级对象时列出候选。另查付款国与船坞所有者是否相同。不能确认的条目保留为未知。没有读取任何存档，也没有验证 4.6.2 沿用这些字段。

即便辨认出同类在建项目，也要排除战损前的订单。[旧版 AI 舰队记录](https://github.com/MattMills/stellarstellaris-win/blob/master/docs/ai_fleets.md#L255-L281)提示舰船可能在完工后才分配到舰队。验收时把新项目出现、资源支出和舰船加入原舰队分开。单次状态记录不能确定四海发出了命令。

### 防御战中的原版援军合同

4.6.2 的效果说明列出带接收方的 `issue_contract`。本机原版 `common/missions/missions/02_contracts.txt` 中的 `contract_join_war` 在发布时标记合同，接单时把承接方加入雇主当时的所有战争并登记雇佣关系。RC19 用这两个不同的结果核实发布和加入原战，另查调用前后的贸易库存。是否接受、是否派舰抵达、战斗结果均须分别核对。该接口不能给普通帝国的造船厂下订单。

[C++ 状态核对工具](../native/README.zh.md)新增两次记录对比，区分早已在建、同编号异项及可能新增的本国订单。不向游戏发送命令。未用 4.6.2 实际队列验证字段。

## 部分船型可以指定保有数量

本机 4.6.2 的 `common/ship_sizes/00_ship_sizes.txt` 第 19–24 行区分占比和数量目标，第 638–642 行和 1017–1019 行分别定义泰坦和殖民舰。生物和天灾泰坦另见 `00_biogenesis.txt` 与 `25_cosmogenesis.txt`。原版殖民舰目标见 `common/script_values/00_script_values.txt` 的 `desired_colonizers`。

RC20 的[生成步骤](../tools/prepare_hull138.py)先核对上游定义，再让原有数量字段读取[殖民舰](../mod/sihai/common/script_values/sihai_colonizer153.txt)和[三类泰坦](../mod/sihai/common/script_values/sihai_capital154.txt)的目标。其余 15 种按占比分配的船型沿用占比。脚本能改变希望保有的数量，不能单凭这个数值确认引擎已分配具体船坞。验收需区分目标求值、可识别的新订单、实际交付和归队，现有 C++ 工具只做观察。

## 区分事件采样与游戏配置求值

4.6.2 导出的 `triggers.log` 第 2207 至 2209 行允许在条件中使用 `log`。RC21 仅在隔离观察目录里给实际造舰预算和舰种定义增加[读取记录](../tools/observe_demand155.py)。记录放在原条件之后，无论记录本身返回什么，增加的条件都为真。数量公式在事件和舰种定义中分开命名，以免把事件自己调用公式算作游戏读取。仅有读取记录无法证明船坞收到新订单。没有日志时也不能直接认定未读取。

[本机 C++ 工具](../native/README.zh.md)另行检查测试状态中前份船坞项目消失与后份出现新舰的时间关系。项目与实舰没有得到证实的共用编号，只列匹配范围。缺少进度、资源详情或编制目标时保留能核实的身份，不据此估算扣款和缺编数。

## 同星系的合编请求

4.6.2 的本机导出列出舰队效果 `queue_actions` 和舰队订单检查 `merge_fleet_order`。动作写法参考 [Aggressive Crisis Engine 的公开用例](https://github.com/OldEnt/stellaris-aggressive-crisis-engine/blob/master/events/acemod_fleet_events.txt#L6013-L6021)。该例针对特殊势力，不能证明普通 AI 在本版游戏里会接受或保留命令。

RC22 的[战损事件](../mod/sihai/events/sihai_refit.txt)只在本国已有单舰完工后处理。原舰队和新舰均以国家和对象双向标记核对。记录原舰队到战后复查最多 1,120 天。接受新舰的期限最多 300 天，同时必须仍在对应船型的观察期内。复战时撤销待办。对方舰队、租借舰、联盟舰、两次损失涉及多个舰队的情况不发令。合编不会新增舰艇或改变资源，不清空任务，不下达跨星系移动指令。[验收方法](DECISIONS-110.zh.md#rc22-隔离观察的验收办法)将原版先行分配、请求、合并命令与最终名册分开统计。船坞生产订单仍缺直接接口。

## 下一次实测怎么判断成效

以一次对接壤邻国的决策为单位，分别看军情取得、目标入选、正式议案、引擎事件和结果。每个环节都可能失败。没有有效目标时应当知道是停战、无宣称、情报不足、力量不够，还是缺少其他条件。若看到同一议案反复被自己的冷却拦截，先修四海。若看到引擎接单后频繁取消，才有依据调查该动作的控制权。

目前没有实际数据证明普通国家舰队被两个 AI 同时指挥。也没有证据表明每次提名落空都源于引擎否决。参见[两段旧局记录与新候选检查](CANDIDATE-110.zh.md)。
