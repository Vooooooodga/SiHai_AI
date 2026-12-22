# 四海与社区模组如何分工

**以四海 0.80.1 和本机 4.6.2 (9281) 为准。** 核心保留文明动机、信息边界、主状态与结果复查。适配层只选合适的行动、识别各国实际能知道的后果。相同领域只选一个负责具体规则的模组。上一版 Mac 组合加载报错，0.80.1 待实测。[本轮证据](NATIVE-080.zh.md)。详见[安装与回退](../integrations/README.zh.md)、[65 项原需求](REQUIREMENTS.zh.md)和[本版证据](NATIVE-080.zh.md)。

## 九项本机订阅和对照输入

| 项目 | 静态核对结果 | 建议 |
|---|---|---|
| [Stellar AI](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307) · AvaruusSisu | 0.21.8，标注 4.6.2，提供月度战略更新。与四海有 6 个重合经济计划和 17 类重合预算 | 启用四海协作包。合用 Base 和谍报系列需要[本地覆盖](NATIVE-080.zh.md)。未加入独立的 Ship Designs |
| [Ariphaos Unofficial Patch](https://steamcommunity.com/sharedfiles/filedetails/?id=1995601384) | 本机 4.2.4。与 EED 存在 70 个相同事件编号，与 Stellar AI 有 87 个位于不同文件的同名项 | 不加载整包。仅对当前原版农业、发电自动化加入两处区划检查 |
| [Expanded Mods Base](https://steamcommunity.com/sharedfiles/filedetails/?id=2994821528) | 4.6.*，EED 前置。与 CCO 有五个附庸外交同名动作，与 DPE 有一个同名侮辱动作 | 先加载，见下文的本地合并 |
| [EED](https://steamcommunity.com/sharedfiles/filedetails/?id=2574175110) | 4.6。47 项行动，其中相对本机原版新增 16 项，13 项列入本模组的 AI 策略 | 复用行动和后果。未列出的三项涉及通信、机械破坏、L 星门，不等同于游戏中无法触发 |
| [CCO](https://steamcommunity.com/sharedfiles/filedetails/?id=3496262792) | 1.11.0，标注 4.6.*，作者列出 Nemesis。12 对玩家和电脑行动，电脑基础影响力和渗透消耗均较低 | 本地同价包校准仍保留的 11 对。其他收益、可见性和选择算法不保证与玩家相同 |
| [EED & CCO Patch](https://steamcommunity.com/sharedfiles/filedetails/?id=3571310683) | 工坊页、说明及更新记录为 1.5.0，本地描述符为 1.4.0，均标 4.5 系列 | 排在两个主模组下方。合并策略有效性需实测 |
| [Dynamic Political Events](https://steamcommunity.com/sharedfiles/filedetails/?id=1227620643) | 原模组 4.4，加载时发现失效的舰队演习和人口迁移相关引用 | 保留原版 DPE，在它下方启用 Bug Fix；国内危机只观察本国新发生的变化 |
| [Dynamic Political Events - Bug Fix](https://steamcommunity.com/sharedfiles/filedetails/?id=3804350662) | 1.1.1，描述符标 4.5，覆盖 DPE 的 21 个脚本路径 | 先合并补丁，再检查侮辱、领袖及附庸等重叠内容。已随组合加载到主菜单，尚未进局 |
| [Vassals Expanded and Reworked - FunEFork](https://steamcommunity.com/sharedfiles/filedetails/?id=2183551683) | 2.0，标注 4.4，采用协议机制，替代旧版 1813104049 | 50 个重名预设需合并，保留原税率和整合限制。分项税、独立战争和旧档兼容性待验证 |

### 为何已有兼容补丁还需要适配

- 两个主模组使用同一路径的 00_base_strategies.txt。只保留 EED 文件会在策略列表里丢掉 12 个 CCO 电脑选项，只保留 CCO 文件会少四个 EED 选项。作者补丁保留了 EED 的策略、行动、政策对应关系，以市场征收取代关闭分部。CCO 原把 12 项放在默认策略，补丁把余下 11 项全部放入进取型策略。其加权条件要求和平、无联邦、非和平主义等。不能由此推断所有帝国都会使用这些行动。
- 四海本体的边境调查只列出收集情报。独立[谍报包](../integrations/espionage/mod/sihai_espionage/)另设策略，可候选收集情报、窃取科技、破坏恒星基地、工业破坏、渗透舰队指挥、抹黑特使。玩家和电脑都可能是目标。此策略只读自己的信息和已有外交关系，不代表上游也满足四海的信息约束。例如 CCO 自带的舰队指挥策略直接读取目标军力。未核实引擎对其是否另有限制。
- [本地准备工具](../tools/prepare_covert46.py)读取玩家自己的文件，保留作者补丁的 11 项，移除五处无对应定义的 operation_awaken_worm 和一处同策略重复工业破坏，保留 operation_consume_star。其余模组若补回旧定义，须重新核对。渗透舰队指挥的 AI 基础消耗从 80/28 改为玩家的 120/50。工具还把 CCO 的五个附庸动作并入本机 Base。四个原先与原版相同，支持独立动作保留 Base 两个国民理念条件。未核实其他依赖提供的全部理念。
- [DPE 单独适配](../tools/prepare_dpe46.py)和 [DPE 加 Bug Fix 适配](../tools/prepare_dpefix80.py)使用不同输入。两份结果不能叠加。详见[测试与判据](NATIVE-080.zh.md)。

## 65 项分工

| 编号 | 可用的已有工作 | 四海仍需负责或验证 |
|---|---|---|
| 01–06 | [Dynamic Difficulty](https://steamcommunity.com/sharedfiles/filedetails/?id=1590362799)支持自定义数值和动态增长 | 七档决策节奏、权限、公平审计。关闭一组加成不能证明消除所有差异。当前不叠加两个难度提供方 |
| 07–13 | 原版情报与 EED 的协议情报 | 过期、误判、国力趋势、不同消息来源和等待成本。不能从第三方动作反推隐蔽真相 |
| 14–21 | [More AI Personalities](https://steamcommunity.com/sharedfiles/filedetails/?id=701432146)提供个性，DPE 提供国内事件 | 制度和文化对授权、复议、冒险及特殊社会的约束。国内危机看自身后果。没有为每个组合验证独立路线 |
| 22–23 | [Aggressive Crisis Engine](https://steamcommunity.com/sharedfiles/filedetails/?id=2268189539)面向危机自身 | 不同阶段、资源和地图下，普通帝国如何应对危机仍由四海负责 |
| 24–28 | 原版通信与外交关系 | 询价、隐瞒、信用、节流、第三方预警与复核。相互友好仍可能存在独立利益冲突 |
| 29–31 | EED、CCO 提供具体行动。另有[强化谍报效果](https://steamcommunity.com/sharedfiles/filedetails/?id=2617191468)，本组合未采用 | 动机、目标选择、损害与归因分离。未验证多国长期欺骗、伪装身份或真实发起率 |
| 32–33 | 现行附庸协议与议会制度，可选快速议会包 | 边境兑现、宗主预警和忠诚复议。缩短议会周期不会自动实现联合拉票、联邦立法或代理战争 |
| 34–41 | 已按本机 0.21.8 接入 [Stellar AI](https://steamcommunity.com/workshop/filedetails/?id=3610149307)。[StarNet](https://steamcommunity.com/sharedfiles/filedetails/?id=1712760331)、[StarTech](https://steamcommunity.com/sharedfiles/filedetails/?id=2494712590)可参考。所查 [Ariphaos](https://steamcommunity.com/sharedfiles/filedetails/?id=1995601384) 标题是 4.2 | 暂保留四海独立路径。交接前核对预算、星球定位、区划和岗位写入者。以有人工作、实际增产且维护可承受为准。第 37 项未通过。没有 60% 性能收益的证据 |
| 42–47 | [Stellar AI Ship Designs](https://steamcommunity.com/sharedfiles/filedetails/?id=3648445904)提供配装。[Separate Peace Treaties](https://steamcommunity.com/sharedfiles/filedetails/?id=2489137159)涉及次要参战方退出 | 战损记忆、协防授权和兑现复查。尚未接入外部舰船方案、强制断约、有限战争赔款或战略资源禁运 |
| 48–51 | 上述项目与[已有同类比较](PEERS.zh.md) | 从结果修正行为，比较同等礼遇下各文明的竞争差异。未找到完整等价物，不能断言全工坊独有 |
| 52–55 | 原版运行人口、剧情、战斗与寻路 | 管理接管边界、操作频率，避免多个模组同时写同一项目 |
| 56–63 | 各作者的测试仅对各自组合有效 | 实测、跨平台、存读档、退出、回退、文档与发布。第 60 项仍未通过 |
| 64 | 原生运行和多线程独立于本模组 | 不引入进程注入、后台程序或额外启动方式 |
| 65 | 政治事件提供叙事 | 四海保留面向玩家的条约互动、游戏内状态和可选目标 |

所有未列为本机核对的项目仅参考公开说明。下一次联合实测需分别验证实际启动、行动发起、结果归因、旧局恢复与退出。先固定谍报组，只在它通过后逐项加入议会、政治或经济提供方。未验证的第三方组件不作为本体必需项。
