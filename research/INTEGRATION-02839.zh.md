# 四海 AI 0.28.39 · 新国家、附庸与盟军增援

## 原版依据与选择

4.6.2 的 common/on_actions/00_on_actions.txt 将创建国家及变更类型的当前对象都指定为该国。创建来源可能不是国家，不能直接当作母国。forceofwill_scripted_effects.txt 的两条建国分支使用 origin_separatists，部分机械叛乱也使用它。pre_ftl_scripted_effects.txt 的 achieve_ftl_effect 先写 primitives_can_into_space 再切换为普通国家。另有启蒙记录 was_enlightened。它们均为本机原版脚本观察，不能涵盖其他 Mod 的建国方式。

- [入口](../mod/sihai/common/on_actions/sihai.txt)与[复查](../mod/sihai/events/sihai_plan.txt)仅在创建或转型后安排一次 14 日复查。创建分支从第二年起，转型分支要求原版进入太空标记。复查要求普通单机 AI、有首都、非游牧、未登记、未退休、已有其他活跃四海国家。满足新附庸、分离起源或近期太空转型之一才调用原来的登记。不会从存档批量登记。开局第一年新建、14 日后才获首都或签约、已独立后才变附庸的未登记国家可能错过。已有登记的国家随当前宗属身份判断。
- [判断](../mod/sihai/common/scripted_triggers/sihai_plan.txt)和[选择](../mod/sihai/common/scripted_effects/sihai_plan.txt)保留思潮、理念、制度各自的 1.9、1.85、1.45 倍。每个方向最多一次情境修正 1.35 倍，属于相对权重。两种新国家经历持续 3600 天。选定方向保持 900 天，影响相应提案，原有短缺、紧急动员、资格和预算仍可阻止执行。未模拟叛乱前政治，未识别每场叛乱的成因。
- [协防](../mod/sihai/events/sihai_aid.txt)保留本土后备和盟友星堡安全条件，援助往绩与可靠关系合计最多 1.2 倍。[邻接检查](../mod/sihai/common/scripted_triggers/sihai_sortie.txt)只在选定舰队后执行，按单个可见星系比较，不合计多路增援，不读取敌方命令。没有更改原版攻击舰队选择星堡的逻辑。

## 检查

250 份脚本，308 个事件。核对 4080 次本地调用、42 份历史基线。上版 305 个事件未见丢失或类型变化，142 个延时目标未见丢失。旧星球标记 sh_local_rest 仅保留读取。检查只能发现部分错误。

## Mac 隔离续局实测

4.6.2（1e80），arm64 直启，窗口，独立用户目录，仅启用候选。复制上一版 200 星、资源 1 倍、上将难度的本地地球联合国测试档，从 2205.01.22 到 2207.03.11。首次接触选第一项。2026-12-21 07:45:18 至 07:47:46 本地时间，菜单退出至桌面，等待返回 0，崩溃目录空。日志 34 行提示包括既有的 26 条模组文件缺失、1 条难度同名、打开读档列表后 6 条旗帜和 1 条肖像提示。另有 9 条挂载失败。未见新增脚本错误。仅选本地测试档，未选云端战役。

| 电脑帝国 | 2207 年方向及匹配条件 | 通过的计划（年份后两位） |
| --- | --- | --- |
| 龙扎亲王国 | 内政 · 思潮 | 06年内政、07年科研 |
| 腓特西亚统一体 | 科研 | 06年科研 |
| 贾斯嘉瓦兹集体意识 | 内政 · 制度 | 未见 |
| 耶龙集体 | 内政 · 制度 | 未见 |
| 利什安亲王国 | 内政 · 思潮 | 未见 |
| 伊科维尼亚天佑基金会 | 内政 · 思潮 | 07年科研 |
| 人类联邦 | 内政 · 思潮 · 制度 | 未见 |

方向与通过的计划分别统计。6 个选内政、1 个选科研，集中度较高。匹配条件不证明因果。未见 ENTRY、AID、REGISTER、UPGRADE 记录，不能证明新增三类分支实际效果。未另存、回退或测试 Windows、0.26.0 升级、长局及其他规模。保留原播放集及升级前存档，勿用新版保存覆盖原档。

## 本轮日志摘录

```text
[2205.8.19] SIHAI SURVEY nearby mineral opening
[2205.9.22] SIHAI SURVEY nearby mineral opening
[2205.10.4] SIHAI SURVEY nearby mineral opening
[2206.1.1] SIHAI SURVEY route considered
[2206.1.1] SIHAI PLAN ENACT CIVIC 龙扎亲王国
[2206.1.1] SIHAI PLAN ENACT LAB 腓特西亚统一体
[2206.1.13] SIHAI ACCORD no options
[2206.1.13] SIHAI FRONTIER live contact no project
[2206.3.16] SIHAI SURVEY nearby mineral opening
[2206.5.3] SIHAI SURVEY outpost observed in recorded system
[2206.10.24] SIHAI SURVEY nearby mineral opening
[2206.11.6] SIHAI SURVEY nearby mineral opening
[2207.1.1] SIHAI SURVEY route considered
[2207.1.1] SIHAI PRIORITY domestic 贾斯嘉瓦兹集体意识
[2207.1.1] SIHAI BASIS authority 贾斯嘉瓦兹集体意识
[2207.1.1] SIHAI PRIORITY domestic 龙扎亲王国
[2207.1.1] SIHAI BASIS ethic 龙扎亲王国
[2207.1.1] SIHAI PLAN ENACT LAB 龙扎亲王国
[2207.1.1] SIHAI PRIORITY domestic 耶龙集体
[2207.1.1] SIHAI BASIS authority 耶龙集体
[2207.1.1] SIHAI PRIORITY domestic 利什安亲王国
[2207.1.1] SIHAI BASIS ethic 利什安亲王国
[2207.1.1] SIHAI PRIORITY research 腓特西亚统一体
[2207.1.1] SIHAI PRIORITY domestic 伊科维尼亚天佑基金会
[2207.1.1] SIHAI BASIS ethic 伊科维尼亚天佑基金会
[2207.1.1] SIHAI PLAN ENACT LAB 伊科维尼亚天佑基金会
[2207.1.1] SIHAI CIVIC eligible edge 人类联邦
[2207.1.1] SIHAI PRIORITY domestic 人类联邦
[2207.1.1] SIHAI BASIS ethic 人类联邦
[2207.1.1] SIHAI BASIS authority 人类联邦
[2207.1.13] SIHAI ACCORD no options
[2207.1.13] SIHAI FRONTIER live contact no project
[2207.1.24] SIHAI SURVEY outpost observed in recorded system
```
