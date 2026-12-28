#!/bin/zsh -f
# Local 4.6.2 collection test only. Finder double click runs one foreground game.
set -eu
base="${0:A:h}"
game="$HOME/Library/Application Support/Steam/steamapps/common/Stellaris"
bin="$game/stellaris.app/Contents/MacOS/stellaris"
stop() { print -u2 -- "$1"; exit 1; }
[[ -x "$bin" && -f "$base/profile/dlc_load.json" && -f "$base/settings.txt" ]] || stop '缺少隔离配置或游戏。'
[[ -z "${DYLD_INSERT_LIBRARIES:-}" ]] || stop '当前环境含额外插件，停止测试。'
for option in 'fullScreen=no' 'borderless=no' 'autosave=0' 'x=1280' 'y=800'; do
  /usr/bin/grep -Eq "^[[:space:]]*${option}[[:space:]]*$" "$base/settings.txt" || stop '窗口或存档设置不符合本次隔离要求。'
done
if [[ -f "$base/profile/mod/sihai_collection_462.mod" ]]; then
  /usr/bin/grep -Fqx '{"disabled_dlcs":[],"enabled_mods":["mod/sihai_collection_462.mod"]}' "$base/profile/dlc_load.json" 2>/dev/null || stop '隔离测试须只加载玩家合集。'
  packages=(sihai_collection_462)
else
  packages=(sihai sihai_politics sihai_espionage sihai_vassals sihai_stellar sihai_council sihai_local80)
fi
for package in "${packages[@]}"; do
  /usr/bin/grep -Fqx 'version="1.1.0"' "$base/profile/mod/$package.mod" || stop '四海与协作包版本不一致。'
done
# Keep the readable Finder folder. The game's argument parser truncated
# the old userdir immediately before " - Mac", despite shell quoting.
runs="${base:h}/SihaiAI_110_Runs"
[[ "$runs" != *[^A-Za-z0-9/_.-]* && "$runs" != */-* ]] || stop '测试目录的上级路径须为英文路径，不能含空格或以短横线开头的目录。未启动。'
[[ ! -L "$runs" ]] || stop '测试目录为链接，未启动。'
/bin/mkdir -p "$runs"
kind=Test
if (( $# == 1 )) && [[ "$1" == --prepare-only ]]; then
  kind=Prep
elif (( $# )); then
  stop '不支持额外启动参数。'
fi
# This optional local pointer names the player's existing Mac launcher.
# Never copy the plugin, alter its guard or choose injection settings here.
entry="$bin"
mt=''
if [[ -e "$base/mt-entry.txt" || -L "$base/mt-entry.txt" ]]; then
  [[ -f "$base/mt-entry.txt" && ! -L "$base/mt-entry.txt" ]] || stop '多线程入口配置无效。'
  folder=$(<"$base/mt-entry.txt")
  [[ "$folder" =~ '^Stellaris-M2Pro\.[[:alnum:]]{8}$' ]] || stop '多线程入口目录名不匹配。'
  mt="$game/$folder"
  entry="$mt/launch"
  [[ -d "$mt" && ! -L "$mt" && -f "$entry" && -x "$entry" && ! -L "$entry" &&
     -d "$mt/Logs" && ! -L "$mt/Logs" && -f "$mt/Engine/libstellaris_mt.dylib" &&
     ! -L "$mt/Engine" && ! -L "$mt/Engine/libstellaris_mt.dylib" ]] || stop '缺少已安装的多线程入口或库。'
  [[ -d "$mt/six.pending" && ! -L "$mt/six.pending" ]] || stop '当前测试只使用已有保护下的保守模式，请核对启动器。'
  print '请求现有多线程启动器的保守模式。具体以本轮加载记录为准。'
fi
if [[ -f "$base/profile/mod/sihai_collection_462/common/prescripted_flags/sihai_test85.txt" ]]; then
  rank=准将
  if [[ -f "$base/profile/mod/sihai_collection_462/events/sihai_observe160.txt" ]]; then rank=上将; fi
  print "本轮预设只供新局。选择地球联合国、小型 400 星、${rank}、高侵略、非铁人，中期 2225、末期 2250。"
  print '请核对 12 个 AI、0 个高级、1 个失落帝国、1 个掠夺者和前太空文明 2 倍。开局暂停输入 observe，运行到第 5 天左右再暂停。'
elif [[ -f "$base/profile/mod/sihai_local80/common/prescripted_flags/sihai_test85.txt" ]]; then
  print '本轮预设只供新局。选择地球联合国、小型 400 星、准将、高侵略、非铁人，中期 2225、末期 2250。请核对 12 个 AI、2 个高级、前太空文明 2 倍。'
  print '复测首日观察时，2200.01.01 输入 observe。第 5 天暂停，核对开局授权、登记和阵容。'
fi
if [[ "$kind" == Test ]] && /usr/bin/pgrep -x stellaris >/dev/null; then stop '已有游戏进程，请勿重复启动。'; fi
trial=$(/usr/bin/mktemp -d "$runs/$kind.XXXXXXXX")
/bin/cp -R "$base/profile" "$trial/user"
/bin/cp "$base/settings.txt" "$trial/user/settings.txt"
[[ -d "$trial/user/mod" && -f "$trial/user/dlc_load.json" && ! -L "$trial/user" ]] || stop '未能准备隔离目录。'
# Only seed the dedicated new-game observer, never a player profile. Do
# not duplicate an existing block or silently replace another test case.
if [[ -f "$trial/user/mod/sihai_collection_462/events/sihai_observe163.txt" &&
      -f "$trial/user/mod/sihai_collection_462/common/prescripted_flags/sihai_test85.txt" ]]; then
  config="$trial/user/settings.txt"
  [[ -f "$config" && ! -L "$config" ]] || stop '隔离设置无效。'
  if /usr/bin/grep -Eq '^[[:space:]]*galaxy_config_sp[[:space:]]*=' "$config"; then
    print '已保留本次测试的星系配置。请在新游戏界面核对难度，进局后再查实际档位。'
  else
    printf '\r\ngalaxy_config_sp=\r\n{\r\n\tmid_game_start=25\r\n\tend_game_start=50\r\n\taggressiveness=high\r\n\tdifficulty=admiral\r\n}\r\n' >> "$config"
    print '本次新局预设上将。请在游戏界面确认，进入新局后先暂停并核对实际档位。'
  fi
fi
if [[ "$kind" == Prep ]]; then
  print -- "仅准备文件，未启动游戏。目录 $trial"
  exit 0
fi

cd "$game"
print -- "四海 AI 1.1.0 合集隔离测试\n记录保存在 $trial\n只用「新游戏」，不要点「继续」或「载入」。隔离配置仍可能列出原有存档。到主菜单请先双击同目录的「查看测试结果」。保留本窗口，游戏内从菜单退出。"
/bin/date > "$trial/start.txt"
if [[ -n "$mt" ]]; then
  print 'distance-only' > "$trial/requested-mt.txt"
fi
"$entry" -userdir="$trial/user" -windowed >"$trial/stdout" 2>"$trial/stderr" &
entrypid=$!
print -- "$entrypid" > "$trial/entry-pid"
mtstatus=''
if [[ -z "$mt" ]]; then
  print -- "$entrypid" > "$trial/pid"
  print -- "本轮游戏 PID $entrypid，游戏本体直启。"
else
  print -- "启动器 PID $entrypid，等待核实游戏及插件。"
  for ((attempt=0;attempt<45;attempt++)); do
    if ! /bin/ps -p "$entrypid" -o pid= >/dev/null; then break; fi
    if [[ -z "$mtstatus" ]]; then
      for record in "$mt"/Logs/steam.????????/status.txt(.Nom[1,5]); do
        [[ "$record" -nt "$trial/start.txt" && ! -L "$record:h" ]] || continue
        if /usr/bin/grep -Fxq "entry_pid=$entrypid arch=arm64" "$record"; then
          mtstatus="$record"
          break
        fi
      done
    fi
    if [[ -n "$mtstatus" ]]; then
      if /usr/bin/grep -q '^mode=vanilla ' "$mtstatus"; then break; fi
      child=$(/usr/bin/awk '/^mode=distance-only pid=[0-9]+ matrix=6 ai=0 scheduler=0 threads_from_parent=0$/ {sub(/^pid=/,"",$2);print $2}' "$mtstatus")
      if [[ "$child" == <-> && -f "$mtstatus:h/plugin.log" &&
            "$(/bin/ps -p "$child" -o ppid= | /usr/bin/tr -d ' ')" == "$entrypid" &&
            "$(/bin/ps -p "$child" -o comm=)" == "$bin" &&
            "$(/bin/ps -ww -p "$child" -o args=)" == *"-userdir=$trial/user "* ]]; then
        if /usr/bin/grep -Eq 'INIT +Stellaris v4\.6\.2 \(9281\) arm64 verified' "$mtstatus:h/plugin.log" &&
           /usr/bin/grep -Eq 'MODULE opt_mac_distmatrix +enabled=1 installed=1 hooks_ok=1 hooks_failed=0 .*p_threads=6,' "$mtstatus:h/plugin.log" &&
           /usr/bin/grep -Eq 'READY +modules_installed=1/6 detours=1 patches=0 ' "$mtstatus:h/plugin.log" &&
           /usr/sbin/lsof -nP -a -p "$child" -d txt -Fn | /usr/bin/grep -Fxq "n$mt/Engine/libstellaris_mt.dylib"; then
          print -- "$child" > "$trial/pid"
          print 'distance-only threads=6' > "$trial/loaded-mt.txt"
          print -- "游戏 PID $child，已核验多线程距离矩阵，6 线程。"
          break
        fi
      fi
    fi
    /bin/sleep 1
  done
  if [[ ! -s "$trial/loaded-mt.txt" ]]; then
    print '未确认本轮多线程加载。请从主菜单退出，不计入多线程测试。'
  fi
fi
rc=0
wait "$entrypid" || rc=$?
print -- "$rc" > "$trial/entry-exit.txt"
if [[ -z "$mt" ]]; then
  print -- "$rc" > "$trial/exit.txt"
elif [[ -n "$mtstatus" && -s "$trial/loaded-mt.txt" ]] &&
     /usr/bin/grep -Fxq "exit=$rc" "$mtstatus"; then
  print -- "$rc" > "$trial/exit.txt"
  if [[ "$rc" == 0 ]] && /usr/bin/grep -Fxq 'verified=arm64-distance6-hook1-clean-exit' "$mtstatus"; then
    print 'distance-only clean' > "$trial/verified-mt.txt"
  fi
fi
if [[ -s "$trial/exit.txt" ]]; then
  /bin/date >> "$trial/exit.txt"
  print -- "游戏进程退出码 $rc"
else
  print -- "入口返回 $rc，游戏进程退出状态未核实。"
fi
/bin/zsh -f "$base/查看测试结果.command" "$trial" || true
exit "$rc"
