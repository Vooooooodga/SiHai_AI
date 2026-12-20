# 四海 AI 0.28.5 · 玩家接管和旧约

**仅静态检查。** 本次没有启动游戏、读档或运行模拟。上次 [Steam 实测](STEAM-028.zh.md) 的 0.28.0 能正常退出，但脚本加载有错误。0.28.1 至 0.28.5 均未实机复测。正在玩 0.26.0 请继续使用原来的播放集与战役。

[玩家说明](../CHANGES_FOR_PLAYERS.md) · [升级和回退计划](../UPDATING.zh.md) · [65 项需求](REQUIREMENTS.zh.md)

## 哪些决定要再确认

| 情况 | 0.28.5 的处理 | 依据 |
|---|---|---|
| 玩家接管开局已登记的电脑帝国 | 新选国家在单机下由人控制时退出四海决策。保留每月复查。切回电脑后不重新登记。保留已经生效的原版政策和边境。 | [原版回调接入](../mod/sihai/common/on_actions/sihai.txt) · [389 与 307](../mod/sihai/events/sihai_upgrade.txt) · [月检 6 与解约 2](../mod/sihai/events/sihai.txt) · [停止决策](../mod/sihai/common/scripted_effects/sihai.txt) · [撤销待办](../mod/sihai/common/scripted_effects/sihai_plan.txt) |
| 人类答复互开邀请 | 先复核哪一国收到邀请。再回到提议国核对条约和资格。提议国行动前重查同意是否仍有效。不会替玩家开境。 | [收信](../mod/sihai/events/sihai_player.txt) · [提议国复验 390](../mod/sihai/events/sihai_reply.txt) · [开境 145–149](../mod/sihai/events/sihai_accord.txt) |
| 观察期间换手 | 发信时记录对方当时是玩家还是电脑。两次通行观察与稍后回访分别校验。缺少回访所需记录时，不因该次复查修复好感或收回通行权。 | [发信](../mod/sihai/common/scripted_effects/sihai_player.txt) · [参与者](../mod/sihai/common/scripted_triggers/sihai_accord.txt) · [回访记录](../mod/sihai/common/scripted_effects/sihai_reciprocity.txt) · [回访条件](../mod/sihai/common/scripted_triggers/sihai_reciprocity.txt) |
| 对方提出同胞交涉 | 接受前复查双方是否仍可通信、是否和平、对方能否看到原星球和相关人口。答应后 360 天尝试复核，一次承诺只供一次复查。 | [238、239](../mod/sihai/events/sihai_grievance.txt) · [观察资格](../mod/sihai/common/scripted_triggers/sihai_grievance.txt) |
| 商业协定撤销后很快重签、又撤销 | 再次解除时也清除该方合作和供货消息。90 天限制仍用于经济冲击和重排问询。供货方收到对应确认后才可回访。 | [解除与收讫](../mod/sihai/common/scripted_effects/sihai_strategy.txt) · [183](../mod/sihai/events/sihai_strategy.txt) · [195](../mod/sihai/events/sihai_quotes.txt) · [供货资格](../mod/sihai/common/scripted_triggers/sihai_quotes.txt) |
| 断联后重新建立通信 | 按对象撤销旧研究与通行观察，保留原有行动冷却。不会撤销已发生的原版交易或清空所有历史积怨。 | [121](../mod/sihai/events/sihai_age.txt) · [清理](../mod/sihai/common/scripted_effects/sihai_stakes.txt) · [复查条件](../mod/sihai/common/scripted_triggers/sihai_passage.txt) |
| 旧局尚未完成月度接续，或相同对手再次开战 | 战损复议学说、评估战果均要求能识别原战争。旧战损缺少记录时不改变学说。 | [223–227](../mod/sihai/events/sihai_campaign.txt) · [战争和参战方条件](../mod/sihai/common/scripted_triggers/sihai_campaign.txt) |

原版 4.6.2 的 `common/on_actions/00_on_actions.txt` 第 6015–6021 行说明新选国家是当前对象。原版 `events/origin_events_shadows_shroud.txt` 第 5270–5281 行用国家事件处理玩家接管。没有据此推定控制台、观察者和短暂代管都派发同一通知。若两次检查之间切走又切回，脚本可能看不到这次切换。停止四海决策不影响原版自己的 AI 或全局难度定义。

## 玩家来信

| 事件 | 最长答复期，单位为游戏日 | 默认项 |
|---|---|---|
| 同胞待遇 238 | 90 | 不作承诺 |
| 通行 303 | 105 | 拒绝，不扣好感 |
| 能量币、食物或消费品 304 / 305 | 首次 36，复查 46 | 不答或跳过 |
| 矿物 311 / 313 | 首次 15，复查 25 | 不答或跳过 |

[物资](../mod/sihai/common/scripted_triggers/sihai_player.txt) · [矿物](../mod/sihai/events/sihai_minerals.txt) · [中文来信](../mod/sihai/localisation/simp_chinese/sihai_l_simp_chinese.yml)

90 天是本次为同胞交涉选择的期限。通行和普通物资分别按后续行动前的剩余天数设限，矿物沿用已有期限。十种语言都标明上限。采用原版 `events/astral_planes_events.txt` 第 2252 行可见的默认选项写法。引擎何时自动关闭、选项排版、同日先后顺序和翻译质量尚未实机核对。旧版已经打开的信件或未完成的回访如果缺少新版凭据，可能无法继续。不能保证玩家点击失效选项时会看到原因提示。

## 旧版本核对

- 安装包有 219 个游戏文件，另附升级说明。207 份 TXT 定义 241 个事件，检查 2,757 处本地调用，最长本地触发链为 8。核对原版 68 个回调名、136 条事件连接和其中 15 个指定的事件类型。没有运行引擎解析器。
- 静态比对 0.25.0、0.26.0、0.27.2、0.28.0 至 0.28.4 共八份内容。各版旧事件仍有同类型定义。0.26.0 有 165 个事件，直接写明编号的延迟目标有 77 个，展开供货回信 183、184 后是 79 个。当前有 111 个延迟目标，按类型、编号、等待天数和传递对象区分为 115 种写法。
- 0.26.0 到 0.28.2 的供货方在发出消息时排入 96 天后的 195。自 0.28.3 起，买方约 12 天后收到消息，再向供应方排入 84 天后的 195。旧的 `from = from` 和新的 `from = root` 都指向买方，仍由供应方执行。0.28.5 还要查供应方是否收到确认。旧回访缺记录时可能跳过。没有把这一差异算成完全相同。
- 0.28 系列两处按国家区分的标记改在接收事件写入。同胞交涉从 237 的星球所有者移到 238，通行答复从 303 的提议国移到 390。原来指向发起国或答复者的 ROOT 改由传入的 FROM 表达。分别保留 15 年和 295 天期限。脚本检查核对传参和期限，未验证存档里的实际对象。
- 0.26.0 的星球冷却仍会读取，两个难度文件与该包内容一致。0.25.0 有两项不再写入的旧记录，未承诺从该版本升级。0.28.0 另有一项战败记录的参数写法变化，详见 [修订说明](STEAM-028.zh.md)。旧档是否能成功读取、续存或回退无法通过文件比较确认。

## 如何复核

在含对应历史提交的完整仓库中可执行以下静态检查。打包时请选择还不存在的文件名。原版目录和脚本文档目录须分别指向本机 4.6.2 安装和同版已导出的文档。安装包本身不依赖这些工具。

```sh
python3 -B tools/check_loading.py
python3 -B tools/check_game_interfaces.py "$GAME" "$DOCS"
python3 -B tools/check_difficulty.py "$GAME"
python3 -B tools/package.py ../SihaiAI-0.28.5-candidate.zip
python3 -B tools/check_save_surface.py --require-upgrade --candidate ../SihaiAI-0.28.5-candidate.zip
```

## 尚未执行的实机验收

1. 独立窗口环境确认只加载目标版本，先查主菜单日志和菜单退出。加载失败或退出异常就停。
2. 有合适的非个人测试档和授权后，按[试升计划](../UPDATING.zh.md)加载从开局启用 0.26.0 的副本。核验下个月接续一次、另存、读回。回退时选回旧播放集和升级前备份。不要用旧版打开新版另存的进度。
3. 分别检查未答复、明确拒绝、承诺后换手、通行两次观察不一致、未收到确认时回访。比对实际边境、好感、玩家政策和日志。验证调查同胞的原星球易主或失去视野后不会判定玩家失约。
4. 再核对短期重签又解约、断联再接触、与同一对手再次开战。留意不同规模、资源、难度和游戏阶段下的信件频率与执行开销。目前没有这些对照结果。
