# 四海 AI

适用于《群星》4.6.2 的单机 AI 增强 Mod。纯 P 社脚本，无需后台程序或多线程插件。

**[下载 0.26.0 朋友试玩包](https://github.com/Vooooooodga/SiHai_AI/raw/refs/heads/main/playtest/SihaiAI-playtest.zip)**　·　[安装与回退](FRIENDS.zh.md)　·　[问题反馈](playtest/FEEDBACK.txt)

**[30 秒看懂原版和四海的区别](CHANGES_FOR_PLAYERS.md)**　·　包含 0.25.0、0.26.0 与开发版 0.27.2 的差别和实测范围。

## 这个 Mod 改了什么？

两个电脑帝国约好互开边境后，一方可能反悔。先开放的一方如果迟迟等不到回应，也可能收回通行权。四海让电脑帝国根据自己掌握的情报、眼下的资源和过去的交往，调整部分政策、建设重点和外交选择。具体建造、舰队指挥与战斗仍由原版负责。

- **内政与换届**　新统治者可能搁置前任的提案，也可能保留已有进展的项目。财政紧张时，不同政体会重新考虑哪些计划还负担得起。
- **动态外交**　邻国的领土宣称与安全协定会影响信任。答应互相开放边境的一方可能反悔，先开放的一方可以继续等，也可以收回通行权。
- **情报与预警**　电脑帝国可以向商业伙伴询问物资余量。消息会过期，伙伴也可能主动更正。听到转述的危机预警后，收信国可以找最初的报告者核实。
- **建设与科研**　根据现有区划、劳动力和供应情况，AI 可把合适的星球转向采矿、发电、农业、消费品、合金或科研，也会调整研究倾向。
- **战争与配装**　反复遭受损失并看清敌舰装备后，AI 可以调整自动设计使用的武器或防御偏好。情报不足时，它也可能保持原样。
- **难度调整（测试中）**　难度会影响记忆和复核方式。本版还尝试取消常规难度带来的数值加成，实际效果尚未逐档确认。

这些选择取决于局势，并非每局都会出现。玩家不用操作额外面板。

## 三步安装

**[Windows 模组库找不到四海？](playtest/WINDOWS.zh.md)** 已装 0.25.0 可以直接排查，无需先升级。

1. 关闭游戏和启动器，解压上方的试玩包。装过旧版的玩家，请先把同名文件和文件夹移到别处备份。
2. 打开解压出来的 `mod` 文件夹，把 **`sihai.mod` 和 `sihai/`** 一起放进《群星》用户目录下的 `mod` 文件夹。不要多套一层 `mod`。
3. 从 Steam 打开 Paradox 启动器，先在「模组库」搜索 `Sihai`，再添加到新播放集，**只启用「四海 AI • Sihai (单机)」**，开始单人、非铁人新局。

| 系统 | 常见安装目录 |
|---|---|
| Windows | `文档\Paradox Interactive\Stellaris\mod` |
| macOS | `~/Documents/Paradox Interactive/Stellaris/mod` |

使用迁移过的文档目录或 Linux 时，参看[安装说明](FRIENDS.zh.md)。无需把仓库放进游戏安装目录。

## 兼容性与已知问题

- **建议仅用测试新局**。暂不建议用于长期存档、铁人、联机，或与其他改动 AI、难度和舰船设计的 Mod 混用。当前实机记录来自 Apple Silicon Mac，其他平台尚未实测。
- **开局和退出**。在旧版的两组对照中（400 星、资源 1× 和 600 星、资源 0×），原版与四海各一次均正常退出。更早一次异常退出的原因仍未查明。
- **玩法验证**。600 星旧版短局观察到了消费品短缺、内政提案和保留星球定位的选择。主动调查、开境反悔和战损后的新配装逻辑尚未在该局自然出现，中后期表现待测。
- **已知日志问题**。难度脚本有一条同名定义提示。600 星测试还发现一处清理旧情报的脚本错误。试玩包已修正该处调用，尚未进游戏复测。

想回到原版时，切回原播放集，使用启用四海前的存档。需要保留原版难度加成的朋友可以下载[旧版 0.25.0](https://github.com/Vooooooodga/SiHai_AI/releases/download/v0.25.0/SihaiAI-0.25.0-playtest.zip)。

<details>
<summary>给开发者的仓库说明</summary>

只维护 `main`。游戏读取 [mod/](mod/) 下的[事件](mod/sihai/events/)、[触发条件](mod/sihai/common/scripted_triggers/)、[执行效果](mod/sihai/common/scripted_effects/)及经济和预算定义。`lab/` 和 `experiments/` 保留历史记录和旧工具，游戏不会加载。

[65 项需求与 147 份脚本对照](research/IMPLEMENTATION.zh.md) · [本次改动清单](CURRENT.zh.md) · [600 星实机记录](research/LIVE-M4.zh.md) · [400 星实机记录](experiments/exchange/README.md) · [需求与未完成项](research/REQUIREMENTS.zh.md) · [开发目标](GOAL.zh.md) · [提交历史](https://github.com/Vooooooodga/SiHai_AI/commits/main/)

[开发版 0.27.2](research/DEVELOPMENT-0272.zh.md) 会在改变星球定位后复查当地岗位和全国收支，让结果影响下一次选择。另含[情报调查与造舰](research/INTELLIGENCE-0271.zh.md)、[开局通知、局势判断、战争学说和联邦协防](research/INTEGRATION-027.zh.md)。这些改动还没有经过实机验证，未加入上方的朋友试玩包。

</details>
