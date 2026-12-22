# 4.6.2 本地兼容补丁

[下载生成工具](../playtest/Sihai-compat-462.zip)。支持《群星》4.6.2 (9281)，需要 Python 3.9 或更高版本。只读取你已经安装的游戏和订阅。已在 Mac 生成并逐文件读回，五个配置都未单独进局。没有上传 Steam 工坊。

| 选择一组 | 播放集从上至下排列，最后放生成的补丁 | 处理范围 |
|---|---|---|
| subjects | 四海本体 0.80.17 → 四海附庸协作包 0.80.17 | 按性格和历史调整四类协定评分，提高合适的附庸提案权重。使用原版 common/diplomatic_actions/00_actions.txt，不与其他改动同一外交表的模组混用 |
| stellar | Stellar AI 0.21.8 → 四海本体 0.80.17 → 四海 Stellar 协作包 0.80.17 | 把已通过审核的备战请求接入 Stellar 原有造舰预算。普通动员仍需财力、船坞等条件。这个小组合不含潜伏者选角所需的谍报包 |
| dpe | Expanded Mods Base → Dynamic Political Events 4.4 → Dynamic Political Events - Bug Fix 1.1.1 | 调整侮辱事件、军官事件、统治者种族检查等 |
| covert | Expanded Mods Base → Expanded Espionage and Diplomacy 4.6 → Chris’ Covert Operations 1.11.0 → EED & CCO Patch 1.4.0（描述文件版本） | 移除失效的行动引用，合并附庸外交动作，11 组行动的 AI 基础影响力和谍力费用与玩家对齐 |
| combined | Expanded Mods Base → 上述谍报三项 → DPE → DPE Bug Fix | 合并同一份外交表，只启用这个补丁 |

**外交补丁更新**　下载当前本体和生成工具，重新生成 subjects，替换旧生成项。只更新本体不会加入动员期间（含暂缓军费时）的提案限制和新的安全协定评分。完整测试合集已合并同一套外交规则，不要再叠加 subjects。详见[四类协定](vassals/README.zh.md)。

**Stellar 补丁的适用范围**　此次更新需重新生成 stellar，单独更新四海本体不会改变旧补丁。它和隔离合集共用七份脚本，另有一份按组合去重的原版战争目标文件。上尉及以上，动员仍有效且邻国、宣称、情报和军力满足条件时，针对该国的征服评分乘以 1.5。Stellar 的否决条件照常生效。舰队容量和维护费预算按少尉基准估算，减弱军力差对外交评价的影响。评估敌方援军需要目标的外交协议情报和援军的军力情报，过期时可能低估对手。停止 Stellar 每月按他国真实库存精确补足资源的援助，保留四海询价与援助。盟友可能因此收到较少物资。

**五选一。** subjects 和 stellar 需要四海本体及表中对应的协作包。subjects 不依赖任何订阅模组，命令中的订阅目录仍需存在。五组都不含旧 VER、FunEFork 和完整隔离合集的额外修订。原作者版本变化后需要复查。游戏、订阅和程序文件保持原样。

解压后在含 tools 的目录中打开终端。用本机的游戏和订阅目录替换下方路径，成品目录须不存在且位于工具、游戏和 Steam 库之外。Windows 可用 py -3 代替 python3。下面示范谍报和政治组合。只做 Stellar 联动时，将 combined 换成 stellar。

```sh
python3 -B tools/build_compat88.py "游戏根目录" "Steam库/steamapps/workshop/content/281990" --preset combined --out "../Local462"
```

把生成目录内 mod 下的同名文件和文件夹放入游戏用户目录的 mod 下。新建独立播放集测试。回退时停用生成项，恢复原播放集并使用测试前存档。生成目录包含本机作者文件，仅限个人使用，不能转发或上传。工具不读取存档，不启动游戏。
