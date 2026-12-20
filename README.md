# 四海 AI

《群星》4.6.2 的单机 AI Mod。电脑帝国会根据自己看见的威胁、资源缺口和交往经历，调整部分政策、建设重点和外交选择。具体建造和战斗仍由原版执行。

**[下载朋友试用包](https://github.com/Vooooooodga/SiHai_AI/releases/download/v0.25.0/SihaiAI-0.25.0-playtest.zip)**　·　[安装与回退](FRIENDS.zh.md)　·　[反馈](playtest/FEEDBACK.txt)

只想试玩就用上面的 ZIP。解压后将 `mod` 内的 `sihai.mod` 和 `sihai/` 放进游戏用户目录的 `mod` 文件夹。请备份同名旧文件，单独建播放集，只开四海，使用单机、非铁人新局。试用包仍保留原版难度加成，尚不建议用于长期存档。

### 当前开发

只维护 **main**。这里的 [最新 Mod 源码](mod/) 包含尚在验证的改动，包括取消常规难度数值加成。无需挑选分支、运行后台程序或安装多线程插件。请不要把整个仓库放入游戏。

- 游戏直接读取 [事件](mod/sihai/events/)、[判断条件](mod/sihai/common/scripted_triggers/)和[执行逻辑](mod/sihai/common/scripted_effects/)里的 P 社脚本。`lab/` 和 `experiments/` 里的旧工具和记录保留供追溯，游戏不加载这些文件。开发已停止模拟。
- [本次游戏内改动](CURRENT.zh.md)包括换届与财政复议、邻国宣称与安全协定、通行承诺和反悔、区域预警转述与求证、补给消息的纠正、六种星球专业化、科研和战损后的配装偏好。当前整合包仅核对了文件和接口，尚未进入游戏。
- [上次实机记录](experiments/exchange/README.md)覆盖 400 星、1 倍资源、原版和仅四海各一局。两个进程都正常退出。新增调查尚未自然触发，难度脚本有一条同名定义提示。
- [功能与未完成项](research/REQUIREMENTS.zh.md)列出全部需求和证据。[开发目标](GOAL.zh.md)说明设计取舍与安全边界。

试用包会在通过对应验收后单独更新。旧版本可从[提交历史](https://github.com/Vooooooodga/SiHai_AI/commits/main/)查看。
