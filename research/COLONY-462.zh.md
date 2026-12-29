# 查到宜居星，什么时候才会造殖民船

核对范围为本机《群星》4.6.2（9281）、Stellar AI（3610149307）和四海 RC40 生成后的完整合集。证据限于文件。这里的“计划”指游戏的 `ai_colonize_plans`，与四海的边境提名分开计算。

**一颗星球具备殖民条件，尚无殖民计划时，已查到的普通殖民船最低需求没有预造分支。** 计划数为零时，原版没有把最低需求设为 1，Stellar 的殖民加权也不会启动，四海不能用翻倍把零变为正数。现有船、已有订单、特殊事件及引擎其他下单路径仍需分别验证。

## 三方分别影响什么

| 环节 | 原版 | Stellar AI | 四海 RC40 合集 |
|---|---|---|---|
| 选择扩张方向 | 宜居度参考下限为 35%。少行星加权的阈值为 5，每少一颗加 0.25 | 每少一颗改为加 0.35。只有两颗时，这一项由 1.75 变成 2.05 | 完整勘测后的前哨候选限于可采矿或能补边界缺口的星系。只有一个己方邻居、无矿但有适居星的方向可能漏选 |
| 形成计划 | 殖民船计划与改造计划分开。例如荒野帝国按改造路径处理 | 读取已存在的计划 | 四海的勘测完成、提名前哨、建站和殖民意向都不能证明游戏已把某颗星球列入计划 |
| 普通殖民船最低需求 | 常规或觉醒帝国有至少 1 项计划时基础值设为 1。另有替代舰型的文明排除普通舰型 | 未改这两项需求定义 | 仅普通舰型改读 `sh153_colonizers`。至少 2 项计划、2 个不同己控星系各有合格星球，还需满足边疆方向、和平、财政与船坞等条件，才把这一项乘 2。计划总数不能证明对应这两个星系 |
| 普通殖民合金支出 | 预算有独立资格和资源条件，合格时基础权重为 0.5 | 和平、非游牧、有计划、无经济危机时乘 1.5。若殖民地少于 3 且无军事紧急，改乘 1.75。战争舰队优先时另有 0.25 系数 | 生成后的这段预算与 Stellar 相同。两种和平条件分别得到 0.75 与 0.875 的相对权重，不能解读成造船概率或资源数量 |

## 断点与验证

RC40 在本国新前哨有已勘测的可殖民目标、通过资格复查时，殖民选项基础权重 45 乘 1.55，前哨选项基础权重 32 乘 0.6。两项都参与时，仅算这一对系数，分别为 69.75 和 19.2。还有其他修正与竞争选项。

殖民选项获选后，`sh_settle_back` 给出最长 110 天的资金窗口。生成目录里 `sh_bid33_sh_settle_colony_alloys` 只有定义，没有支出项消费它。普通殖民船需求也不读这次获选记录。因而内部抽选结果无法通过上述两处直接影响该笔实际订单。工程船前哨扩张预算另有 1.25 与 0.8 两个方向的系数，不适用于殖民支出。

复验宜比较三个场景。第一组有已查明的本国宜居星、零计划。第二组有一项计划和新前哨。第三组有两项计划和两个合格星系。分别记录计划数、四海选择、游戏读取的预算和需求、实际船坞订单及同星系殖民。若船只早已存在，单凭抵达不能归因于本轮选择。

## 复核位置

- 原版 `common/defines/00_defines.txt`、`common/game_rules/00_rules.txt` 的 `should_colonize_use_terraform`、`common/script_values/00_script_values.txt` 第 294–315 行和 `common/ship_sizes/00_ship_sizes.txt` 的 `colonizer.ai_ship_data.min`。
- Stellar 的 `common/defines/9999_stellarai_defines.txt`、`common/scripted_triggers/stellarai_reactive_triggers.txt` 与 `stellarai_strategy_triggers.txt`、`common/scripted_variables/stellarai_vars_fleet.txt` 与 `stellarai_vars_economy.txt`。比对生成前后 `common/ai_budget/01_alloys_budget.txt` 的 `alloys_expenditure_colonies_expand`。特殊种族支出及食物、消费品、能量预算另查。
- [RC40 前哨资格](../mod/sihai/common/scripted_triggers/sihai_survey.txt)、[殖民比较](../mod/sihai/common/scripted_effects/sihai_settlement.txt)、[资金窗口](../mod/sihai/common/scripted_triggers/sihai_settlement.txt)、[普通舰型最低需求](../mod/sihai/common/script_values/sihai_colonizer153.txt)与[生成器的舰型适配](../tools/prepare_hull138.py)。以上断点以 RC40 提交 `b95f6f8` 对应的生成结果为准，后续版本须重新比对。
