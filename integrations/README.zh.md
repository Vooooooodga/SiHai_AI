# 四海 AI 0.80.14 可选包

适用本机核对的《群星》4.6.2 (9281) 单机。**0.80.11 Mac 新局观察了 50 年，仍有脚本报错。0.80.14 尚未实测。先不要启用完整合集。** [原因与证据](../research/MAC-08011.zh.md)。 [四海本体](../FRIENDS.zh.md)可以独立使用。下列下载只包含四海原创文件，第三方模组由 Steam 分发。

**单条目合集测试**　[下载本地生成器](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/Sihai-collection-kit.zip) · [准备九项订阅和生成步骤](COLLECTION.zh.md)。工具在玩家电脑上合并文件。生成目录不能分享。此方案单独测试，不与下方组合叠加。尚未验证启动器识别和实际运行。

[争取新附庸](vassals/README.zh.md)需要额外生成 subjects 补丁，只启用附庸协作包时处理已有关系。

本体和谍报协作包请一起更新。正式动员时，四海放弃尚未落实的和平附庸提名，谍报优先级只给动员对象。原版及其他 Mod 仍能选择别国，已开始的间谍行动照常进行。

## 和 Stellar AI 一起玩

[下载协作包](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_stellar.zip)。只加经济 AI 时，依次启用 [Stellar AI](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307)（AvaruusSisu，核对版本 0.21.8）、四海本体、协作包。把解压后 mod 下的两项放入用户模组目录。无需 StarNet。

协作包按 Stellar AI 的管理范围分工。对其管理的帝国，四海暂停 60 条预算及 114 个经济子计划，只保留谍报、共同体、协议、宣称四项影响力预算。例如一国仍可能为了边境利益拒绝友好邻国的通行请求。即使首次更新尚未到达或中断超过 45 个游戏日，四海也不会据此接管经济。务必同步更新本体和协作包，并将协作包排在两者之后。

仅玩上述三项时，可以用 [stellar 本地补丁](PATCHES.zh.md) 让已批准的动员进入 Stellar 的军备预算评估。它也让 Stellar 在评估征服时优先考虑同一动员目标。造舰与宣战仍由游戏决定。补丁还会停用按盟友真实库存自动补足的援助，并调整军情时效检查、军力好感和舰队成本估算。仅装协作包时，这些规则仍由 Stellar 决定。

**完整组合还需要本机合并文件。** 单靠调整顺序会覆盖区划、谍报和议会制裁。不要直接勾选整个合集。下方各节先介绍单项用途，联合测试顺序见文末。

[战备、DPE 和谍报独立补丁工具](PATCHES.zh.md)仅适用于指定的小组合，不能和这里的完整合集叠加。

## 谍报协作

[下载谍报协作](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_espionage.zip)。需要 Nemesis。解压，将 mod 下的文件夹与同名 .mod 复制到用户模组目录。在独立播放集按以下顺序自上而下启用，保留作者补丁在两项主模组之后。

1. [Expanded Mods Base](https://steamcommunity.com/sharedfiles/filedetails/?id=2994821528)
2. [Expanded Espionage and Diplomacy](https://steamcommunity.com/sharedfiles/filedetails/?id=2574175110)
3. [Chris’ Covert Operations](https://steamcommunity.com/sharedfiles/filedetails/?id=3496262792)
4. [Expanded Espionage and Diplomacy & CCO Patch](https://steamcommunity.com/sharedfiles/filedetails/?id=3571310683)
5. 四海 AI 本体
6. 四海 AI • 谍报协作
7. 如有为自己安装版本专门生成的本地同价补丁，放在最后。文件含第三方内容，请勿转发。

**能观察到什么**　有现成间谍网、在和平时期有余力的 AI，每年最多选一个网络，在 120 天内争取执行行动。合作邻国可能在军情过期后悄悄调查。商人公会和排外帝国有各自的调查理由。军事动员时，有争端又持有宣称且有新鲜军情的帝国才可通过四海选择破坏。外交竞争者可针对共同体宿敌的特使。协议仍有效时，这条新增规则不会对研究或商业伙伴发动破坏。

**调查邻国 [仅静态检查]**　少尉及以上，四海先观察边境。年度检查后第 85 天，协作包才考虑提名。已有行动在进行时，经费充足的帝国可等至多 120 天。行动结束或取消两天后，若仍符合条件，就补查一次。不会强派特使或提前结束冷却。若本体仍在观察、调查或召回冷却中，协作包让出本次机会。没有合适的现成网络时，须有空闲特使才会考虑建网。民主制、议会制或和平派需要曾经掌握、现已过期的军情。

- 军国主义帝国或警察国家如果已经对示好者产生警戒，可能核查该邻国。送礼本身不等于背叛。
- 邻国对本国提出宣称后，军国、排外、警察国家或影子内阁可能调查。其他文明若记得该邻国曾入侵，或记录了重复宣称，也可以考虑。仅有宿敌身份不够。
- 上尉及以上，走边疆路线、已对邻国提出宣称的非和平派，若有军国思潮、民族主义热忱、卓越海军、影子内阁或遭该国入侵的记忆，可以申请核实军力。互不侵犯、科研、商业协定仍有效时，这项理由不成立。第 150 天复查时，如果调查事由已失效且没有行动进行，撤回偏好。不会撤掉已派出的特使。
- 潜伏者可复查自己此前选定的公开合作对象，仍须双方开放边境并有商业、科研或互不侵犯协定。一般商业或科研合作本身不足以让四海通过这条途径调查玩家。

上述建网申请只允许收集情报，须缺少有效军情，并排除停战、防御协定、同一联邦及近期反谍风险。已派人的争端网络沿用原六类行动的筛选，处于警戒核查中的对象只允许调查。

引擎仍可拒绝，其他模组也可自行提议。四海没有保证派遣特使、成功行动或锁定原版 AI。只有目标和行动类型都与有效候选吻合，第一次收到阶段、取消或结束通知才让四海暂停新增建议 540 天。吻合不能证明行动由四海发起。若取消的情报收集与伙伴调查对象匹配，四海对该对象的再次调查提议会暂缓 900 天，不据此认定对方有敌意。已有行动继续。侦测到本国受损后，AI 会更谨慎地核实情报。仅凭损害无法确认幕后国家。

**秘密备战**　仅单机新局。潜伏者可先记录一个公开合作对象，走内政方向时还须在后续复核中确认同一伙伴、条约及储备。谍报包在符合条件的独立电脑帝国中只选一个，无合格候选时不补位，旧档不重选。主动收集情报结案也能定向核查，要求仍有特使、渗透至少 60、相对军力情报有效。只有过去 720 天内正式批准过 180 天备战计划，才可能因谍报或主动开战被揭穿。没有强制宣战、提前撕毁停战或隐藏真实政体。未实机验证。

仅启用公开 Stellar 协作包时，四海让出预算，保留外交行为。要让 Stellar 响应秘密备战，需在该协作包之后加载私用合并文件。若本国正处于经济危机或舰船所需资源不足，四海不会在该分支追加军备。计划获批不保证造舰。

## 快速议会与制裁

[下载快速议会](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_council.zip)。安装方式同上，可单独启用。投票期由 1440 日改为 360 日，提前结束门槛由 720 日改为 180 日，休会由 720 日改为 180 日。每级科技、贸易、军容和行政制裁的主要负面效果加强 50%，外交权重扣减维持原值，对玩家和电脑同样适用。单用公开包不调整表决偏好。与 EED 组合时，需本地合并制裁，另有 26 项决议、21 项联邦法律的评价调整。请勿叠加同类议会规则或制裁修改。

## 附庸与政局

[附庸与宗主](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_vassals.zip)依赖四海。使用当前协议，商业、平等、议会制和科研文明对自治条件会有不同反应。请勿叠加旧版 VER。[适用范围](vassals/README.zh.md)

[DPE 政局协作](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_politics.zip)仅供研究。依赖四海和 Dynamic Political Events。读取新发生的本国政治信号。不会修复 DPE 4.4 的旧版事件，暂不推荐启用。

## 退出测试

回到上次使用的播放集，载入启用这些补丁之前的存档。若用同一路径升级本地包，先移出旧版同名目录。移除内容模组可能让已存在的任务和事件失去定义。未验证中途增删和旧档回退。暂不推荐将 Dynamic Political Events 或 Vassals Expanded and Reworked 放入常用播放集。

## 组合测试与回退

以下顺序用于开发者隔离测试。不要拿日常存档验证，也不要只按顺序勾选后跳过本地适配。

1. Expanded Mods Base → Stellar AI → EED → CCO → EED & CCO Patch
2. [Dynamic Political Events](https://steamcommunity.com/sharedfiles/filedetails/?id=1227620643) → [Dynamic Political Events - Bug Fix](https://steamcommunity.com/sharedfiles/filedetails/?id=3804350662) → [Vassals Expanded and Reworked - FunEFork](https://steamcommunity.com/sharedfiles/filedetails/?id=2183551683)
3. 四海本体 → 谍报协作 → 快速议会与制裁 → Stellar AI 协作 → 附庸与宗主 → DPE 政局协作
4. Sihai local collection 本地适配，最后加载。不要再叠加旧版适配、原 VER、StarNet 或完整 Ariphaos。

开发者在仓库根目录准备。GAME 是 4.6.2 游戏路径，WORKSHOP 是 workshop/content/281990，PRIVATE 是三处目录以外全新的空路径。另需本机 Ariphaos 4.2.4 作为两处区划检查的对照来源。

```sh
python3 -B tools/stage_collection79.py "$GAME" "$WORKSHOP" --political --dpe-fix --out "$PRIVATE"
```

**伙伴调查分工 [仅静态检查]**　完整合集里，一国已派特使核实邻国消息，且情报网、渗透力和经费符合调查条件时，八种和平时期的普通策略会暂时跳过这条间谍网。其他目标仍可用。游戏可能不选择调查，原本能在这条网上做的其他行动可能延迟。单装谍报协作包不含此调整。

该适配仅供指定版本的隔离新局测试。合并同名对象可能改变加载顺序，不要用于旧档或额外订阅组合。生成时补入星海决议、投票理由、部分谍报行动、政治事件和附庸条款的中文。保留已有译文，缺译时仍可能出现英文。可用 `python3 -B tools/check_collection_zh86.py "$GAME" "$PRIVATE"` 检查生成目录的星海决议及其引用。该检查不证明游戏内显示正常。

生成器会读取本机订阅并制作隔离副本，不会启动游戏或修改播放集。该目录含第三方文件，仅限自用，不要转发。更新后须重新生成。回退时停用测试目录，恢复原播放集，使用切换前的存档。[验收记录](../research/NATIVE-080.zh.md)

[不开四海时，各组件如何行动](../research/INDEPENDENT-462.zh.md)
