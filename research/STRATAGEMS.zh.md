# 四海 AI · 试探、欺骗与用兵

## 其他游戏做到了什么

- [DeepNash 与 Stratego](https://deepmind.google/blog/mastering-stratego-the-classic-game-of-imperfect-information/) 的公开对局里有弱子冒充强子、牺牲棋子换取关键身份信息的实例。Stratego 是双人零和游戏。《群星》还要考虑第三国和长期协定，不能照抄牺牲成本。
- [CICERO 与 Diplomacy](https://ai.meta.com/research/cicero) 结合盘面、对话历史和可能行动来计划谈判。可借鉴的是先问合作有什么用、失败后怎么办。该资料不能证明 CICERO 专门训练了背叛。
- [Should I Trust You?](https://aclanthology.org/2025.findings-acl.1287/) 研究人类在 Diplomacy 中的协议与欺骗，比较提议给双方带来的预期回报。可疑利益分配只应促使复查，不能直接判罪。
- [UAlbertaBot 研究](https://www.cs.mun.ca/~dchurchill/publications/pdf/DavidChurchill_phd_thesis.pdf#page=108) 在星际争霸里评估交战和撤退。[AlphaStar](https://deepmind.google/blog/alphastar-grandmaster-level-in-starcraft-ii-using-multi-agent-reinforcement-learning/) 在训练阶段设置专门寻找弱点的对手。两者均为研究项目。四海不接入外部模型，也不启动战斗模拟。

## 已有行为与限制

[通行谈判](../mod/sihai/events/sihai_accord.txt)区分应允时的私下打算和对方实际开境后的选择。电脑收件人若有扩张计划、处于竞争环境且不受约束，可能先承诺再保留单向通行。正常履约、临时反悔和有意失约分开处理。[反应](../mod/sihai/events/sihai_reciprocity.txt)只依据能观察到的情况。玩家来信仍由玩家作答。不能把电脑之间的失约逻辑当成电脑已经能向玩家主动撒谎。

0.28.37 增加了安全条约门槛。重视边防的政府需要条约才能作出两类新承诺，但[单向利用条件](../mod/sihai/common/scripted_triggers/sihai_reciprocity.txt)又排除这些条约。因此这一类政府在这些条件下会拒绝或沉默，不能假意承诺。要区分谨慎、扩张欲与欺骗意愿。后续应单独验证这种限制是否让有动机的政府过于保守。

## 0.28.38 实装进展

[规则与实测](INTEGRATION-02838.zh.md)。现已把可见矿点、双边关系的机会成本与同一对象的通路损失用于两次决策。重视安全的政府若有影子内阁、边疆目标和实际借道机会，且不属于极端排外或排外孤立型、关系利益较低，较高难度下可以在满足其余限制时假意承诺。真正开放仍要单独检查安全条件。提议方不读取对方的意图。十年记录只影响同一对象的有意单向利用。

## 接下来怎样验证

1. 先比较维持现状、双方开放、仅自己开放三个结果。以本国已知的通路价值、承诺成本及近期失约记录判断，不能查询对方的机密计划。遇到明显不对称时优先等待实际行动，可由安全条约或可验证履约改变决定。
2. 同一文明允许尝试不同策略。只有预期获益超过曝光、贸易受损和未来信誉代价，才考虑欺骗。换届、重新结盟或风险变化后重新判断。受骗方只能记住对方没有按约开境，不能读到对方的动机。
3. 玩家提出的 1k 舰队进攻 900 星堡案例需要分开看星堡、可见增援、情报时间和损失承受能力。缺少增援资料不能默认增援为零。先验证游戏能改动哪些集结、动员和撤退决定。没有真实的舰队动作和后续反应，就不能宣称实现佯攻、诱敌或迂回。
4. 验收要分别记录真实承诺、开放、失约、复查和下一次选择，区分玩家与电脑。征服倾向不自动等于喜欢欺骗，和平主义也不保证公开全部信息。
