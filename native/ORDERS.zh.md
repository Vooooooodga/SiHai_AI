# Mac 原生补员的接入状态

**尚未接入游戏。** [C++ 代码](replacement.cpp)能审核补员请求和核对回执。[头文件](replacement.hpp)里的 `Host` 是四海定义的抽象接口，当前没有 Mac 实现。没有引擎回调、真实订单或实机结果。玩家无需安装此目录。

## 首个动作

在单机非铁人局中，由独立的普通电脑帝国为战后原舰队正常付费补造一艘缺编军舰。选这个动作是为了能逐笔查明国家、订单、扣费和实舰归属。它不涉及指挥玩家舰队、凭空造舰或停用原版 AI。

- [战后复查](../mod/sihai/events/sihai_refit.txt)选择补造后，`sh_refit28_build` 只开放 90 游戏日。`sh156_accept` 的 300 天和原舰队标记的 345 天只延长交付观察，不能延长付款期限。
- 读取本国的 `sh_028_active`、`sh135_build_alloys`、`sh135_build_food`。后两项必须恰有一个成立。读取[原舰队和损失舰体](../mod/sihai/common/scripted_triggers/sihai_refit.txt)时以该国为 ROOT。只有唯一匹配的原舰队、单一损失类别和确认过的设计才具备资格。脚本标记不提供实际编制缺额。
- 必须核对整个编制中只缺这一艘，且没有在建或在途增援。舰队所有者、控制者和付款国必须一致。核对所有资源的真实报价、库存、保留额度、可用船坞和舰容。缺资料或存在冲突时停止。
- 一次决策对象最多提交一次。跨对象和读档去重需要宿主在提交前持久地消费同一战损的发令资格。无法确认是否已消费时不重发。当前代码本身不具备跨读档去重能力。

## Mac 接口核对

本机《群星》4.6.2 的 arm64 主程序公开定义只有程序头和 main。已安装多线程库的 arm64 公开定义只有 `mts_mac_is_active`。在 libPDXSDK 的公开定义中没有找到游戏帝国补员命令。账户国家和模组加载顺序不能用作舰队接口。导出表检查不能证明引擎内部不存在对应功能。

[多线程项目的 Mac 模块接口](https://github.com/tom63001/TrueMultiThreadingStellaris/blob/c2954c5/mt/src/macos/mac_module.h)没有提供帝国发令接口。[stellaris-mcp 0.8.3](https://github.com/Yidhar/stellaris-mcp/releases/tag/v0.8.3)面向特定 Windows 构建。[命令说明](https://github.com/Yidhar/stellaris-mcp/blob/v0.8.3/README.md)中的按舰队增援也不能证明可指定任意电脑帝国作为付款人。

接入需要先在 Mac 上获得游戏逻辑线程回调，确认触发者确实为电脑帝国，并读取其编制、队列和报价。随后由宿主在同一线程重新检查并提交正常付费命令。正式验收要求把返回的命令与同一笔新订单、付款和新舰关联起来。订单须能指向原舰队、同一设计、数量一，交付后还要核对新舰归属、控制者和所在舰队。只看到资源下降、同型舰完工或自动合编均不计入。

## 本次检查

本机 Apple Clang 21.0.0，C++20，arm64。编译、归档和静态分析通过。对照 RC26 生成版核对了 3 个国家条件、2 个预算入口、10 个国家标记、原舰队双向标记、90 天时限，以及 18 类损失标记与游戏舰体名。只确认名称和脚本存在，未验证运行时的求值结果。

在仓库根目录可将静态产物编译到新建临时目录。

```sh
set -eu
out="$(mktemp -d)"
clang++ -std=c++20 -arch arm64 -O2 -Wall -Wextra -pedantic -Wconversion -Werror -fno-exceptions -fno-rtti -c native/replacement.cpp -o "$out/replacement.o"
/usr/bin/libtool -static -o "$out/libsihai_orders.a" "$out/replacement.o"
clang++ --analyze -std=c++20 -arch arm64 -Wall -Wextra -Wconversion -Werror -pedantic -fno-exceptions -fno-rtti native/replacement.cpp -o "$out/analysis.plist"
```

静态库不能通过播放集加载。构建不会调用游戏、运行模拟或生成订单。
