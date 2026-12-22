# 4.6.2 本地兼容补丁

[下载生成工具](../playtest/Sihai-compat-462.zip)。支持《群星》4.6.2 (9281)，需要 Python 3.9 或更高版本。只读取你已经安装的游戏和订阅。已在 Mac 生成并逐文件读回，三个独立配置尚未分别进局。没有上传 Steam 工坊。

| 选择一组 | 播放集从上至下排列，最后放生成的补丁 | 处理范围 |
|---|---|---|
| dpe | Expanded Mods Base → Dynamic Political Events 4.4 → Dynamic Political Events - Bug Fix 1.1.1 | 调整侮辱事件、军官事件、统治者种族检查等 |
| covert | Expanded Mods Base → Expanded Espionage and Diplomacy 4.6 → Chris’ Covert Operations 1.11.0 → EED & CCO Patch 1.4.0（描述文件版本） | 移除失效的行动引用，合并附庸外交动作，11 组行动的 AI 基础影响力和谍力费用与玩家对齐 |
| combined | Expanded Mods Base → 上述谍报三项 → DPE → DPE Bug Fix | 合并同一份外交表，只启用这个补丁 |

**不要叠加三个补丁。** 仅面向表中组合，不含 Stellar AI、FunEFork 和四海隔离合集的额外修订。无需四海本体。原作者版本变化后需要复查。游戏、订阅和程序文件保持原样。

解压后在含 tools 的目录中打开终端。用本机的游戏和订阅目录替换下方路径，成品目录须不存在且位于工具、游戏和 Steam 库之外。Windows 可用 py -3 代替 python3。

```sh
python3 -B tools/build_compat88.py "游戏根目录" "Steam库/steamapps/workshop/content/281990" --preset combined --out "../Local462"
```

把生成目录内 mod 下的同名文件和文件夹放入游戏用户目录的 mod 下。新建独立播放集测试。回退时停用生成项，恢复原播放集并使用测试前存档。生成目录包含本机作者文件，仅限个人使用，不能转发或上传。工具不读取存档，不启动游戏。
