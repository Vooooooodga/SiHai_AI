# 四海 0.33.0 · 同类预算和政策让权

本版只做静态检查。继续暂停旧局试升。参见[上次实机记录](INTEGRATION-0320.zh.md)。

## 预算分配

4.6.2 的 common/ai_budget/00_README.txt 第 18 至 36 行说明，每项权重占总权重的一部分。common/economic_plans/00_example.txt 开头说明同名计划可以合并，满足全部计划后还可选最低权重计划。仅把权重设为零不足以证明独占控制。保留原版预算、政策选项、经济计划和建筑。Rust 工具继续只读。主状态仍由游戏内 sh_mode30_enter 写入。舰队移动和交战由原版处理。

四海的 60 项预算里，35 项分属 11 组共享资源、支出类型和用途的预算。每次判断时，后项检查所有更高项的原始条件。相同国家在相同输入下每组最多一项符合，允许全部不符。其余 25 项保持原条件。不同用途仍竞争同一种资源，同用途的原版预算仍可生效。没有冻结库存或承诺特定订单。

以下是 [ai_budget](../mod/sihai/common/ai_budget/) 的优先顺序，每行从左到右。配套条件见 [sihai_plan.txt](../mod/sihai/common/scripted_triggers/sihai_plan.txt)。为避免过深调用，六项直接写入后续预算。检查器比对前项条件及后项排除式。

```
sihai_muster30_alloys sihai_plan_aid_alloys sihai_ready sihai_dispatch_alloys sh_refit28_build_alloys sihai_mask_alloy_ships
sihai_muster30_food sihai_plan_aid_food sihai_bio_ready sihai_dispatch_food sh_refit28_build_food sihai_mask_food_ships
sihai_drawdown_mine sihai_frontier_minerals sihai_station
sihai_drawdown_bio_mine sihai_frontier_food sihai_bio_station
sihai_buffer sihai_nonmineral_trade sihai_mat_market sihai_plan_commercial
sihai_local sihai_mat_industry sihai_plan_restore
sh_refit28_upgrade_alloys sihai_retrofit
sh_settle_colony_alloys sihai_plan_settle
sh_settle_nexus_alloys sihai_plan_mega
sihai_port_reserve sh_settle_outpost_alloys
sh_cap28_gas sihai_science_reserve
```

优先顺序是设计选择。战前集结排在联合造舰前，基础短缺优先于常规商业计划。若前项一直满足，后项可能一直不生效。新增判断也可能增加耗时。没有实测这两个影响。

## 政策变动

- [军工转换](../mod/sihai/common/scripted_effects/sihai_industry.txt)在执行前复查。未确认则停 360 天。[月检和政策变更](../mod/sihai/events/sihai_response.txt)发现已离开军工，放弃跟踪并停 3600 天。第 30 至 74 天月检若仍为军工，才记录 MILITARY RETAINED。[复员](../mod/sihai/common/scripted_triggers/sihai_security.txt)要求仍有四海转换记录。只能确认军工标记消失，不能区分民用与平衡。
- [贸易政策](../mod/sihai/common/scripted_effects/sihai_supply.txt)的两个方向先检查主状态。[月检、变更和第 75 天回访](../mod/sihai/events/sihai_supply.txt)发现政策与跟踪记录不同，结束旧观察并暂停 3960 天。切换未确认暂停 360 天。
- 两次读数之间改走又改回且未收到变化通知，仍可能漏判。记录只能证明观察到的状态，不能确定修改者。暂停只约束四海，可能延误财政纠偏。

## 旧档重载问题

只读比对上轮两个隔离目录的 2221.12.17 测试存档，副本内容一致。舰队 19 的九艘舰船中，28 和 16778624 属于该舰队且 disengaged=yes。舰队缓存脱离数为 2，战斗对手为舰队 105。战斗记录中的名称为紫红舰队和太空变形虫。重载时 10:27:10 报告舰船被送回战斗，早于 10:27:26 首条四海日志。存档在读入前就具备该状态，无法确定其成因、是否异常或四海是否间接参与。没有把存档纳入仓库。

## 验收边界

[接口检查](../tools/check_game_interfaces.py)核对分组、门槛、政策归属和让权。含原版的最长条件链 8 层，效果链 4 层。仍有 200 处输入类型未知，旧星球标记 sh_local_rest 缺少可见写入者。58 组历史接口对照不等同于实际读档。

下次隔离实测需分开记录三个问题。先检查无交战测试档的重载与退出，再观察动员期间的实际支出与交付，最后核对政策被改变后是否仍有四海反向切换。没有对应支出或政策证据的项目继续列为未验证。不对个人存档做试验，回退需恢复旧版播放集并读取升级前副本。
