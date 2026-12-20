# 情报如何改变军备决策 · 0.27.1

本次更新针对 4.6.2 的单机新局。只对已登记的普通 AI 之间生效。沿用 [0.27.0 的其他改动](INTEGRATION-027.zh.md)。新版本未进游戏验证，旧版的建网或任务完成记录不能代替本次验收。

## 同一个邻国，两种结果

若本国能直接看到对方舰队实力，沿用边境判断，无需为这个问题新派特使。看不清时，先看有无资格、余钱和人手，再决定是否花时间追查。调查期间可能先从别的渠道看清对方，也可能到行动结束仍然看不清。

假设起初看到本国较弱。难度 2–6 的 AI 可在 95 天后复核。期间如果对方已不占优，AI 更新判断，放弃这项额外投入。如果军力差距依旧，本国有可用船厂和物资，AI 可以提高短期造舰的预算权重。只有在本国此前输给该邻国或遭其反复宣称，又有足够民用余量、缺少合金收入且符合政策规则时，才进一步考虑改变经济政策。民主或和平主义帝国还需同时有败战及近期宣称。下表列出各环节的触发条件和记录。

| 步骤 | 脚本和条件 | 怎么核验 |
|---|---|---|
| 受理 | [10–13](../mod/sihai/events/sihai_security.txt)、[网络选择](../mod/sihai/common/scripted_triggers/sihai_security.txt)、[费用](../mod/sihai/common/scripted_triggers/sihai_intelligence.txt) | 原版收集情报基础费用为 20 影响力，维护费 4 能量，谍报力量成本 10。追加偏好要求能量净收入大于 4，难度至少 3 时还须影响力净收入至少 2 或库存超过 200。保留原有库存、防挤占与人手条件。难度至少 4 时另看本国可造船的条件、扩张机会或现行军工政策。实际开支由游戏决定。 |
| 确认 | [16–18](../mod/sihai/events/sihai_field.txt)、[对象与行动](../mod/sihai/common/scripted_triggers/sihai_field.txt) | 监视时看清会留下 `visible during watch`。匹配的行动完成后隔一天另查，须有本国回执和该对象标记，可见才会留下 `visible after receipt`。两种记录都无法证明情报由这次任务提供。没有新鲜舰队情报、回执过期、撤销或对象失效，都不能授权新增投入。 |
| 复议 | [判断](../mod/sihai/common/scripted_effects/sihai_intelligence.txt)、[229](../mod/sihai/events/sihai_intelligence.txt) | 对照 `SIHAI PROBE` 后的两个国名。排期后只复核一次。关系变动或信息过期记为 `lapsed`，实力反转记为 `revised`，政府忙、余量不足等记为 `unavailable`。其他边境的警戒和原版订单独立保留。 |
| 执行 | [合金及食物预算](../mod/sihai/common/ai_budget/sihai_defense.txt)、[军工政策](../mod/sihai/common/scripted_effects/sihai_industry.txt) | `ship preference opened` 只表明允许额外预算。相应的四海造舰权重在符合既有条件时乘 1.25，不改资源产出或舰船属性。难度至少 3 且另经政策检查才可能申请原版军工政策。`policy confirmed` 表示随后读到政策标志，仍需核对游戏界面及民用收支。政策受原版冷却约束，不随预算自动撤回。 |
| 观察 | [230、231](../mod/sihai/events/sihai_intelligence.txt)、[完工入口](../mod/sihai/common/on_actions/sihai.txt) | 约每 60 天单独检查原对象，最多三次，正常到第 180 天结束。只记首次观察到的本国军舰完工，限自有自控且有船厂的基地所在星系。`hull observed` 可能是更早就排队的订单。`closed unconfirmed` 也不能证明没有造舰。 |
| 中断 | [中断](../mod/sihai/common/scripted_effects/sihai_interrupt.txt)、[关系重建](../mod/sihai/events/sihai_age.txt)、[清理](../mod/sihai/common/scripted_effects/sihai_strategy.txt) | 联系重建清除这对国家的调查、回执、待复议及短期偏好，保留行动间隔和暴露代价。中断后允许没有结尾日志，不能当作正常完结或未生产。原版已在进行的建网和间谍行动不受强制取消。 |

## 证据与限度

本次核对了本机 4.6.2 的 `common/espionage_operation_types/operations.txt`、`common/intel_categories/04_intel_military.txt`、`common/policies/00_policies.txt`、`common/on_actions/00_on_actions.txt` 以及引擎生成的接口说明。脚本静态检查覆盖 143 个 TXT、184 个事件和 473 个命名条件与效果，未发现未定义的四海事件或命名调用。静态检查无法证实实际作用域、触发率、预算合并方式、政策成功率或性能。

条件只在检查时刻成立。船厂可能排满，联系和情报在两次复核间可能变化。政策一旦生效会依照原版规则影响合金和消费品生产，存在误判成本。比较是否值得继续调查目前使用阈值及权重，尚未对各种信息来源和机会成本求统一的预期收益。

后续实机验收应在安全的隔离新局中先检查 `SIHAI START 0.27.1`、`SIHAI REGISTER 0.27.1`、`SIHAI NOTICE 0.27.1` 和界面通知。再按同一国家及同一对象的时间线，分别核对未获得情报、失效、复议、预算、政策和完工。未自然发生的分支保留未验证。回退请见[安装与回退](../CURRENT.zh.md)。
