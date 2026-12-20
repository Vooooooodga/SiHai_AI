# 四海 AI 0.28.33 单机实测与文明差异

## 这次测了什么

2026 年 12 月 21 日在 Apple Silicon 的《群星》4.6.2 上，直接以 arm64 启动，只启用从测试包解出的 0.28.33。独立用户目录，1280×800 窗口，关闭自动存档。没有使用日常启动器、多线程插件、控制台或个人存档。

- 06:44:07 启动，06:45:19 开始生成星系，启动种子 2091072020，世界种子 274328149。
- 地球联合国，上将难度，非铁人，600 恒星，椭圆，超空间航路 1×。隔离配置中高级帝国为 0，资源丰富度原始值为 1，未核对资源倍率界面。
- 06:45:30 记录启动和首个 AI 登记。2200 年 1 月 2 日有发送版本通知的请求，未展开核实通知文字。玩家选择了原版的“拥抱新生命的纽带”，随后略过“宜居星球调查”。

### 第一轮选择

2201 年 1 月 1 日，日志里有 14 个不同的电脑帝国名，各有一次选择。下表只统计该日的四海优先事项。方向有效期为 900 天，计划能否通过还要看财政、治理和风险。

| 优先事项 | 帝国数 | 其中的例子 |
|---|---:|---|
| 内政 | 6 | 人类联邦、星海弥兰会议 |
| 对外交流 | 5 | 曼达苏拉动力公司、瑟姆拉星海联邦 |
| 科研 | 3 | 辛达里协议、昆丹帝国 |
| 边疆 | 0 | 上一版另一局曾出现，本次首轮没有 |

2200 年，星海弥兰会议、提留林奈斯聚落国同盟与星海乌德卡冯哥联盟之间有 12 条双边观察日志，其中包含同一对国家的重复记录。随后三国的首轮选择都是内政。协议观察、合作意愿、好感上升、主动放行和实际履约需要分别核实，不能按条数推算。

首轮能确认不同国家作了不同选择。没有记录每个国家的全部思潮、国民理念与可选项，不能把差异归因到某个单独因素。

### 从选择到执行

- 2201 年 10 月 25 日，弥特隆圣洁神权国实际把贸易政策换成了消费品方向。四海只有核对新政策已生效并进入冷却后才记录切换。2202 年 1 月 10 日，75 天后同一帝国仍通过贸易取得消费品，能源收支为正，消费品收支不为负。没有记录触发切换的具体缺口，也没有把此后收支归功于单项政策。见[政策条件](../mod/sihai/common/scripted_triggers/sihai_supply.txt)、[切换](../mod/sihai/common/scripted_effects/sihai_supply.txt)和[回访](../mod/sihai/events/sihai_supply.txt)。
- 2202 年 1 月 1 日，8 个不同名字的帝国通过了计划，其中科研 5 个、内政 3 个。人类联邦先选内政，后来通过内政计划。曼达苏拉动力公司先选对外交流，后来通过内政计划。星海乌德卡冯哥联盟先选内政，后来通过科研计划。不能据此断言已建成研究设施或签订了条约。
- 2201 年 6 月 2 日出现区划订单记录，四海观察到了订单，无法据此确认是谁发出了订单。

### 再次选择

2204 年 1 月 1 日，同一批 14 个名字各有一次选择。边疆 5、科研 4、对外交流 4、内政 1。12 个国家改变了方向。辛达里协议仍然重视科研，乌尔图多聚群仍然重视对外交流。此前三国的双边观察随后出现分化，星海弥兰会议选择科研，另外两国选择对外交流并通过协定类计划。优先事项会参与提案选择，计划还要单独审议。无法推断这两国互相签了协定。

本次方向变化较多。首次选择时没有国家选择边疆，后续机会可能改变，部分方向也要满足资格要求。当前 900 天到期后可以重新选择，有长期性格偏好，但没有让上次入选的方向自动获得加权。需要结合多个自然开局的可选项和实际行动判断连续性，不能仅用首轮的比例调高或调低合作。

游戏还记录了多次次日核实采矿站、本土项目竣工、殖民开工和后续复核。只能确认对应条件被满足，无法从这些记录得出四海提高了经济产出。

第三轮在 2207 年 1 月 1 日发生，14 个国家中 8 个优先边疆、3 个科研、2 个内政、1 个对外交流。按同名帝国与 2204 年逐项对照，8 个改变了方向。三次观察属于同一局，不能当成三个独立样本。

### 科研伙伴的通行调查

2207 年 1 月 13 日出现调查启动，4 月 28 日出现“两次检查均开放”和“未目击”。[通行调查](../mod/sihai/events/sihai_accord.txt)复查的是原科研伙伴。符合条件的来访需要在本国境内、传感器可见、未隐形、未瘫痪的对方科研船或工程船。本次未取得此类证据，没有由这次调查直接转入合作。不能证明期间始终开放、对方从未派船或双方关系已经变化。这也不代表间谍网调查得到验证。

## 测试边界

- 2207 年 8 月 21 日从菜单退出到桌面，本地时间 06:51:40 收到游戏退出码 0，进程已不在，隔离崩溃目录为空。退出时窗口控制返回文件读取错误，退出结论以实际子进程状态为准。没有强退或自动重启。
- 错误日志 27 行，26 行工坊路径缺失，1 行难度同名定义，游戏提示采用四海定义。另有 9 条 DLC 挂载失败输出。没有出现上一版的勘测类型错误，但也**没有触发单船通过整套检查的确认记录**。尚不能确定是来源、时机还是后续资格限制，原科研队伍完成任务也未验证。下一步先区分收到的消息类型、舰队定位和可见性条件，再评估勘测结果。保留所有权、传感器和队伍核实要求。
- 这次没有验证全面的外交平衡、人口掠夺后 12 年的变化、是否正确重新分配每个星球、战争行为、中后期表现或 Windows 启动器。未做原版对照。旧版事件入口保留的静态检查无法保证旧档升级安全。**正在玩 0.26.0 的战役请继续使用原播放集。**

## 勘测时的实际问题

4.6.2 的原版说明写的是科研舰队。上一局引擎实际把一艘船交给四海，直接询问它是否被租借时出现错误。两者都可能作为输入，因此先找所属舰队，再核对舰种、所有权、控制权、租借状态、所在星系、勘测与传感器范围。有观察任务时，还要确认舰队和带队科学家正是当初登记的那一对。

同一项静态检查加入单船路径后，在 0.28.32 找到了三处类型不匹配，分别为入口的租借判断、原舰队标记与复核时的租借判断。实机只报告了入口错误。改后对两种输入都检查，未检出类型不匹配。没有收到勘测来源时仍不记功，不把交换星图当作本国科研船完成任务。

| 可查证的内容 | 对应位置 |
|---|---|
| 只在单船通过整套勘测入口时记一条诊断，游戏内十年最多一次，不改变决策 | [勘测事件](../mod/sihai/events/sihai_survey.txt) |
| 同一舰队和科学家是否仍在一起 | [科研队伍](../mod/sihai/common/scripted_triggers/sihai_survey.txt) |
| 选择与计划通过时在本机日志标注帝国名，不增设玩家弹窗 | [国家计划](../mod/sihai/common/scripted_effects/sihai_plan.txt) |
| 同时检查单船和舰队 | [输入类型](../tools/check_engine_scopes.py) · [调用条件](../tools/check_game_interfaces.py) |

## 文明差异

[开发顺序与验收条件](CIVILIZATIONS.zh.md) · [上版的实机记录](INTEGRATION-02832.zh.md)。本版保留以下规则。表格描述脚本允许发生的行为，未逐项在实机验证。

| 文明 | 触发条件与四海的选择 | 你可能看到的差别 |
|---|---|---|
| 技术治国 | 正在研究时更倾向科研方向。国家已通过科研计划且可更换科研政策时，提高计算技术的优先度。 | 具备科技至上的帝国可能偏向计算技术。具体科技仍由游戏选择。 |
| 能工巧匠及企业对应理念 | 工匠已经成规模、没有贸易区和在岗交易员的工坊，在消费品净收入不足时避开转军工，补工匠时优先考虑有工厂区的合适星球。 | 贸易副产出不再一律压低这些工厂的选择机会。 |
| 商人公会 | 政治家在岗且有贸易区、交易员或足够贸易劳力时，四海在多种转型和首矿候选中保留这类城市。 | 有商业协议的伙伴也更易被列为通行洽谈对象。 |
| 种族洁癖 | 舰容利用率低于 65%、合金不足 400、消费品超过 650，且原料、收支与内政条件允许时，可提前考虑军工。 | 不必等到战败才考虑补铸造岗位或转军工星。 |
| 噬杀蜂群 | 有科研计划，能合法调整研究方向时，即便没有正在推进的相关飞升，也可考虑生物学。 | 科研政策可能更早转向生物学。 |
| 铁心灭绝者 | 有防务需求，舰容利用率低于 75%，能源库存超过 450、净收入至少 6 且满足合金舰船预算条件。 | 更倾向把合金留给舰船，具体建造仍由原版决定。 |
| 同化斗士 | 有正在同化的人口，当地住房为负且有扩建空间时，符合财政条件就暂缓当次外拓计划。 | 可能先处理本土住房，同时保留原有生产分工。 |
| 失控机仆 | 有失业的有机宝贝、当地可建且财政允许时，本轮先不选拓疆或对外经营。接待型机仆排除在这项检查之外。 | 有机会把支出留给国内，不能保证建成庇护所。 |
| 内圣之道 | 没有殖民安排时，降低新一轮外拓倾向。原版外交限制继续生效。 | 更倾向留在境内发展，仍可在有合适机会时殖民。 |
| 野蛮掠夺者 | 对方仍关闭边境又没有防御约定时，不因预警单方面放行。掠来人口造成住房紧张时，未来 720 天调整内外发展取舍。 | 可能拒绝通行，或在有安置压力时转向内政。 |
| 死亡教团及企业对应理念 | 祭品与行政岗位同时有人、满足社会条件时，保护当地分工并更倾向内政。仅有祭品提供的科研不能使星球成为科研候选。 | 更少因科研副产出把祭祀星转成科研星。四海不替它执行献祭。 |

## 附录　日期与游戏日志节选

只保留本次新局的游戏日期与四海消息，省略引擎位置。按原顺序列出三个年度的方向、各年计划通过、政策回访、通行调查及部分工程记录。没有列出的事件不能仅凭本表判定从未发生。

```text
[2200.1.1] SIHAI START 0.28.33 single player
[2200.1.1] SIHAI REGISTER 0.28.33 first eligible AI
[2200.1.2] SIHAI NOTICE 0.28.33 requested
[2201.1.1] SIHAI PRIORITY research 辛达里协议
[2201.1.1] SIHAI PRIORITY exchange 曼达苏拉动力公司
[2201.1.1] SIHAI PRIORITY domestic 联合伊垂兰联合
[2201.1.1] SIHAI PRIORITY domestic 伟大艾卜西安邦
[2201.1.1] SIHAI PRIORITY domestic 星海弥兰会议
[2201.1.1] SIHAI PRIORITY exchange 库瓦格虔圣基金会
[2201.1.1] SIHAI PRIORITY research 弥特隆圣洁神权国
[2201.1.1] SIHAI PRIORITY research 昆丹帝国
[2201.1.1] SIHAI PRIORITY exchange 乌尔图多聚群
[2201.1.1] SIHAI PRIORITY domestic 人类联邦
[2201.1.1] SIHAI PRIORITY domestic 星海乌德卡冯哥联盟
[2201.1.1] SIHAI PRIORITY domestic 提留林奈斯聚落国同盟
[2201.1.1] SIHAI PRIORITY exchange 瑟姆拉星海联邦
[2201.1.1] SIHAI PRIORITY exchange 亚斯敦祝圣基金会
[2201.10.25] SIHAI SUPPLY 弥特隆圣洁神权国 switched
[2202.1.1] SIHAI PLAN ENACT CIVIC 曼达苏拉动力公司
[2202.1.1] SIHAI PLAN ENACT LAB 伟大艾卜西安邦
[2202.1.1] SIHAI PLAN ENACT LAB 库瓦格虔圣基金会
[2202.1.1] SIHAI PLAN ENACT LAB 弥特隆圣洁神权国
[2202.1.1] SIHAI PLAN ENACT LAB 昆丹帝国
[2202.1.1] SIHAI PLAN ENACT CIVIC 人类联邦
[2202.1.1] SIHAI PLAN ENACT LAB 星海乌德卡冯哥联盟
[2202.1.1] SIHAI PLAN ENACT CIVIC 提留林奈斯聚落国同盟
[2202.1.10] SIHAI SUPPLY 弥特隆圣洁神权国 covered
[2202.8.2] SIHAI PROJECT MINING VERIFIED
[2202.9.4] SIHAI PROJECT MINING VERIFIED
[2203.1.1] SIHAI PLAN ENACT LAB 辛达里协议
[2203.1.1] SIHAI PLAN ENACT LAB 伟大艾卜西安邦
[2203.1.1] SIHAI PLAN ENACT LAB 星海弥兰会议
[2203.1.1] SIHAI PLAN ENACT SITE 库瓦格虔圣基金会
[2203.1.1] SIHAI PLAN ENACT CIVIC 人类联邦
[2204.1.1] SIHAI PRIORITY research 辛达里协议
[2204.1.1] SIHAI PLAN ENACT SITE 辛达里协议
[2204.1.1] SIHAI PRIORITY research 曼达苏拉动力公司
[2204.1.1] SIHAI PRIORITY frontier 联合伊垂兰联合
[2204.1.1] SIHAI PLAN ENACT LAB 联合伊垂兰联合
[2204.1.1] SIHAI PRIORITY frontier 伟大艾卜西安邦
[2204.1.1] SIHAI PLAN ENACT LAB 伟大艾卜西安邦
[2204.1.1] SIHAI PRIORITY research 星海弥兰会议
[2204.1.1] SIHAI PRIORITY frontier 库瓦格虔圣基金会
[2204.1.1] SIHAI PRIORITY exchange 弥特隆圣洁神权国
[2204.1.1] SIHAI PRIORITY frontier 昆丹帝国
[2204.1.1] SIHAI PLAN ENACT CIVIC 昆丹帝国
[2204.1.1] SIHAI PRIORITY exchange 乌尔图多聚群
[2204.1.1] SIHAI PLAN ENACT LAB 乌尔图多聚群
[2204.1.1] SIHAI PRIORITY frontier 人类联邦
[2204.1.1] SIHAI PRIORITY exchange 星海乌德卡冯哥联盟
[2204.1.1] SIHAI PLAN ENACT PACT 星海乌德卡冯哥联盟
[2204.1.1] SIHAI PRIORITY exchange 提留林奈斯聚落国同盟
[2204.1.1] SIHAI PLAN ENACT PACT 提留林奈斯聚落国同盟
[2204.1.1] SIHAI PRIORITY research 瑟姆拉星海联邦
[2204.1.1] SIHAI PLAN ENACT SITE 瑟姆拉星海联邦
[2204.1.1] SIHAI PRIORITY domestic 亚斯敦祝圣基金会
[2204.1.9] SIHAI PROJECT MINING VERIFIED
[2204.2.28] SIHAI PROJECT MINING VERIFIED
[2204.3.17] SIHAI PLAN colony work started
[2205.1.1] SIHAI PLAN ENACT LAB 曼达苏拉动力公司
[2205.1.1] SIHAI PLAN ENACT SITE 伟大艾卜西安邦
[2205.1.1] SIHAI PLAN ENACT LAB 库瓦格虔圣基金会
[2205.1.1] SIHAI PLAN ENACT CIVIC 弥特隆圣洁神权国
[2205.1.1] SIHAI PLAN ENACT LAB 提留林奈斯聚落国同盟
[2205.7.16] SIHAI PROJECT MINING VERIFIED
[2206.1.1] SIHAI PLAN ENACT SITE 辛达里协议
[2206.1.1] SIHAI PLAN ENACT LAB 伟大艾卜西安邦
[2206.1.1] SIHAI PLAN ENACT LAB 星海弥兰会议
[2206.1.1] SIHAI PLAN ENACT LAB 弥特隆圣洁神权国
[2206.1.1] SIHAI PLAN ENACT LAB 星海乌德卡冯哥联盟
[2206.1.1] SIHAI PLAN ENACT LAB 提留林奈斯聚落国同盟
[2206.1.1] SIHAI PLAN ENACT PACT 瑟姆拉星海联邦
[2206.1.1] SIHAI PLAN ENACT CIVIC 亚斯敦祝圣基金会
[2206.1.13] SIHAI ORBIT research priority
[2207.1.1] SIHAI PRIORITY research 辛达里协议
[2207.1.1] SIHAI PLAN ENACT SITE 辛达里协议
[2207.1.1] SIHAI PRIORITY research 曼达苏拉动力公司
[2207.1.1] SIHAI PRIORITY frontier 联合伊垂兰联合
[2207.1.1] SIHAI PRIORITY frontier 伟大艾卜西安邦
[2207.1.1] SIHAI PRIORITY frontier 星海弥兰会议
[2207.1.1] SIHAI PRIORITY domestic 库瓦格虔圣基金会
[2207.1.1] SIHAI PLAN ENACT CIVIC 库瓦格虔圣基金会
[2207.1.1] SIHAI PRIORITY frontier 弥特隆圣洁神权国
[2207.1.1] SIHAI PRIORITY frontier 昆丹帝国
[2207.1.1] SIHAI PRIORITY research 乌尔图多聚群
[2207.1.1] SIHAI PRIORITY frontier 人类联邦
[2207.1.1] SIHAI PLAN ENACT SITE 人类联邦
[2207.1.1] SIHAI PRIORITY frontier 星海乌德卡冯哥联盟
[2207.1.1] SIHAI PLAN ENACT LAB 星海乌德卡冯哥联盟
[2207.1.1] SIHAI PRIORITY domestic 提留林奈斯聚落国同盟
[2207.1.1] SIHAI PLAN ENACT PACT 提留林奈斯聚落国同盟
[2207.1.1] SIHAI PRIORITY frontier 瑟姆拉星海联邦
[2207.1.1] SIHAI PRIORITY exchange 亚斯敦祝圣基金会
[2207.1.1] SIHAI PLAN ENACT PACT 亚斯敦祝圣基金会
[2207.1.13] SIHAI REVIEW option study
[2207.1.13] SIHAI ACCORD study started
[2207.4.28] SIHAI ACCORD open at two checks
[2207.4.28] SIHAI ACCORD study no sighting
[2207.5.4] SIHAI PROJECT MINING VERIFIED
```
