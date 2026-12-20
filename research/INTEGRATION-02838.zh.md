# 四海 AI 0.28.38 · 借道的价值与失约的代价

## 实装范围

1. [出面的一方](../mod/sihai/common/scripted_triggers/sihai_accord.txt)和[签约后直接向玩家邀请的一方](../mod/sihai/common/scripted_triggers/sihai_player.txt)先查自己与该国的历史。难度值至少为 4 且自己仍闭境时，若仍记得对方未回报开放，先等对方开放或要求有共同防御条约。这不解除其他限制。真正打开本方边境前再次检查。既有开放不因这条规则而撤销。
2. [电脑收件人](../mod/sihai/common/scripted_triggers/sihai_reciprocity.txt)从自己控制、位于己方星系的基地出发，查相邻可见的提议国星系，再查下一跳本国已勘测、能看见、允许进入且有未开发矿点的无人星系。排除直接邻接己方的终点。中间星系在对方开境后要有通行权。只在考虑相关承诺时查询。该规则不能证明路线唯一、安全抵达、工程船实际可用或收益已实现。
3. [承诺与执行](../mod/sihai/events/sihai_accord.txt)是两次决定。较高难度的机会主义行为需要具体机会，或边疆目标、既往扩张经验、周边拥挤同时成立且不是重要伙伴。对有明确经贸、科研或已用通路利益的伙伴，两次权重各乘 0.35。互不侵犯或共同防御等已有约束仍排除有意骗取通行。普通承诺和实际开境保留安全审查。极端排外及排外孤立型不适用影子内阁例外。没有新增舆论加成。
4. [复查](../mod/sihai/events/sihai_reciprocity.txt)在有意不开放后 395 天执行。仍能通信、非战争、无停战限制、仍相邻、双方可管控边境且仍有科研或商业协议、双方闭境且未在同一联邦，才记住此次通路已失去。记录 3600 天，只阻止对同一对象再次有意单向利用。并不推断关境原因。另一方没有读取私下意图的入口。原有短期通用冷却仍在。

## 升级与限制

新旧复查仍使用相同事件号。新增 455 天的当事国记录与原复查标记同日写入。缺少新记录的旧待办保留原有 1440 天一般性反应，避免把旧事错归为新版观察。新记录与特定对象绑定，在通信关系重建时纳入原有清理。若在待办期间制度或条约变化，新增开境复查可能使旧承诺无法实施。未实际读写旧档，不能保证升级或降级安全。

静态核对 41 组历史输入，250 个 TXT、305 个事件，4063 处本地调用。未发现作用域冲突。行星 sh_local_rest 是为旧版本保留的读取项，现行写入附带国家后缀。静态检查不证明分支可达或游戏结果。

## 实机观察

Mac arm64，4.6.2，隔离目录，仅启用候选包。地球联合国，200 星椭圆，设置 6 个电脑帝国、无高级开局、上将、1 倍资源、非铁人、1280×800 窗口，关闭自动保存。生成记录 random=918054448，世界种子 1766997191。

200 星上将新局，2205.01.22 在隔离目录本地保存并在同一进程重载，回到相同日期的地图，菜单退出码 0。未继续推进重载后的日期，未测跨版。4 次外交复查没有可用选项，未见新借道与失约行为。两轮分别有 7 个国家记录优先方向，游戏设置的初始电脑帝国数量和实际参加评估的国家数量不同。人类联邦在 2204 年已经可以选边疆，实际仍选内政，且同年通过选址计划。战略重点不等于最终计划。

| 电脑帝国 | 2201 年方向及匹配条件 | 2204 年方向及匹配条件 | 通过的计划（年份后两位） |
| --- | --- | --- | --- |
| 贾斯嘉瓦兹集体意识 | 内政 · 制度 | 内政 · 制度 | 02年内政 |
| 龙扎亲王国 | 科研 | 内政 · 思潮 | 05年科研 |
| 耶龙集体 | 内政 · 制度 | 交流 | 02年内政 |
| 利什安亲王国 | 科研 | 内政 · 思潮 | 未见 |
| 腓特西亚统一体 | 内政 · 制度 | 内政 · 制度 | 01年内政、05年科研 |
| 伊科维尼亚天佑基金会 | 科研 · 制度 | 内政 · 思潮 | 02年内政、03年选址、04年选址、05年科研 |
| 人类联邦 | 内政 · 思潮 · 制度 | 内政 · 思潮 · 制度 | 02年选址、04年选址 |

菜单显示 4.6.2 (b9e3)，进程于 07:36:09 启动，07:39:42 退出。隔离崩溃目录为空。存档界面未勾选云端保存，独立测试目录出现 636271 字节的本地档。读取列表还会展示云端条目，只选中本轮本地测试档。保存文件未纳入源码或发布包。

进入读取列表前有 26 条模组缺失提示、1 条难度同名提示，标准错误另有 9 条挂载失败。07:39:17 打开列表时新增 6 条旗帜纹理和 1 条肖像选择器提示，早于点击本地档。无法凭时间关系确认原因。重载后没有新增错误日志条目，未测试重启后的读取、0.26.0 升级、回退、Windows 或中后期。

## 日志节选

```text
[2200.1.1] SIHAI START 0.28.38 single player
[2200.1.1] SIHAI REGISTER 0.28.38 first eligible AI
[2200.1.2] SIHAI NOTICE 0.28.38 requested
[2201.1.1] SIHAI PRIORITY domestic 贾斯嘉瓦兹集体意识
[2201.1.1] SIHAI BASIS authority 贾斯嘉瓦兹集体意识
[2201.1.1] SIHAI PRIORITY research 龙扎亲王国
[2201.1.1] SIHAI PRIORITY domestic 耶龙集体
[2201.1.1] SIHAI BASIS authority 耶龙集体
[2201.1.1] SIHAI PRIORITY research 利什安亲王国
[2201.1.1] SIHAI PRIORITY domestic 腓特西亚统一体
[2201.1.1] SIHAI BASIS authority 腓特西亚统一体
[2201.1.1] SIHAI PLAN ENACT CIVIC 腓特西亚统一体
[2201.1.1] SIHAI PRIORITY research 伊科维尼亚天佑基金会
[2201.1.1] SIHAI BASIS authority 伊科维尼亚天佑基金会
[2201.1.1] SIHAI CIVIC blocked edge 人类联邦
[2201.1.1] SIHAI PRIORITY domestic 人类联邦
[2201.1.1] SIHAI BASIS ethic 人类联邦
[2201.1.1] SIHAI BASIS authority 人类联邦
[2201.4.16] SIHAI SURVEY target system
[2201.4.16] SIHAI SURVEY source ship
[2201.4.16] SIHAI SURVEY science class
[2201.4.16] SIHAI SURVEY own fleet
[2201.4.16] SIHAI SURVEY fleet location known
[2201.4.16] SIHAI SURVEY both locations match
[2201.4.16] SIHAI SURVEY in range
[2201.4.16] SIHAI SURVEY charted
[2201.4.16] SIHAI SURVEY ship fleet confirmed
[2201.10.7] SIHAI SURVEY nearby mineral opening
[2202.1.1] SIHAI PLAN ENACT CIVIC 贾斯嘉瓦兹集体意识
[2202.1.1] SIHAI PLAN ENACT CIVIC 耶龙集体
[2202.1.1] SIHAI SURVEY route considered
[2202.1.1] SIHAI PLAN ENACT CIVIC 伊科维尼亚天佑基金会
[2202.1.1] SIHAI PLAN ENACT SITE 人类联邦
[2202.1.13] SIHAI ACCORD no options
[2202.1.13] SIHAI FRONTIER live contact no project
[2202.5.26] SIHAI SURVEY outpost observed in recorded system
[2202.8.17] SIHAI SURVEY nearby mineral opening
[2203.1.1] SIHAI SURVEY route considered
[2203.1.1] SIHAI PLAN ENACT SITE 伊科维尼亚天佑基金会
[2203.1.13] SIHAI ACCORD no options
[2203.1.13] SIHAI FRONTIER live contact no project
[2203.2.11] SIHAI SURVEY nearby mineral opening
[2203.4.16] SIHAI SURVEY nearby mineral opening
[2203.4.18] SIHAI SURVEY outpost observed in recorded system
[2203.6.2] SIHAI SURVEY nearby mineral opening
[2203.7.3] SIHAI SURVEY nearby mineral opening
[2203.8.26] SIHAI SURVEY nearby mineral opening
[2203.8.27] SIHAI SURVEY nearby mineral opening
[2204.1.1] SIHAI SURVEY route considered
[2204.1.1] SIHAI PRIORITY domestic 贾斯嘉瓦兹集体意识
[2204.1.1] SIHAI BASIS authority 贾斯嘉瓦兹集体意识
[2204.1.1] SIHAI PRIORITY domestic 龙扎亲王国
[2204.1.1] SIHAI BASIS ethic 龙扎亲王国
[2204.1.1] SIHAI PRIORITY exchange 耶龙集体
[2204.1.1] SIHAI PRIORITY domestic 利什安亲王国
[2204.1.1] SIHAI BASIS ethic 利什安亲王国
[2204.1.1] SIHAI PRIORITY domestic 腓特西亚统一体
[2204.1.1] SIHAI BASIS authority 腓特西亚统一体
[2204.1.1] SIHAI PRIORITY domestic 伊科维尼亚天佑基金会
[2204.1.1] SIHAI BASIS ethic 伊科维尼亚天佑基金会
[2204.1.1] SIHAI PLAN ENACT SITE 伊科维尼亚天佑基金会
[2204.1.1] SIHAI CIVIC eligible edge 人类联邦
[2204.1.1] SIHAI PRIORITY domestic 人类联邦
[2204.1.1] SIHAI BASIS ethic 人类联邦
[2204.1.1] SIHAI BASIS authority 人类联邦
[2204.1.1] SIHAI PLAN ENACT SITE 人类联邦
[2204.1.13] SIHAI ACCORD no options
[2204.1.13] SIHAI FRONTIER live contact no project
[2204.1.22] SIHAI SURVEY outpost observed in recorded system
[2204.3.3] SIHAI SURVEY outpost observed in recorded system
[2204.7.3] SIHAI SURVEY nearby mineral opening
[2205.1.1] SIHAI PLAN ENACT LAB 龙扎亲王国
[2205.1.1] SIHAI PLAN ENACT LAB 腓特西亚统一体
[2205.1.1] SIHAI PLAN ENACT LAB 伊科维尼亚天佑基金会
[2205.1.1] SIHAI SURVEY route considered
[2205.1.13] SIHAI ACCORD no options
[2205.1.13] SIHAI FRONTIER possible station
[2205.1.13] SIHAI ORBIT research priority
[2205.1.13] SIHAI FRONTIER live contact no project
```
