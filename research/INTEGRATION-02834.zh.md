# 四海 AI 0.28.34 文明取向实测

**新局进入 2202 年，观察到三类本国条件。原版建筑添加出现失败记录，这一版未通过验收。** 朋友的 0.26.0 播放集保持原样。

## 实测了哪些选择

2026 年 12 月 21 日 06:56:36，用 Apple Silicon 的 arm64 入口启动《群星》4.6.2，仅在独立用户目录启用测试包，1280×800 窗口，关闭自动存档。没有使用多线程入口、控制台、日常播放集或旧存档。地球联合国，600 恒星，椭圆，上将，非铁人，超空间航路 1×。启动种子 692537110，世界种子 420316844。06:57:50 记录版本与首个登记的电脑帝国。

- 2201 年 1 月 1 日，12 个不同名称的电脑帝国选择方向，6 个科研，3 个内政，3 个对外交流。7 个帝国的选择至少命中一项直接支持条件，5 个命中思潮，3 个命中权力制度，1 个命中国民理念，类别有重叠。另 5 个选中的方向没有命中这三类直接支持条件。
- 祖默邦联选择交流，同时符合思潮和国民理念，此后通过科研计划。天选民选择内政，符合思潮和权力制度，也通过了内政计划。达尔枢纽选择科研，符合权力制度，次年通过科研计划。不能根据名字推断具体政体。开局八年内的记录只显示选择与哪类条件相符，不显示未选项或决定性原因。
- 2200 年 11 月 19 日首个受检勘测消息确实来自单船，找到了科研舰队并通过所有权、控制权和租借检查。目标可见且已勘测。未记录舰队与目标在同一星系，未给船队记功。无法判断舰队已移动、目标类型不同还是比较条件不成立。0.28.32 的租借类型错误未重现。

## 新发现的建筑错误

06:59:20 的错误日志记录了一次奢侈住所添加失败，条件中可用舒适度低于 500 未满足，其他豁免也未满足。原版定义在 common/buildings/07_amenity_buildings.txt。四海对这项建筑只有排队与完成类别检查，未直接发出添加指令。四海对建设倾向的间接影响不能排除。

同秒的四海消息来自[建筑完成通知](../mod/sihai/events/sihai_projects.txt)调用的[项目复核](../mod/sihai/common/scripted_effects/sihai_orders.txt)。记录没有共同的地点和订单标识，不能认定两者是同一项目。原检查依赖最近变化的建筑类型，不能证明建筑实际增加。应保留之前的所有权与冲突检查，并保守地核实建筑存量。

出现这条错误后停止测试。2202 年 6 月 8 日从菜单退出，06:59:35 游戏返回 0，进程消失，隔离崩溃目录为空。窗口工具在退出时返回文件读取错误。错误日志共 63 行，其中 26 条工坊路径提示、1 条难度同名提示和 36 行建筑错误详情。另有 9 条 DLC 挂载失败输出。未测到再次选择，不能判断新规则是否减少来回切换。

## 帝国如何选择方向

本版先看本国的思潮、有效国民理念和权力制度。三者各自决定倾向，当前机会决定有没有得选，国内压力和过去执行得好不好会影响取舍。其他帝国的来信、投票、警报和善意不直接参与抽取长期方向。

| 本轮方向 | 支持这项选择的思潮 | 相关国民理念举例 | 本版给予倾向的权力制度 |
|---|---|---|---|
| 内政 | 排外、唯心 | 内圣之道、能工巧匠、死亡教团、失控机仆、议会制度 | 独裁、蜂巢 |
| 科研 | 唯物 | 技术治国、天然神经网络、自省 | 寡头、机械智能 |
| 边疆 | 军国、威权 | 私营勘探者、野蛮掠夺者、种族洁癖、噬杀蜂群、铁心灭绝者、同化斗士 | 帝制 |
| 对外交流 | 亲外、和平、平等 | 商人公会、外交使团、公共关系专家、共情者 | 民主、企业 |

以上是四海的设计取舍。原版的对外关系限制照常生效。有机体和格式塔可以通过不同条件偏向同一方向。格式塔没有常规思潮加权。特殊国家仍需具有四海普通电脑帝国的参与资格。

- **持续影响。** 同一方向内，思潮权重乘 1.9，相关极端思潮另乘 1.2，有效理念乘 1.85，权力制度乘 1.45。一个类别内满足多项仍只算一次。原版相关 AI 性格只在没有对应理念加权时乘 1.1。四海的随机性格对此次方向最多乘 1.06。以上是相对权重，最终仍在合格选择中按权重抽取。不能按倍率推算某个因素决定了多少次行动。
- **延续与重审。** 当前方向保留 900 天。另记上次选择 1440 天，只记一项。再次选择时，若思潮、理念或制度中至少有一种仍支持上次方向，可以额外乘 1.65。派系变化、民主或寡头等制度的换届信号，以及较高难度下对应的项目压力会取消这次延续加权。原有改革重审会清除这份记录。没有上次方向的旧国家不追填历史。
- **行动受到约束。** 没有扩张或勘察机会时不选边疆，不能正常开展外交或实行内圣之道时不选对外交流。遇到资源短缺、紧急边防或战后恢复时，仍先处理现实需要。四海提出科研、内政、商业、协定、选址或宣称计划时，会直接复查相关方向有没有本国制度支持。随机性格对这六类提案的额外加权降至 1.05。
- **外交。** 随机抽到谨慎的国家不会再仅凭这一点被排除在合作姿态之外。排外、征服倾向与民族主义热忱仍要求更具体的理由。对通行邀请、预警后开放边境等决定，随机性格的单项倍率调到 0.95 或 1.05。已有承诺、真实损害和原版禁令继续单独判断。
- **仍有边界。** 制度对重审和资格的影响与普通倍率分开。没有把每种政体限定为一条路线，也没有为所有国民理念写专属行动。个体差异可能重合。四海不接管舰队微操，没有把对方友好的次数当成支持本国长期路线的依据。

## 代码与原版依据

| 复核内容 | 文件 |
|---|---|
| 三类本国条件、领导人及派系变更 | [国家条件](../mod/sihai/common/scripted_triggers/sihai_plan.txt) · [换届和年度审议](../mod/sihai/events/sihai_plan.txt) |
| 方向、历史记录、具体提案与条件日志 | [国家计划](../mod/sihai/common/scripted_effects/sihai_plan.txt) |
| 合作条件和通行反应 | [合作与通行](../mod/sihai/common/scripted_triggers/sihai_accord.txt) · [回应](../mod/sihai/events/sihai_accord.txt) · [预警](../mod/sihai/common/scripted_effects/sihai_passage.txt) |
| 勘测输入、所属舰队、所在星系和原队伍 | [勘测复核](../mod/sihai/events/sihai_survey.txt) |
| 脚本、作用域与旧版事件入口检查 | [条件检查](../tools/check_game_interfaces.py) · [输入类型检查](../tools/check_engine_scopes.py) · [旧版入口](../tools/check_save_surface.py) |

已对照本机 4.6.2 原版 common 下的 scripted_triggers/00_scripted_triggers.txt、governments/authorities、governments/civics、personalities 及外交限制。普通思潮判断包含对应的极端思潮，格式塔的蜂巢与机械智能分别按原版政体判断。这里给出的倍率和方向划分是本 Mod 的设计选择。原版意见和条约条件继续有效，没有为极端唯物和极端唯心再重复扣分。[十一类国民理念的具体行为](INTEGRATION-02832.zh.md) · [上一版的独立单局](INTEGRATION-02833.zh.md)。

静态检查覆盖 250 份文本、305 个事件、314 个效果、634 个条件。对照 37 组历史输入，旧事件入口和延时处理未发现丢失，未解释的旧标记 sh_local_rest 仍待核实。没有读写旧局以验证存档反序列化，无法保证升级安全。

## 附录　实机日期与日志节选

只保留游戏日期和本局选择、命中条件、计划与部分观察记录，省略引擎文件位置。

```text
[2200.1.1] SIHAI START 0.28.34 single player
[2200.1.1] SIHAI REGISTER 0.28.34 first eligible AI
[2200.1.2] SIHAI NOTICE 0.28.34 requested
[2200.11.19] SIHAI SURVEY source ship
[2200.11.19] SIHAI SURVEY science class
[2200.11.19] SIHAI SURVEY own fleet
[2200.11.19] SIHAI SURVEY in range
[2200.11.19] SIHAI SURVEY charted
[2201.1.1] SIHAI PRIORITY research 瓦鲁特星海统治集团
[2201.1.1] SIHAI BASIS ethic 瓦鲁特星海统治集团
[2201.1.1] SIHAI PRIORITY research 皮伊尔独存实体
[2201.1.1] SIHAI PRIORITY exchange 祖默邦联
[2201.1.1] SIHAI BASIS ethic 祖默邦联
[2201.1.1] SIHAI BASIS civic 祖默邦联
[2201.1.1] SIHAI PLAN ENACT LAB 祖默邦联
[2201.1.1] SIHAI PRIORITY exchange 全能族序列
[2201.1.1] SIHAI PRIORITY domestic 利希纳基金会
[2201.1.1] SIHAI BASIS ethic 利希纳基金会
[2201.1.1] SIHAI PRIORITY research 扎伊瓦邦联国
[2201.1.1] SIHAI PRIORITY domestic 创泽鲁恒星霸权
[2201.1.1] SIHAI BASIS authority 创泽鲁恒星霸权
[2201.1.1] SIHAI PRIORITY research 布夫轰顿神权国
[2201.1.1] SIHAI PRIORITY research 达尔枢纽
[2201.1.1] SIHAI BASIS authority 达尔枢纽
[2201.1.1] SIHAI PRIORITY research 人类联邦
[2201.1.1] SIHAI PRIORITY exchange 忒伊亚保护者联邦
[2201.1.1] SIHAI BASIS ethic 忒伊亚保护者联邦
[2201.1.1] SIHAI PRIORITY domestic 天选民
[2201.1.1] SIHAI BASIS ethic 天选民
[2201.1.1] SIHAI BASIS authority 天选民
[2201.1.1] SIHAI PLAN ENACT CIVIC 天选民
[2201.1.13] SIHAI ACCORD no options
[2201.4.24] SIHAI ORDER ACCEPT
[2201.7.29] SIHAI ORDER ACCEPT
[2201.10.5] SIHAI ORDER ACCEPT
[2202.1.1] SIHAI PLAN ENACT LAB 祖默邦联
[2202.1.1] SIHAI PLAN ENACT CIVIC 利希纳基金会
[2202.1.1] SIHAI PLAN ENACT LAB 扎伊瓦邦联国
[2202.1.1] SIHAI PLAN ENACT LAB 达尔枢纽
[2202.1.1] SIHAI PLAN ENACT LAB 人类联邦
[2202.1.1] SIHAI PLAN ENACT LAB 忒伊亚保护者联邦
[2202.1.13] SIHAI ACCORD no options
[2202.1.26] SIHAI ORDER ACCEPT
[2202.4.27] SIHAI PROJECT DOMESTIC COMPLETED
```
