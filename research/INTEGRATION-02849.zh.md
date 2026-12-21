# 0.28.49 情报的时效与来源

仅静态检查。沿用[上版的战略阶段](INTEGRATION-02848.zh.md)。游戏内记录本国对单一对象的判断，不读取个人存档，不发送控制台指令，不依赖运行时重载。

- [旧军力判断](../mod/sihai/common/scripted_triggers/sihai_age.txt)与[复核选择](../mod/sihai/common/scripted_effects/sihai_field.txt)。难度索引大于 3、技术治国、对方军力情报已过期、仅保留一种方向且短期和中期标记都已消失时，停止直接采信旧判断。复核仍需符合其他条件。450 天从本国评估起算，730 天的方向记忆不会因此续期。
- [调查](../mod/sihai/common/scripted_triggers/sihai_security.txt)只给对应网络的目标缺失当前军力情报时增加倾向，粮食或消费品紧张时撤去这项倾向。原版仍可自行调查。
- [战例](../mod/sihai/common/scripted_triggers/sihai_screen.txt)、[防线](../mod/sihai/common/scripted_triggers/sihai_strategy.txt)和[军备](../mod/sihai/common/scripted_triggers/sihai_arsenal.txt)核实舰船和所属舰队的归属、控制权、隐形及传感器范围，排除租借与联盟舰队。可能漏掉真实遭遇。[出动](../mod/sihai/common/scripted_triggers/sihai_sortie.txt)在比较目的地与预备队所在地威胁前检查感知。引擎计算的威胁合计是否排除所有隐藏单位尚未验证。
- 4.6.2 自带 triggers.log 第 541–547 行说明 has_intel 已排除过期情报。显式排除过期是重复防护，不能据此推断旧版曾读到实时敌情。年度阶段日志增加国家名，显示格式待验证。

## 检查范围

253 份脚本，338 个事件编号，4622 处调用，作用域检查未报告冲突。保留旧局清理用的 sh_local_rest 读取。对照 0.28.48 未发现事件类型改变或延迟处理丢失。尚未实测 0.28.49 的加载、读档、战争或复核频率，不能据此保证旧档安全。后续在隔离局追踪同一观察者和目标，分别检查情报恢复、超过 450 天、遭遇租借舰队及缺粮时的行动。
