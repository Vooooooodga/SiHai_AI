# 0.28.46 · 库存预警、产业分工与主力留守

适用 4.6.2。仅静态检查。未运行模拟或游戏，未替换朋友版。

## 财政与建设

- [年度决策](../mod/sihai/events/sihai_plan.txt)的 125 号事件检查已登记、非游牧的电脑帝国。[库存与净收入](../mod/sihai/common/script_values/sihai_forecast.txt)沿用原版 trade_bonus 和 get_resource_amount 使用的数值读取方法。[期限判断](../mod/sihai/common/scripted_triggers/sihai_plan.txt)要求净收入为负且库存加上月净收入乘以月数后不大于零。只读本国数据，不写入资源。
- 能量、矿物和本国需要的食物、消费品先查六个月，再查十二个月。六个月内危险优先安排补给。十二个月内有压力且战线紧急、尚未达到原有配给条件，可以同时动员。其后保留原有低库存判断与紧急动员。第 4–6 档在没有更紧急事项时再查二十四个月。复议中的常规议案也会检查十二个月风险。
- [选择生产重点](../mod/sihai/common/scripted_effects/sihai_plan.txt)只在最早命中的时段内抽取一项，考虑两个月内见底、劳力适配、生物舰战时用粮以及民需与矿物同时吃紧。查日志时将 SIHAI FORECAST BAND 和 CHOICE 与实际库存核对。沿用 375 天生产标记，[六阶段经济计划](../mod/sihai/common/economic_plans/sihai.txt)再次检查低库存或二十四个月内的缺口。恢复后可停止额外侧重。年度判断无法捕获所有月内突变，既有补给标记也可能晚于收入恢复才到期。没有预知订单、市场价格或未来战损。
- [星球分工](../mod/sihai/common/scripted_triggers/sihai_workforce.txt)在工厂、铸造、科研候选地检查对应竞争岗位或上游岗位。本地相应在岗规模达到 50 且全国余量偏低时，要求至少两处合格殖民地有相应在岗劳力。条件区分催化和珍珠潜水员。两处在岗不保证能完全抵消转型损失，小国可能因此推迟转型。

## 战时选择

- [战役](../mod/sihai/common/scripted_triggers/sihai_campaign.txt)的额外造舰安排检查矿物和适用民生资源。通常要求超过二十四个月，守方十二个月，近期本土陆战六个月。仍受能源、舰船原料、配给和厌战等条件约束。秘密备战查二十四个月。战损后按生物舰或常规舰分别看食物或合金。[支出意愿](../mod/sihai/common/scripted_effects/sihai_campaign.txt)也会依本土陆战与长期缺口变化。
- [普通分兵参数](../mod/sihai/common/defines/sihai_concentration.txt)将 4.6.2 的 NAI.FLEET_SUPERIORITY_FACTOR 从 1.5 改为 1.8。全局生效范围由引擎决定，不区分文化和难度。没有改危机专用参数或战力估值。不能保证停止分兵或改变特定目标选择，可能加重多线迟援，也可能和其他修改相同参数的 Mod 冲突。
- [盟友派援](../mod/sihai/events/sihai_aid.txt)要求[另一支闲置的本土舰队至少同等强](../mod/sihai/common/scripted_triggers/sihai_sortie.txt)。[首都检查](../mod/sihai/common/scripted_triggers/sihai_aid.txt)在首都遇敌或可见邻接敌军达到派遣舰队战力时拒派。守土或谨慎者也防范较弱的邻接敌军。只影响此次移动请求，原版仍可能重新调度。

## 证据与验收

本机静态检查覆盖 4389 处本地调用、327 个事件定义、17918 处指令角色，未发现角色冲突或已检查作用域不匹配。仍有旧的 sh_local_rest 只读记录。49 个历史参照中，0.26.0 的 165 个事件编号、77 个延迟目标未见类型丢失或处理缺失。未证明存档升级安全。回退请使用原播放集及升级前的存档副本。

后续实测须分别记录低资源和常规资源下的月净收入、库存、短缺持续时间、岗位变化与造舰交付。战争中核对首都传感器覆盖、出发前保留舰力、原版重新派遣、各战线兵力与失守率。加载无错误不能代替上述观察。
