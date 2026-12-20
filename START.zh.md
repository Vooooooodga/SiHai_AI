# 四海 AI · M3 隔离研究记录

> **M3 · study-exchange-1 仅供隔离研究。** 400 星、1× 资源，原版至 2205 年、仅四海至 2210 年，两局菜单退出均为 0。四次复核没有可行动作，新增调查与姿态切换只在离线对照中触发。跟踪到 14 笔区划排队。难度定义提示仍在，历史 Z1 异常未定因。
>
> [实机与离线证据](experiments/exchange/README.md) · [安装和回退](experiments/exchange/INSTALL.zh.md) · [65 项需求及缺口](research/REQUIREMENTS.zh.md) · [难度范围](experiments/difficulty/README.md) · [M2 对照](experiments/accord/README.md)

## 0.25.0 源码包导览（历史）

安装请使用另附的单机实验版，只将其中的四海模块加入独立播放集。切勿把整份源码或其中的 QA 测试模块装进个人游戏。实验会真的创建敌舰、改变物资并触发战斗。

| 想了解什么 | 先打开 |
|---|---|
| 试用包安装、回退与已知限制 | playtest/README.txt、README.zh.md |
| 0.25.0 敌舰装备、情报与造舰 | experiments/combat/README.md |
| 原版舰船、行星和四海的交界 | DECISIONS.zh.md |
| 创意工坊发布准备与跨平台验收 | WORKSHOP.zh.md |
| 舰型演算、船厂可用性、星港实战、机动舰队损失、换主与民需否决、军工转产和组件账单、掠夺者与基地加固、星门、互惠和预警对象选择、危机预警与开放边境、调查支出、到期回执、匿名损失与特使派遣、真实轰炸与后续消息、难民政策、外交答复与改策、特殊势力分类、劫掠、谍报和战后经济的实测回看 | annual.html，截至 0.24.0 的历史回看，交互无需联网 |
| 实机事件、测试条件、错误和退出 | VALIDATION.zh.md |
| 按原任务核对进度和缺口 | COVERAGE.zh.md 和 GOAL.zh.md |
| 游戏内源码 | mod/sihai |
| 事件入口、复核步骤和离线实验命令 | DEVELOPMENT.zh.md |
| 每局的引擎摘录与试验输入 | evidence 与 experiments，最新为 U1–U7 |
| 实机测试专用模块 | qa，仅供审查，R4 新舰受损情境 |
| 可运行的离线算法、解释器和 HTML 生成器 | lab |
| 历次版本与当时的说明 | legacy |

源码包不含个人存档、原版程序、优化插件或任何外部联网服务。各局保留的输入和随机数只支持复核，不能保证重新开局会有相同的原版随机过程。
