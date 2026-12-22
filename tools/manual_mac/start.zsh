#!/bin/zsh -f
# Local 4.6.2 collection test only. Finder double click runs one foreground game.
set -eu
base="${0:A:h}"
game="$HOME/Library/Application Support/Steam/steamapps/common/Stellaris"
bin="$game/stellaris.app/Contents/MacOS/stellaris"
stop() { print -u2 -- "$1"; exit 1; }
[[ -x "$bin" && -f "$base/profile/dlc_load.json" && -f "$base/settings.txt" ]] || stop '缺少隔离配置或游戏。'
[[ -z "${DYLD_INSERT_LIBRARIES:-}" ]] || stop '当前环境含额外插件，停止测试。'
if /usr/bin/pgrep -x stellaris >/dev/null; then stop '已有游戏进程，请勿重复启动。'; fi
for option in 'fullScreen=no' 'borderless=no' 'autosave=0' 'x=1280' 'y=800'; do
  /usr/bin/grep -Eq "^[[:space:]]*${option}[[:space:]]*$" "$base/settings.txt" || stop '窗口或存档设置不符合本次隔离要求。'
done
for package in sihai sihai_politics sihai_espionage sihai_vassals sihai_stellar sihai_council sihai_local80; do
  /usr/bin/grep -qx 'version="0.80.4"' "$base/profile/mod/$package.mod" || stop '四海与协作包版本不一致。'
done
# Keep the readable Finder folder. The game's argument parser truncated
# the old userdir immediately before " - Mac", despite shell quoting.
runs="${base:h}/SihaiAI_0804_Runs"
[[ "$runs" != *[^A-Za-z0-9/_.-]* && "$runs" != */-* ]] || stop '测试目录的上级路径须为英文路径，不能含空格或以短横线开头的目录。未启动。'
[[ ! -L "$runs" ]] || stop '测试目录为链接，未启动。'
/bin/mkdir -p "$runs"
kind=Test
if (( $# == 1 )) && [[ "$1" == --prepare-only ]]; then
  kind=Prep
elif (( $# )); then
  stop '不支持额外启动参数。'
fi
trial=$(/usr/bin/mktemp -d "$runs/$kind.XXXXXXXX")
/bin/cp -R "$base/profile" "$trial/user"
/bin/cp "$base/settings.txt" "$trial/user/settings.txt"
[[ -d "$trial/user/mod" && -f "$trial/user/dlc_load.json" && ! -L "$trial/user" ]] || stop '未能准备隔离目录。'
if [[ "$kind" == Prep ]]; then
  print -- "仅准备文件，未启动游戏。目录 $trial"
  exit 0
fi

cd "$game"
print -- "四海 AI 0.80.4 合集隔离测试\n记录保存在 $trial\n只用「新游戏」，不要点「继续」或「载入」。隔离配置仍可能列出原有存档。到主菜单请先双击同目录的「查看测试结果」。保留本窗口，游戏内从菜单退出。"
/bin/date > "$trial/start.txt"
"$bin" -userdir="$trial/user" -windowed >"$trial/stdout" 2>"$trial/stderr" &
gamepid=$!
print -- "$gamepid" > "$trial/pid"
print -- "本轮 PID $gamepid"
rc=0
wait "$gamepid" || rc=$?
print -- "$rc" > "$trial/exit.txt"
/bin/date >> "$trial/exit.txt"
print -- "游戏进程退出码 $rc"
/bin/zsh -f "$base/查看测试结果.command" "$trial" || true
exit "$rc"
