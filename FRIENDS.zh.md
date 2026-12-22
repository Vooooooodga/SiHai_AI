# 单独安装四海 AI 本体 1.0.0

**想体验潜伏者、秘密援军和合集联动，请用[完整合集安装说明](integrations/COLLECTION.zh.md)。** 下面的包仅供单独测试四海本体。请勿与合集同时启用。

[下载 Windows 和 Mac 通用 ZIP](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/SihaiAI-playtest.zip)。适用于《群星》4.6.2 单机非铁人模式。

1. 退出游戏和启动器，解压 ZIP。打开《群星》的用户模组目录，找不到 `mod` 就新建它。
   - Windows 按 Win + R，输入 `shell:Personal`，打开 `Paradox Interactive\Stellaris\mod`。文档可能在 OneDrive。
   - Mac 在 Finder 按 ⇧⌘G，输入 `~/Documents/Paradox Interactive/Stellaris/mod`。
2. 从解压出的 `mod` 内复制 **`sihai.mod` 和 `sihai` 文件夹**。若有旧的同名两项，先将它们移到模组目录外，避免混入旧文件。确认能看到 `mod/sihai/descriptor.mod`，不要套两层 `mod`。
3. 从 Steam 打开 Paradox 启动器，搜索 **Sihai**，把「四海 AI • Sihai (单机)」加入当前播放集并启用。停用旧版，点「开始游戏」。游戏语言沿用原设置。[搜不到时](playtest/WINDOWS.zh.md)

**继续旧局**　主菜单直接选「载入游戏」。不再使用旧版 EXE、command 或终端，无需改名。普通本地档可以直接选。旧版 Mac 隔离目录里的 `SihaiCampaigns` 不会自动出现在正常列表里，请保留原目录。[旧档位置与回退](UPDATING.zh.md)

**确认安装**　进入单机游戏，走过一个游戏日。点击左上角国旗，在「修正」中找「四海 AI · 游戏内脚本已加载 · 1.0.0」。

**确认 AI 已经决策**　打开首都星球 → 决议 → 四海 AI 1.0.0 · 运行状态与规则。若显示“当前没有电脑帝国参与”，中途首次加入四海不会自动登记现存国家。刚读档会重新开始记录。若尚未记录到采纳，继续几个月再查，查询间隔为 60 个游戏日。“已有电脑帝国采纳方案”只表示本次至少采纳过一次。它不代表完成了建设，也不说明某份协议由四海促成。

Mac 曾验证 0.72.0 升级到 [0.72.1](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/7377e6f38813287b77bb12b319e3f968d38c90a6/playtest/SihaiAI-playtest.zip)。1.0.0 尚未验证旧局续玩。希望能回退时，请另存一份。
