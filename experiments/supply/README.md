# 四海 AI · 提前储备民用品，值得吗？

> 本报告仅对应 [0.26.0-rc.2 的游戏脚本和记录](https://github.com/Vooooooodga/SiHai_AI/tree/v0.26.0-rc.2/experiments/supply)。本研究分支的 [H1](RUNWAY.zh.md) 是后续离线推演，未参与以下实机对照。

**0.26.0-rc.2　｜　《群星》4.6.2　｜　受控实机对照及独立五年局**

在开局物资承压的测试里，尤斯联合体尚有少量民用品结余。四海让它提前改变了贸易政策。到第 254 天，这个文明多存了 100.38 民用品，同时放弃了五个结算期合计约 50.19 的贸易凝聚力。对照局也没耗尽库存。这一次能确认选择改变了，仍不能认定这样更划算。

只启用候选包另跑五年，期末 7 个活跃 AI 均未解锁所需传统，未记录到四海供给行动。**一般试用仍推荐 [0.25.0](https://github.com/Vooooooodga/SiHai_AI/releases/tag/v0.25.0)**。本候选不并入该包。

[交互对照页源码与下载](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/preview.html) · [逐项回放结果](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/results.json) · [玩家包安装与回退](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/preview/README.txt)

## 哪个决定是四海做的

V4 和 V5 采用相同开局和相同测试模块，保留对真实赤字的干预。V5 仅在四海的[预判分支加一行禁用条件](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V5/disable-forecast.patch)。V5 并非纯原版。比较对象是这个分支的增量影响。

| 尤斯联合体 | V4 启用预判 | V5 关闭预判 |
|---|---:|---:|
| 第 99 天改策前，民用品库存 | 92.48 | 92.48 |
| 第 99 天改策前，民用品月结余 | +0.83 | +0.83 |
| 贸易政策 | 第 99 天四海转向民用品 | 第 101 天原版改策，第 102 天读到凝聚力 |
| 第 121 天民用品月结余 | +20.86 | +0.83 |
| 同期凝聚力月结余 | +25.43 | +35.45 |
| 同期能源月结余 | +33.36 | +33.36 |
| 第 254 天民用品库存 | 217.05 | 116.67 |

- [改策前账目](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V4/events.txt#L753-L756)显示月总开支 34.82，库存能在完全停产时维持 2.66 个月。若**假设**开支增加 10%，原有月结余将变成 −2.65。按当前贸易能源收入 40.01 推算，改策后承压结余约 +17.35，剩余能源月结余约 +33.36。这个假设不会改变游戏的实际开支。
- [V4 第 99 天](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V4/events.txt#L783-L786)同时记录贸易政策变更回调、民用品标记和四海确认。[V5](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V5/events.txt#L783-L784)第 4 国记录 `reserve`，只说明没有通过预算分支，不能据此断言缺钱。第 3 国已有实际赤字，两组都由四海改策。
- 第 120 天仍读到旧账。第 121 天的[V4 账目](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V4/events.txt#L2346-L2360)和[V5 账目](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V5/events.txt#L2305-L2317)中，民用品净差 +20.02958、凝聚力净差 −10.01479，与贸易政策分项逐项相符。到第 174 天，四海观察到两个净额达标，`covered` 只代表当期民用品与能源能维持。
- 5 国在第 99 天改策前的所有已采字段均一致。其余 4 国在比较期内各采样点都相符。第 4 国的能源月收入及库存两组相同，且第 99 到 109 天都从 420.19 降到 20.19。没有追踪这笔 400 的支出用途。仅看月收入可能忽略大额付款。
- 第 209 天仍有测试压力标记，第 224 天已消失。第 254 天两局都有民用品盈余。五次月度贸易凝聚力分项之和为 50.18870，未测净库存差或下一项传统具体延后多久。民用品与凝聚力没有固定的战略等价关系。

## 其他两次检验

**V6 降低能源供给。** 相对 V4，测试修正额外给五国各减 18 能源月产出。第 4 国民用品数据一致，剩余能源月结余估算从 33.36 降到 15.36，低于预判要求的 25。[四海没有介入](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V6/events.txt#L787-L791)，之后原版选了凝聚力。第 5 国反而改为民用品。到决策时，V6 的该国能源库存为 346.30，V4 仅 100.30，分别高于和低于 180 的门槛。降低产出也可能伴随消费路径变化，不能将每国的差异都归为月收入直接作用。

**V7 只启用解压后的候选包。** [播放清单](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V7/dlc_load.json)里没有测试模块。2200.1.1 → 2205.1.1 在引擎内快进 1,800 天。[首尾检查](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V7/events.txt#L4-L32)均显示当前玩家未启用四海、至少一个 AI 启用且无非默认国家启用。末次读到 7 个活跃 AI 名称，没有解锁、需求或锁定标记命中，整个筛选记录里无供给行动。其他模块留下 5 行订单受理和 13 行项目记录，不能据此推断完成了 18 个项目。首尾采样不能证明中间每一天的状态。没有为这局追加传统、调整经济或强制选政策。

## 游戏脚本如何取舍

[每月与传统回调](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/mod/sihai/common/on_actions/sihai.txt#L15-L16) → [延时复核](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/mod/sihai/events/sihai_supply.txt) → [资格与预算](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/mod/sihai/common/scripted_triggers/sihai_supply.txt) → [执行与节奏控制](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/mod/sihai/common/scripted_effects/sihai_supply.txt)。

1. 只看本国的资源、就业、政策和已有承诺。符合条件的普通 AI 要先采纳商业传统，连续两次月报受压。两次解锁通知不能代替两个月的报告。排除战争、附庸、格式塔、游牧、灭绝类和工人合作社等情况。
2. 难度脚本值 3 起考虑实际赤字，月结余低于 −1 且库存不足。库存门槛按阶段从 300 到 650、1,000。4 起加入预判，当前月结余低于 1，库存低于 150 且不足六个月总开支，假设开支增加 10% 会产生赤字，改策能补足且仍有超过 25 能源月结余。5 起多检查在建任务、贸易结余及改策后的供给余量。这些规则没有额外数值加成，原版难度本身的加成仍在。
3. 解锁对应传统后，等待两天再复核。仅当仍是默认贸易转换、冷却已过且选项合法，未被危机、防御等任务占用，才可能行动。若有原料且同一受控星球上同时存在失业人口和空闲工匠岗位，先等一次。晚期、军国倾向或曾付出较高代价时要求更大的能源余量。只据当下可以观察的贸易分项估算，不能知道未来精确需求。
4. 原版先改策时放弃。四海只调用原生贸易政策，并要求民用品政策生效且进入冷却，才记为成功。国家行动节奏锁 90 天，供给干预锁 3,600 天，75 天后查看实际贸易收入和收支。若暴露缺口，提高之后 5,400 天内的能源储备要求。不绕过原版冷却，不凭一次坏账直接撤销政策。

## 实验范围与复核

Apple Silicon Mac，arm64，原有六线程入口，4.6.2，独立用户目录和单人新局。tiny，配置 AI 数 6，准将。配置数量和脚本实际在场数量分别记录。启动参数 `-random=1212325994`，生成种子 1411448905。未手动禁用 DLC，未逐一验证 DLC 授权组合。没有测试 Windows、Linux、普通启动器导入、联机或大型后期性能。

V4–V6 在第 3 天给 5 个适格 AI 补商业传统，将民用品库存设为 90，并施加 210 天的 −20 民用品基础产出。第 97 天补对应政策传统。[测试脚本](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/experiments/supply/V4/sihai_qa/events/assign.txt)不发出贸易政策命令。第 0 天为 2200.1.1，统一截到第 254 天，逐国比较 54 个采样日。V4 开局暂停期间电脑控制曾断开，恢复连接后继续同一进程。V6 在第 178 天拒绝宜居星球调查，已晚于主要政策和复核时点。V7 期末查询后控制连接中断，复核日志后从原进程菜单正常退出。退出操作的界面回读超时，入口与进程结果另行核验。

每组保留脱敏事件节选、加载清单、引擎报错摘要和退出摘要。V1–V7 启动入口与游戏退出码均为 0，插件记录关闭完成。各组有 26 条既有创意工坊缺文件提示，V2 另有 1 条解析错误。没有据此推断所有组合都能正常退出。测试脚本会改变经济和传统，切勿装入常用播放集。

在仓库根目录可离线复核，无需运行游戏。

```sh
node lab/supply-check.cjs
python3 -B experiments/supply/replay.py | cmp - experiments/supply/results.json
python3 -B experiments/supply/make_view.py | cmp - experiments/supply/preview.html
node experiments/supply/view-check.cjs
```

[供给规则检查](https://github.com/Vooooooodga/SiHai_AI/blob/v0.26.0-rc.2/lab/supply-check.cjs)用脚本子集解释器跑了 2,303 个合成用例。延后就业、不同阶段、困难档与失利记忆等分支仅有部分离线覆盖。交互页测试用简化 DOM 检查六个日期、两条曲线和四种压力场景。滑块改变离线假设，不会修改游戏或重算历史。

**安装与回退**　开发包仅复制 `mod/sihai.mod` 与 `mod/sihai/` 两项，原同名文件先移出保留。独立播放集开非铁人新局。结束后停用并移出本次两项，恢复旧文件与原播放集，回到启用前的存档或另开新局。已生效的政策和冷却不会因移除 Mod 自动撤销。不要将实验目录、QA 或 GitHub 整仓直接装入游戏。

## 前三轮保留的反例

V1 先用 0.25.0 加测试模块。第 3 天给五个普通 AI 追加商业传统和贸易选项，原版于第 30 至 35 天改变五国贸易政策。相同文字的日志行被合并，不能用缺行推断国家状态。V2 开始逐国标记，但新脚本的国家名在脚本效果中缺转义，解析失败，停在主菜单。V2/parse-failure.patch 保留相对 rc.1 的失败差异。

V3 使用修正后的 rc.1。第 3 天准备商业传统，施加 210 天的流量冲击，民用品库存设为 160。第 97 天开放新选项。2、3 号在第 35 天出现民用品净流出，第 65 天观察到两次确认。第 98 天 3 号已有待审核标记。第 100 天引擎改变该国贸易政策，早于四海的六天复查，四海没有再执行。五个国家均在第 98 至 102 天有贸易政策回调，四国改用民用品。第 134 天 3 号贸易政策已贡献约 13.60 民用品。不能把这些变化算成四海的效果。

## 下一步

把放弃凝聚力的代价、大笔能源支出风险与民用品耗尽时间一起纳入决策。以真实短缺、传统进度、应急储备和误干预率作为后续比较指标。扩大种子、阶段和文化覆盖，观察完整政策冷却。现有证据只能支持受控场景中的机制变化。
