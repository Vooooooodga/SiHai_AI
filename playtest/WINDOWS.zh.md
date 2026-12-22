# Windows 启动器里搜不到四海

先完全退出游戏和启动器。按 Win + R，输入 `shell:Personal`，打开 `Paradox Interactive\Stellaris\mod`。显示文件扩展名，检查两项。

| 你装的是 | 用户 mod 目录下应当能找到 | 启动器搜索 |
|---|---|---|
| [完整合集](../integrations/COLLECTION.zh.md) | `sihai_collection_462.mod` 和 `sihai_collection_462\descriptor.mod` | 本地合集 |
| [四海本体](../FRIENDS.zh.md) | `sihai.mod` 和 `sihai\descriptor.mod` | Sihai |

完整合集要先运行生成器，再复制 `SihaiLocal\mod` 里的两项。不要复制 `SihaiKit\mod`，那里只有本体。检查文件名没有多出 `.txt`，也没有嵌套两层 `mod`。

从 Steam 重新打开启动器，清除模组库筛选，按上表搜索。将找到的条目加入独立播放集，只启用这一项。

若仍找不到，可以用启动器的「创建模组」查看它实际使用的目录。关闭启动器后检查上表两项是否在该目录中。无需上传或删除启动器数据库。
