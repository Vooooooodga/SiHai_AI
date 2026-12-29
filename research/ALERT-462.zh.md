# RC42 关注与戒备审查

基线 `442cb60`，路径均在 `mod/sihai`。以下是源码推断和复验条件，尚未入局。

| 可复现情境 | 原断点 | 修订后的判据 |
|---|---|---|
| 甲关注乙，第 120 天没有军情，第 300 天已有可比较军情 | `events/sihai_reserve166.txt` 的 .16605 只看一次，随后要等别的事件送来报告 | 仅原盲查可安排 .16609。看同一对国家的 `RECHECK pending → fresh → ASSESS defend/hold`。换人、换目标、撤销、缔约、付费调查或已评估均不得补读。趋势观察只在第 241 天检查 |
| 原关注还剩 25 天，甲刚查实威胁、资金未齐，其他条件均满足 | `common/scripted_effects/sihai_warning166.txt` 的 sh166_report 仅给付费回执更新选择，而等下个月需超过 30 天 | 当日独立军情也可沿用同一目标重新选择，应见 `REBIND → ALERT → REVIEW referred`。不续军情，不越过 193 天间隔 |
| 军国甲舰容已用 95%，确认弱于宿敌乙，压力可持续 55 天 | 仅年度 sh166_assess 能走 `common/scripted_effects/sihai_trend.txt` 的基地建议，回执先被舰容挡住 | 单一有效威胁且休整结束才可见 `REVIEW station`。仅 `SIHAI224 STATION preference` 表示获 55 天基地倾向，位置或成本不足应见 `site_or_cost`。该分支不另投造舰 |

`common/scripted_triggers/sihai_warning166.txt` 的 sh166_chosen 核对 A/B 槽与控制者，sh240_watch_due 核对国家与同一邻国的 385 天时钟。`common/scripted_effects/sihai_military.txt` 的 ASSESS 只证明完成实力判断。预算获选、下单与建成须分别取证。
