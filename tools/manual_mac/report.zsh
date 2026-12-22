#!/bin/zsh -f
# Only inspect the selected local test. No game or Steam commands.
set -eu
base="${0:A:h}"
runs="${base:h}/SihaiAI_0804_Runs"
[[ ! -L "$runs" ]] || { print '未读取链接目录。'; exit 1; }
trials=("$runs"/Test.????????(/Nom))
# Original path used before separating the userdir from the Finder folder.
if (( ! ${#trials} )); then trials=("$base"/Test.????????(/Nom)); fi
(( ${#trials} )) || { print '尚无测试。'; exit 1; }
trial="${1:-$trials[1]}"
[[ ( "${trial:h}" = "$runs" || "${trial:h}" = "$base" ) && "${trial:t}" = Test.???????? && ! -L "$trial" ]] || exit 1
logs="$trial/user/logs"
print -- "本轮记录 $trial"
ended=0
result=0
if [[ -s "$trial/exit.txt" ]]; then
  ended=1
  rc=$(/usr/bin/head -1 "$trial/exit.txt")
  print -- "游戏进程已结束，退出码 $rc。"
  if [[ "$rc" != 0 ]]; then
    result=1
    print '异常退出，停止本轮测试。请保留本轮记录。'
  fi
else
  print '尚无退出记录。'
fi
if [[ -f "$trial/stderr" ]] && /usr/bin/grep -F 'Failed to mount ' "$trial/stderr" | /usr/bin/grep -q ' with error not found'; then
  print '发现路径挂载失败，请核对本轮 stderr。'
  result=1
fi
for name in game error setup; do
  if [[ ! -f "$logs/$name.log" ]]; then
    if (( ended )); then
      print '本轮游戏日志不完整，无法确认模组加载。'
    else
      print '尚未取得完整游戏日志，无法确认模组加载。'
    fi
    exit 1
  fi
done
if /usr/bin/grep -qE '\. SIHAI NATIVE RESUME [0-9.]+' "$logs/game.log"; then
  print '本次进程曾载入旧局，以下统计不作独立新局验收。不要覆盖旧档。'
  result=1
fi
/usr/bin/awk -v ended="$ended" '
/\[dlc.cpp:1847\]: Could not find files for mod: .*\/workshop\/content\/281990\/[0-9]+[[:space:]]*$/ { w++; next }
NF { if (++n<=3) print substr($0,1,250) }
END {
  printf "工坊路径提示 %d 行，其他错误日志 %d 行。\n",w,n
  if(n && !ended) print "请从菜单退出，不进新局。"
  else if(w && !n) print "仍有工坊路径提示，保留原日志核查，不计为零报错。"
  else if(!n) print "截至目前无错误日志。"
  if(n || w) exit 1
}' "$logs/error.log" || result=1
/usr/bin/awk '
/tag = sihai45_online / { core=1 }
/tag = stellarai_diplomatic_capacity / { stellar=1 }
/tag = cco_support_logistics_low / { cco=1 }
END {
  printf "静态修正注册（1 表示有记录）  四海 %d，Stellar %d，CCO %d。\n",core,stellar,cco
  if(!(core && stellar && cco)) { print "尚未确认三项注册，请先不要进局。"; exit 1 }
}' "$logs/setup.log" || result=1
/usr/bin/awk '
/\[[0-9]+\.[0-9]+\.[0-9]+\] Log effect, .*\. SIHAI[0-9]* / {
  sub(/\r$/, "")
  match($0, /\[[0-9]+\.[0-9]+\.[0-9]+\] Log effect,/)
  day=substr($0,RSTART+1,RLENGTH-1); sub(/\].*/, "", day)
  if (/\. SIHAI (START |NATIVE RESUME )/) {
    start=draw=cast=plan=expose=queue=vote=stellar=ver=dpe=veto=cancelled=reversed=fork=clash=0
    master=""
    segment++
    start=($0 ~ /\. SIHAI START 0\.80\.4 single player$/)
    registerAI=(start && day==regDay && segment==1)
  }
  if (/\. SIHAI REGISTER 0\.80\.4 first eligible AI$/) { registerAI=1; regDay=day }
  if (!segment) next
  last=day
  if (/\. SIHAI MASTER /) master=day
  if (/\. SIHAI83 TRANSIT new pledge blocked$/) veto++
  if (/\. SIHAI79 PARTNER observed matching cancelled$/) cancelled++
  if (/\. SIHAI VASSALS80 amendment reversed$/) reversed++
  if (/\. SIHAI80 CAST new game draw completed$/) draw++
  if (/\. SIHAI80 CAST assigned$/) cast++
  if (/\. SIHAI84 VER domestic priority considered$/) fork++
  if (/\. SIHAI84 DPE interspecies crisis observed$/) clash++
  if (/\. SIHAI80 MASK preparation window opened$/) plan++
  if (/\. SIHAI MASK80 preparations exposed$/) expose++
  if (/\. SIHAI80 RATIFY democracy queued 75d$/) queue++
  if (/\. SIHAI80 RATIFY democracy approved after review$/) vote++
  if (/\. SIHAI79 STELLAR planning active /) stellar++
  if (/\. SIHAI VASSALS80 verified clause for 180 days$/) ver++
  if (/\. SIHAI79 DPE domestic shock /) dpe++
}
END {
  if (!segment) { print "未记录四海开局或读档，尚无局内行为证据。"; exit }
  printf "最近一局，最后四海记录 %s，最后主状态记录 %s。\n",last,(master ? master : "无")
  printf "本版新局 %d，首个 AI 登记 %d，民主复议排队 %d、批准 %d。\n",start,registerAI,queue,vote
  printf "Stellar 启用或恢复 %d，政治冲击 %d，附庸改约后 90 天核验 %d。\n",stellar,dpe,ver
  printf "拒绝新通行承诺 %d，关联伙伴调查取消 %d，附庸复核撤销 %d。\n",veto,cancelled,reversed
  printf "附庸政局自主评估 %d，严重族群冲突 %d。\n",fork,clash
  printf "抽签完成 %d，选中 %d，秘密备战计划 %d，曝光 %d。\n",draw,cast,plan,expose
  if (!(start && registerAI && draw==1)) print "未确认本版新局的登记和抽签，暂不要切观察者。"
  print "按最近一局日志计数。零次可能尚未触发，计划不代表已造舰。"
}' "$logs/game.log"
exit "$result"
