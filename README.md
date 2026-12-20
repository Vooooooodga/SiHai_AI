# 四海 AI · Sihai

> **实验分支 0.25.0-rc.2**　这里的 mod 对应矿物重点实验 S6，描述文件中版本为 0.25.0。S7 禁用两个子计划。五个首都均未观察到新增采矿建设，详见[配对记录](experiments/colony/MINING.zh.md)。本候选未纳入试用包。

《群星》4.6.2 单机实验 Mod。文明会根据自己知道什么、能承受什么和过去经历了什么，调整部分外交、经济与防卫决策。原版继续处理内政、战术和大多数具体订单。无需外部服务或多线程插件。

**[下载 0.24.0 朋友试用包](https://github.com/Vooooooodga/SiHai_AI/releases/download/v0.24.0/SihaiAI-0.24.0-playtest.zip)**　｜　[安装与回退](playtest/README.txt)　｜　[反馈模板](playtest/FEEDBACK.txt)

解压后仅复制 `mod` 里的 `sihai.mod` 和 `sihai/` 至游戏用户目录的 `mod`。保留同名旧文件，另建播放集，只启用四海，单人非铁人新局。停用时移出本次新增两项，回到原播放集和启用前的存档。请勿安装整个仓库、QA 或历史版本合集。

[原版 AI 操作与四海分工](research/README.md)　｜　[七个社区项目](research/PEERS.zh.md)　｜　[行星建设实机对照](experiments/colony/README.md)　｜　[矿物重点实机对照](experiments/colony/MINING.zh.md)

## 能验证什么

例如，同样损失一艘新船，原船厂失守后，另一处可用船厂可能改变 AI 是否转产军工。具体政策仍受敌情、国内供应和冷却约束。可查阅[决策说明](DECISIONS.zh.md)、[版本记录](README.zh.md)、[覆盖与缺口](COVERAGE.zh.md)和[测试边界](VALIDATION.zh.md)。

实机证据来自 Apple Silicon Mac 的隔离新局，含人为布置条件的测试。Windows、Linux、普通启动器导入和自然中后期仍需验证。尚未发布到创意工坊。反馈请去掉私人路径、账户信息和完整存档。

## 源码与复核

- `mod/` 为当前游戏脚本，`playtest/` 为试用说明。
- `lab/`、`qa/`、`tools/` 为离线模型、测试 Mod 与检查工具。参见[开发说明](DEVELOPMENT.zh.md)。
- `evidence/` 为筛选后的测试记录，省略了本机身份、启动细节和无关原始日志。离线回放不会启动游戏。
- `early/` 与 `legacy/` 保存早期原型和历版项目源码快照，采用一次导入，后续版本按 Git 标签追踪。
- [任务书](GOAL.zh.md)和[跨平台计划](WORKSHOP.zh.md)列出开发边界与待办。
