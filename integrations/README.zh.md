# 四海 AI 0.78.0 可选包

适用本机核对的《群星》4.6.2 (9281) 单机。**均未在游戏中实测。** [四海本体](../FRIENDS.zh.md)可以独立使用。下列下载只包含四海原创文件，第三方模组由 Steam 分发。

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

引擎仍可拒绝，其他模组也可自行提议。四海没有保证派遣特使、成功行动或锁定原版 AI。一次行动的阶段完成、取消或结束会让本扩展暂停新增建议 540 天。已有行动继续。侦测到本国受损后，AI 会更谨慎地核实情报。仅凭损害无法确认幕后国家。

## 快速议会与制裁

[下载快速议会](https://raw.githubusercontent.com/Vooooooodga/SiHai_AI/main/playtest/sihai_council.zip)。安装方式同上，可单独启用。投票期由 1440 日改为 360 日，提前结束门槛由 720 日改为 180 日，休会由 720 日改为 180 日。每级科技、贸易、军容和行政制裁的主要负面效果加强 50%，外交权重扣减维持原值，对玩家和电脑同样适用。没有改变投票倾向。请勿叠加同类议会规则或制裁修改。

## 退出测试

回到上次使用的播放集，载入启用这些补丁之前的存档。若用同一路径升级本地包，先移出旧版同名目录。移除内容模组可能让已存在的任务和事件失去定义。未验证中途增删和旧档回退。暂不推荐将 Dynamic Political Events 或 Vassals Expanded and Reworked 放入常用播放集。

## 维护者

在仓库根目录使用 Python 3.9 或更高版本。下列程序只用于本地准备。游戏运行无需 Python。GAME 是 4.6.2 安装根目录，WORKSHOP 是 workshop/content/281990，PRIVATE 是仓库、游戏和工坊目录外一个尚不存在的目录，父目录需已存在。

```sh
python3 -B tools/check_espionage_stack.py "$GAME" "$WORKSHOP"
python3 -B tools/prepare_covert46.py "$GAME" "$WORKSHOP" --out "$PRIVATE"
```

同价补丁只面向[这组具体输入](../research/ECOSYSTEM.zh.md)。工坊更新后移出本地覆盖，再重新核对生成。生成器不能识别所有上游变更。可另选新目录，在第二条命令末尾加 `--with-dpe` 创建含 DPE 的研究版。两个版本同名，二选一，含 DPE 时需先启用原 DPE。独立的 `tools/prepare_dpe46.py` 仅适合 Base + DPE，不与以上两包混用。任何本地生成的覆盖文件都不进入公共包。
