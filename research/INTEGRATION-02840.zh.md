# 四海 AI 0.28.40 · 共同宿敌与单方缓和

### 0.28.40 面对共同宿敌时，邻国可能先停止损害关系

**[尚未自然触发]** 原版可以派特使损害关系。现在较高难度（第 4–6 档，从 0 起算）的电脑会考虑暂时收手。它必须知道双方有共同宿敌，而且能判断这个宿敌就在自己边上，舰队至少与自己相当。

- 和平主义、企业政体和外交使团理念更愿意收手。军国主义和帝制更愿意保持压力。近期宣称、已查明的间谍事件或严重旧怨可能使提议根本不会出现。
- 如果电脑召回了派到你这里的特使，确认任务结束后，你可能收到「四海 AI · 特使召回」。你可以照常让自己的特使继续损害关系，也可以主动撤回。电脑看不到你的命令和打算，半年后只看双方当时是否还在损害关系。
- 如果原本双方都在损害关系，复查时都已停止，并且没有新的冲突信号，它在随后两年挑选需要监视的邻国时可能少关注你。若它仍停手而你继续施压，它会在十年内避免向你重复这次让步。

不会强制解除宿敌、改变停战期限或替玩家下令。原版仍可重新派遣特使，不保证双方最终和解。

## 证据与边界

- 4.6.2 的 01_intel_diplomacy.txt 列有 rivalries。原版 envoy_events.txt 使用 is_harming_relations_with 和 harm_relations。00_actions.txt 的 action_end_rivalry 会复查羞辱宣战理由，00_defines.txt 的 MIN_RIVAL_YEARS 为 10。本版不调用强制解除宿敌或批量撤走特使的命令。
- [候选](../mod/sihai/common/scripted_triggers/sihai_envoy.txt)只遍历本国特使和本国宿敌，需要有对接收国的宿敌情报及对第三国的相对舰队情报。不能得知对方如何评价第三国。两次判断只要求当时存在合格共同宿敌，可能不是同一个第三国。
- [安排](../mod/sihai/common/scripted_effects/sihai_envoy.txt)使用既有年度复议机会。议会或民主制等待 75 天，其余 35 天。[复查](../mod/sihai/events/sihai_envoy.txt)需要同一名特使、同一国家、唯一损害关系任务且无冷却。仅请求解除本方任务，5 天后本人空闲且本方已无该任务才算确认。复用原来召回消息的开关。180 天后复查双边行动，仅当双方仍适用且本方未重新施压时才可能更新记忆。两次观察无法证明中途连续停手，更不能确定动机。
- [边境评估](../mod/sihai/events/sihai_security.txt)在原本合法的候选中重排。受挫权重 1.25 倍，双方收手的 0.65 倍可被新的施压、宣称、敌对或间谍证据取消。没有增送好感或资源。
- 检查 250 份脚本、311 个事件、4112 次调用、43 份历史基线。上版 308 个事件未见丢失或类型变化，143 个延时目标未见丢失。旧标记 sh_local_rest 只读。十种语言各 86 个条目，未逐个实测显示。

## Mac 隔离实测

2026-12-21 本地 07:53:00 至 07:56:09。4.6.2（8ded）原生 arm64 窗口直启，单独目录，只启用 0.28.40。200 星、1 倍资源、上将。载入 0.28.38 地球联合国 2205.01.22 本地测试副本，首次接触选第一项。2207.03.12 另存本地（662202 字节），核对旧测试副本未改，游戏内重载新档并推进至 2207.04.20。菜单退出返回 0，崩溃目录为空。未选云存档。

34 行提示包括 26 条模组文件缺失、1 条难度同名定义、打开读档列表后 6 条旗帜和 1 条肖像提示。标准错误另有 9 条挂载失败。未看到新增脚本错误。没有 FLANK 或 ENTRY 记录，没有验证撤回、消息、半年后的决定、新文明进入、长期效果、Windows 或 0.26.0 回退。旧战役保留原播放集和旧存档。

## 同一测试起点的方向选择

| 电脑帝国 | 2207 年方向及匹配条件 | 通过的计划（年份后两位） |
| --- | --- | --- |
| 龙扎亲王国 | 边疆 · 思潮 · 制度 | 06年内政、07年内政 |
| 腓特西亚统一体 | 科研 | 06年内政、07年科研 |
| 伊科维尼亚天佑基金会 | 科研 · 制度 | 06年内政 |
| 贾斯嘉瓦兹集体意识 | 交流 | 未见 |
| 耶龙集体 | 科研 | 未见 |
| 利什安亲王国 | 科研 | 未见 |
| 人类联邦 | 边疆 · 思潮 · 理念 | 未见 |

[上轮](INTEGRATION-02839.zh.md) 2207 年六国内政、一国科研。这次七国均有科研、交流和边疆资格，内政始终可选。四国选科研、两国选边疆、一国选交流。资格仅说明战略方向可以进入抽选，选择与具体提案、命令、建成效果分开统计。两次运行的版本及随机过程不同，不能从本次反推上一轮各国可选项或将变化归因于撤使规则。本轮没有修改选择权重。诊断只在前八年选择时记录，不增加抽选。

## 日志摘录

```text
[2205.8.19] SIHAI SURVEY nearby mineral opening
[2205.9.22] SIHAI SURVEY nearby mineral opening
[2205.10.4] SIHAI SURVEY nearby mineral opening
[2206.1.1] SIHAI SURVEY route considered
[2206.1.1] SIHAI PLAN ENACT CIVIC 龙扎亲王国
[2206.1.1] SIHAI PLAN ENACT CIVIC 腓特西亚统一体
[2206.1.1] SIHAI PLAN ENACT CIVIC 伊科维尼亚天佑基金会
[2206.3.16] SIHAI SURVEY nearby mineral opening
[2206.5.3] SIHAI SURVEY outpost observed in recorded system
[2206.8.17] SIHAI SURVEY nearby mineral opening
[2206.10.24] SIHAI SURVEY nearby mineral opening
[2207.1.1] SIHAI SURVEY route considered
[2207.1.1] SIHAI OPTION research 贾斯嘉瓦兹集体意识
[2207.1.1] SIHAI OPTION frontier 贾斯嘉瓦兹集体意识
[2207.1.1] SIHAI OPTION exchange 贾斯嘉瓦兹集体意识
[2207.1.1] SIHAI PRIORITY exchange 贾斯嘉瓦兹集体意识
[2207.1.1] SIHAI OPTION research 龙扎亲王国
[2207.1.1] SIHAI OPTION frontier 龙扎亲王国
[2207.1.1] SIHAI OPTION exchange 龙扎亲王国
[2207.1.1] SIHAI PRIORITY frontier 龙扎亲王国
[2207.1.1] SIHAI BASIS ethic 龙扎亲王国
[2207.1.1] SIHAI BASIS authority 龙扎亲王国
[2207.1.1] SIHAI PLAN ENACT CIVIC 龙扎亲王国
[2207.1.1] SIHAI OPTION research 耶龙集体
[2207.1.1] SIHAI OPTION frontier 耶龙集体
[2207.1.1] SIHAI OPTION exchange 耶龙集体
[2207.1.1] SIHAI PRIORITY research 耶龙集体
[2207.1.1] SIHAI OPTION research 利什安亲王国
[2207.1.1] SIHAI OPTION frontier 利什安亲王国
[2207.1.1] SIHAI OPTION exchange 利什安亲王国
[2207.1.1] SIHAI PRIORITY research 利什安亲王国
[2207.1.1] SIHAI OPTION research 腓特西亚统一体
[2207.1.1] SIHAI OPTION frontier 腓特西亚统一体
[2207.1.1] SIHAI OPTION exchange 腓特西亚统一体
[2207.1.1] SIHAI PRIORITY research 腓特西亚统一体
[2207.1.1] SIHAI PLAN ENACT LAB 腓特西亚统一体
[2207.1.1] SIHAI OPTION research 伊科维尼亚天佑基金会
[2207.1.1] SIHAI OPTION frontier 伊科维尼亚天佑基金会
[2207.1.1] SIHAI OPTION exchange 伊科维尼亚天佑基金会
[2207.1.1] SIHAI PRIORITY research 伊科维尼亚天佑基金会
[2207.1.1] SIHAI BASIS authority 伊科维尼亚天佑基金会
[2207.1.1] SIHAI OPTION research 人类联邦
[2207.1.1] SIHAI OPTION frontier 人类联邦
[2207.1.1] SIHAI OPTION exchange 人类联邦
[2207.1.1] SIHAI CIVIC eligible edge 人类联邦
[2207.1.1] SIHAI PRIORITY frontier 人类联邦
[2207.1.1] SIHAI BASIS ethic 人类联邦
[2207.1.1] SIHAI BASIS civic 人类联邦
[2207.1.13] SIHAI ACCORD no options
[2207.1.13] SIHAI FRONTIER possible station
[2207.1.13] SIHAI ORBIT research priority
[2207.1.24] SIHAI SURVEY outpost observed in recorded system
[2207.3.14] SIHAI PROJECT INCONCLUSIVE
```
