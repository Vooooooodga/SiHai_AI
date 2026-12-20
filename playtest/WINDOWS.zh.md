# Windows 上的模组库找不到四海

**仍从 Steam 启动《群星》，在 Paradox 启动器里选播放集，再按「开始游戏」。** 本文针对 0.25.0 朋友包。四海还没上创意工坊，使用本地安装。下面两种方式择一，只启用一份。

## 先检查现有安装

1. 打开「模组库 / Mod library」（有些版本叫「所有已安装的模组」），清除筛选，搜索 `Sihai`。如果有「四海 AI • Sihai (单机)」，直接将它加入新播放集并启用。新建播放集本身不会安装文件。
2. 如果没有，完全关闭游戏和启动器。按 `Win + R` 输入 `shell:Personal`，进入 `Paradox Interactive\Stellaris\mod`。若文档迁移过，可能位于 OneDrive。请核对下面两行，开启文件扩展名显示，排除 `.mod.txt`。

```text
Stellaris\mod\sihai.mod
Stellaris\mod\sihai\descriptor.mod
```

[原包](https://github.com/Vooooooodga/SiHai_AI/releases/download/v0.25.0/SihaiAI-0.25.0-playtest.zip)解压后有一层 `SihaiAI-0.25.0-playtest\mod\`。只复制该层里的 `sihai.mod` 和 `sihai` 两项。已有同名项先移到别处备份。不要把外层文件夹、ZIP 或多一层 `mod` 放到上面的位置。再从 Steam 打开启动器复查模组库。

## 仍找不到时让启动器建立本地条目

1. 在启动器进入 **模组库 → 上传模组（Upload Mod）→ 创建模组（Create a Mod）**。名称填 `Sihai Local 025`，版本填 `0.25.0`，目录名填 `sihai_local_025`，选一个可用标签。只点「创建」，不选发布平台、不点最终上传。若目录已被占用，另取空目录名。
2. **先检查模组库能否搜到 `Sihai Local 025`。** 必要时关闭启动器再从 Steam 打开。此时还没有复制任何四海脚本。若空条目也始终不可见，先停在这里。反馈启动器版本、模组库筛选和创建结果截图即可，请遮住用户名。无需清缓存、删数据库或更改 Steam 设置。
3. 看启动器提示的实际位置，或从新条目的菜单打开所在文件夹。关闭启动器。把 [0.25.0 纯内容包](https://github.com/Vooooooodga/SiHai_AI/raw/refs/heads/main/playtest/SihaiAI-0.25.0-content.zip) 解压到临时目录，只把 **`common`、`events`** 复制进刚创建的 `sihai_local_025`，与它生成的 `descriptor.mod` 同级。保留启动器生成的两个描述文件。已有原包也可以直接取其中 `mod\sihai\` 下的这两个目录，无需再下载。
4. 再从 Steam 打开启动器，新建播放集并只添加、启用 **Sihai Local 025**。在首页选中该播放集，开始单人非铁人测试新局。要停用就切回原播放集，回到原存档前先确认已停用四海。

```text
mod\sihai_local_025.mod
mod\sihai_local_025\descriptor.mod
mod\sihai_local_025\common\…
mod\sihai_local_025\events\…
```

纯内容包从 0.25.0 发布附件原样提取 68 个游戏脚本，必须配合启动器创建的条目，单独放在 `mod` 根目录无效。0.26.0 请用其原包里的两目录和对应版本号，勿混装。看到条目只说明启动器识别了它。此前 Mac 的隔离实测直接启动游戏，尚未验证这台 Windows 电脑的启动器导入和实际加载。

可参考[本地安装的目录图示](https://aerolfos.github.io/stellaris_mod_deploy_action/General%20Stellaris%20mod%20support/mod_installation/)和[《群星》玩家使用启动器创建本地条目的经验](https://www.reddit.com/r/Stellaris/comments/1ub1csf/mods_not_showing_up_in_library/)。
