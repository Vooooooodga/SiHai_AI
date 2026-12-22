# 四海 AI 本地合集生成器

[下载合集生成器 ZIP](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/Sihai-collection-kit.zip)

适用于《群星》4.6.2 (9281) 单机非铁人。**仅供隔离测试**。Mac 已验证文件生成和读回。1.0.0 [首轮观察](../research/MAC-100-candidate.zh.md)有一处建筑错误，后续修改待实测。0.80.17 已完成 [Mac 合并版隔离新局测试](../research/MAC-08017.zh.md)。启动器识别与 Windows 仍待验证。先不要用主力存档。

合集里，特使的派遣和撤回由原版管理。四海仍会选择希望调查的目标，但不会为了调整关系而撤回特使。单独启用四海时也不召回特使。

八种和平时期的谍报策略会在已有间谍网中评估调查需要。军情缺失且有针对该国的安全顾虑时，收集情报的权重乘三。商业型帝国不满足这项条件但缺少贸易伙伴的外交情报时乘二。两类情报均有效且没有明确争端时可减半。四海已有提名时不叠加这些调整。

经济政策由游戏或经济模组处理。四海不再切换军工与均衡经济，也不会在读档后强制恢复旧政策。战争风险和民用资源短缺仍会影响战略判断。

发展中的封建、霸权或商业型帝国可以在争取附庸前核实邻国过期的军情。如果军情已确认己方占优，但对方的外交信息不足，AI 也可以先调查已有使馆或商业往来的电脑邻国。这两类调查都沿用现有特使与行动预算，不能直接触发附庸提案。仅在军力和外交情报有效、己方舰队占优且没有旧怨等障碍时，四海才把对应提案权重乘二。没有额外加权时沿用原规则。

**帝国封地**　帝国封地的原宗主国解体时，每个符合条件的非首都星系只处理一次。仅转移原宗主国的殖民地，跳过空星系。请重新生成，勿叠加旧合集。暂不建议在已经发生分裂的存档里验证此改动。

**简体中文补充**　重新生成合集后，新增外交、间谍、前超光速文明、领袖、政治事件和联姻等中文文本。不会改动订阅文件。部分事件沿用原作者的角色和星球引用，实际指向仍需在游戏里检查。

## 准备

安装 Python 3.9 或更高版本。工具只使用标准库。请让 Steam 下载完成以下九项订阅，退出游戏和启动器。

- [Expanded Mods Base](https://steamcommunity.com/sharedfiles/filedetails/?id=2994821528)、[Stellar AI](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307)
- [EED](https://steamcommunity.com/sharedfiles/filedetails/?id=2574175110)、[CCO](https://steamcommunity.com/sharedfiles/filedetails/?id=3496262792)、[EED 与 CCO 补丁](https://steamcommunity.com/sharedfiles/filedetails/?id=3571310683)
- [DPE](https://steamcommunity.com/sharedfiles/filedetails/?id=1227620643)、[DPE Bug Fix](https://steamcommunity.com/sharedfiles/filedetails/?id=3804350662)、[VER FunEFork](https://steamcommunity.com/sharedfiles/filedetails/?id=2183551683)
- [Ariphaos 4.2.4](https://steamcommunity.com/sharedfiles/filedetails/?id=1995601384) 只作两处区划规则的核对来源，不整包加入。

## 窗口生成

1. 把 ZIP 完整解压到 Steam 库外。Windows 上若已关联 Python，双击 SihaiKit 内的 `SihaiSetup.py`。Mac 上可用 Python Launcher 打开它。窗口需要 Python 自带的 Tkinter，没有窗口时用下方命令。
2. 选择包含 `launcher-settings.json` 的 Stellaris 游戏目录。工具会寻找同一个 Steam 库的订阅。如果订阅装在另一块盘，请手动选择对应的 `steamapps/workshop/content/281990` 文件夹。
3. 默认在 SihaiKit 旁新建 SihaiLocal。若同名文件夹已存在，请换一个输出位置。点「生成合集」，成功后按下方安装步骤操作。

## 命令行生成（任选一种方式即可）

1. 把 ZIP 完整解压到 Steam 库以外的短路径。在解压后的 SihaiKit 目录打开终端。
2. 把下方游戏路径替换为本机路径。若订阅在另一库，在游戏路径后另加订阅目录参数，例如 `"E:\SteamLibrary\steamapps\workshop\content\281990"`。Windows 用第一行，Mac 用第二行。输出文件夹必须尚不存在。

```sh
py -3 -B tools/build_collection.py "D:\SteamLibrary\steamapps\common\Stellaris" --out "../SihaiLocal"
python3 -B tools/build_collection.py "$HOME/Library/Application Support/Steam/steamapps/common/Stellaris" --out "../SihaiLocal"
```

## 安装

1. 等待显示成功。只复制生成的 SihaiLocal/mod 里的 sihai_collection_462.mod 和 sihai_collection_462 文件夹。不要复制工具目录中的 mod。Windows 按 Win + R 输入 `shell:Personal`，打开 Paradox Interactive/Stellaris/mod。Mac 打开 ~/Documents/Paradox Interactive/Stellaris/mod。若已存在同名文件，先把旧的两项一起移到游戏目录外保留。
2. 从 Steam 打开启动器，新建播放集，只启用「四海 AI · 本地合集（单机测试）」。不再单独勾选四海、协作包、原订阅或其他生成补丁。开测试新局。

工具不读取存档、不改变播放集。遇到版本、路径或来源检查失败就停，不要安装残缺目录。上游更新后需重新生成。输出含本机游戏和他人作品，仅供本机使用，不能转发或上传。退回时恢复原播放集与测试前的存档。合并后的条目使用独立名称，原版和旧四海仍可单独选择。

## 简中核对范围

本轮在已安装的 4.6.2 合集中补了 1,700 条译文，其中 1,202 条来自缺失中文时显示的英文，另有 498 条来自原有简中文件。生成物命中全部 3,095 条译文。与修订 2 对比，变化仅在 9 个简中文本文件。

按独立英文单词筛查，剩余 63 项均为其他语言的词尾、代词等语法片段。筛查无法保证所有界面都已汉化，混合文本、动态角色称谓、特定 DLC 组合仍可能显示异常。联姻和决斗中的角色变量沿用原作者脚本。政治事件中的英文单复数词尾不再插入中文句子。
