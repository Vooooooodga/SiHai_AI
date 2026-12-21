#!/bin/zsh -f
set -eu
umask 077
sourceRoot="${0:A:h}"
game="$HOME/Library/Application Support/Steam/steamapps/common/Stellaris"
fail() { print -u2 -- "$1"; exit 1; }
[[ "$(/usr/bin/arch)" == arm64 ]] || fail '需要 Apple Silicon 原生终端'
relative=$(/usr/bin/plutil -extract exePath raw -o - "$game/launcher-settings.json") || fail '找不到默认 Steam 启动配置'
[[ "$relative" == ./Stellaris-M2Pro.????????/launch ]] || fail '未找到受支持的多线程入口，停止'
entry="$game/${relative#./}"
[[ -x "$entry" ]] || fail '缺少已配置的入口'
export RUSTUP_AUTO_INSTALL=0
compiler="$(command -v rustc || true)"
if [[ -z "$compiler" && -x "$HOME/.cargo/bin/rustc" ]]; then compiler="$HOME/.cargo/bin/rustc"; fi
if [[ -z "$compiler" && -x /opt/homebrew/bin/rustc ]]; then compiler=/opt/homebrew/bin/rustc; fi
[[ "$compiler" == /* && -x "$compiler" ]] || fail '需要本机已有的 Rust 编译器'
session=$(/usr/bin/mktemp -d "$sourceRoot/SihaiSession.XXXXXXXX")
print -r -- "四海独立测试目录 $session"
"$compiler" --target=aarch64-apple-darwin --edition=2021 -O "$sourceRoot/sidecar/bridge.rs" -o "$session/sihai"
exec "$session/sihai" --play "$sourceRoot" "$session/user" "$entry" 2200 500 86400
