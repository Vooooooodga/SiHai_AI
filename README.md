# 四海 AI

《群星》4.6.2（9281）单机非铁人。电脑帝国根据性格、军情、利益和交往记录选择合作、试探或施压的对象。[玩法说明](CHANGES_FOR_PLAYERS.md)

**仅支持本地生成器安装。** [Windows 和 Mac 完整教程](https://github.com/Vooooooodga/SiHai_AI/blob/main/integrations/COLLECTION.zh.md)

1. 在 [Steam 四海合集](https://steamcommunity.com/sharedfiles/filedetails/?id=3861432576) 点「订阅全部」，下载完成后退出游戏和启动器。
2. [下载 1.1.0 候选版生成器](https://github.com/Vooooooodga/SiHai_AI/raw/refs/heads/main/playtest/Sihai-collection-kit.zip)，完整解压，用 Python 3.9+ 打开 `SihaiKit/SihaiSetup.py`。选择游戏、订阅和输出目录，点「生成合集」。
3. 生成成功后，打开 **`SihaiLocal/mod/`**，把 `sihai_collection_462.mod` 和 `sihai_collection_462/` 一起复制到用户文档的 `Paradox Interactive/Stellaris/mod/`。**不要复制 `SihaiKit/mod/`，那里只有本体。**
4. 从 Steam 启动，新建播放集，**只启用「四海 AI · 本地合集（单机）」**。所有工坊原订阅和单独补丁都保持关闭，无需排序。

**进局后点国旗，在国家修正里核对「1.1.0 RC42 合集」。** 升级时先移出旧合集文件夹，再复制新版，避免残留旧的议会加速设置。生成结果仅供本机使用。

[原版与四海的决策对照](research/DECISIONS-462.zh.md) · [RC42 验证范围](research/RC42.zh.md) · 本版补上了对同一邻国的军情复查，修正了扩张期合金预算对紧急防御的压制。玩家合集不含 Mac 原生试验库。
