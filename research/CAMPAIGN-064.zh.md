# 四海 AI 0.64.0 · 简中启动与战时决策核对

[源码](https://github.com/Vooooooodga/SiHai_AI/tree/5ba79db7ce8ebc1819dc1494bbc3502e2005d0da) · [Windows x64 构建](https://github.com/Vooooooodga/SiHai_AI/actions/runs/50777999425) · [安装](../FRIENDS.zh.md) · [实机验收条件](ACCEPTANCE.zh.md)

## Windows 语言

旧入口为每局创建独立配置，未指定语言。4.6.2 的 settings-layout.json 将英文列为默认值，简体中文键为 l_simp_chinese。这能解释部分旧包的英文界面。尚未看到朋友使用的版本、入口和画面，具体原因待核实。

从 0.61.1 起，[启动程序](../sidecar/profile.rs)创建新配置时写入 `language="l_simp_chinese"`。0.64.0 还将正常的[连接](../sidecar/heartbeat.rs)、[季度反馈和存档提醒](../sidecar/schedule.rs)改用中文。日常启动时可从“四海 AI 0.64.0 · 简体中文”识别版本。找不到游戏、手动选择路径和故障诊断仍可能出现英文。版本行只能确认启动程序的版本和预设语言，实际语言要看游戏画面。

已下载 Windows 构建包，核对 EXE 的简中默认设置、版本和中文进度文案，未发现英文默认配置。其余 285 个文件与该提交的打包输入逐一一致。中英文各 138 个文本键，已核对两份键集合、文件头和非空内容。未在 Windows 运行。请分别观察游戏主菜单、四海通知和载入旧局后的文字。若只有启动窗口出现英文，需区分诊断消息与正常进度。

## 战时三层分工

1. [季度规划](../sidecar/bridge.rs)读取[本国战时状态](../mod/sihai/common/scripted_effects/sihai_bridge.txt)。仍在履行协防的帝国在协防和防守间选择。正在求援、本土集结观察未结束、承诺信息缺少或冲突时只建议防守。收到来信本身不等于已承诺。经济风险、战损和多线作战仍可使建议转为防守。
2. [游戏内仲裁](../mod/sihai/common/scripted_triggers/sihai_plan.txt)在接收进攻建议和计算额外军费时复核当前承诺。已在交战的编队不能作为可用主力。有效进攻计划期间不新接可选的[协防观察](../mod/sihai/common/scripted_triggers/sihai_sortie.txt)。在本国殖民地或船坞星系，另需同星系一支闲置、符合条件且战力不低于候选的舰队。额外军费还要[复核战场、主战国及参战关系](../mod/sihai/common/scripted_triggers/sihai_campaign.txt)。
3. [协防反馈](../mod/sihai/events/sihai_aid.txt)区分请求、答复、抵达与参战。失去据点时停止旧观察，不能据此判定失信。四海没有强行调舰。引擎仍能调走留守舰队，观察结果不能证明该舰为四海派出、救援成功或原版分兵已解决。

[战损复查](../mod/sihai/events/sihai_refit.txt)在符合条件的损失窗口只记录一艘的舰体家族，覆盖 18 类，四种普通生物舰的各成长阶段按家族归并。旧局未带舰型的历史窗口保留原有宽松判断，不授予新的同型交付记录。下水同型也不能证明是该笔预算导致。普通船厂不用于判断三种泰坦可补造。[屏卫偏好](../mod/sihai/common/scripted_triggers/sihai_screen.txt)扩展到符合条件的生物舰。仅观察可见装备，设计、生产与战斗由原版决定。

[战后重建](../mod/sihai/events/sihai_peace.txt)在脱战约 60 天仍有受灾殖民地时安排一次 180 天后的复查。届时再次核对和平、损害、资源与现有项目。重新参战或再次脱战清理上次标记。同日多场脱战、对象被吞并、附庸换主和同盟变更仍需实机观察。

## 构建与证据范围

- Mac Rust 在警告视为错误的条件下编译通过，Windows x64 编译和[打包检查](../tools/package_playtest.py)通过。Mac 源码包 295 个文件，Windows 包 286 个文件。未运行新版游戏、未访问玩家存档。
- [加载引用](../tools/check_loading.py)核对 6,914 处调用，450 个效果、945 个触发条件，最长本地触发调用链 8 层。[原版接口](../tools/check_game_interfaces.py)核对 279 个舰船部件键。[作用域](../tools/check_engine_scopes.py)未报告不匹配，仍有既有星球标记 sh_local_rest 未找到写入者。
- [升级静态核对](../tools/check_save_surface.py)检查了 95 份历史版本，91 份通过。0.26.0、0.62.0、0.63.0 的事件类型与延迟入口保留。0.39–0.42 历史候选有事件 6393 重号，前三份另有未闭合代码块。没有读写这些版本的存档，不能据此保证跨版本续玩。
- [日志审阅](../tools/review_strategy.py)复核原有 Mac 0.47、0.48、0.49 记录，各匹配 15、2、9 次导入。0.49.1 匹配 3 次，2222.05 空批次尾部仍缺确认，审阅返回失败。新版实机需用 --require-commitment 校验每条战时记录只有一种承诺状态，分别观察本土紧急求援、承诺过期及采样后角色变化。旧记录无法验证新增玩法。

目前仍是开发试玩包。上述改动没有取得新版本实机证据，65 项验收状态未上调。
