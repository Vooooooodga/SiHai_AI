# 四海 AI 0.79.0 可选包

适用本机核对的《群星》4.6.2 (9281) 单机。**Mac 组合启动未通过，未进入战局，修订后未复测。先不要启用完整合集。** [原因与证据](../research/NATIVE-079.zh.md)。 [四海本体](../FRIENDS.zh.md)可以独立使用。下列下载只包含四海原创文件，第三方模组由 Steam 分发。

## 和 Stellar AI 一起玩

[下载协作包](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_stellar.zip)。只加经济 AI 时，依次启用 [Stellar AI](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307)（AvaruusSisu，核对版本 0.21.8）、四海本体、协作包。把解压后 mod 下的两项放入用户模组目录。无需 StarNet。

收到月度更新的帝国由 Stellar AI 负责重叠的经济计划，四海仍处理对外关系和情报。例如一国仍可能为了边境利益拒绝友好邻国的通行请求。首次更新前或连续 45 个游戏日未收到更新时，四海会按自己的规则判断。

**完整组合还需要本机合并文件。** 单靠调整顺序会覆盖区划、谍报和议会制裁。不要直接勾选整个合集。下方各节先介绍单项用途，联合测试顺序见文末。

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

少尉及以上，找不到合适的现成网络，且还有预算和特使时，也可能提名一个有商业或科研协议的电脑邻国进行调查。民主制或和平派需要曾经掌握、现已过期的军情。这条途径只收集情报。

引擎仍可拒绝，其他模组也可自行提议。四海没有保证派遣特使、成功行动或锁定原版 AI。一次行动的阶段完成、取消或结束会让本扩展暂停新增建议 540 天。已有行动继续。侦测到本国受损后，AI 会更谨慎地核实情报。仅凭损害无法确认幕后国家。

## 快速议会与制裁

[下载快速议会](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_council.zip)。安装方式同上，可单独启用。投票期由 1440 日改为 360 日，提前结束门槛由 720 日改为 180 日，休会由 720 日改为 180 日。每级科技、贸易、军容和行政制裁的主要负面效果加强 50%，外交权重扣减维持原值，对玩家和电脑同样适用。单用公开包不调整表决偏好。与 EED 组合时，需本地合并制裁，另有 26 项决议、21 项联邦法律的评价调整。请勿叠加同类议会规则或制裁修改。

## 附庸与政局

[附庸与宗主](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_vassals.zip)依赖四海。使用当前协议，商业、平等、议会制和科研文明对自治条件会有不同反应。请勿叠加旧版 VER。[适用范围](vassals/README.zh.md)

[DPE 政局协作](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_politics.zip)仅供研究。依赖四海和 Dynamic Political Events。读取新发生的本国政治信号。不会修复 DPE 4.4 的旧版事件，暂不推荐启用。

## 退出测试

回到上次使用的播放集，载入启用这些补丁之前的存档。若用同一路径升级本地包，先移出旧版同名目录。移除内容模组可能让已存在的任务和事件失去定义。未验证中途增删和旧档回退。暂不推荐将 Dynamic Political Events 或 Vassals Expanded and Reworked 放入常用播放集。

## 组合测试与回退

按以下顺序准备单机测试，谍报需要 Nemesis。这里只列出一套待验收组合。

1. Expanded Mods Base → Stellar AI → EED → CCO → EED & CCO Patch。
2. 四海本体 → 谍报协作 → 快速议会与制裁 → Stellar AI 协作 → 附庸与宗主。
3. 最后加载由本机文件生成的 Sihai local collection。它已经包含谍报同价、区划、附庸、制裁和议会适配。不要再叠加单独生成的覆盖文件。

本地组合还会降低单凭舰队强弱产生的好感变化，暂停精准读取伙伴库存的自动补贴，校正舰队扩编的难度计算。没有加入旧版附庸、政治事件或整套 Ariphaos。详见[核对记录和未测项](../research/NATIVE-079.zh.md)。

开发者可在仓库根目录运行准备工具。GAME 是 4.6.2 安装目录，WORKSHOP 是 workshop/content/281990，PRIVATE 为仓库、游戏和工坊目录外尚不存在的新目录。需要上面五份订阅以及 Ariphaos 4.2.4 作为本地区划对照输入。仅用于准备文件，游戏不需要 Python。

```sh
python3 -B tools/stage_collection79.py "$GAME" "$WORKSHOP" --out "$PRIVATE"
```

输出包含本机工坊路径及第三方内容，不可转发。它不会改启动器或安装模组。工坊更新后需重新核对并另建目录。回退时停止使用这个目录，恢复原播放集和启用前的存档。研究 DPE 时可单独使用 prepare_covert46.py 的 --stellar --with-dpe 模式，不得与上述本地覆盖叠加。
