# 舰队补员取证

仅用于开发者的 Mac 隔离测试。玩家无需安装或运行。此程序只读标准输入，不能向游戏发令。订单与扣费仍缺接口，见[引擎核对记录](../research/ENGINE-110.zh.md)。

## 观察对象

[隔离配置生成器](../tools/observer_collection118.py)只在新观察副本中加入[舰队事件](../tools/observe_fleet136.py)。一次只观察一个案例，前后两次开始至少间隔 390 游戏日。发生战损时，原舰队中还要有另一艘符合条件的本国军舰。样本使用[现有的 18 类舰体](../mod/sihai/common/scripted_triggers/sihai_refit.txt)，包括 6 类常规舰、5 类生体舰和 7 类宇宙创生舰。生体舰成长阶段归到同一类，只有初生舰体和生体泰坦可记为交付。不统计租借舰队、联盟舰队或他国控制的舰队。

1. 记录损舰的舰种和原舰队。在 180 游戏日内跟踪该国第一艘符合条件的完工军舰，即使它与损失舰种不同。
2. 分别核对舰种、进入原舰队、在任意本国舰队参战、随原舰队参战。国家和舰体、国家和舰队均互相标记，不用显示名称配对。归队后调往别处参战不能计作随原舰队参战。
3. 分开计数战损后 0 至 90 天和 91 至 180 天的完工。只有再接到同一艘新舰的被毁事件才记为再损。到期复查原舰队和新舰。若对象已失效则单列，保留失效前观察到的事实。读档后另起统计，排除上段遗留的延迟事件。追踪标志会到期，观察事件不发出订单或改变资源。

完工舰可能早于战损就已排队。舰种相同也无法证明属于同一设计或同一订单。原舰队解散、舰体转隶、事件未上报、样本冷却或观察期过短都可能造成遗漏。严禁据此计算全银河补员成功率。

## 使用

以下命令从仓库根目录执行。将 `BASE` 设为独立测试工具目录，`TRIAL` 设为本轮隔离目录。只处理已获许可的测试日志。

```sh
clang++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -arch arm64 \
  native/fleet_observer.cpp -o "$BASE/sihai-fleet"
"$BASE/sihai-fleet" < "$TRIAL/user/logs/game.log"
```

对连续输入可加 `--stream` 逐条显示日期和进展。必须从本次开局或读档记录开始输入。隔离目录里的新版报告也可通过 `zsh -f "$BASE/查看测试结果.command" "$TRIAL" --fleet` 追加统计。常规报告不会运行读取器。

返回 0 表示识别到观察启动标志且已读记录顺序有效，样本数可以为零，未到期样本会单列。2 表示读取异常、顺序异常或缺少到期记录，3 表示没有启用这版观察，4 表示没有开局或读档记录，64 表示参数错误。仅处理完整换行的记录。

## 从同一时刻的状态记录复核

[第二个工具](fleet_state.cpp)用于核对未来获准导出的隔离测试数据。只接受标准输入中的单份 4.6.2 游戏状态文本，最多 256 MiB。它不搜索文件、不解压存档，也不会将数据传给四海或联网。完整状态包括超出帝国视野的内容，不能接入 AI 决策。仅限已明确授权的非个人测试数据，勿提交原始文件。

```sh
clang++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -arch arm64 \
  native/fleet_state.cpp -o "$BASE/sihai-fleet-state"
"$BASE/sihai-fleet-state" < "$ISOLATED_GAMESTATE_TEXT"
```

默认要求同一份记录中只有一个带观察标记的国家和一支带标记的原舰队，并且观察尚未结束。若尚无标记的旧测试记录有经独立核实的国家与舰队编号，可加 `--pair 国家编号 舰队编号`。手工选择的对象不提供 AI 身份或战损证据。

|核对内容|依据和限制|
|---|---|
|原舰队与编制|先核对[国家持有的舰队](https://github.com/IanHeinrich/stellaris-galaxy-forge/blob/main/docs/format-notes.md#L2422-L2427)，再核对[模板反向引用和国家的模板列表](https://github.com/IanHeinrich/stellaris-galaxy-forge/blob/main/docs/format-notes.md#L356-L360)。|
|设计与实舰|逐舰核对所在舰队编号。设计编号参考 [Companion 的读取顺序](https://github.com/gitmaan/stellaris-companion/blob/main/stellaris_save_extractor/military.py#L893-L929)。目标数量的候选字段来自[社区解析工具示例](https://github.com/pjmagee/paradox-clausewitz-save#readme)。尚未证实本机 AI 模板包含同样的字段。|
|船坞|按[基地的独立船坞引用](https://github.com/IanHeinrich/stellaris-galaxy-forge/blob/main/docs/format-notes.md#L374-L380)查队列，核对基地所属舰队和队列所有者。根据[项目表](https://github.com/IanHeinrich/stellaris-galaxy-forge/blob/main/docs/format-notes.md#L567-L569)回查条目，仅列项目编号集合。公开示例涉及前哨站和行星，尚未确认非空船坞的具体字段。|

返回 0 仅说明所选记录的关联和数量均可读取，3 表示仅有部分信息，2 表示输入或身份核对失败，64 表示参数错误。某时刻的船坞条目不能证明增援目的、来源、下单、扣费或完成。无法得知已在路上的军舰数时，不把编制差额当成采购量。

## 已核对

在 Apple Silicon 上编译通过。用两段 1.0.0 实机日志按事件原文独立复核，首段有 4 条战线损舰和 8 条战时同类舰完工，续局有 3 条和 2 条。两次均返回 3，旧日志没有同舰体追踪。1.1.0 RC5 观察副本相对原诊断配置只新增两份观察文件，在启动文件添加两处标记。尚无这版观察事件的实机数据。

状态读取器能拒绝误传的游戏日志和空对象编号。尚未用真实游戏状态数据验证任何字段关联。两份工具通过 Mac arm64 编译、Clang 静态分析和 Mac x86_64 语法检查。没有进行 Windows 验证。
