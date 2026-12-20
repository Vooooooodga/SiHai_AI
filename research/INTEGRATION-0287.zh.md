# 四海 AI 0.28.7 · 星球建设与就业

适用《群星》4.6.2 单机。**[仅静态检查]** 未启动游戏、读取存档或运行模拟。第 37 项仍未通过，旧 S 组未观察到新增采矿建设或矿工分配差异。第 60 项仍须验证存读档和退出。朋友正在玩的 0.26.0 保持原播放集。

## 电脑帝国何时调整首都

[年度观察](../mod/sihai/common/scripted_effects/sihai_strategy.txt)后，第 64 天复核，事务冲突时最多再等 96 天。原有的[缺矿专项](INTEGRATION-0283.zh.md)要求电脑帝国已登记、难度档位大于 2、本年度选择矿物、矿物库存不足 1000、月收入低于 −1、净收入仍为负，还要通过战事、其他紧缺和行动间隔检查。

1. 优先考虑适合改定位的非首都城市星球，再考虑已有的矿业星球，最后才考虑普通首都。已有矿业星球和普通首都需要有在岗矿工、能扩建、手上矿物超过 450、能量超过 250 且能量净收入为正。普通城市星球即使不能扩建仍可能依靠现有矿工改定位。
2. 扩建核对空余区划、采矿余量、住房和当地劳动人口。已有矿工空岗、全星空岗超过 200 或正在建设理想城时不追加扩建请求。检查同一组至少 50 失业或平民人口可任矿工，宜居度至少 65%。不保证足以填满新区划。
3. 0.28.7 允许最后一个候选地点改为“首都采掘星球”。仅限常规非格式塔、非游牧帝国。开局超过 25 年且拥有至少 5 颗行星，首都至少有 200 名在岗矿工，至少 70% 的人口属于非失业工人阶层。要求消费品存量超过 450 且月收入至少 5，合金超过 500 且月收入至少 8。排除已经行星飞升、特殊殖民地及若干特殊区划类型。条件不足时仍可能只请求预算。
4. 首都采掘定位偏向基础产业，牺牲其他岗位的部分收益。180 天时复核资格，540 天时回看。若矿物净收入已不为负、消费品紧缺、矿工不足 100 或非失业工人占比低于 60%，可以考虑恢复普通首都。仅限本次改过的地点，原业主与控制权、首都身份、当前定位、中期记录、和平及空闲条件均须符合。改回也占用行动机会。施工、战争、失去控制或更换业主等都可能中止复议。没有强制定时恢复，也不干预玩家接管后的定位。

[资格](../mod/sihai/common/scripted_triggers/sihai_extraction.txt) · [选址和复议](../mod/sihai/common/scripted_effects/sihai_extraction.txt) · [180 天复核](../mod/sihai/events/sihai_extraction.txt) · [定位连续性](../mod/sihai/common/scripted_triggers/sihai_development.txt) · [540 天结算](../mod/sihai/events/sihai_development.txt)

## 区分工程和就业

| 现场观察 | 代码中的处理 | 仍不能证明 |
|---|---|---|
| 选定地点有建筑或区划入队 | 60、61 关闭本次额外预算申请，180 天时不再续请。原版订单及其他预算保留。 | 预算花在了该星球，或下单由四海促成 |
| 矿区离开队列 | 394 单独记录离队，停止这次申请 | 一定是取消、退款或完工 |
| 矿区完工 | 395 记录完成。只有同星、同业主、本次观察期内先见入队才记为有两种记录。 | 入队与完成必属同一笔订单 |
| 复查时工人和净收入都增加 | 要求矿工人数、矿物相关有效劳动力、全国矿物净收入均上升，且有改定位，或者同时有入队、完工和矿区数净增。还需满足财政余量等条件，才记录正面经验。 | 收入改善是该工程单独造成的，或未来一定增建 |

以上规则仅适用于缺矿专项。仅有改定位和就业改善，可以支持一次岗位调整经验，不能记为新矿区。既有普通复查和荒野等路径保留原先的判断。国家行星预算是相对支出权重，四海没有直接添加区划、建筑、工人、资源或指定施工队列。

[排队](../mod/sihai/events/sihai_orders.txt) · [区划离队和完工](../mod/sihai/events/sihai_extraction.txt) · [经验与转手清理](../mod/sihai/common/scripted_effects/sihai_development.txt) · [行星预算](../mod/sihai/common/ai_budget/sihai_context.txt)

## 工厂、铸造和科研

- [选址](../mod/sihai/common/scripted_triggers/sihai_workforce.txt)使用原版实际岗位 artisan 和 foundry。过去使用的两种显示职业无法直接任职。人口适配只影响选择，不强制调岗。
- 工厂选址、工厂升级候选和[等待本地补给](../mod/sihai/common/scripted_triggers/sihai_supply.txt)会按当地生产方式检查基本原料。普通工匠需 6 矿，催化需 9 食物，湿地采珠需 4 矿和 3 食物，催化兼采珠需 2 矿和 6 食物。这是一份基础维护费估计，未覆盖全部修正、全厂人数和附属国额外支出。
- 仅因本地有工匠空岗而多等一次时，要求同星存在符合资格、未在同化的失业人口。其他等待原因仍保留。[升级资格](../mod/sihai/common/scripted_triggers/sihai_capacity.txt)按各职业分别核对至少 50 名合格失业人口和宜居度。科研三科可能指向同一群人，不能相加为 150 名独立候选者。

## 本机原版依据

- common/colony_types/00_colony_types.txt 第 1034–1090、1291–1366 行。普通首都提供通用劳动力加成，采掘首都偏向工人，采矿、发电、农业和工业建设偏好为 1.5。普通首都和采掘首都的基础选择权重分别为 1000 和 0。实际是否保留脚本指定的定位待测。
- common/defines/00_defines.txt 第 2227–2231 行与 common/districts/02_rural_districts.txt 第 163–182 行。核对 AI 区划空岗上限与理想城建设限制。原版另有建筑空岗上限，未据此假定升级使用完全相同的判据。
- common/pop_jobs/02_specialist_jobs.txt 第 3140–3161、3250–3284、3375–3386 行和 common/scripted_triggers/01_scripted_triggers_jobs.txt 第 486–493 行。核对显示职业、原料和采珠条件。
- common/on_actions/00_on_actions.txt 第 3073、3125、3183、3190 行与原版脚本文档 last_district_changed、num_assigned_jobs、total_workforce_with_job_tag、pop_amount_percentage、count_owned_pop_amount。岗位人数与有效劳动力分开。人口组作用域、队列时序和短期标记实际存续仍需进游戏验证。

## 复核和回退

| 本轮静态检查 | 结果 |
|---|---|
| 本地调用与定义 | 2818 处调用，212 个效果，458 个触发条件。最长本地触发链为 8。 |
| 接口 | 68 种原版回调、139 个事件连接。核对 24 个入口的事件类型、17 个原版规则目录的 164 个名称及两项显示职业。 |
| 升级入口 | 210 个 TXT，246 个事件。保留 0.26.0 的 165 个事件和 77 个直接延迟入口。对照 0.28.6 未发现旧事件类型改变或延迟入口丢失。 |
| 安装包 | 222 个游戏文件和一份说明。旧版的难度定义保持不变，实际同名覆盖顺序待核实。 |

在仓库根目录运行下列静态检查。GAME 指向原版 4.6.2，DOCS 指向已有的原版脚本文档，OUT 指向空的独立输出目录。历史对照需要完整 Git 历史。

```sh
python3 -B tools/check_loading.py
python3 -B tools/check_game_interfaces.py "$GAME" "$DOCS"
python3 -B tools/check_difficulty.py "$GAME"
python3 -B tools/package.py "$OUT/SihaiAI-0.28.7-candidate.zip"
python3 -B tools/check_save_surface.py --require-upgrade --candidate "$OUT/SihaiAI-0.28.7-candidate.zip"
```

后续在获准的隔离实机验收中，先核对主菜单加载与退出。再分别验证早期小国、成熟帝国、不同资源条件、空岗临界值、采珠与催化组合。按同一电脑帝国、同一星球和日期核对 SIHAI EXTRACTION 下的 review opened、district queued、district left queue、district completed、final review，另看矿工、区划、定位和收支，分别保留无变化和中断的结果。用原版同条件局核对自然建设。没有观察到就保留未通过或未触发状态。

旧档升级必须另存并复读，特别检查转手、接管、未完成的矿业复查、旧队列和切回原播放集。静态检查不读取存档，也不保证存档兼容。回退同时使用原版号、原播放集与升级前存档，详见[升级与回退](../UPDATING.zh.md)。
