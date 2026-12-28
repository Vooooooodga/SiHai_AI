# Mac 原生补员的接入状态

**尚未接入游戏。** [C++ 代码](replacement.cpp)能审核补员请求和核对回执。[头文件](replacement.hpp)里的 `Host` 是四海定义的抽象接口，当前没有 Mac 实现。没有引擎回调、真实订单或实机结果。玩家无需安装此目录。

## 首个动作

在单机非铁人局中，由独立的普通电脑帝国为战后原舰队正常付费补造一艘缺编军舰。选这个动作是为了能逐笔查明国家、订单、扣费和实舰归属。它不涉及指挥玩家舰队、凭空造舰或停用原版 AI。

- [战后复查](../mod/sihai/events/sihai_refit.txt)选择补造后，`sh_refit28_build` 只开放 90 游戏日。`sh156_accept` 的 300 天和原舰队标记的 345 天只延长交付观察，不能延长付款期限。
- 读取本国的 `sh_028_active`、`sh135_build_alloys`、`sh135_build_food`。后两项必须恰有一个成立。读取[原舰队和损失舰体](../mod/sihai/common/scripted_triggers/sihai_refit.txt)时以该国为 ROOT。只有唯一匹配的原舰队、单一损失类别和确认过的设计才具备资格。脚本标记不提供实际编制缺额。
- 必须核对整个编制中只缺这一艘，且没有在建或在途增援。舰队所有者、控制者和付款国必须一致。核对所有资源的真实报价、库存、保留额度、可用船坞和舰容。缺资料或存在冲突时停止。
- 一次决策对象最多提交一次。跨对象和读档去重需要宿主在提交前持久地消费同一战损的发令资格。无法确认是否已消费时不重发。当前代码本身不具备跨读档去重能力。

## 在 Mac 程序内部找到的两条路径

在本机 4.6.2 (9281) 的 arm64 文件上执行了[只读核对](trace_mac_orders.py)。从程序保留的 C++ 类型、虚函数表、函数边界、直接调用和字符串引用交叉定位。只检查给定构建，不加载游戏。识别不到唯一候选时检查失败。

|入口|已找到的静态证据|仍需现场验证|
|---|---|---|
|舰队增援按钮|按钮构造并检查 `CReinforceFleetCommand`。检查和执行均进入舰队模板评估，涉及船坞与支付能力。执行端遍历增援清单，构造 `CAddBuildableToQueueCommand` 并逐项检查。|实际模板和付款方、总缺额、最终新增多少笔。两个静态调用点不代表一局下单两次。|
|电脑帝国内政 AI|从 `CAIInteriorMinister` 追到同时引用普通舰和增援舰构造逻辑的评估函数。在追到的一条下单分支中，提交前构造的是普通舰项目。该分支也使用 `CAddBuildableToQueueCommand`，与增援路径共享建造资格和队列可用性检查。|本局实际走哪个分支、是否带有原编制关联、同一帝国的命令最终是否进入船坞。不能推断所有 AI 只造普通舰。|

电脑帝国的建造请求和后续 `CAIAddStrategyCommand` 可进入同一处命令处理逻辑。不能把两次调用当两艘船，也不能把策略命令当建造结果。命令执行中的 `adding` 调试文字位于实际插入之前。它单独出现时不计为订单。

进一步用 `CCountryAI` 清理命令数组的位置，交叉核对写入时读取的长度、批处理时读取的数组和处理后清零的长度。游戏推进函数可以经国家批处理逐个取出命令，交给舰队增援按钮也会调用的分发函数。两处调用的第二个参数取值不同，尚未确认这个参数的完整语义。共用分发函数不能证明玩家命令适用于任意电脑帝国。

[补员判定](replacement.cpp)据此区分 AI 暂存、船坞接单、支付、完工和归队。暂存请求需要单独关联到真实命令和建造项目。后续回执如果换了命令、项目或实舰，明确报关联冲突。普通新舰、联邦舰和共同体舰均不能算作指定本国舰队的增援。这里的约束只作用于四海自身的候选动作，不会禁止游戏原有造舰。

在仓库根目录运行下方命令。参数是本机游戏主程序路径。输出不含游戏代码、地址和玩家信息。

```sh
python3 -IB native/trace_mac_orders.py "$STELLARIS_EXECUTABLE"
```

静态检查只能证明几段代码及其引用在该构建内存在。检查依赖该版本的类型表、方法次序和函数大小，不能当成另一版本的调用约定。间接调用、条件分支是否通过、游戏线程、对象寿命和回执关联尚未实测。下一步先用一笔自然产生的电脑帝国订单核对这些信息。

## Mac 公开接口核对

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
