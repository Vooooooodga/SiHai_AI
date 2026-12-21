# 四海 AI 0.42.0 单机开发试玩

适用于 Steam《群星》4.6.2（9281）。Windows 与 Mac 共用游戏脚本。新入口尚未实机验收，不要覆盖旧版，不要读入主力存档。

## Windows 10 / 11 x64

1. 保持 Steam 在线运行，先退出《群星》。需要已安装的 [TrueMultiThreadingStellaris v1.2.0 Win64](https://github.com/tom63001/TrueMultiThreadingStellaris/releases/tag/v1.2.0)，启用距离矩阵模块。第三方插件请自行评估，包内不含插件。
2. 将 Windows 包完整解压到本地可写 NTFS 目录，例如 `D:\Games\Sihai`。不要放到游戏、模组或存档目录。包内应有 SihaiAI.exe，不需要安装 Rust。
3. 双击 `run-playtest.cmd`。找不到游戏时，从 Steam 的“浏览本地文件”找到 `stellaris.exe`，将它拖到启动文件上。遇到系统拦截请停止，不要关闭安全防护。

此入口直接启动 Steam 库里的游戏，不经过 Paradox 播放集。仅在启动器勾选 Mod 无法运行 Rust。若 Steam 另起进程、未生成新日志或插件未确认，四海停止续期。请从菜单退出，保留提示，不要连续重启。

## Apple Silicon Mac

使用源码包，需要已有本机 Rust 工具链和 Steam 默认位置的 Stellaris-M2Pro 受保护入口。普通安装插件不满足此条件。解压到新的可写目录，运行 run-playtest.command。保留原保护标记。

## 确认与回退

每次启动会在解压目录创建新的 SihaiSession 目录。保持终端打开。只开 2200 年、单机、非铁人隔离新局。先确认窗口和独立目录下的 logs/game.log；若出现个人存档或非预期配置，请从主菜单退出。Windows 的隔离参数、日期命令和插件日志格式仍需实机验证。

等待终端显示 Rust + MT handshake confirmed。游戏内出现运行确认后才算握手成功。若未确认，不要继续游玩。使用游戏菜单退出，等待终端结束。回退时用原来的 Steam 播放集启动，恢复原版或旧版存档。四海入口不安装或移除第三方插件。

监看覆盖 2200 至 2699 年，最多 24 小时，不主动结束游戏。每年 2、5、8、11 月的 16 日收集动员、交战和休整记录，28 日尝试回传。和平发展仅在 11 月加入。国家消失或回执不全可能停止续期。运行确认最多保留 40 游戏日，静态难度规则可能继续生效。

排查时记录系统、游戏版本、日期和提示。SIHAI40 ACK 表示当月确认，SIHAI39 ADVICE 或 VETO 表示接收或拒绝。SIHAI PRIORITY 表示选定方向，SIHAI PLAN ENACT 表示通过提案，都不能证明原版执行完毕。
