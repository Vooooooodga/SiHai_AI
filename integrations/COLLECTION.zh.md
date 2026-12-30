# 四海 AI 1.1.0 候选版安装教程

适用于《群星》4.6.2（9281），单机非铁人。**唯一安装方式是用生成器在本机合并。Steam 负责下载素材，启动器只启用一个本地 Mod。** 已经生成成功的玩家直接看第 3 步。

## 1. 下载素材和工具

1. 在 [四海 AI 独立合集](https://steamcommunity.com/sharedfiles/filedetails/?id=3861432576) 点「订阅全部」。等 Steam 下载完成，再退出游戏和 Paradox 启动器。保留订阅，不把这些条目加入播放集。
2. 安装 [Python 3.9 或更高版本](https://www.python.org/downloads/)。将随本说明提供的候选版生成器 ZIP 完整解压到 Steam 游戏目录之外。公开发布页的 1.0.0 生成器只会生成旧版。
3. 用 Python 打开解压后的 `SihaiKit/SihaiSetup.py`。Windows 可双击已关联 Python 的文件，Mac 可用 Python Launcher 打开。窗口打不开时请看文末。

## 2. 生成合集

| 生成器中的选项 | 选择哪个文件夹 |
|---|---|
| 游戏目录 | Steam 库右键《群星》→ 管理 → 浏览本地文件。选含 `launcher-settings.json` 的 `steamapps/common/Stellaris`，不要选游戏程序本身 |
| 订阅目录 | 选 `steamapps/workshop/content/281990`。若游戏和订阅在不同硬盘，以实际下载位置为准 |
| 输出位置 | 选一个尚无 `SihaiLocal` 子文件夹的位置，例如下载目录。生成器会自动新建该子文件夹 |

确认找到九项订阅后点「生成合集」。**只有显示生成成功后才复制文件。** 版本或来源检查失败时，保留报错，不安装残缺输出。

## 3. 复制生成结果

打开**输出位置**下的 `SihaiLocal/mod/`，把下面两项一起复制到游戏用户目录的 `mod` 文件夹。不要复制整个 `mod` 目录。已有同名文件时，先将旧的两项移出，以免新旧文件混在一起。

- **Windows** 按 Win + R，输入 `shell:Personal`，打开 `Paradox Interactive\Stellaris\mod`。文档可能位于 OneDrive。
- **Mac** 在 Finder 按 ⇧⌘G，输入 `~/Documents/Paradox Interactive/Stellaris/mod/`。

复制后应能看到以下结构。没有 `mod` 目录时可新建。

```text
Stellaris/mod/
├── sihai_collection_462.mod
└── sihai_collection_462/
    ├── descriptor.mod
    ├── common/
    ├── events/
    └── …
```

**最容易复制错的是 `SihaiKit/mod/`。** 里面的 `sihai.mod` 与 `sihai/` 只是本体。一次 Mac 实例中，本体约 2.49 MB，生成的合集约 33.24 MB。上游更新会改变体积，请以文件名和生成成功提示为准。

## 4. 启用并检查

从 Steam 打开启动器，新建独立播放集，**只启用「四海 AI · 本地合集（单机）」**。不启用「四海 AI • Sihai (单机)」、五个四海补丁、九项原订阅或其他本地补丁。无需手动排序。第一次验证也请关闭其他界面模组。

选中该播放集，点「开始游戏」。建议新建单机非铁人测试局。**点击国旗，在国家修正里找「1.1.0 RC43 合集」**，应与生成器标题中的编号一致。升级请用新生成的整份目录替换旧目录。合并复制可能留下旧版的 `common/defines/zz_sihai_council.txt`，导致议会继续加速，或留下已经撤掉的单船勘测指令。

**开局确认规则。** 在四海首次弹窗中选「标准规则」，四海不会给 AI 额外补贴。选择「本局启用 AI 补贴与潜伏者强化」会同时开启 AI 拓殖、征服补给和潜伏者加成，本局内不能撤回。仅新局首月有这个选择，直接关闭或读入尚未选择的存档都按标准规则运行。旧档已获得的资源、舰船和飞升会保留。想对比策略强弱，请开新局、用标准规则。

- 只看到「四海 AI • Sihai (单机)」时，检查是否拿错了工具目录，或复制成了 `mod/mod/`。完全退出启动器再打开。
- 部分上游订阅标注旧版本。不要为消除提示而自行更改版本号，也不要把它们单独启用。
- 上游更新后，换一个空输出位置重新生成，再替换上述两项。生成结果含本机游戏和第三方内容，仅供本机使用，请勿转发。
- Mac 早期合并候选完成过 50 年观察，仍有报错。发布前修订、Windows 和旧档尚未完成实机验证。

## 九项订阅与四海各自负责什么

科研船自行勘测。四海在勘测结束后根据本国可见的航线、风险和适居机会比较扩张项目，影响国家预算。建站和殖民由游戏和 Stellar AI 执行。安装包不含原生试验库，不接管单船派遣。详见[原版与四海的决策对照](https://github.com/Vooooooodga/SiHai_AI/blob/main/research/DECISIONS-462.zh.md)。

上尉及以上难度，按计划建成的前哨在财政安全、局势一致时能积累经验。以后遇到相似局势，AI 可能更愿意再投资前哨。这条规则只影响国家项目优先级。

合集里共 15 项。生成器读取以下九项上游订阅。四海本体和五个协作模块随工具提供，不需要玩家逐一安装。
1. [Expanded Mods Base](https://steamcommunity.com/sharedfiles/filedetails/?id=2994821528)　提供外交与谍报扩展共用的基础规则。
2. [Stellar AI](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307)　负责电脑帝国的经济计划、建设和军备判断。
3. [Expanded Espionage and Diplomacy](https://steamcommunity.com/sharedfiles/filedetails/?id=2574175110)　扩展情报网、秘密行动、外交事件和议案。
4. [Chris’ Covert Operations](https://steamcommunity.com/sharedfiles/filedetails/?id=3496262792)　加入秘密资助援军、政治干预等行动。
5. [Expanded Espionage and Diplomacy & CCO Patch](https://steamcommunity.com/sharedfiles/filedetails/?id=3571310683)　处理前两项的重复行动与 AI 策略。
6. [Dynamic Political Events](https://steamcommunity.com/sharedfiles/filedetails/?id=1227620643)　加入政治丑闻、内部冲突等事件。
7. [Dynamic Political Events - Bug Fix](https://steamcommunity.com/sharedfiles/filedetails/?id=3804350662)　修正前一项的部分事件。
8. [Vassals Expanded and Reworked - FunEFork](https://steamcommunity.com/sharedfiles/filedetails/?id=2183551683)　扩展附庸类型和宗主关系。
9. [Ariphaos 4.2](https://steamcommunity.com/sharedfiles/filedetails/?id=1995601384)　仅核对两处区划规则，不整包加载。

四海本体根据性格、情报、历史和利益选择目标。五个协作模块分别衔接 Stellar AI 军备评估、EED 与 CCO 调查及潜伏者、星海议会谴责与制裁、附庸和宗主关系、DPE 国内政局。提出调查或战备目标不保证实际派遣或宣战。

四海评议前哨时会考虑需要多守几条航道、能否采矿，以及前方已勘测的宜居机会。建站后再检查相邻星系。消费品告急时，有效的本地报价可以改变 Stellar 的采购顺序，费用照付。合集不含实验用的原生选址库。

## 生成窗口打不开时

图形窗口需要 Tkinter。也可以在解压后的 `SihaiKit` 文件夹内打开终端，用同一个生成器执行下方对应系统的一行。把示例游戏目录换成本机路径。若订阅在另一库，在游戏路径后、`--out` 前追加带引号的 `281990` 完整路径。输出目录必须尚不存在。成功后继续第 3 步。

Windows

```powershell
py -3 -B tools/build_collection.py "D:\SteamLibrary\steamapps\common\Stellaris" --out "../SihaiLocal"
```

Mac

```sh
python3 -B tools/build_collection.py "$HOME/Library/Application Support/Steam/steamapps/common/Stellaris" --out "../SihaiLocal"
```
