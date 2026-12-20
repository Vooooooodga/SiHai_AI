# 四海 AI · Sihai

> **研究分支，退出验收失败，暂不试用。** [收信与行动实测](experiments/receipt/README.md)中，AI 在冷却中记录更新，20 天后才转为合作。菜单退出异常，已停止追加启动。下文的试用包及预览说明属于早期版本。

> **整合预览 study-mandate-1**　[65 项需求的范围与缺口](research/REQUIREMENTS.zh.md)及[整合说明和复现实验](experiments/mandate/README.md)优先于下文的历史排期。选举程序、科研与经营、联合防御和经济计划已接入同一套脚本，新增功能只通过离线检查。暂不安装、试用或发布。

> **军情时效研究**　[本国记忆、过期与纠错](experiments/age/README.md)已接入军力调查判断，2,688 组隐藏输入对照仅在离线执行。过期的生产情报仍用原规则。

> **文明与项目研究**　[思潮强度、特殊社会与战略延续](experiments/priorities/README.md)已写入研究脚本，只有静态和离线证据。Z1 后未追加启动。朋友版保持不变。

> **难度研究更新**　[65 条需求核对表](research/REQUIREMENTS.zh.md) · [取消原版难度加成的范围](experiments/difficulty/README.md)。当前源码默认尝试移除通用难度加成，保留四海 0–6 档决策差异。只通过静态和离线检查，实际效果与其他局势差异待查。

[朋友试用指南](FRIENDS.zh.md)　｜　[开发排期与当前缺口](ROADMAP.zh.md)　｜　[目标任务书](GOAL.zh.md)　｜　[文明身份核查](https://github.com/Vooooooodga/SiHai_AI/blob/study-identity-1/experiments/identity/README.md)

> **0.26.0-rc.5 单机预览**　当供应方如实回访，缺矿仍是本国自己的问题。两组受控实验里，新版分别更早合作和多等 65 天。另有七国五年观察与同种子差异。[实机证据](experiments/attribution/LIVE.zh.md) · [安装与回退](experiments/attribution/preview/README.txt) · [随机性与文明差异](experiments/diversity/README.md)

> **实验分支 0.26.0-rc.4**　[回访实测](experiments/followup/LIVE.zh.md)中，人类联邦因测试设置的接收限制错过回访时，不再给供应方记缺报。再次收到相同答复，旧版维持扩张，新版改为合作。双方矿物账目仍然相同。[试用说明](experiments/followup/preview/README.txt) · [回访机制](experiments/followup/README.md) · [离线交互图](experiments/followup/timeline.html)

> **实验分支 0.26.0-rc.3**　[传统与供给实测](experiments/horizon/README.md)中，一次暂缓改策让原版有机会选择凝聚力。该国后两次选传统的时间分别提前 90 和 330 个游戏日，突发减产时则只剩 38.15 民用品。长期收益未知。[试用说明](experiments/horizon/preview/README.txt) · [算法](experiments/supply/RUNWAY.zh.md)

> **实验分支 0.26.0-rc.2**　[民用供给实测](experiments/supply/README.md)中，一个 AI 提前改变贸易政策，累计多存 100.38 民用品，也放弃了部分凝聚力。无测试干预的五年局没有触发。这个候选尚未并入下方的 0.25.0 朋友试用包。

《群星》4.6.2 单机实验 Mod。文明会根据自己知道什么、能承受什么和过去经历了什么，调整部分外交、经济与防卫决策。原版继续处理内政、战术和大多数具体订单。无需外部服务或多线程插件。

**[下载 0.25.0 朋友试用包](https://github.com/Vooooooodga/SiHai_AI/releases/download/v0.25.0/SihaiAI-0.25.0-playtest.zip)**　｜　[安装与回退](playtest/README.txt)　｜　[反馈模板](playtest/FEEDBACK.txt)

解压后仅复制 `mod` 里的 `sihai.mod` 和 `sihai/` 至游戏用户目录的 `mod`。保留同名旧文件，另建播放集，只启用四海，单人非铁人新局。停用时移出本次新增两项，回到原播放集和启用前的存档。请勿安装整个仓库、QA 或历史版本合集。

[原版 AI 与四海 0.24 的分工](research/README.md)　｜　[七个社区项目](research/PEERS.zh.md)　｜　[行星建设实机对照](experiments/colony/README.md)　｜　[矿物重点实机对照](experiments/colony/MINING.zh.md)　｜　[护卫舰实机对照](experiments/design/README.md)

## 0.25.0 有什么变化

一个文明看见带导弹的敌舰并反复受损，可能会改变舰队学说。只有看清敌方装备、具备相关科技、有船厂和资源、又缺屏卫时才考虑。用哪种设计、排多少订单依然由原版决定。

在[两年实战对照](experiments/combat/README.md)中，两局中同一个 AI 都造好了五艘护卫舰，完工日期逐一吻合。启用新判断时，后三艘都是装有点防御或防空组件的屏卫舰。关闭这一项时，五艘都是炮舰。另两组里，缺乏舰队细节情报或敌舰使用红激光时，都没换学说。

战争和参战舰艇由测试模块布置。战损、学说回调和新舰完工由游戏产生。尚未测得战争胜率、净成本或自然对局里的触发频率。可以对照[先前的模拟战报实验](experiments/design/RESPONSE.zh.md)。

## 能验证什么

例如，同样损失一艘新船，原船厂失守后，另一处可用船厂可能改变 AI 是否转产军工。具体政策仍受敌情、国内供应和冷却约束。可查阅[决策说明](DECISIONS.zh.md)、[版本记录](README.zh.md)、[覆盖与缺口](COVERAGE.zh.md)和[测试边界](VALIDATION.zh.md)。

实机证据来自 Apple Silicon Mac 的隔离新局，含人为布置条件的测试。Windows、Linux、普通启动器导入和自然中后期仍需验证。尚未发布到创意工坊。反馈请去掉私人路径、账户信息和完整存档。

## 源码与复核

- `mod/` 为当前游戏脚本，`playtest/` 为试用说明。
- `lab/`、`qa/`、`tools/` 为离线模型、测试 Mod 与检查工具。参见[开发说明](DEVELOPMENT.zh.md)。
- `evidence/` 为筛选后的测试记录，省略了本机身份、启动细节和无关原始日志。离线回放不会启动游戏。
- `early/` 与 `legacy/` 保存早期原型和历版项目源码快照，采用一次导入，后续版本按 Git 标签追踪。
- [任务书](GOAL.zh.md)和[跨平台计划](WORKSHOP.zh.md)列出开发边界与待办。
