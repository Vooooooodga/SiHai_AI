# Windows 上从四海 0.26 继续旧局

只适合 Steam《群星》4.6.2（9281）、Windows 10/11 x64、单机非铁人本地档。需要其他 Mod 才能玩的档请继续用原播放集。Windows 尚未实机验证，不能保证旧档兼容。升级后难度规则可能变化。平民和学员档若已出现赤字、叛乱或机械起义，暂停查看进度再继续。

1. 在 0.26 里手动另存一个本地档，记下日期，退出游戏并保持 Steam 在线。保留原档、0.26 和播放集。
2. 确认已安装[多线程插件 v1.2.0](https://github.com/tom63001/TrueMultiThreadingStellaris/releases/tag/v1.2.0) 并启用距离矩阵。插件独立于四海，会影响日常游戏。按作者说明使用 `stellaris_mt_universal_win64.zip`，其中 `version.dll` 和 `stellaris_mt.ini` 位于 `stellaris.exe` 旁。已有同名文件时先确认来源，勿直接覆盖。
3. [下载四海 Windows 包](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/SihaiAI-Windows-x64.zip)，完整解压到新的本地 NTFS 目录，如 `D:\Games\Sihai58`。确认包内说明是 0.58.0，保留这份 ZIP。无需安装 Rust，也不用在 P 社启动器添加新版。
4. 在 `run-playtest.cmd` 旁新建 `import` 文件夹。**复制**旧档进去，将副本改名为 `continue.sav`。打开显示文件扩展名，避免变成 `continue.sav.sav`。
5. 双击 `run-playtest.cmd`，出现导入提示按 Y。找不到游戏时把 Steam 本地文件中的 `stellaris.exe` 拖到启动文件上。没有导入提示、系统拦截或无法确认隔离时停止。
6. 在“载入游戏”中核对日期，选本地 Sihai 下的 continue.sav，勿选云档。保持终端开启，开始走时间后确认终端显示 `Rust + MT handshake confirmed` 且游戏内出现运行确认。未确认请从菜单退出。

**保存进度**　手动另存本地新档，退出后确认它在本轮 `SihaiSession.*\save games` 下。下次需要将这个新档的副本放进全新解压目录的 `import\continue.sav`，否则会再次读取旧进度。

**退回旧版**　菜单退出并等待终端结束。通过 Steam 选择原 0.26 播放集，读取升级前的原档。若本次新增多线程插件，按插件作者说明单独还原，切换播放集不会关闭它。
