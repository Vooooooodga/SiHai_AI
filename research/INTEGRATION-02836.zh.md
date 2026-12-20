# 四海 AI 0.28.36 · 哪些文明有机会选择自己偏好的方向

## 选择规则

[战略选择](../mod/sihai/common/scripted_effects/sihai_plan.txt)从内政、科研、边疆、交流中选一项。基础权重依次为 28、25、25、18。符合[本国条件](../mod/sihai/common/scripted_triggers/sihai_plan.txt)的方向分别乘以思潮 1.9、国民理念 1.85、权力制度 1.45。同类只计一次，部分极端思潮有额外系数。开局随机性格对单项的直接系数最多 1.06。权重用于比较可选方向，不能解释为最终概率。换届、既往选择、受挫、科研与拓展条件也会影响结果。邻国回信不直接参与这一轮抽选。

本次沿用这些系数，依据原版 4.6.2 的国民理念定义，新增了 11 项对应关系。下表是四海的设计选择。原版没有规定这四种战略方向。

| 更倾向 | 新纳入的原版理念标识（省略 civic_） |
|---|---|
| 内政 | functional_architecture、byzantine_bureaucracy、agrarian_idyll、efficient_bureaucracy |
| 科研 | hive_pooled_knowledge |
| 边疆 | eager_explorers、hive_stargazers、machine_exploration_protocol、privatized_exploration |
| 交流 | machine_diplomatic_protocols、free_traders |

例如原版功能建筑有建造速度加成，四海让这种文明更常考虑内政。原版智械外交协议增加特使，四海让它更常考虑交流。没有添加新特使、产量或建造速度。同一国可以同时受到不同方向的吸引。

## 勘测信息的作用

[勘测事件](../mod/sihai/events/sihai_survey.txt)改为对照舰队所在星系与目标所在星系，保留控制权、非租借、视野和勘测完成判断。只有单独核实过配对的科学家和船队才能记入派遣成果。普通本国科考船也可以发现矿点。若本国已有支持边疆的思潮、国民理念或制度，且邻近己方基地的勘测矿点复查仍有效，边疆方向也可以参加选择。原有扩张意图等其他资格继续有效。矿点信息不会替代建造和预算判断。

## 实机条件

Mac arm64 隔离用户目录，4.6.2，直接启动候选包，1280×800 窗口，地球联合国，600 星椭圆，上将，资源 1 倍，非铁人，关闭自动保存。生成记录为 random=1820804571、世界种子 1092622483。仅测四海，没有加载多线程插件或个人存档。

2201 年 1 月 1 日，10 国首次选择，内政 4、科研 5、交流 1。人类联邦、托沦企业都支持边疆，但在当前选择规则下都不具备资格。其他 8 国没有命中已列入四种方向的有效国民理念。未记录每个国家的全部理念，不能推断这些国家没有自己的国民理念。5 国选择与至少一项自身条件相符，另外 5 国未匹配，个性影响仍不充分。

2201 年 3 月 27 日首次确认勘测来自本国控制的科研船，目标和舰队所在的星系一致。7 月 8 日首次记录邻近矿点。2202 年 1 月 1 日有报告通过复查，2 月 7 日第一次收到[前哨站事件](../mod/sihai/common/on_actions/sihai_settlement.txt)，[当场检查](../mod/sihai/events/sihai_settlement.txt)要求施工方在该星系仍有自己的矿点记录。复查和施工日志没有国家名，不能按日期把相邻两条合并为同一决定。不能证明已竣工或选址由四海改变。也不能将普通勘测算作特定派遣科学家的成果。

## 两轮结果

10 国两轮选择共 20 次，14 次符合至少一种本国条件。思潮匹配 12 次，制度 6 次，理念 2 次，三类可以重叠。7 国改变方向。两国有边疆理念，首轮均不符合拓展条件，第二轮均可选且选中。托沦企业通过了选址计划，人类联邦当轮未见选址获批。勘测记录里共有 8 次矿点发现、3 次复查通过、3 次矿点所在星系出现前哨站施工事件。没有记录是哪一项条件让边疆变为可选，不能把两国的选择归因于矿点或某个单一权重。

| 电脑帝国 | 2201 年方向及匹配条件 | 2204 年方向及匹配条件 | 通过的计划（年份后两位） |
| --- | --- | --- | --- |
| 皇家特拉克普仙地区 | 内政 | 边疆 · 思潮 · 制度 | 未见 |
| 非瓦利安星系群 | 科研 | 内政 · 思潮 | 03年科研 |
| 伊莫尔兹跨星公司 | 内政 · 思潮 | 内政 · 思潮 | 02年内政 |
| 托沦企业 | 交流 · 思潮 · 制度 | 边疆 · 思潮 · 理念 | 04年选址 |
| 巴维统一体 | 科研 | 科研 | 未见 |
| 帕德罗格之阳联邦 | 内政 · 思潮 | 内政 · 思潮 | 未见 |
| 胡法尔协议 | 科研 | 内政 · 制度 | 未见 |
| 皮伊尔开明王国 | 科研 · 思潮 | 边疆 · 制度 | 02年科研、03年科研 |
| 萨提雷尔之赐 | 科研 | 内政 · 思潮 · 制度 | 01年内政、02年科研、04年科研 |
| 人类联邦 | 内政 · 思潮 · 制度 | 边疆 · 思潮 · 理念 | 02年内政 |

方向是优先考虑的事项，计划仍受预算和其他机会影响。列出的是选择时相符的条件，未标注表示三类条件均未匹配。两轮来自相同国家，不能当成 20 个独立样本，和上一版的不同地图也不能直接比较。后续需覆盖更多国民理念，观察不同文明在相似外部条件下是否仍有不同选择。

## 退出和边界

测试于 2026-12-21 07:15:24 至 07:19:50。游戏菜单显示 4.6.2 (f494)，2204.02.10 退出至桌面，父进程收到退出码 0，隔离崩溃目录为空。错误日志有 26 条模组文件缺失提示和 1 条 ideological_strength_difficulty_bonus 同名提示，标准错误另有 9 条挂载失败。没有观察到其他错误日志条目。不能据此保证兼容所有 DLC 或零报错。

静态核对 250 份 TXT、305 个事件，未发现作用域不匹配。检查器仍提示行星标记 sh_local_rest 没有直接写入，脚本有带国家后缀的写入，仍需确认两者是否完全一致。0.26.0 的 165 个事件类型和 77 个延时目标均保留。没有验证旧档升级、回退、Windows 启动器或中后期。

## 游戏日志节选

只保留游戏日期与相关事件正文。CIVIC eligible 和 blocked 表示理念方向有资格或受限，BASIS 是最终方向命中的条件，PLAN ENACT CIVIC 表示内政计划获批。

```text
[2200.1.1] SIHAI START 0.28.36 single player
[2200.1.1] SIHAI REGISTER 0.28.36 first eligible AI
[2200.1.2] SIHAI NOTICE 0.28.36 requested
[2201.1.1] SIHAI PRIORITY domestic 皇家特拉克普仙地区
[2201.1.1] SIHAI PRIORITY research 非瓦利安星系群
[2201.1.1] SIHAI PRIORITY domestic 伊莫尔兹跨星公司
[2201.1.1] SIHAI BASIS ethic 伊莫尔兹跨星公司
[2201.1.1] SIHAI CIVIC blocked edge 托沦企业
[2201.1.1] SIHAI PRIORITY exchange 托沦企业
[2201.1.1] SIHAI BASIS ethic 托沦企业
[2201.1.1] SIHAI BASIS authority 托沦企业
[2201.1.1] SIHAI PRIORITY research 巴维统一体
[2201.1.1] SIHAI PRIORITY domestic 帕德罗格之阳联邦
[2201.1.1] SIHAI BASIS ethic 帕德罗格之阳联邦
[2201.1.1] SIHAI PRIORITY research 胡法尔协议
[2201.1.1] SIHAI PRIORITY research 皮伊尔开明王国
[2201.1.1] SIHAI BASIS ethic 皮伊尔开明王国
[2201.1.1] SIHAI PRIORITY research 萨提雷尔之赐
[2201.1.1] SIHAI PLAN ENACT CIVIC 萨提雷尔之赐
[2201.1.1] SIHAI CIVIC blocked edge 人类联邦
[2201.1.1] SIHAI PRIORITY domestic 人类联邦
[2201.1.1] SIHAI BASIS ethic 人类联邦
[2201.1.1] SIHAI BASIS authority 人类联邦
[2201.3.27] SIHAI SURVEY target system
[2201.3.27] SIHAI SURVEY source ship
[2201.3.27] SIHAI SURVEY science class
[2201.3.27] SIHAI SURVEY own fleet
[2201.3.27] SIHAI SURVEY fleet location known
[2201.3.27] SIHAI SURVEY both locations match
[2201.3.27] SIHAI SURVEY in range
[2201.3.27] SIHAI SURVEY charted
[2201.3.27] SIHAI SURVEY ship fleet confirmed
[2201.7.8] SIHAI SURVEY nearby mineral opening
[2201.10.13] SIHAI SURVEY nearby mineral opening
[2202.1.1] SIHAI PLAN ENACT CIVIC 伊莫尔兹跨星公司
[2202.1.1] SIHAI SURVEY route considered
[2202.1.1] SIHAI PLAN ENACT LAB 皮伊尔开明王国
[2202.1.1] SIHAI PLAN ENACT LAB 萨提雷尔之赐
[2202.1.1] SIHAI PLAN ENACT CIVIC 人类联邦
[2202.2.7] SIHAI SURVEY outpost observed in recorded system
[2202.4.10] SIHAI SURVEY nearby mineral opening
[2202.6.4] SIHAI SURVEY outpost observed in recorded system
[2202.9.30] SIHAI SURVEY nearby mineral opening
[2202.12.13] SIHAI SURVEY outpost observed in recorded system
[2203.1.1] SIHAI PLAN ENACT LAB 非瓦利安星系群
[2203.1.1] SIHAI SURVEY route considered
[2203.1.1] SIHAI PLAN ENACT LAB 皮伊尔开明王国
[2203.2.9] SIHAI SURVEY nearby mineral opening
[2203.5.23] SIHAI SURVEY nearby mineral opening
[2203.7.13] SIHAI SURVEY nearby mineral opening
[2203.10.14] SIHAI SURVEY nearby mineral opening
[2204.1.1] SIHAI SURVEY route considered
[2204.1.1] SIHAI PRIORITY frontier 皇家特拉克普仙地区
[2204.1.1] SIHAI BASIS ethic 皇家特拉克普仙地区
[2204.1.1] SIHAI BASIS authority 皇家特拉克普仙地区
[2204.1.1] SIHAI PRIORITY domestic 非瓦利安星系群
[2204.1.1] SIHAI BASIS ethic 非瓦利安星系群
[2204.1.1] SIHAI PRIORITY domestic 伊莫尔兹跨星公司
[2204.1.1] SIHAI BASIS ethic 伊莫尔兹跨星公司
[2204.1.1] SIHAI CIVIC eligible edge 托沦企业
[2204.1.1] SIHAI PRIORITY frontier 托沦企业
[2204.1.1] SIHAI BASIS ethic 托沦企业
[2204.1.1] SIHAI BASIS civic 托沦企业
[2204.1.1] SIHAI PLAN ENACT SITE 托沦企业
[2204.1.1] SIHAI PRIORITY research 巴维统一体
[2204.1.1] SIHAI PRIORITY domestic 帕德罗格之阳联邦
[2204.1.1] SIHAI BASIS ethic 帕德罗格之阳联邦
[2204.1.1] SIHAI PRIORITY domestic 胡法尔协议
[2204.1.1] SIHAI BASIS authority 胡法尔协议
[2204.1.1] SIHAI PRIORITY frontier 皮伊尔开明王国
[2204.1.1] SIHAI BASIS authority 皮伊尔开明王国
[2204.1.1] SIHAI PRIORITY domestic 萨提雷尔之赐
[2204.1.1] SIHAI BASIS ethic 萨提雷尔之赐
[2204.1.1] SIHAI BASIS authority 萨提雷尔之赐
[2204.1.1] SIHAI PLAN ENACT LAB 萨提雷尔之赐
[2204.1.1] SIHAI CIVIC eligible edge 人类联邦
[2204.1.1] SIHAI PRIORITY frontier 人类联邦
[2204.1.1] SIHAI BASIS ethic 人类联邦
[2204.1.1] SIHAI BASIS civic 人类联邦
```
