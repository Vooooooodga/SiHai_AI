#!/bin/zsh -f
set -eu
base="${0:A:h}"
trials=("$base"/Test.*(/Nom))
(( ${#trials} )) || { print '尚无测试。'; exit 1; }
trial="${1:-$trials[1]}"
[[ "${trial:h}" = "$base" && "${trial:t}" = Test.* && ! -L "$trial" ]] || exit 1
logs="$trial/user/logs"
print -- "本轮记录 $trial"
if [[ -f "$trial/exit.txt" ]]; then
  print -- "退出码 $(/usr/bin/head -1 "$trial/exit.txt")"
else
  print '尚未记录进程退出。'
fi
for name in game error setup; do
  [[ -f "$logs/$name.log" ]] || { print '记录不完整。加载中请稍后查看。'; exit 1; }
done
/usr/bin/awk '
/\[dlc.cpp:1847\]: Could not find files for mod:/ { w++; next }
NF { if (++n<=3) print substr($0,1,250) }
END {
  printf "工坊路径提示 %d 行，其他错误日志 %d 行。\n",w,n
  if(n) print "请从菜单退出，不进新局。"
  else if(w) print "仍有工坊路径提示，保留原日志核查，不计为零报错。"
  else print "截至目前无错误日志。"
}' "$logs/error.log"
/usr/bin/awk '
/SIHAI START 0\.80\.2 single player/ { start++ }
/SIHAI80 CAST new game draw completed/ { draw++ }
/SIHAI80 CAST assigned/ { cast++ }
/SIHAI80 MASK preparation window opened/ { plan++ }
/SIHAI MASK80 preparations exposed/ { expose++ }
/SIHAI80 RATIFY democracy queued 75d/ { queue++ }
/SIHAI80 RATIFY democracy approved after review/ { vote++ }
/SIHAI79 STELLAR planning active/ { stellar++ }
/SIHAI VASSALS80 verified clause for 180 days/ { ver++ }
/SIHAI79 DPE domestic shock/ { dpe++ }
END {
  printf "新局 %d，民主复议排队 %d、批准 %d。\n",start,queue,vote
  printf "Stellar 接管记录 %d，政治冲击 %d，附庸履约 %d。\n",stellar,dpe,ver
  printf "抽签完成 %d，选中 %d，秘密备战计划 %d，曝光 %d。\n",draw,cast,plan,expose
}' "$logs/game.log"
print '这是当前日志条数。零次可能是尚未触发，备战计划不代表已造舰。'
