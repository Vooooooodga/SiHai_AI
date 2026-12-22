# 四海 AI 本地合集生成器

适用于《群星》4.6.2 (9281) 单机非铁人。**仅供隔离测试**。Mac 已验证文件生成和读回。尚未在启动器或游戏中验证合并版，Windows 也未验证。先不要用主力存档。

## 准备

安装 Python 3.9 或更高版本。工具只使用标准库。请让 Steam 下载完成以下九项订阅，退出游戏和启动器。

- [Expanded Mods Base](https://steamcommunity.com/sharedfiles/filedetails/?id=2994821528)、[Stellar AI](https://steamcommunity.com/sharedfiles/filedetails/?id=3610149307)
- [EED](https://steamcommunity.com/sharedfiles/filedetails/?id=2574175110)、[CCO](https://steamcommunity.com/sharedfiles/filedetails/?id=3496262792)、[EED 与 CCO 补丁](https://steamcommunity.com/sharedfiles/filedetails/?id=3571310683)
- [DPE](https://steamcommunity.com/sharedfiles/filedetails/?id=1227620643)、[DPE Bug Fix](https://steamcommunity.com/sharedfiles/filedetails/?id=3804350662)、[VER FunEFork](https://steamcommunity.com/sharedfiles/filedetails/?id=2183551683)
- [Ariphaos 4.2.4](https://steamcommunity.com/sharedfiles/filedetails/?id=1995601384) 只作两处区划规则的核对来源，不整包加入。

## 生成与安装

1. 把 ZIP 完整解压到 Steam 库以外的短路径。在解压后的 SihaiKit 目录打开终端。
2. 把下方两条路径替换为本机游戏目录与订阅目录。Windows 用第一行，Mac 用第二行。输出文件夹必须尚不存在。

```sh
py -3 -B tools/build_collection.py "D:\SteamLibrary\steamapps\common\Stellaris" "D:\SteamLibrary\steamapps\workshop\content\281990" --out "../SihaiLocal"
python3 -B tools/build_collection.py "$HOME/Library/Application Support/Steam/steamapps/common/Stellaris" "$HOME/Library/Application Support/Steam/steamapps/workshop/content/281990" --out "../SihaiLocal"
```

3. 等待显示成功。只复制生成的 SihaiLocal/mod 里的 sihai_collection_462.mod 和 sihai_collection_462 文件夹。不要复制工具目录中的 mod。Windows 按 Win + R 输入 `shell:Personal`，打开 Paradox Interactive/Stellaris/mod。Mac 打开 ~/Documents/Paradox Interactive/Stellaris/mod。若已存在同名文件，先把旧的两项一起移到游戏目录外保留。
4. 从 Steam 打开启动器，新建播放集，只启用「四海 AI · 本地合集（单机测试）」。不再单独勾选四海、协作包、原订阅或其他生成补丁。开测试新局。

工具不读取存档、不改变播放集。遇到版本、路径或来源检查失败就停，不要安装残缺目录。上游更新后需重新生成。输出含本机游戏和他人作品，仅供本机使用，不能转发或上传。退回时恢复原播放集与测试前的存档。合并后的条目使用独立名称，原版和旧四海仍可单独选择。
