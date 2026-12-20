# 启用四海后默认移除难度加成 ｜ study-difficulty-1

**研究候选，数值结果待核，暂不试用。** 朋友包 0.25.0、rc.5 和 Z1 沿用原版加成。Z1 的退出故障发生在本改动之前，详见[收信与退出记录](../receipt/README.md)。初次研究只做静态与离线检查。后续 [M2 上将难度新局](../accord/README.md) 的 error.log 出现一次 ideological_strength_difficulty_bonus 同名提示，引擎指明采用 sihai_difficulty.txt 第 2 行。此证据只涉及该脚本值。13 组静态修正的合并规则、各国最终数值与低难度实值仍缺对照。

## 玩家会遇到什么变化

目标是照常在新局选择 0–6 档，四海按该档改变记忆、复核、信息使用和机会成本。启用四海时，以下原版难度修正默认归零，无需额外子 Mod、控制台或另选少尉。没有额外的玩家操作面板。旧版的存档和默认播放集没有改动。

| 适用对象 | 4.6.2 本机定义核对 | 候选处理 |
|---|---|---|
| 常规 AI | 高四档合计 48 项。普通少尉的块已经为空 | 消除开采与研究站、岗位劳力、舰容、维护、船厂、迁移、稳定、储存上限及难度调整倍率。保留原本空白的少尉定义 |
| 玩家 | 最低两档合计 11 项 | 归零低档生产、舰容、稳定和首次接触加成，低难度可能更难 |
| 非普通国家 | 少尉至最高档合计 20 项 | 移除由国家类型缩放的武器、船体、装甲与护盾加成。原版少尉 NPC 也有基础加成，因此部分战斗在这一档也可能变容易 |
| 虚空虫 | 低两档合计 6 项负修正 | 同步消除低难度专门削弱，可能令低档更凶险。保留独立的危机成长与常规缩放 |
| 玩家意识形态 | 低两档共用一个独立脚本值 | 只将难度奖励来源设为 0，保留其他来源 |

[静态修正](../../mod/sihai/common/static_modifiers/sihai_difficulty.txt)仅声明 13 个同名空块。[独立脚本值](../../mod/sihai/common/script_values/sihai_difficulty.txt)单独设为零。两者均在四海包内，没有 replace_path、替换整份原版文件、发放补偿、每日抵扣或改变游戏难度选项。全局定义在加载时生效，不受四海 AI 的玩家、开局登记或多人过滤条件控制。限单机新测试局，禁止用于多人验证或旧档续玩。

## 仍有差异

- 原版难度还有分散的事件、局势、AI 开关及出生配置。低档赤字、叛乱和部分起源的缓冲仍在。失落帝国舰队、灰蛊、掠夺者、天灾等脚本仍可读开局难度。危机倍率、先进开局、独立设置、文化、领袖和真实科技效果保持原有来源。严格的全局数值等同尚未实现。
- 清空通用 NPC 加成也可能影响带有危机标签的单位。保留危机强度选项不代表战斗结果不变。在相同经济下，AI 的真实决策和原版其他行为也可能使产出随后分化。
- 方案依赖同名定义后读覆盖，文件名排序在本机原版编号文件之后。[社区覆盖表](https://tagamegames.github.io/stellaris-wiki-ja/wiki/modding/)与[4.x 制作记录](https://steamcommunity.com/sharedfiles/filedetails/?id=2874656750)支持这一选择。[另一作者旧说明](https://github.com/corsairmarks/planetary_modifier_enhancements)有不同记录。加载顺序、空块处理、同名冲突、日志是否报错及界面是否继续显示原版说明均须在目标版本实测。不可仅以静态文件或工具提示放行。
- 具体参考为本机 common/static_modifiers 的 00_static_modifiers.txt 第 106–220 行和 21_static_modifiers_grand_archive.txt 第 31–42 行，common/script_values 的 09_script_values_forceofwill.txt 第 358–378 行。低难度额外缓冲例见 common/situations/02_deficit_situations.txt 第 263–278 行和 common/inline_scripts/situations/revolt_monthly_progress.txt 第 183 行附近。未分发原版文件。

## 已完成的检查

- 在仓库根用 `node lab/equality-check.cjs` 复算[目标范围](results.json)，逐个检查允许的键、空值及遗漏。用 `python3 -B experiments/difficulty/inspect.py "$GAME"` 指向本人已有的 4.6.2 安装根目录，可复算[本地比对摘要](input.json)。只读取三份原版定义与两份候选，统计覆盖的数值项。
- `node lab/depth-check.cjs` 复算[离线对照](depth.json)。本次历史版本为 36 份脚本、92 条难度判断。study-priorities-1 增加项目延续后为 37 份脚本、94 条判断。study-uncertainty-1 加入情报复核后为 38 份脚本、98 条判断。study-mandate-1 将计划反馈纳入后为 40 份脚本、111 条判断。study-accord-1 纳入邻国通行与姿态后为 42 份脚本、115 条判断。study-exchange-1 在开放科研协定的延迟复查和记忆上增加档位区别，当时为 42 份脚本、119 条判断。旧表不覆盖 [main 新增行为](../../CURRENT.zh.md)。仅在内存中固定四海各档用于核查，检查正向与反向门槛、七档组合和 588 个年度权重对照。实际包沿用开局难度，未提供第二个档位开关。未模拟原版经济、游戏调度、视觉效果或胜率。
- `node lab/review.cjs`、`node lab/portable.cjs` 和 lab 下 39 份 *-check.cjs 通过，另复核此前多组回放。无本轮游戏记录。

## 下一步与回退

在退出故障排查和恢复启动许可之前停止游戏实验。之后用独立干净新局，先对照无 Mod、旧四海、此候选。相同种子和启动参数，逐档核对玩家、普通 AI、附庸和可观察 NPC 的实际修正明细，先比初始来源，再看后续表现。把难度调整开关与缩放设定分别交叉，核对开局、中期及抵达满值时的差异。再查虚空虫、意识形态、关停后恢复、重载、清洁日志及退出状态。重点记录任何重复定义、未覆盖、意外连带变化和新增错误。

本轮没有部署。若今后在隔离测试播放集启用，回退时退出并停用研究包，以原播放集另开新局核对。切勿混载两个四海版本。源码基线为 [study-passive-receipt-1](https://github.com/Vooooooodga/SiHai_AI/tree/study-passive-receipt-1)，同样未经发布验收。
