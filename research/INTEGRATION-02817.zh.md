# 四海 AI 0.28.17 · 通信设置与备用安装

**状态为仅静态检查。** 《群星》4.6.2。原生脚本，未引入运行时依赖。本版没有启动游戏或启动器，没有读档、写档、测试订阅或发布。上次 [0.28.0 主菜单实测](STEAM-028.zh.md)有脚本错误。朋友使用的 0.26.0 包未替换，原战役暂缓升级。

## 玩家自主恢复通信

[首都决议](../mod/sihai/common/decisions/sihai_inbox.txt)显示版本号。可用时手动打开[通信设置](../mod/sihai/events/sihai_inbox.txt)，首项关闭且没有效果。其余选项按自己的静音记录显示，每次只移除选中的一条。既不更改对方的判断，也不清除承诺或发信间隔。恢复后新的询问仍按原条件发生，已在处理的事件仍按本来的期限与资格核对。

| 恢复项 | 旧静音记录 | 原来的询问入口 |
|---|---|---|
| 互开边境 | `sh_route28_quiet` | [303](../mod/sihai/events/sihai_player.txt)，还影响[边境审查](../mod/sihai/common/scripted_effects/sihai_safeguard.txt)和[特使召回通知](../mod/sihai/common/scripted_effects/sihai_envoy.txt)，保留特使通知的独立间隔 |
| 物资问询 | `sh_trade28_quiet` | [304、305](../mod/sihai/events/sihai_player.txt)及[矿物 311、313](../mod/sihai/events/sihai_minerals.txt) |
| 同胞处境 | `sh_kin28_quiet` | [238](../mod/sihai/events/sihai_grievance.txt) |
| 向盟友预警 | `sh_dispatch28_quiet` | [408](../mod/sihai/events/sihai_dispatch.txt)，只恢复询问玩家是否愿意发送 |

### 为什么有时打不开

[可用条件](../mod/sihai/common/scripted_triggers/sihai_player.txt)要求首都为玩家拥有并控制的星球，使用者和所有者为同一普通单机玩家。新决议不设费用或排队时间，AI 权重为零。七种限时询问或本窗口已开启时暂不提供入口。执行前再核对一次。切换为 AI 或不再符合普通玩家条件时撤回窗口。选择时只核对本国身份和对应静音记录，不读取 AI 的隐藏状态。

4.6.2 原版 `common/on_actions/00_on_actions.txt` 的 `on_decision_enacted` 关联两项原版事件。这个回调本身不会被四海禁用。

1. `events/focus_events_1.txt` 的 `focus.110` 可记录首次星球决议。因此只在已有这条记录时开放点击。脚本只知道已有记录，不能辨认第一次决议来自哪个 Mod。
2. `events/timeline_events.txt` 的 `timeline.59` 在特定条件下可记录破碎之环修复。对该起源、首都在破碎环段且尚无修复记录的组合一律限制点击。这个范围偏保守，避免额外查询整个星系内其他行星的状态。

这两项保护还需要实际检查。其他 Mod 可能额外监听任意决议。入口不可用时不用为了验证而额外花资源。可核对开局或首次升级消息。决议可见只能说明对应入口和文字可见，不证明每项 AI 行为生效。

## 安装、备用导入和回退

- [本地候选](../UPDATING.zh.md)为 242 个游戏文件加一份指南，使用独立的 `sihai_0_28_17` 路径。请避免同时启用两个四海。
- Windows 模组库看不到手动安装时，可另用 240 个文件的纯内容包。用启动器创建全新条目，退出启动器后放入三个目录，保留它生成的两个描述文件。启动器识别效果未验证。
- [未发布工坊草稿](../WORKSHOP.zh.md)只比纯内容包多一个内层描述文件，未绑定工坊编号。未更改用户的播放集、游戏目录和插件。恢复旧局需选回原播放集，读取升级前的独立备份。停用不能撤销已发生的选择。

## 检查依据

- [原版接口](../tools/check_game_interfaces.py)核对两项原版事件、首都归属、七个待答事件、关闭选项和四条恢复路径。[加载检查](../tools/check_loading.py)核对 3,284 个本地调用，517 个条件和 246 个效果。最长可见条件链 8 层。
- [作用域检查](../tools/check_engine_scopes.py)覆盖 269 个事件和首都决议，未发现可识别的命令角色或类型冲突。沿用的旧星球标记 `sh_local_rest` 只有读取位置，当前写入的是按国家区分的记录。工具依据文字引用和有限类型推断，无法替代引擎解析。
- [历史接口](../tools/check_save_surface.py)对照了 20 份历史版本，包含 0.26.0 的 165 个事件及 77 个延时目标。未发现比对范围内的事件类型改变或延时处理入口缺失。本次没有新增延时任务，没有验证反序列化、进行中的来信或读写档。
- [打包](../tools/package.py)核对十种语言的键、版本和时限。[导出](../tools/package_workshop.py)逐字节复核本地候选后再拆分。尚未核对所有语言的画面长度、外语起源译名、按钮排版及缺少 DLC 时的显示。

### 如何复核

使用完整 Git 历史、4.6.2 原版安装和对应版本已导出的脚本文档。以下命令从仓库根目录运行，输出路径须未被占用。打包和导出无需游戏目录。

```sh
python3 -B tools/check_loading.py
python3 -B tools/check_game_interfaces.py "$GAME" "$DOCS"
python3 -B tools/check_engine_scopes.py "$GAME" "$DOCS"
python3 -B tools/check_difficulty.py "$GAME"
python3 -B tools/check_difficulty_rules.py --game "$GAME" --details
python3 -B tools/package.py ../SihaiAI-0.28.17-candidate.zip
python3 -B tools/check_save_surface.py --require-upgrade --candidate ../SihaiAI-0.28.17-candidate.zip
python3 -B tools/package_workshop.py ../SihaiAI-0.28.17-candidate.zip ../workshop-draft.zip
python3 -B tools/package_workshop.py ../SihaiAI-0.28.17-candidate.zip ../launcher-content.zip --content-only
```

### 仍需实机确认

先确认游戏能无新脚本错误载入和从菜单退出。之后在隔离的非个人测试档核对首次决议前后、破碎环段、被占首都、玩家切换及限时来信期间的入口。观察关闭不变、单类恢复、等待时间、已有承诺和旧消息，再另存读回并验证回退。实际升级、Windows 导入、难度数值、后期稳定性和订阅更新均未通过验收。
