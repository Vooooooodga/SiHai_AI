# Windows 启动器里搜不到四海

先完全退出游戏和启动器。按 Win + R，输入 `shell:Personal`，打开 `Paradox Interactive\Stellaris\mod`。显示文件扩展名，检查两项。

- `sihai.mod`，避免多出 `.txt`。
- `sihai\descriptor.mod`，旁边应有 `common`、`events`、`localisation`。

从 Steam 重新打开启动器，清除模组库筛选后搜索 Sihai。将它加入正在使用的播放集。

如果仍找不到，可用启动器的「创建模组」新建本地条目，记下它显示的路径。关闭启动器，把 ZIP 内 `mod/sihai/` 的三个内容文件夹复制进去，保留启动器生成的描述文件。只启用这一份即可，无需上传或删除启动器数据库。

[返回安装说明](../FRIENDS.zh.md)
