# 四海 AI · Windows 试玩

**0.70.0 默认简体中文。** 保持 Steam 在线，退出游戏。[下载 Windows x64 试玩包](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/SihaiAI-Windows-x64.zip)，完整解压到新文件夹，例如 `D:\Games\Sihai70`。

**每次玩都双击新文件夹里的 `SihaiAI.exe`。** 在《群星》主菜单选“新游戏”或“载入游戏”。用过 0.26 或 0.65 的玩家在这里选原来的单机非铁人本地档。无需再到启动器里启用旧版。自动打开的窗口留着即可。

**0.60 续档**　能看到最新进度就直接选。若进度只在旧包里，退出后把旧包 `SihaiSession.…\save games\` 下对应的战役文件夹复制到 `文档\Paradox Interactive\Stellaris\save games\`。遇到同名文件夹，给副本换个目录名。旧包的 `import\continue.sav` 可能只是最初的进度。无需改存档名。

启动窗口应显示“四海 AI 0.70.0 · 简体中文”。如果主菜单仍是英文，请告诉我们英文出现的位置，发该处截图即可。部分报错保留英文诊断。无需发送存档。

菜单显示的是原档。覆盖或删除直接生效，是否备份由你决定。四海不自动备份，默认请求关闭自动存档，退出前记得保存。

适用于 Windows 10/11 x64、Steam《群星》4.6.2（9281）和已开启距离矩阵的[多线程插件 v1.2.0](https://github.com/tom63001/TrueMultiThreadingStellaris/releases/tag/v1.2.0)。不需安装 Rust、改播放集或改存档名。

0.70.0 尚未在 Windows 实机验证。仅适用于普通本地 NTFS 路径，暂不支持 OneDrive 重定向、其他必需 Mod 或云档。升级后难度规则可能改变。首次连接可等到下一个月 20 日。若提示连接过期，可关闭游戏内提示，保持启动窗口开启，等“已连接”或“已导入”。若提示停止规划，请从游戏菜单退出。等启动窗口关闭再清理文件。[故障和回退说明](PLAYTEST.zh.md)

如果反复过期，正常退出后可把那次的 `SihaiSession.…\logs\game.log` 拖到新版 `SihaiAI.exe` 上，只看摘要。旧版 0.65 的日志也可以用。先看最后一次确认和最后一次导入日期。排查时可附同一会话目录中的 `sihai-session.txt`。无需发送存档。
