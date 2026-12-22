# 不开四海时，电脑会用哪些功能？

电脑已经可以主动选择部分谍报行动、响应附庸要求、安排发展计划。能在菜单看到一个行动，不代表每种性格都有它的选择规则。

以下为本机订阅文件的静态核对。假定不装四海及其生成补丁，同名文件以最后加载者为准。未单独运行无四海对照，权重不是百分比。基础包靠前，EED 和 CCO 在其兼容补丁之前，DPE 在 Bug Fix 之前。Stellar AI 也包含同名谍报策略文件，若它覆盖兼容补丁，下列策略示例可能不成立。

| 组件 | 什么时候有机会发生 | 影响 |
|---|---|---|
| Stellar AI | 受其管理、偏好征服的帝国在和平期宣称星系 | 记录宣称对象，后续可用于战略判断。不会因此立即宣战。 |
| EED + CCO 补丁 | 常规策略对邻国的间谍网权重乘 2。进取型策略偏向军国、排外等帝国，同时有战争、联邦、和平思潮等限制 | 从当前可用行动加权抽选。进取型和常规型拥有的行动清单不同。 |
| EED 工业破坏 | 进取型策略的对应权重平时为 0，宿敌或交战时为 20。需 Nemesis，有未受该破坏且破坏度不高于 75 的合格星球，间谍网没有其他行动 | 脚本标价 120 影响力，50 渗透力，维护 10 能源。能启动不代表一定成功。 |
| CCO 渗透舰队指挥部 | AI 专用目标为一般帝国，冷却结束，同一间谍网无行动。该策略基础权重 150，目标战力高于 15000、交战、宿敌各加 50 | 标价 80 影响力，28 渗透力，维护 10 能源。和平时也可能考虑。 |
| DPE + Bug Fix | 赢得战争的一方触发随机抽选。以领袖崇拜事件为例，须为帝制或独裁制、非唯物、有传统派系，且没有相关国民理念、既有崇拜或近期丑闻等阻碍 | 满足条件后才有机会进入政治事件。电脑无需主动发起。 |
| VER FunEFork | 收到臣服要求时，低信任情形可使接受评分减 100，可汗继承者有例外。军国且有帝国主义派系还可减 50 | 改变提案被接受的难易，不保证强国会主动要求弱国臣服。 |
| Expanded Mods Base、兼容补丁及 Ariphaos | 分别提供依赖、合并冲突和修正原版规则。四海合集只采用 Ariphaos 的局部修订 | 不代表同一套跨国决策。直接启用完整版和四海局部修订效果不同。 |

## 对应文件

- Stellar AI 的 common/on_actions/stellarai_strategy_on_actions.txt 和 events/stellarai_strategy_events.txt。
- 兼容补丁的 common/ai_espionage/spynetworks/00_base_strategies.txt。EED 与 CCO 的 common/ai_espionage/operations/00_base_policies.txt 和 infiltrate_fleet_command_policy.txt，以及 common/espionage_operation_types 下的 operations.txt 和 cco_infiltrate_fleet_command_operations.txt。
- DPE Bug Fix 的 common/on_actions/cc_events_on_actions.txt 和 events/cc_political_events.txt。
- FunEFork 的 common/diplomatic_actions/zzz_veru_actions.txt 和 common/agreement_presets 下的协议。

四海能影响哪些决定，需要核对具体对象、行动阶段和结果。一次结案与提名重合也不能证明是四海促成。
