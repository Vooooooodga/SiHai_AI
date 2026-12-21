#!/bin/zsh -f
set -eu
umask 077
sourceRoot="${0:A:h}"
game="$HOME/Library/Application Support/Steam/steamapps/common/Stellaris"
fail() { print -u2 -- "$1"; exit 1; }
case "${sourceRoot:l}/" in
    */"paradox interactive"/*|*/"save games"/*|*/userdata/*|*/steamapps/*)
        fail '请先将试玩包解压到游戏及个人配置以外的新目录' ;;
esac
[[ "$(/usr/bin/arch)" == arm64 ]] || fail '需要 Apple Silicon 原生终端'
relative=$(/usr/bin/plutil -extract exePath raw -o - "$game/launcher-settings.json") || fail '找不到默认 Steam 启动配置'
[[ "$relative" == ./Stellaris-M2Pro.????????/launch ]] || fail '未找到受支持的多线程入口，停止'
entry="$game/${relative#./}"
[[ -x "$entry" ]] || fail '缺少已配置的入口'
mode=--local
case "${1:-}" in
    --play) mode=--play ;;
    --installed|"") ;;
    *) fail '请双击启动四海试玩。仅隔离测试使用 --play' ;;
esac
(( $# <= 1 )) || fail '请不要传入其他参数'
copy="$sourceRoot/import/continue.sav"
[[ ! -L "$sourceRoot/import" && ! -L "$copy" ]] || fail '请使用普通目录与存档副本'
if [[ -e "$sourceRoot/import" && "$mode" != --play ]]; then
    [[ -f "$copy" ]] || fail 'import/continue.sav 必须是普通文件'
    print -r -- '已发现 import/continue.sav。仅限单机非铁人存档副本，难度规则可能变化。请在载入游戏菜单选择隔离副本。'
    print -n -- '确认使用新的隔离副本继续游戏吗？输入 Y 确认，其他输入取消。 '
    read -r answer || exit 1
    [[ "$answer" == [Yy] ]] || exit 0
    mode=--resume
fi
if [[ "${1:-}" == --installed ]]; then
    app="$sourceRoot/SihaiAI"
    [[ -f "$app" && ! -L "$app" && -x "$app" ]] || fail '本机试玩程序不完整'
    session=$(/usr/bin/mktemp -d "$sourceRoot/SihaiSession.XXXXXXXX")
    exec "$app" "$mode" "$sourceRoot" "$session.user" "$entry" 2200 500 86400
fi
print -r -- '四海 AI 正在编译本地试玩程序，请保持窗口开启。'
export RUSTUP_AUTO_INSTALL=0
compiler="$(command -v rustc || true)"
if [[ -z "$compiler" && -x "$HOME/.cargo/bin/rustc" ]]; then compiler="$HOME/.cargo/bin/rustc"; fi
if [[ -z "$compiler" && -x /opt/homebrew/bin/rustc ]]; then compiler=/opt/homebrew/bin/rustc; fi
[[ "$compiler" == /* && -x "$compiler" ]] || fail '需要本机已有的 Rust 编译器'
session=$(/usr/bin/mktemp -d "$sourceRoot/SihaiSession.XXXXXXXX")
profile="$session.user"
[[ ! -e "$profile" && ! -L "$profile" ]] || fail '测试目录已存在，已停止'
print -r -- "四海独立测试目录 $profile"
"$compiler" --target=aarch64-apple-darwin --edition=2021 -O "$sourceRoot/sidecar/bridge.rs" -o "$session/sihai"
exec "$session/sihai" "$mode" "$sourceRoot" "$profile" "$entry" 2200 500 86400
