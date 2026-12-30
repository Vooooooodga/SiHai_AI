# 四海 AI

《群星》4.6.2（9281）单机非铁人。电脑帝国根据性格、军情、利益和交往记录选择合作、试探或施压的对象。[玩法说明](CHANGES_FOR_PLAYERS.md)

**仅支持本地生成器安装。** [Windows 和 Mac 完整教程](https://github.com/Vooooooodga/SiHai_AI/blob/main/integrations/COLLECTION.zh.md)

1. 在 [Steam 四海合集](https://steamcommunity.com/sharedfiles/filedetails/?id=3861432576) 点「订阅全部」，下载完成后退出游戏和启动器。
2. [下载 1.1.0 候选版生成器](https://github.com/Vooooooodga/SiHai_AI/raw/refs/heads/main/playtest/Sihai-collection-kit.zip)，完整解压，用 Python 3.9+ 打开 `SihaiKit/SihaiSetup.py`。选择游戏、订阅和输出目录，点「生成合集」。
3. 生成成功后，打开 **`SihaiLocal/mod/`**，把 `sihai_collection_462.mod` 和 `sihai_collection_462/` 一起复制到用户文档的 `Paradox Interactive/Stellaris/mod/`。**不要复制 `SihaiKit/mod/`，那里只有本体。**
4. 从 Steam 启动，新建播放集，**只启用「四海 AI · 本地合集（单机）」**。所有工坊原订阅和单独补丁都保持关闭，无需排序。

**点国旗核对国家修正「1.1.0 RC43 合集」。** 升级前移出旧合集的整个文件夹和描述文件，避免旧指令残留。生成结果仅供本机使用。

**开局默认不发额外补贴。** 选择「标准规则」即可。若想挑战强化的潜伏者，可在同一窗口开启本局 AI 补贴。两种选择使用同一个合集。

科研船由游戏调度。四海根据完整勘测结果和帝国性格，比较眼前的建站机会和多走一跳能取得的宜居星系，影响国家预算。Mac 的两套局部选址规则仅用于独立研究，玩家包不含原生试验库。

[当前进度](CURRENT.zh.md) · [需求与证据](research/STATUS.zh.md) · [原版与四海的决策对照](research/DECISIONS-462.zh.md)
