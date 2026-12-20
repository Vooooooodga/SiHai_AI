# 四海 AI 0.28.37 · 通行谈判中的本国利益

## 哪些规则变了

参考本机 4.6.2 原版 common/personalities/00_personalities.txt，和平商人与排外孤立者在商业协议、科研协议接受度与边境摩擦上有不同偏好。没有覆盖原版文件。四海在[通行决策](../mod/sihai/common/scripted_triggers/sihai_accord.txt)里增加以下判断。

- 本国极端排外、排外孤立型、民族主义热忱或警察国家会强调安全。帝制或独裁制在具备军国或威权思潮、又有边疆重点或扩张计划时也会如此。强调安全的政府要新开本国边境须有共同防御条约。非极端排外且非排外孤立型政府在没有优先开发边疆时也可用互不侵犯条约。其他安全条件照常适用。请求对方开放而本方原已开放时不额外设此限制。
- [对玩家发起邀请](../mod/sihai/events/sihai_player.txt)时，签约后等 100 日再复查。两类正面往来证据合并为一次 1.15 倍，原先最多 1.82 倍。有合适的商业、科研、安全或制度需求时 1.55 倍，只计一次。权重不等于概率。
- [计划驱动的伙伴选择](../mod/sihai/common/scripted_effects/sihai_accord.txt)共用上述利益条件。科研和商业协议同时存在时，[选择邀请依据](../mod/sihai/common/scripted_effects/sihai_player.txt)优先使用已批准的专项计划，其他情况下结合科技、贸易倾向与当前发展重点。玩家看到的仍是同一封互开边境来信。没有增加弹窗次数上限或绕过冷却。
- [电脑收件人](../mod/sihai/events/sihai_accord.txt)按来信所引用的协议判断是否符合本国专长，匹配则普通承诺权重乘 1.45。未通过安全条件时普通承诺与假意承诺同时失去资格，可明确拒绝或沉默。已经作出的承诺沿用原复查规则。与已有单向利用条件之间的限制见[兵法与试探](STRATAGEMS.zh.md)。
- [首次接触政策](../mod/sihai/common/scripted_triggers/sihai_frontier.txt)增加以科研计划和文明特征为依据的候选路径。仍需安全、阶段与原版政策资格，不能在接触进行中切换。重视边防的政府还须有开放经历和科研倾向。

## 实机观察

Mac arm64，4.6.2，隔离目录，单独加载候选包，1280×800 窗口，地球联合国、200 星椭圆、上将、非铁人，资源 1 倍，关闭自动保存。生成记录 random=131962970，世界种子 780671734。窗口控制中断后核对同一 PID 和启动时间，恢复时仍在新局设置界面，未重新启动。

200 星上将新局运行至 2202.06.09，菜单退出码 0。8 国首轮选择中，科研 4、交流 3、内政 1。两次外交复查没有可用选项。未观察到新版通行邀请、拒绝、假意承诺或首次接触政策改变。画面上的原版接触报告不能作为四海改变政策的证据。版本显示 4.6.2 (a02e)。开始时间 07:23:02，结束时间 07:31:55，包括控制中断等待。未产生隔离崩溃报告。26 条模组文件缺失提示、1 条难度同名提示，标准错误仍有 9 条挂载失败。

| 电脑帝国 | 2201 年方向及匹配条件 | 通过的计划（年份后两位） |
| --- | --- | --- |
| 沙扎拉克邦 | 科研 · 思潮 | 未见 |
| 埃斯特瓦尼恒星邦联 | 交流 | 未见 |
| 甘拉瑞弗联盟 | 科研 · 思潮 · 制度 | 未见 |
| 洛克乌格拉克瓦动力公司 | 科研 | 02年科研 |
| 天佑刻萨姆基金会 | 内政 · 思潮 | 02年科研 |
| 奥比斯客户协同社 | 交流 · 思潮 · 制度 | 02年科研 |
| 人类联邦 | 交流 | 02年内政 |
| 忒伊亚保护者联邦 | 科研 · 思潮 · 制度 | 01年科研 |

## 静态检查

4043 处本地调用，250 份 TXT，305 个事件，作用域检查未发现冲突。检查器仍提示行星标记 sh_local_rest 没有直接写入，带国家后缀的写入需继续核对。检查了两类承诺的安全条件、对玩家的合并权重与引用协议的选择。保留上一版事件类型与延时目标。没有验证旧档升级、回退、Windows、稀有事件或中后期表现。

## 日志节选

```text
[2200.1.1] SIHAI START 0.28.37 single player
[2200.1.1] SIHAI REGISTER 0.28.37 first eligible AI
[2200.1.2] SIHAI NOTICE 0.28.37 requested
[2201.1.1] SIHAI PRIORITY research 沙扎拉克邦
[2201.1.1] SIHAI BASIS ethic 沙扎拉克邦
[2201.1.1] SIHAI PRIORITY exchange 埃斯特瓦尼恒星邦联
[2201.1.1] SIHAI PRIORITY research 甘拉瑞弗联盟
[2201.1.1] SIHAI BASIS ethic 甘拉瑞弗联盟
[2201.1.1] SIHAI BASIS authority 甘拉瑞弗联盟
[2201.1.1] SIHAI PRIORITY research 洛克乌格拉克瓦动力公司
[2201.1.1] SIHAI PRIORITY domestic 天佑刻萨姆基金会
[2201.1.1] SIHAI BASIS ethic 天佑刻萨姆基金会
[2201.1.1] SIHAI PRIORITY exchange 奥比斯客户协同社
[2201.1.1] SIHAI BASIS ethic 奥比斯客户协同社
[2201.1.1] SIHAI BASIS authority 奥比斯客户协同社
[2201.1.1] SIHAI CIVIC blocked edge 人类联邦
[2201.1.1] SIHAI PRIORITY exchange 人类联邦
[2201.1.1] SIHAI PRIORITY research 忒伊亚保护者联邦
[2201.1.1] SIHAI BASIS ethic 忒伊亚保护者联邦
[2201.1.1] SIHAI BASIS authority 忒伊亚保护者联邦
[2201.1.1] SIHAI PLAN ENACT LAB 忒伊亚保护者联邦
[2201.1.13] SIHAI ACCORD no options
[2201.1.13] SIHAI FRONTIER live contact no project
[2201.3.23] SIHAI SURVEY target system
[2201.3.23] SIHAI SURVEY source ship
[2201.3.23] SIHAI SURVEY science class
[2201.3.23] SIHAI SURVEY own fleet
[2201.3.23] SIHAI SURVEY fleet location known
[2201.3.23] SIHAI SURVEY both locations match
[2201.3.23] SIHAI SURVEY in range
[2201.3.23] SIHAI SURVEY charted
[2201.3.23] SIHAI SURVEY ship fleet confirmed
[2201.7.29] SIHAI SURVEY nearby mineral opening
[2201.12.27] SIHAI SURVEY nearby mineral opening
[2202.1.1] SIHAI SURVEY route considered
[2202.1.1] SIHAI PLAN ENACT LAB 洛克乌格拉克瓦动力公司
[2202.1.1] SIHAI PLAN ENACT LAB 天佑刻萨姆基金会
[2202.1.1] SIHAI PLAN ENACT LAB 奥比斯客户协同社
[2202.1.1] SIHAI PLAN ENACT CIVIC 人类联邦
[2202.1.3] SIHAI SURVEY nearby mineral opening
[2202.1.13] SIHAI ACCORD no options
[2202.1.13] SIHAI FRONTIER live contact no project
[2202.1.13] SIHAI FRONTIER no fit
[2202.1.19] SIHAI SURVEY nearby mineral opening
[2202.3.22] SIHAI SURVEY outpost observed in recorded system
```
