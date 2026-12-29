#!/bin/zsh -f
# Only inspect the selected local test. No game or Steam commands.
set -eu
base="${0:A:h}"
runs="${base:h}/SihaiAI_110_Runs"
[[ ! -L "$runs" ]] || { print '未读取链接目录。'; exit 1; }
trials=("$runs"/(Test|MTTest).????????(/Nom))
# Original path used before separating the userdir from the Finder folder.
if (( ! ${#trials} )); then trials=("$base"/(Test|MTTest).????????(/Nom)); fi
(( ${#trials} )) || { print '尚无测试。'; exit 1; }
trial="${1:-$trials[1]}"
[[ ( "${trial:h}" = "$runs" || "${trial:h}" = "$base" ) && "${trial:t}" = (Test|MTTest).???????? && ! -L "$trial" ]] || exit 1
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
if [[ -e "$trial/requested-mt.txt" ]]; then
  if [[ -f "$trial/loaded-mt.txt" ]] && /usr/bin/grep -Fxq 'distance-only threads=6' "$trial/loaded-mt.txt"; then
    print '仅启用了距离矩阵优化，使用 6 线程。'
  else
    print '多线程加载未确认。'
    result=1
  fi
  if [[ -s "$trial/entry-exit.txt" ]]; then
    if [[ -f "$trial/verified-mt.txt" ]] && /usr/bin/grep -Fxq 'distance-only clean' "$trial/verified-mt.txt"; then
      print '多线程启动器确认正常收尾。'
    else
      print '启动器已退出，未能核实多线程正常收尾。'
      result=1
    fi
  fi
fi
if [[ -s "$trial/plugin.log" && ! -L "$trial/plugin.log" ]]; then
  /usr/bin/awk '
    /MODULE opt_mac_/ {
      if ($0 !~ /installed=1 / || $0 !~ /hooks_failed=0 /) next
      if (/opt_mac_ai / && /bypassdist=0.*lpt=0 opinion_tlv=0 bpcache=0/) trial=1
      sub(/^.*MODULE opt_mac_/,""); sub(/ .*/,"")
      modules=modules " " $0
    }
    /READY +modules_installed=/ { split($0,a,"modules_installed="); split(a[2],b," "); count=b[1] }
    /MAC_DISTMATRIX .*threads=/ { split($0,a,"threads="); threads=int(a[2]) }
    END {
      if (count) print "插件报告加载模块", count, "其中无安装错误的模块为" modules
      if (threads) print "距离矩阵实测使用",threads,"线程。该值只描述距离计算。"
      if (trial) print "AI 模块的四项性能优化均未启用。"
    }' "$trial/plugin.log"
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
else
  # Compare only consecutive January 1 samples. Exclude the initial menu
  # and setup interval. Do not estimate a missing date from a later event.
  /usr/bin/awk '
    /^\[[0-9:]+\].*: \[22[0-9][0-9]\.0?1\.0?1\] Log effect/ {
      split(substr($0,2,8),t,":")
      stamp=t[1]*3600+t[2]*60+t[3]
      sub(/^.*: \[22/,"22")
      year=substr($0,1,4)+0
      if (year<last) rollback=1
      if (year<2201 || year==last) next
      if (last && year==last+1) {
        delta=(stamp-thenStamp+86400)%86400
        i=int((last-2201)/10)
        amount[i]+=delta; samples[i]++
      }
      last=year; thenStamp=stamp
    }
    END {
      if (rollback || last<2202) exit
      for (i=0;i<10;i++) if (samples[i]) {
        first=2201+10*i
        end=(last<first+10?last:first+10)
        printf "%d 至 %d 年初，%d 个完整年份平均每年 %.1f 秒，含暂停和后台负载。\n",first,end,samples[i],amount[i]/samples[i]
      }
    }' "$logs/game.log"
fi
# Some engine messages are concatenated without a line break. Count headers
# separately from nonempty lines. Do not hide a mixed line as a path warning.
/usr/bin/awk -v ended="$ended" '
{
  sub(/\r$/, "")
  buf=$0
  headers=gsub(/\[[0-9][0-9]:[0-9][0-9]:[0-9][0-9]\]\[/,"",buf)
  if (headers==1 && /^\[[0-9:]+\]\[dlc\.cpp:1847\]: Could not find files for mod: .*\/workshop\/content\/281990\/[0-9]+[[:space:]]*$/) { w++; next }
  diagnostic+=headers
  # The country diagnostic can repeat the component failure. Keep both raw
  # entries above, but only group the row that states the hull and component.
  if (headers==1 && /\[component\.cpp:[0-9]+\]: Country .+ cannot build any component in the component set [a-zA-Z0-9_]+ for design Temp .+ and size [a-zA-Z0-9_]+$/) {
    part=$0
    sub(/^.* cannot build any component in the component set /,"",part)
    sub(/ for design Temp .*/,"",part)
    hull=$NF
    key=hull " / " part
    if (!design[key]++) first[key]=substr($0,2,8)
    last[key]=substr($0,2,8)
  }
}
NF { if (++n<=3) print substr($0,1,250) }
END {
  printf "工坊路径提示 %d 行，其他错误日志 %d 个带时间戳的条目，共 %d 个非空行。\n",w,diagnostic,n
  for (key in design)
    printf "临时设计缺部件 %s，报告 %d 次，首次 %s，末次 %s（本机时钟）。\n",key,design[key],first[key],last[key]
  if(n && !ended) print "加载报错时不要开局。局中孤立错误先记录，持续刷错或卡死时停止测试。"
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
/\[[0-9]+\.[0-9]+\.[0-9]+\] Log effect, .*\. SIHAI[0-9]* / || /\[[0-9]+\.[0-9]+\.[0-9]+\] Log trigger, .*\. SIHAI((97|155|166|197) READ|166 (WEIGH|BID)|199 EXEMPT) / {
  sub(/\r$/, "")
  match($0, /\[[0-9]+\.[0-9]+\.[0-9]+\] Log (effect|trigger),/)
  day=substr($0,RSTART+1,RLENGTH-1); sub(/\].*/, "", day)
  if (/\. SIHAI (START |NATIVE RESUME )/) {
    intake81=clear81=regime81=eligible81=evidence81=links81=defer81=busy81=0
    readBudget155=readPatrol159=readPorts159=readFront155=readRatio155=readMin155=paidPartial155=paidMissing155=0
    start=draw=cast=plan=expose=queue=vote=stellar=ver=dpe=veto=cancelled=reversed=fork=clash=0
    peer81=withdraw81=review81=running81=0
    waitEnd=released=resumed=closedCase=withdrawn=0
    seen103=claim103=0
    first106=trade106=science106=abort106=lost106=fleet106=0
    claim107=treaty107=intel107=power107=other107=pass107=0
    earlyStart=($0 ~ /\. SIHAI START / && day ~ /^2200\./)
    earlyLab=earlyHome=earlyEdge=earlyExchange=earlyUnset=earlyResearch=earlyFrontier=0
    pickLab=pickHome=pickEdge=pickExchange=earlySigned=earlyApproved=earlyInvalid=aidInvalid=0
    pref113=reserve113=empty113=compatible121=0
    path116=fleet116=pacts116=0
    grant112=aid112=edge112=nemesis115=0
    state113=front113=rest113=security114=treaties114=market114=current114=neutral114=excluded114=0
    blocked111=raid111=raidEmpty111=aid111=aidEmpty111=0
    refused110=obs0x0=obs0x1=obs0x2=obs1x0=obs1x1=obs1x2=obs1x3=obs2x0=obs2x1=obs2x2=obs2x3=obs2x4=obs2x5=obs2x6=obs2x7=obs2x8=obs3x0=obs3x1=obs3x2=0
    state105=hold105=inputs105=deficit105=runway105=project105=rival105=0
    request103=start103=current103=unknown103=defer103=passive89=0
    hold99=decline99=missing99=ready99=lost99=changed99=stop99=bound99=0
    peer104=self104=neither104=present104=absent104=0
    bids100=paired100=displaced102=lost100=noted100=open100=void100=0
    staffed=requests=readyNow=partnerEnd=0
    target81=caution81=report81=0
    masked81=yield81=navy81=income81=energy81=material81=0
    edgePost=obsoletePost=readyPost=blockedPost=absentPost=0
    objectives=ships=bound=wins=losses=launch81=held81=resume81=stop81=expired81=0
    wait980=wait981=wait982=wait983=wait984=wait985=0
    maskIntent=watch990=watch991=watch992=watch993=watch994=watch995=0
    master=""
    created=proposed=partnerStart=unclear=gapCheck=freshReport=stillUnknown=deferred=matchEnd=legacyEnd=0
    nominate=matchFirst=matchFinish=otherFinish=matchedPeace=entered=urgent=edgeScored=0
    scheduled=small=commodore=admiral=grandAdmiral=normal=roster=shadow=crime=subj=fed=hive=machine=probe=blocked=baseline=review=pacts=empty=0
    ports160=patrol160=keep160=delivered160=raised160=0
    segment++
    edition=""
    observedLevel=""
    conflictingLevel=0
    prep130=follow130=seen130=miss130=rest130=terms130=mail130=reply130=invite130=0
    war131=review131=locked131=expired131=grants131=0
    for (k132 in note132) delete note132[k132]
    row195=starts195=window195=0
    for (k137 in refit137) delete refit137[k137]
    for (key131 in checks131) delete checks131[key131]
    start=($0 ~ /\. SIHAI START 1\.1\.0 single player$/)
    registerAI=(start && day==regDay && segment==1)
  }
  if (/\. SIHAI COLLECTION [0-9.]+ RC[0-9]+$/) {
    edition=$0
    sub(/^.*\. SIHAI COLLECTION /,"",edition)
  }
  if (match($0,/\. SIHAI RULES [0-6] /)) {
    digit=substr($0,RSTART+RLENGTH-2,1)
    if (length(observedLevel) && observedLevel!=digit) conflictingLevel=1
    observedLevel=digit
  }
  if (/\. SIHAI147 OBS ready$/) note132["obs147"]++
  if (/\. SIHAI162 OBS ready$/) note132["obs162"]++
  if (/\. SIHAI162 VIEW tier /) note132["view162"]++
  if (/\. SIHAI162 YEAR baseline /) note132["year162"]++
  if (/\. SIHAI147 PAIR claim /) note132["claim147"]++
  if (/\. SIHAI147 PAIR (proxy|total|conquest|other) /) note132["war147"]++
  if (/\. SIHAI REGISTER 1\.1\.0 first eligible AI$/) { registerAI=1; regDay=day }
  if (/\. SIHAI130 PREP (observe|contest) /) prep130++
  if (/\. SIHAI130 FOLLOW selected /) follow130++
  if (/\. SIHAI130 FOLLOW public_only /) note132["public_only"]++
  if (/\. SIHAI140 TIGHT (market|wait|ineligible|consumed)( |$)/) {
    k140=$0
    sub(/^.*\. SIHAI140 TIGHT /,"",k140)
    sub(/ .*/,"",k140)
    note132["tight " k140]++
  }
  if (/\. SIHAI130 CLAIM observed /) seen130++
  if (/\. SIHAI130 WINDOW unmatched /) miss130++
  if (/\. SIHAI130 RETRY (fleet|treaties) confirmed /) {
    pair130=$0
    sub(/^.*\. SIHAI130 RETRY (fleet|treaties) confirmed /,"",pair130)
    if (split(pair130,peers130," / ")==2 && peers130[1]!=peers130[2] &&
        length(peers130[1]) && length(peers130[2]) &&
        peers130[1] !~ /^(不明帝国|Unknown Empire|<gone>)$/ && peers130[2] !~ /^(不明帝国|Unknown Empire|<gone>)$/ &&
        pair130 !~ /[][]/ && peers130[1] !~ /^ | $/ && peers130[2] !~ /^ | $/) rest130++
    else note132["retryLegacy"]++
  }
  else if (/\. SIHAI130 RETRY_MISSING /) note132["retryMissing"]++
  else if (/\. SIHAI130 RETRY/ && !/\. SIHAI130 RETRY cancelled_(fleet|treaties) /) note132["retryLegacy"]++
  if (/\. SIHAI130 TERMS current /) terms130++
  if (/\. SIHAI BORDER130 delivered /) mail130++
  if (/\. SIHAI BORDER130 reply /) reply130++
  if (/\. SIHAI BORDER130 invitation delivered/) invite130++
  if (/\. SIHAI WAR (strategic review requested|local change reviewed) /) war131++
  if (/\. SIHAI ARSENAL evidence review queued /) review131++
  if (/\. SIHAI ARSENAL decision lapsed /) expired131++
  if (/\. SIHAI ARSENAL policy [a-z_]+ locked /) locked131++
  if (/\. SIHAI (PASS opened|ACCORD own border open)$/) grants131++
  if (/\. SIHAI131 (PROBE d(30|120|225)|REFIT) [a-z_]+ country=/) {
    key131 = $0
    sub(/ country=.*/, "", key131)
    sub(/^.*\. SIHAI131 /, "", key131)
    checks131[key131]++
  }
  if (!segment) next
  if (/Log effect, .*\. SIHAI199 HULL completed country=./) note132["hulls199"]++
  if (/Log effect, .*\. SIHAI199 REFRESH (requested|expired|ineligible|priority) country=[^=]+$/ ||
      /Log trigger, .*\. SIHAI199 EXEMPT (ordinary|machine|militant) country=[^=]+$/) {
    actor199=$0
    sub(/^.*\. SIHAI199 /,"",actor199)
    action199=actor199
    sub(/ country=.*/,"",action199)
    sub(/^.* country=/,"",actor199)
    if (action199 ~ /^EXEMPT /) action199="EXEMPT"
    if (actor199 !~ /[][]/ && actor199 !~ /^(Unknown Empire|不明帝国|<gone>)$/ &&
        !note132["seen199 " action199 SUBSEP day SUBSEP actor199]++) {
      note132["count199 " action199]++
      note132["has199"]=1
    }
  }
  if (/Log effect, .*\. SIHAI197 (MISS|RETRY) (alloys|food|minerals) country=[^=]+$/ ||
      /Log effect, .*\. SIHAI197 INTERRUPT (pause|priority|refresh|final|material|baseline) country=[^=]+$/ ||
      /Log trigger, .*\. SIHAI197 READ (alloys|food|minerals) country=[^=]+$/) {
    actor197=$0
    sub(/^.*\. SIHAI197 /,"",actor197)
    action197=substr(actor197,1,index(actor197," ")-1)
    if (action197=="INTERRUPT") {
      sub(/^INTERRUPT /,"",actor197)
      action197=substr(actor197,1,index(actor197," ")-1)
    }
    sub(/^.* country=/,"",actor197)
    if (actor197 !~ /[][]/ && actor197 !~ /^(Unknown Empire|不明帝国|<gone>)$/ &&
        !note132["seen197 " action197 SUBSEP day SUBSEP actor197]++)
      note132["count197 " action197]++
  }
  # Preserve adjacency across all recognized campaign records. Only
  # materialize the short receipt window following a reserve purchase.
  row195++
  if (/Log effect, .*\. SIHAI142 NAVY reason reserve( country=.+)?$/) {
    starts195++
    note132["start195 " starts195]=row195
    window195=row195+6
  }
  if (row195<=window195 || /\. SIHAI195 LOT /) {
    text195=$0
    sub(/^.*\] Log (effect|trigger), .*\.[ ]SIHAI/,"SIHAI",text195)
    note132["row195 " row195]=text195
    note132["date195 " row195]=day
    if (text195 ~ /^SIHAI195 LOT /) {
      sub(/^SIHAI195 LOT [a-z_]+ country=/,"",text195)
      note132["seen195 " day SUBSEP text195]++
      note132["lots195"]++
    }
  }
  if (/\. SIHAI134 MINE / || /\. SIHAI JOURNAL field /) {
    k132=$0
    sub(/^.*\. SIHAI(134| JOURNAL) /,"",k132)
    note132[k132]++
  }
  if (/\. SIHAI134 WAR subject bound /) note132["subBound"]++
  if (/\. SIHAI137 DEFER [a-z_]+ country=/) {
    key137=$0
    sub(/^.*\. SIHAI137 DEFER /,"",key137)
    sub(/ country=.*/,"",key137)
    checks131["战后暂缓首项 " key137]++
  }
  if (/\. SIHAI137 REFIT (build|upgrade) (food|alloys) (eligible|signal_closed|budget_closed)$/)
    refit137[$(NF-2) " " $(NF-1) " " $NF]++
  if (/\. SIHAI139 FOOD basic$/) note132["food139"]++
  if (/\. SIHAI149 NAVY (muster|truce) (gated|other|overlap|additional|inconsistent) (base|factor) country=.+$/) {
    n149=$0
    sub(/^.*\. SIHAI149 NAVY /,"",n149)
    split(n149,k149," ")
    key149="navy149 " k149[1] " "
    note132[key149 "samples"]++
    note132[key149 k149[2]]++
    if ((k149[2]=="overlap" || k149[2]=="additional") && k149[3]=="factor") note132[key149 "factor"]++
  }
  if (/\. SIHAI ARM own launch during watch /) note132["navy149 truce launch"]++
  if (/\. SIHAI149 NAVY refresh truce country=./) note132["navy149 truce refresh"]++
  if (/\. SIHAI157 MUSTER (ordinary|machine|militant) country=./) note132["muster157"]++
  if (/\. SIHAI155 READ (intel|commit|refit)_[a-z0-9_]+ country=./) readBudget155++
  if (/\. SIHAI155 READ patrol_(alloys|minerals|food|food_base) country=./) readPatrol159++
  if (/\. SIHAI155 READ ports_alloys country=./) readPorts159++
  if (/Log trigger, .*\. SIHAI155 READ front_(alloys|minerals|food|food_war) country=./) readFront155++
  if (/\. SIHAI155 READ share_[a-z0-9_]+ country=./) readRatio155++
  if (/Log trigger, .*\. SIHAI166 (WEIGH|BID (security|inquiry)) country=[^=]+ target=[^=]+$/ ||
      /Log effect, .*\. SIHAI166 DRY country=[^=]+ target=[^=]+$/) {
    pair166=$0
    sub(/^.*\. SIHAI166 /,"",pair166)
    action166=pair166
    sub(/ country=.*/,"",action166)
    sub(/^[^=]+=/,"",pair166)
    if (split(pair166,peers166," target=")==2 && peers166[1]!=peers166[2] &&
        length(peers166[1]) && length(peers166[2]) &&
        peers166[1] !~ /^(不明帝国|Unknown Empire|<gone>)$/ && peers166[2] !~ /^(不明帝国|Unknown Empire|<gone>)$/ &&
        pair166 !~ /[][]/ && peers166[1] !~ /^ | $/ && peers166[2] !~ /^ | $/) {
      key166=day SUBSEP pair166
      if (!note132["seen166 " action166 SUBSEP key166]++) note132[action166]++
      if (action166 ~ /^BID / && !note132["bid166 " key166]++) note132["bid166"]++
    }
  }
  if (/Log effect, .*\. SIHAI166 REVIEW [a-z_]+ country=.+ target=./) note132["review166"]++
  if (/Log effect, .*\. SIHAI166 SIGHT country=.+ target=./) note132["sight166"]++
  if (/Log effect, .*\. SIHAI166 ESCALATE country=.+ target=./) note132["escalate166"]++
  if (/Log effect, .*\. SIHAI166 LOOK reserved country=.+ target=./) note132["reserved193"]++
  if (/Log effect, .*\. SIHAI166 LOOK unknown country=.+ target=./) note132["unknown193"]++
  if (/Log effect, .*\. SIHAI166 LOOK incomparable country=.+ target=./) note132["incomparable193"]++
  if (/Log effect, .*\. SIHAI205 TREND country=.+ target=./) note132["trend205"]++
  if (/Log effect, .*\. SIHAI205 QUIET country=.+ target=./) note132["quiet205"]++
  if (/Log effect, .*\. SIHAI205 COMPARE country=.+ target=./) note132["compare205"]++
  if (/Log effect, .*\. SIHAI166 REUSE country=.+ target=./) note132["reuse166"]++
  if (/Log effect, .*\. SIHAI166 RETURN country=.+ target=./) note132["return166"]++
  if (/Log effect, .*\. SIHAI166 REBIND country=.+ target=./) note132["rebind166"]++
  if (/Log effect, .*\. SIHAI166 RENEW country=.+ target=./) note132["renew166"]++
  if (/Log effect, .*\. SIHAI166 CLUE contest country=.+ target=./) note132["contest166"]++
  if (/Log effect, .*\. SIHAI166 REVIEW horizon country=.+ target=./) note132["reviewHorizon166"]++
  if (/Log effect, .*\. SIHAI166 REVIEW rest country=.+ target=./) note132["reviewRest166"]++
  if (/Log effect, .*\. SIHAI166 REVIEW rest_horizon country=.+ target=./) note132["reviewRestHorizon166"]++
  if (/Log effect, .*\. SIHAI166 DEFER horizon country=./) note132["annualHorizon166"]++
  if (/Log effect, .*\. SIHAI166 RETAIN save country=./) note132["keepSave166"]++
  if (/Log effect, .*\. SIHAI166 RETAIN push country=./) note132["keepPush166"]++
  if (/Log effect, .*\. SIHAI166 REVIEW spacing country=.+ target=./) note132["spacing166"]++
  if (/Log effect, .*\. SIHAI166 CLEAR country=.+ target=./) note132["clear166"]++
  if (/Log effect, .*\. SIHAI166 REVIEW referred country=.+ target=./) note132["refer166"]++
  if (/Log effect, .*\. SIHAI166 REOPEN country=.+ target=./) note132["reopen166"]++
  if (/Log effect, .*\. SIHAI166 HANDOFF save country=.+ target=./) note132["save166"]++
  if (/Log effect, .*\. SIHAI166 HANDOFF push country=.+ target=./) note132["push166"]++
  if (/Log effect, .*\. SIHAI166 ANNUAL save country=.+ target=./) note132["annualSave166"]++
  if (/Log effect, .*\. SIHAI166 ANNUAL push country=.+ target=./) note132["annualPush166"]++
  if (/Log effect, .*\. SIHAI166 FOLLOW push country=.+ target=./) note132["follow166"]++
  if (/Log effect, .*\. SIHAI202 SELECT span country=.+ target=./) note132["span202"]++
  if (/Log effect, .*\. SIHAI202 SELECT refresh country=.+ target=./) note132["select210"]++
  if (/Log effect, .*\. SIHAI166 REVIEW refresh country=.+ target=./) note132["report210"]++
  if (/Log effect, .*\. SIHAI166 DEFER (frontier_)?refresh country=./) note132["defer210"]++
  if (/Log effect, .*\. SIHAI166 WAIT refresh country=./) note132["wait210"]++
  if (/Log effect, .*\. SIHAI166 FINAL refresh country=./) note132["final210"]++
  if (/Log effect, .*\. SIHAI166 (DEFER|REVIEW) ambiguous country=./) note132["ambiguous210"]++
  if (/Log effect, .*\. SIHAI204 CONFIRM response country=.+ target=./) note132["confirm204"]++
  if (/Log effect, .*\. SIHAI206 CHECK (reserved|unknown|incomparable|lapsed|blocked|retained|unconfirmed) country=.+ target=./) {
    outcome206=$0
    sub(/^.*\. SIHAI206 CHECK /,"",outcome206)
    sub(/ country=.*/,"",outcome206)
    note132["check206 " outcome206]++
    note132["check206"]++
  }
  if (/Log effect, .*\. SIHAI166 STOP material country=./) note132["material203"]++
  if (/Log effect, .*\. SIHAI166 FINAL (short|promote|refresh|priority|yard|income|state|paused|safety|motive|ineligible) country=./) {
    note132["final166"]++
    if (/\. SIHAI166 FINAL short /) note132["short166"]++
    if (/\. SIHAI166 FINAL promote /) note132["promote166"]++
  }
  if (/Log effect, .*\. SIHAI166 (DEFER|REVIEW) priority country=./) note132["defer166"]++
  if (/Log effect, .*\. SIHAI166 WAIT priority country=./) note132["wait166"]++
  if (/Log effect, .*\. SIHAI166 WAIT yard country=./) note132["waitYard166"]++
  if (/Log effect, .*\. SIHAI166 WAIT income country=./) note132["waitIncome166"]++
  if (/Log effect, .*\. SIHAI166 WAIT both country=./) note132["waitBoth166"]++
  if (/Log effect, .*\. SIHAI166 RESUME save country=./) note132["resumeSave166"]++
  if (/Log effect, .*\. SIHAI166 DEFER blocked country=./) note132["annualBlocked166"]++
  if (/\. SIHAI166 (WATCH|ALERT|PROBE|INQUIRY|SAVE|PUSH|END) country=./) {
    row166=$0
    sub(/^.*\. SIHAI166 /,"",row166)
    sub(/ country=.*/,"",row166)
    note132[row166]++
  }
  if (/\. SIHAI166 READ save country=./) note132["saveRead"]++
  if (/\. SIHAI166 READ push country=./) note132["pushRead"]++
  if (/\. SIHAI155 READ min_[a-z0-9_]+ (country=.|source=ship_minimum)/) readMin155++
  if (/\. SIHAI156 REFIT concurrent priority country=./) note132["parallel156"]++
  if (/\. SIHAI156 JOIN (delivery|already|unavailable|incompatible|interrupted|request|order|returned|unconfirmed) country=./) {
    j156=$0
    sub(/^.*\. SIHAI156 JOIN /,"",j156)
    sub(/ country=.*/,"",j156)
    note132["join156 " j156]++
    note132["join156"]++
  }
  if (/\. SIHAI152 REFIT paid_partial country=./) paidPartial155++
  if (/\. SIHAI152 REFIT paid_missing country=./) paidMissing155++
  if (/\. SIHAI149 PURCHASE (muster|truce|unbound) /) {
    s149=$0
    sub(/^.*\. SIHAI149 PURCHASE /,"",s149)
    split(s149,r149," ")
    note132["purchase149 " r149[1]]++
    note132["purchase149"]++
  }
  if (/\. SIHAI151 RELIEF [a-z0-9_]+ issuer=/) {
    relief151=$0
    sub(/^.*\. SIHAI151 RELIEF /,"",relief151)
    sub(/ .*/,"",relief151)
    note132["relief151 " relief151]++
    note132["relief151"]++
  }
  if (/\. SIHAI150 FRONTIER additional /) note132["frontier150 additional"]++
  if (/\. SIHAI150 FRONTIER existing /) note132["frontier150 existing"]++
  if (/\. SIHAI150 DELIVERY (muster|truce) (after_payment |no_receipt |uncertain |unbound$)/) {
    receipt150=$0
    sub(/^.*\. SIHAI150 DELIVERY /,"",receipt150)
    split(receipt150,parts150," ")
    note132["delivery150 " parts150[1]]++
    note132["delivery150 " parts150[1] " " parts150[2]]++
  }
  if (/\. SIHAI150 PREFLIGHT (before |preparing |paid_(alloys|minerals|food) |resumed |preempted |unready |invalid |unbound_(before|paid)$)/) {
    review150=$0
    sub(/^.*\. SIHAI150 PREFLIGHT /,"",review150)
    sub(/ .*/,"",review150)
    note132["preflight150 " review150]++
    note132["preflight150"]++
  }
  if (/\. SIHAI142 NAVY (refresh requested|reason (refit|muster|warning|truce|secret|alarm|intel|preflight|recovery|reserve)|reserve (reached|short|no_deal|no_snapshot)|blocked [a-z_]+|waiting (no_deal|no_snapshot)|(paid|unconfirmed) (food|minerals|alloys|unknown))( country=.*)?$/) {
    n142=$0
    sub(/^.*\. SIHAI142 NAVY /,"",n142)
    sub(/ country=.*/,"",n142)
    note132["navy142 " n142]++
    if (n142 ~ /^blocked /) note132["navy142 blocked"]++
    if (n142 ~ /^unconfirmed /) note132["navy142 unknown"]++
    note132["navy142"]++
  }
  if (/\. SIHAI143 NAVY (funded alloys|funded food|received) country=/) {
    n143=$0
    sub(/^.*\. SIHAI143 NAVY /,"",n143)
    sub(/ country=.*/,"",n143)
    note132["navy143 " n143]++
    note132["navy143"]++
  }
  if (/\. SIHAI141 REFIT (interrupted before decision|new loss after interruption|two losses|one of two at review|two at review|pair priority|partial in priority|two in priority|alternate yard) country=/) {
    r141=$0
    sub(/^.*\. SIHAI141 REFIT /,"",r141)
    sub(/ country=.*/,"",r141)
    note132["refit141 " r141]++
    note132["refit141"]++
  }
  if (/\. SIHAI141 STATION (blocked|no_witness|issued|new_part|unconfirmed) weapon=weapon_type_(energy|kinetic|explosive) country=/) {
    k141=$0
    sub(/^.*\. SIHAI141 STATION /,"",k141)
    sub(/ weapon=.*/,"",k141)
    note132["station141 " k141]++
    note132["station141"]++
  }
  if (/\. SIHAI139 REFIT (scheduled|admitted|exhausted|cancelled) country=/) {
    r139=$0
    sub(/^.*\. SIHAI139 REFIT /,"",r139)
    sub(/ country=.*/,"",r139)
    note132["retry_" r139]++
  }
  if (/\. SIHAI REFIT current launch still in service country=/) note132["serving137"]++
  if (/\. SIHAI REFIT no current launch in service country=/) note132["missing137"]++
  if (/\. SIHAI FRONT late launch cleared warning /) note132["late137"]++
  if (/\. SIHAI134 WAR subject won /) note132["subWon"]++
  if (/\. SIHAI134 WAR subject lost /) note132["subLost"]++
  if (/\. SIHAI130 RETRY cancelled_fleet /) note132["cancelFleet"]++
  if (/\. SIHAI130 RETRY cancelled_treaties /) note132["cancelTreaties"]++
  if (/\. SIHAI(130 WAR |132 (DISPATCH|OP) |133 MARKET )/) {
    k132=$0
    sub(/^.*\. SIHAI(130|132|133) /,"",k132)
    note132[k132]++
  }
  last=day
  if (/\. SIHAI109 AID war invalidated$/) aidInvalid++
  if (earlyStart && day ~ /^220[0-4]\./) {
    if (/\. SIHAI FRAME lab /) earlyLab++
    if (/\. SIHAI FRAME home /) earlyHome++
    if (/\. SIHAI FRAME edge /) earlyEdge++
    if (/\. SIHAI FRAME exchange /) earlyExchange++
    if (/\. SIHAI FRAME undecided /) earlyUnset++
    if (/\. SIHAI OPTION research /) earlyResearch++
    if (/\. SIHAI OPTION frontier /) earlyFrontier++
    if (/\. SIHAI44 SELECT lab /) pickLab++
    if (/\. SIHAI44 SELECT home /) pickHome++
    if (/\. SIHAI44 SELECT edge /) pickEdge++
    if (/\. SIHAI44 SELECT exchange /) pickExchange++
    if (/\. SIHAI73 PACT signed (commercial|research|non_aggression|defensive|migration)$/) earlySigned++
    if (/\. SIHAI80 RATIFY democracy approved after review$/) earlyApproved++
    if (/\. SIHAI118 RESULT hearing_democracy_approved_after_review .+ \/ .+$/) note132["earlyVote118"]++
    if (/\. SIHAI109 AID war invalidated$/) earlyInvalid++
  }
  if (/\. SIHAI106 ASSEMBLY mutual access observed$/) first106++
  if (/\. SIHAI106 ASSEMBLY retained trade and access$/) trade106++
  if (/\. SIHAI106 ASSEMBLY retained research and access$/) science106++
  if (/\. SIHAI118 GATE memory_trade_submit .+ \/ .+$/) note132["trade118"]++
  if (/\. SIHAI118 GATE memory_research_submit .+ \/ .+$/) note132["science118"]++
  if (/\. SIHAI118 RESULT hearing_democracy_approved_after_review .+ \/ .+$/) note132["vote118"]++
  if (/Log effect, .*\. SIHAI118 GATE eligible_(research|trade) .+ \/ .+$/) note132["eligible97"]++
  if (/Log trigger, .*\. SIHAI97 READ (research|trade) .+ \/ .+$/) note132["read97"]++
  if (/Log effect, .*\. SIHAI118 RESULT signed_(research|trade) .+ \/ .+$/) note132["signed97"]++
  if (/\. SIHAI106 ASSEMBLY interrupted$/) abort106++
  if (/\. SIHAI106 ASSEMBLY treaty lost$/) lost106++
  if (/\. SIHAI106 MASK existing fleet only$/) fleet106++
  if (/\. SIHAI108 CLAIM first candidate$/) obs0x0++
  if (/\. SIHAI108 CLAIM first accepted$/) obs0x1++
  if (/\. SIHAI108 CLAIM first observed$/) obs0x2++
  if (/\. SIHAI111 RAID blocked$/) blocked111++
  if (/\. SIHAI111 RAID populated$/) raid111++
  if (/\. SIHAI111 RAID empty_at_creation$/) raidEmpty111++
  if (/\. SIHAI111 AID populated$/) aid111++
  if (/\. SIHAI111 AID empty_at_creation$/) aidEmpty111++
  if (/\. SIHAI113 SLOT state$/) state113++
  if (/\. SIHAI113 SLOT front$/) front113++
  if (/\. SIHAI113 SLOT commitment or cooldown$/) rest113++
  if (/\. SIHAI116 CAST path affinity$/) path116++
  if (/\. SIHAI116 GAP fleet$/) fleet116++
  if (/\. SIHAI116 GAP pacts$/) pacts116++
  if (/\. SIHAI114 CONTEXT security$/) security114++
  if (/\. SIHAI114 CONTEXT claim_treaties$/) treaties114++
  if (/\. SIHAI114 CONTEXT market$/) market114++
  if (/\. SIHAI114 CONTEXT current$/) current114++
  if (/\. SIHAI114 CONTEXT neutral$/) neutral114++
  if (/\. SIHAI114 CONTEXT excluded$/) excluded114++
  if (/\. SIHAI115 NEMESIS hidden selection$/) nemesis115++
  if (/\. SIHAI112 NETWORK grant$/) grant112++
  if (/\. SIHAI112 AID reimbursement$/) aid112++
  if (/\. SIHAI112 OPENING feasible expansion$/) edge112++
  if (/\. SIHAI109 RAID created$/) obs1x0++
  if (/\. SIHAI109 RAID launched$/) obs1x1++
  if (/\. SIHAI109 RAID finished$/) obs1x2++
  if (/\. SIHAI109 RAID cancelled$/) obs1x3++
  if (/\. SIHAI109 AID created$/) obs2x0++
  if (/\. SIHAI109 AID unfunded early$/) obs2x1++
  if (/\. SIHAI109 AID unfunded late$/) obs2x2++
  if (/\. SIHAI109 AID funded low$/) obs2x3++
  if (/\. SIHAI109 AID funded mid$/) obs2x4++
  if (/\. SIHAI109 AID funded high$/) obs2x5++
  if (/\. SIHAI109 AID fleet$/) obs2x6++
  if (/\. SIHAI109 AID finished$/) obs2x7++
  if (/\. SIHAI109 AID cancelled$/) obs2x8++
  if (/\. SIHAI110 GUARD recent pressure$/) obs3x0++
  if (/\. SIHAI110 GUARD current incursion$/) obs3x1++
  if (/\. SIHAI110 SUPPLY still needed$/) obs3x2++
  if (/\. SIHAI107 FRONTIER unclaimed$/) claim107++
  if (/\. SIHAI107 FRONTIER treaty$/) treaty107++
  if (/\. SIHAI107 FRONTIER missing_intel$/) intel107++
  if (/\. SIHAI107 FRONTIER insufficient_power$/) power107++
  if (/\. SIHAI107 FRONTIER motive_cost_or_law$/) other107++
  if (/\. SIHAI107 FRONTIER eligible$/) pass107++
  if (/\. SIHAI98 MUSTER deferred /) wait980++
  if (/\. SIHAI98 MUSTER interrupted /) wait981++
  if (/\. SIHAI98 MUSTER preempted /) wait982++
  if (/\. SIHAI98 MUSTER target invalid /) wait983++
  if (/\. SIHAI98 MUSTER unready /) wait984++
  if (/\. SIHAI98 MUSTER resumed /) wait985++
  if (/\. SIHAI MUSTER pause /) held81++
  if (/\. SIHAI81 MUSTER paused launch /) launch81++
  if (/\. SIHAI81 MUSTER resumed /) resume81++
  if (/\. SIHAI81 MUSTER interrupted /) stop81++
  if (/\. SIHAI81 MUSTER expired /) expired81++
  if (/\. SIHAI MUSTER declined /) refused110++
  if (/\. SIHAI MUSTER objective /) objectives++
  if (/\. SIHAI MUSTER own launch observed /) ships++
  if (/\. SIHAI WAR planned offensive bound /) bound++
  if (/\. SIHAI WAR planned offensive won /) wins++
  if (/\. SIHAI WAR planned offensive lost /) losses++
  if (/\. SIHAI79 PARTNER (watched player )?proposed staffed$/) staffed++
  if (/\. SIHAI79 PARTNER (watched player )?proposed$/) requests++
  if (/\. SIHAI81 SUBJECT peer interrupted /) peer81++
  if (/\. SIHAI81 COVERT withdrawn /) withdraw81++
  if (/\. SIHAI81 COVERT review interrupted /) review81++
  if (/\. SIHAI81 COVERT running match /) running81++
  if (/\. SIHAI96 REVIEW waiting /) waitEnd++
  if (/\. SIHAI96 REVIEW released /) released++
  if (/\. SIHAI96 REVIEW resumed /) resumed++
  if (/\. SIHAI96 REVIEW closed /) closedCase++
  if (/\. SIHAI91 SUBJECT (patron|commercial) shortlist /) bids100++
  if (/\. SIHAI91 SUBJECT same pair established /) paired100++
  if (/\. SIHAI86 HOLDING queue peer$/) peer104++
  if (/\. SIHAI86 HOLDING queue self$/) self104++
  if (/\. SIHAI86 HOLDING queue neither$/) neither104++
  if (/\. SIHAI86 HOLDING finish present$/) present104++
  if (/\. SIHAI86 HOLDING finish not_seen$/) absent104++
  if (/\. SIHAI103 CLAIM repeat candidate /) claim103++
  if (/\. SIHAI103 CLAIM repeat observed /) seen103++
  if (/\. SIHAI100 SUBJECT independence lost /) lost100++
  if (/\. SIHAI102 SUBJECT displaced by muster /) displaced102++
  if (/\. SIHAI100 SUBJECT relation at review /) noted100++
  if (/\. SIHAI100 SUBJECT still eligible /) open100++
  if (/\. SIHAI100 SUBJECT unavailable /) void100++
  if (/\. SIHAI91 SUBJECT wartime withdrawal /) withdrawn++
  if (/\. SIHAI101 VERIFY frontier request /) edgePost++
  if (/\. SIHAI101 VERIFY superseded /) obsoletePost++
  if (/\. SIHAI101 VERIFY posted ready /) readyPost++
  if (/\. SIHAI101 VERIFY posted blocked /) blockedPost++
  if (/\. SIHAI79 PARTNER no posting observed deferred$/) absentPost++
  if (/\. SIHAI95 VERIFY ready /) readyNow++
  if (/\. SIHAI79 PARTNER observed matching finished$/) partnerEnd++
  if (/\. SIHAI92 CREATE /) created++
  if (/\. SIHAI146 (ASSET|TRY|VERIFIED|END|ROUTE|REPORT|SLOT|REVIEW|HIRE) /) {
    k146=$0
    sub(/^.*\. SIHAI146 /,"",k146)
    split(k146,a146," ")
    note132["146 " a146[1] " " a146[2]]++
    note132["route146"]++
  }
  if (/\. SIHAI89 MUSTER eligible /) note132["eligible145"]++
  if (/\. SIHAI201 MUSTER authority_lost /) note132["lost201"]++
  if (/\. SIHAI145 (HEARING|MUSTER|ARM) / || /\. SIHAI129 POOL /) {
    k145=$0
    sub(/^.*\. SIHAI(145|129) /,"",k145)
    split(k145,a145," ")
    note132["145 " a145[1] " " a145[2]]++
    note132["route145"]++
  }
  if (/\. SIHAI144 (BID|START) (native|mature|growing|paused|reserve|shared|other|untracked) /) {
    k144=$0
    sub(/^.*\. SIHAI144 /,"",k144)
    split(k144,part144," ")
    note132[part144[1] " " part144[2]]++
    note132["route144"]++
  }
  if (/\. SIHAI92 CREATE nominated /) proposed++
  if (/\. SIHAI92 CREATE partner /) partnerStart++
  if (/\. SIHAI92 CREATE unresolved /) unclear++
  if (/\. SIHAI92 MATCH finished /) matchEnd++
  if (/\. SIHAI92 LEGACY finished$/) legacyEnd++
  if (/\. SIHAI92 GAP scheduled /) gapCheck++
  if (/\. SIHAI92 GAP current /) freshReport++
  if (/\. SIHAI92 GAP still_unknown /) stillUnknown++
  if (/\. SIHAI92 GAP deferred /) deferred++
  if (/\. SIHAI78 COVERT nominated$/) nominate++
  if (/\. SIHAI86 COVERT matched chapter$/) matchFirst++
  if (/\. SIHAI86 COVERT matched finished$/) matchFinish++
  if (/\. SIHAI86 COVERT unmatched finished$/) otherFinish++
  if (/\. SIHAI86 PEACE /) matchedPeace++
  if (/\. SIHAI MASTER war /) entered++
  if (/\. SIHAI MASTER emergency /) urgent++
  if (/\. SIHAI86 EDGE scored$/) edgeScored++
  if (/\. SIHAI85 SETUP small$/) small++
  if (/\. SIHAI85 SETUP commodore$/) commodore++
  if (/\. SIHAI85 SETUP admiral$/) admiral++
  if (/\. SIHAI85 SETUP grand_admiral$/) grandAdmiral++
  if (/\. SIHAI160 PLAN ports /) ports160++
  if (/\. SIHAI160 PLAN patrol /) patrol160++
  if (/\. SIHAI160 PLAN keep /) keep160++
  if (/\. SIHAI160 END patrol delivered /) delivered160++
  if (/\. SIHAI160 END ports raised /) raised160++
  if (/\. SIHAI85 SETUP normal$/) normal++
  if (/\. SIHAI85 ROSTER /) roster++
  if (/\. SIHAI85 SETUP shadow$/) shadow++
  if (/\. SIHAI85 SETUP criminal$/) crime++
  if (/\. SIHAI85 SETUP imperial_subject$/) subj++
  if (/\. SIHAI85 SETUP common_ground$/) fed++
  if (/\. SIHAI85 SETUP hive$/) hive++
  if (/\. SIHAI85 SETUP machine$/) machine++
  if (/\. SIHAI81 MASK targeted review$/) target81++
  if (/\. SIHAI81 MASK caution received$/) caution81++
  if (/\. SIHAI MASK80 player report$/) report81++
  if (/\. SIHAI81 MASK annual exclusive$/) masked81++
  if (/\. SIHAI81 MASK annual preempted$/) yield81++
  if (/\. SIHAI93 BLOCK state /) state105++
  if (/\. SIHAI105 BLOCK hold /) hold105++
  if (/\. SIHAI105 BLOCK inputs /) inputs105++
  if (/\. SIHAI105 BLOCK deficit /) deficit105++
  if (/\. SIHAI105 BLOCK runway /) runway105++
  if (/\. SIHAI105 CHECK project /) project105++
  if (/\. SIHAI105 CHECK rival /) rival105++
  if (/\. SIHAI85 MASK standby capacity$/) navy81++
  if (/\. SIHAI99 MASK standby selected /) hold99++
  if (/\. SIHAI99 MASK standby declined$/) decline99++
  if (/\. SIHAI99 MASK standby no available line$/) missing99++
  if (/\. SIHAI99 MASK standby line observed /) ready99++
  if (/\. SIHAI99 MASK standby line unavailable /) lost99++
  if (/\. SIHAI99 MASK standby conditions changed /) changed99++
  if (/\. SIHAI99 MASK standby interrupted$/) stop99++
  if (/\. SIHAI99 MASK partner standby approved$/) bound99++
  if (/\. SIHAI89 RATIFY recipient submitted$/) passive89++
  if (/\. SIHAI103 VERIFY terms( |$)/) request103++
  if (/\. SIHAI103 START terms /) start103++
  if (/\. SIHAI103 TERMS current /) current103++
  if (/\. SIHAI103 TERMS still_unknown /) unknown103++
  if (/\. SIHAI103 TERMS deferred /) defer103++
  if (/\. SIHAI85 MASK stock income$/) income81++
  if (/\. SIHAI85 MASK stock energy$/) energy81++
  if (/\. SIHAI85 MASK stock hulls$/) material81++
  if (/\. SIHAI85 MASK reviewed$/) probe++
  if (/\. SIHAI85 MASK blocked /) blocked++
  if (/\. SIHAI85 DPE baseline$/) baseline++
  if (/\. SIHAI85 VER subject review$/) review++
  # RC26 logs named checks. Do not add these to legacy anonymous probes.
  if (/\. SIHAI117 DPE baseline .+$/) note132["dpe117"]++
  if (/\. SIHAI117 VER review .+ \/ .+$/) note132["ver117"]++
  if (/\. SIHAI117 VER petition .+ \/ .+$/) note132["petition117"]++
  if (/\. SIHAI115 PREP (status|reserves|busy|commitment|direction|neighbour|economy|shipyard)$/) {
    note132["prep115"]++
    note132["prep115 " $NF]++
  }
  if (/\. SIHAI128 STOCK (energy_flow|energy_balance|subsistence|food_hulls|mineral_hulls|civilian_alloys)$/ ||
      /\. SIHAI129 STOCK (alloy_income|alloy_balance)$/) {
    note132["stock128"]++
    note132["stock128 " $NF]++
  }
  if (/\. SIHAI73 PACT signed /) pacts++
  if (/\. SIHAI ACCORD no options$/) empty++
  if (/\. SIHAI MASTER /) master=day
  if (/\. SIHAI83 TRANSIT new pledge blocked$/) veto++
  if (/\. SIHAI79 PARTNER observed matching cancelled$/) cancelled++
  if (/\. SIHAI VASSALS80 amendment reversed$/) reversed++
  if (/\. SIHAI86 CAST scheduled once$/) scheduled++
  if (/\. SIHAI80 CAST new game draw completed$/) draw++
  if (/\. SIHAI121 CAST compatible$/) compatible121++
  if (/\. SIHAI113 CAST preferred$/) pref113++
  if (/\. SIHAI113 CAST reserve$/) reserve113++
  if (/\. SIHAI113 CAST no eligible empire$/) empty113++
  if (/\. SIHAI80 CAST assigned$/) cast++
  if (/\. SIHAI84 VER domestic priority considered$/) fork++
  if (/\. SIHAI84 DPE interspecies crisis observed$/) clash++
  if (/\. SIHAI88 MASK public pact intent$/) maskIntent++
  if (/\. SIHAI99 MASK interrupted$/) watch990++
  if (/\. SIHAI99 MASK partner lost$/) watch991++
  if (/\. SIHAI99 MASK preempted$/) watch992++
  if (/\. SIHAI99 MASK unready$/) watch993++
  if (/\. SIHAI99 MASK approved$/) watch994++
  if (/\. SIHAI99 MASK own launch observed$/) watch995++
  if (/\. SIHAI80 MASK preparation window opened$/) plan++
  if (/\. SIHAI MASK80 preparations exposed$/) expose++
  if (/\. SIHAI85 RATIFY democratic recipient$/) intake81++
  if (/\. SIHAI85 RATIFY democratic eligible$/) clear81++
  if (/\. SIHAI81 RATIFY regime changed$/) regime81++
  if (/\. SIHAI81 RATIFY ineligible$/) eligible81++
  if (/\. SIHAI81 RATIFY evidence lost$/) evidence81++
  if (/\. SIHAI81 RATIFY uncorroborated$/) links81++
  if (/\. SIHAI81 RATIFY election deferred$/) defer81++
  if (/\. SIHAI81 RATIFY election unresolved$/) busy81++
  if (/\. SIHAI80 RATIFY democracy queued 75d$/) queue++
  if (/\. SIHAI80 RATIFY democracy approved after review$/) vote++
  if (/\. SIHAI79 STELLAR planning active /) stellar++
  if (/\. SIHAI VASSALS80 verified clause for 180 days$/) ver++
  if (/\. SIHAI79 DPE domestic shock /) dpe++
}
END {
  if (!segment) { print "未记录四海开局或读档，尚无局内行为证据。"; exit }
  if (segment!=1) print "有多个战局起点，不作单局验收。"
  if (note132["has199"] || note132["hulls199"])
    printf "动员次日请求重算 %d，过期 %d，资格失效 %d，预算让位 %d。读到合金造舰免降权 %d 个国家日，动员期本国军舰完工 %d 次。各项独立统计，可能含旧订单。\n",note132["count199 REFRESH requested"],note132["count199 REFRESH expired"],note132["count199 REFRESH ineligible"],note132["count199 REFRESH priority"],note132["count199 EXEMPT"],note132["hulls199"]
  if (note132["count197 MISS"] || note132["count197 RETRY"] || note132["count197 READ"])
    printf "储备到期未达标并记下经验 %d，后续储备采用经验 %d，读取调整后权重 %d。各项按同国同日去重，读取不代表实际支出。\n",note132["count197 MISS"],note132["count197 RETRY"],note132["count197 READ"]
  if (note132["count197 pause"] || note132["count197 priority"] || note132["count197 final"] || note132["count197 material"])
    printf "停止评估本次储备力度，因收入或船坞条件暂停 %d，因预算让路 %d，到期前资格失效 %d，主材料改变 %d。保留原计划期限。\n",note132["count197 pause"],note132["count197 priority"],note132["count197 final"],note132["count197 material"]
  if (note132["count197 baseline"])
    printf "舰容使用率低于和平期目标，暂停额外舰材预留 %d 次。这些记录不计作储备不足。\n",note132["count197 baseline"]
  if (note132["span202"])
    printf "年审库存不足时优先选择持续威胁 %d 次，尚需审批。\n",note132["span202"]
  if (note132["select210"] || note132["defer210"] || note132["report210"] || note132["wait210"] || note132["final210"] || note132["ambiguous210"])
    printf "库存达线，年审选中次日仍有依据的威胁 %d 次。依据不足以支持次日重算，年审 %d、复议 %d、月检 %d、到期前 %d。另有 %d 次未确认唯一警戒对象。同一计划可有多次检查。\n",note132["select210"],note132["defer210"],note132["report210"],note132["wait210"],note132["final210"],note132["ambiguous210"]
  if (note132["count197 refresh"])
    printf "因次日重算依据不足，停止用本次储备推断下次加权 %d 次。\n",note132["count197 refresh"]
  if (note132["confirm204"])
    printf "储备期间同一邻国的新军情继续支持警戒 %d 次，未另开预算。\n",note132["confirm204"]
  if (note132["check206"])
    printf "防御储备期内复查原邻国 %d 次，仍支持原警戒 %d，重读后未确认 %d。未重读的原因包括有调查或回执 %d，军情不足 %d，无法比较 %d，原依据失效 %d，计划受阻或目标不唯一 %d。与续期记录可能重合。\n",note132["check206"],note132["check206 retained"],note132["check206 unconfirmed"],note132["check206 reserved"],note132["check206 unknown"],note132["check206 incomparable"],note132["check206 lapsed"],note132["check206 blocked"]
  if (note132["material203"])
    printf "舰材组合改变或缺少原记录，停止旧动员 %d 次。\n",note132["material203"]
  if (note132["final166"])
    printf "到期前复查 %d 次，库存仍不足 %d，通过复核 %d，其他条件不满足 %d。通过复核不能证明已下单。\n",note132["final166"],note132["short166"],note132["promote166"],note132["final166"]-note132["short166"]-note132["promote166"]
  if (edition=="1.1.0 RC28" || edition=="1.1.0 RC29" || edition=="1.1.0 RC30" || edition=="1.1.0 RC31" || edition=="1.1.0 RC32" || edition=="1.1.0 RC33" || edition=="1.1.0 RC34" || edition=="1.1.0 RC35" || edition=="1.1.0 RC36" || edition=="1.1.0 RC37" || edition=="1.1.0 RC38" || edition=="1.1.0 RC39" || edition=="1.1.0 RC40" || edition=="1.1.0 RC41" || edition=="1.1.0 RC42" || edition=="1.1.0 RC43") {
    if (note132["annualBlocked166"])
      printf "年度评议有备战理由，但未通过冷却、财政、计划或船坞条件 %d 次。\n",note132["annualBlocked166"]
    if (note132["defer166"] || note132["wait166"])
      printf "预算让位或不适用　未新开计划 %d 次，恢复储备或动员仍需等待 %d 次。\n",note132["defer166"],note132["wait166"]
    if (note132["waitYard166"] || note132["waitIncome166"] || note132["waitBoth166"] || note132["resumeSave166"])
      printf "储备暂缓　船坞不可用 %d，净收入偏低 %d，两者兼有 %d。恢复回执 %d 条。按记录分别统计，未逐次配对。\n",note132["waitYard166"],note132["waitIncome166"],note132["waitBoth166"],note132["resumeSave166"]
    if (note132["reserved193"] || note132["unknown193"] || note132["incomparable193"])
      printf "缺报第 120 天或趋势第 241 天未独立比较　已有调查或回执 %d，仍缺有效军情 %d，无法比较军力 %d。\n",note132["reserved193"],note132["unknown193"],note132["incomparable193"]
    if (note132["trend205"] || note132["compare205"])
      printf "趋势关注第 241 天重新比较 %d 次，调查结案后复查较早判断 %d 次。仅计军力比较。\n",note132["trend205"],note132["compare205"]
    if (note132["sight166"])
      printf "缺报关注期间，本国可见军力触发复议 %d 次，不代表谍报结案。逐次配对见调查与派遣。\n",note132["sight166"]
    if (note132["escalate166"])
      printf "已关注邻国的新军情触发威胁复议 %d 次。是否进入储备或动员见调查与派遣。\n",note132["escalate166"]
    if (note132["quiet205"])
      printf "关注期间重新比较后，威胁依据不足 %d 次。包含提前取得情报的情况。\n",note132["quiet205"]
    if (note132["annualSave166"] || note132["annualPush166"])
      printf "年度防御评议确认目标，储备 %d 次、直接动员 %d 次。已包含在国家计划总数中，不能据此确认实际造舰。\n",note132["annualSave166"],note132["annualPush166"]
    if (note132["review166"] || note132["reopen166"] || note132["follow166"] || note132["save166"] || note132["push166"])
      printf "各来源防御复议 %d，直接交预算评议 %d，月检重新提交警戒 %d。复议及月检合计回读具名储备 %d、直接动员 %d。防御储备转动员回读 %d（含月检、到期前和购后复核）。不能当作订单。\n",note132["review166"],note132["refer166"],note132["reopen166"],note132["save166"],note132["push166"],note132["follow166"]
    if (note132["reuse166"] || note132["clear166"])
      printf "复议沿用结案后已有判断 %d，来源未定。新判断撤销原警戒 %d，含调查外的复核。\n",note132["reuse166"],note132["clear166"]
    if (note132["return166"] || note132["spacing166"])
      printf "原关注结束后因调查复议转入新警戒 %d，受目标评议间隔限制 %d。\n",note132["return166"],note132["spacing166"]
    if (note132["rebind166"])
      printf "原关注仍有效，原选择将在 30 天内到期，间隔满 193 天后按核实报告重新选定同一邻国 %d 次。\n",note132["rebind166"]
    if (note132["renew166"] || note132["contest166"])
      printf "同一邻国的警戒续期 %d 次，军国帝国因势均力敌且有领土争端而产生的警戒线索 %d 次。两项均不代表造舰订单。\n",note132["renew166"],note132["contest166"]
    if (note132["reviewHorizon166"] || note132["annualHorizon166"])
      printf "库存未达线，警戒依据剩余有效期不超过 30 天，防御复议暂缓 %d 次，年度评议暂缓 %d 次。\n",note132["reviewHorizon166"],note132["annualHorizon166"]
    if (note132["reviewRest166"] || note132["reviewRestHorizon166"])
      printf "休整中记录警戒但未提交预算 %d 次，休整期覆盖剩余军情有效期而未新增警戒 %d 次。\n",note132["reviewRest166"],note132["reviewRestHorizon166"]
    if (note132["keepSave166"] || note132["keepPush166"])
      printf "潜伏者暂缓新一轮秘密备战，保留储备 %d 次，保留动员 %d 次。不能当作实际订单。\n",note132["keepSave166"],note132["keepPush166"]
    if (note132["WEIGH"] || note132["INQUIRY"])
      printf "间谍网评分读到关注条件 %d 对次，同日同方向只计一次。缺报关注与实际创建的调查对象吻合 %d 次，可能与同一目标发起调查重合。\n",note132["WEIGH"],note132["INQUIRY"]
    if (note132["bid166"])
      printf "调查行动评分按同日同方向去重 %d 对次，安全背景 ×4 有 %d，缺报或兼有贸易背景 ×2.5 有 %d。两类可能重合。与间谍网评分、调查创建分别统计，不能据此认定行动由加权促成。\n",note132["bid166"],note132["BID security"],note132["BID inquiry"]
    if (note132["DRY"])
      printf "缺报调查结案两天后，因仍无军情而暂停对同一目标的舰力调查 %d 对次。同日同方向只计一次，不含已暂停者，不能据此统计全部调查失败。\n",note132["DRY"]
    printf "和平期记录　观察 %d，同一目标发起调查 %d，预警 %d，储备 %d，动员 %d，结束 %d。储备与动员的预算日志各 %d、%d 行，不能当作订单。\n", note132["WATCH"],note132["PROBE"],note132["ALERT"],note132["SAVE"],note132["PUSH"],note132["END"],note132["saveRead"],note132["pushRead"]
  }
  if (edition=="1.1.0 RC26" || edition=="1.1.0 RC27" || edition=="1.1.0 RC28" || edition=="1.1.0 RC29" || edition=="1.1.0 RC30" || edition=="1.1.0 RC31" || edition=="1.1.0 RC32" || edition=="1.1.0 RC33" || edition=="1.1.0 RC34" || edition=="1.1.0 RC35" || edition=="1.1.0 RC36" || edition=="1.1.0 RC37" || edition=="1.1.0 RC38" || edition=="1.1.0 RC39" || edition=="1.1.0 RC40" || edition=="1.1.0 RC41" || edition=="1.1.0 RC42" || edition=="1.1.0 RC43") {
    split("平民 学员 少尉 上尉 准将 上将 元帅",levels," ")
    ranks=commodore+admiral+grandAdmiral
    if (ranks>1 || (commodore && observedLevel!=4) || (admiral && observedLevel!=5) ||
        (grandAdmiral && observedLevel!=6)) conflictingLevel=1
    if (conflictingLevel || !length(observedLevel))
      print "难度记录缺失或不一致，不能确认征服动员的难度条件。"
    else if (observedLevel+0>=4 && ranks==0)
      printf "初始化记录为%s，尚无星系难度复核。请先暂停核对。\n",levels[observedLevel+1]
    else {
      printf "实际难度 %s（%d）。",levels[observedLevel+1],observedLevel
      if (observedLevel+0<3) print "四海征服动员要求上尉及以上。此局仍可观察原版开战。"
      else print "四海征服动员已通过难度门槛。"
    }
  }
  if (segment==1 && earlyStart) {
    printf "开局 2200–2204 年%s。按日志次数统计，同一帝国可多次出现。\n", (last+0<2205 ? "（仅截至 " last "）" : "")
    printf "方向快照，科研 %d，内政 %d，边疆 %d，交流 %d，未定 %d。评估时正在科研 %d，边疆可选 %d。\n",earlyLab,earlyHome,earlyEdge,earlyExchange,earlyUnset,earlyResearch,earlyFrontier
    printf "方向获选，科研 %d，内政 %d，边疆 %d，交流 %d。未统计具体执行命令。\n",pickLab,pickHome,pickEdge,pickExchange
    printf "五类协议签订回调 %d，民主复议批准（具名 %d，匿名 %d，不相加），潜伏者援军因战况失效记录 %s。各项独立，不能据此判断签约原因。\n",earlySigned,note132["earlyVote118"],earlyApproved,(start ? earlyInvalid : "版本不匹配，未统计")
  }
  if (draw) {
    printf "小型星图 %d，准将 %d，上将 %d，元帅 %d，常规 AI %d，预设标识命中 %d。\n",small,commodore,admiral,grandAdmiral,normal,roster
    printf "影子内阁 %d，犯罪企业 %d，附庸起源且已从属 %d，共同起源且已入联邦 %d，蜂群 %d，智械 %d。\n",shadow,crime,subj,fed,hive,machine
    if (!(small && commodore+admiral+grandAdmiral==1 && normal && roster)) print "预设条件未全部确认，请先暂停核对。"
    if (admiral+grandAdmiral!=1 || conflictingLevel) print "未确认上将或元帅，不能验收年度防御选择。"
    if (ports160+patrol160+keep160)
      printf "年度防御选择，星堡 %d，机动 %d，保持原安排 %d。300 天复查见原候选星堡升档 %d、合格新舰交付 %d，可能源于旧订单。\n",ports160,patrol160,keep160,raised160,delivered160
  }
  printf "民主制匿名记录，双向通行初见 %d，贸易复核 %d，科研复核 %d，中断 %d，协议失效 %d。仅动用现役舰队 %d。\n",first106,trade106,science106,abort106,lost106,fleet106
  printf "主动宣称，候选 %d，获选 %d，随后对同一宿敌提出宣称 %d。\n",obs0x0,obs0x1,obs0x2
  if (blocked111+raid111+raidEmpty111+aid111+aidEmpty111 > 0)
    printf "私掠被抢先 %d 次。创建时有船／暂未见船，私掠 %d／%d 支，秘密援军 %d／%d 支。未验证实际参战。\n",blocked111,raid111,raidEmpty111,aid111,aidEmpty111
  if (state113+front113+rest113) printf "秘密备战让位原因，主状态 %d，前线 %d，承诺或冷却 %d。\n",state113,front113,rest113
  if (security114+treaties114+market114+current114+neutral114+excluded114) printf "调查创建时，安全 %d，宣称对象的协定 %d，商业 %d，情报有效 %d，中性 %d，不满足直接评分条件 %d。不能据此归因。\n",security114,treaties114,market114,current114,neutral114,excluded114
  if (fleet116+pacts116) printf "中性调查中缺有效军情 %d，缺有效协定情报 %d。两者可能重叠。\n",fleet116,pacts116
  if (path116) print "潜伏者开局符合天灾倾向，尚须满足实际飞升条件。"
  if (nemesis115) printf "未曝光身份选中星海天罚 %d 次。不证明由四海加权促成。\n",nemesis115
  printf "潜伏者建网补贴 %d 次，援军补贴 %d 次。前五年扩张加权 %d 次，不代表建成。\n",grant112,aid112,edge112
  printf "潜伏者私掠，创建 %d，发起 %d，完成 %d，取消 %d。\n",obs1x0,obs1x1,obs1x2,obs1x3
  if (aidInvalid) printf "本局潜伏者秘密援军因战况失效 %d 次，未扣末期支援费用。\n",aidInvalid
  printf "潜伏者秘密援军，创建 %d，前期资金不足 %d，后期资金不足 %d，小、中、大规模扣款 %d、%d、%d，生成舰队 %d，完成 %d，取消 %d。\n",obs2x0,obs2x1,obs2x2,obs2x3,obs2x4,obs2x5,obs2x6,obs2x7,obs2x8
  printf "守势评估，近期压力 %d，当前威胁 %d，补给复核 %d。\n",obs3x0,obs3x1,obs3x2
  print "分阶段统计，创建、完结和实际生效不能互相替代。潜伏者身份在行动创建时判定。"
  printf "动员筛选邻国次数，缺宣称 %d，条约 %d，军情不足 %d，军力不足 %d，动机、代价或战争规则 %d，合格 %d。\n",claim107,treaty107,intel107,power107,other107,pass107
  if (peer104+self104+neither104+present104+absent104)
    printf "电脑地产入队时，同地可见异类施工 %d，仅见本类 %d，监测范围内均未见 %d。完工回调时本类已建 %d，未见 %d。单次观察不能证明订单成败。\n",peer104,self104,neither104,present104,absent104
  printf "非宿敌重复宣称进入候选 %d，同一非宿敌获反宣称记录 %d。分别计数，不能据此判定预算促成宣称。\n",claim103,seen103
  printf "边疆意向 %d，已中断 %d，其他事务优先 %d，目标失效 %d，准备不足 %d，通过复查 %d。待复查可能跨年。\n",wait980,wait981,wait982,wait983,wait984,wait985
  printf "动员暂停 %d，暂停期间造舰完成 %d，恢复 %d，提前终止 %d，到期未确认 %d。未确认不能视作战败。\n",held81,launch81,resume81,stop81,expired81
  printf "找到候选后拒绝动员 %d，选定目标 %d，窗口内造舰完成 %d，同目标征服开战 %d，记胜 %d，记败 %d。各项独立计数，不能归因于评分。\n",refused110,objectives,ships,bound,wins,losses
  printf "战时状态写入 %d，紧急状态写入 %d，具名议和回执 %d，边疆评分 %d。\n",entered,urgent,matchedPeace,edgeScored
  printf "六类行动提名 %d，吻合阶段 %d，吻合结束 %d，其他结束 %d。吻合不代表行动由四海发起。\n",nominate,matchFirst,matchFinish,otherFinish
  printf "争取附庸选定 %d，期间同一对建立关系 %d，失去独立撤销 %d，动员撤销 %d。期后核实已有关系 %d，仍符合条件未成约 %d，无法继续评估 %d。不能推断是否发出或拒绝提案。\n",bids100,paired100,lost100,displaced102,noted100,open100,void100
  printf "候选邻国变化撤销附庸偏好 %d。谍报撤回 %d，中断复查 %d，撤回前匹配进行中行动 %d。匹配不能证明由四海发起。\n",peer81,withdraw81,review81,running81
  printf "参战撤销附庸偏好 %d。谍报审查等待 %d，收到结束通知 %d，恢复 %d，条件失效 %d。\n",withdrawn,waitEnd,released,resumed,closedCase
  printf "含己方边疆宣称的建网请求 %d。所有待派驻请求第 150 天复查，事由失效 %d，已派驻且达到调查门槛 %d，已派驻未达门槛 %d，未见派驻而暂缓 %d。已提前完成或失效的请求可能不进入复查。\n",edgePost,obsoletePost,readyPost,blockedPost,absentPost
  printf "伙伴核实已派驻提名 %d，其中当时符合调查条件 %d，另有待派驻提名 %d。两类合计创建吻合 %d，结案吻合 %d。\n",staffed,readyNow,requests,partnerStart,partnerEnd
  if (created) {
    printf "创建记录 %d，提名相符 %d，伙伴调查相符 %d，关系不明 %d，创建时相符且已结案 %d。\n",created,proposed,partnerStart,unclear,matchEnd
    printf "军情复核安排 %d，复核时有效 %d，仍未知 %d，新暂缓 %d。军情来源可能另有其人。\n",gapCheck,freshReport,stillUnknown,deferred
  } else print "未观察到行动创建，暂时无法确认创建回调。"
  if (legacyEnd) printf "另有 %d 条结案缺少创建标记，按旧规则核对。\n",legacyEnd
  if (probe+blocked+baseline+review)
    printf "旧版匿名记录，潜伏者评估 %d，未满足条件合计 %d（可重叠），DPE 基线 %d，附庸审查 %d。\n",probe,blocked,baseline,review
  if (note132["dpe117"]+note132["ver117"]+note132["petition117"])
    printf "具名记录，DPE 建立基线 %d 次，附庸关系复核 %d 次，其中待议标记记录 %d 次。复核不代表改约。\n",note132["dpe117"],note132["ver117"],note132["petition117"]
  else if (!baseline && !review) print "未见 DPE 基线或附庸关系复核记录，无法判断是否执行。"
  if (note132["prep115"])
    printf "秘密备战未通过 %d 次，按首个原因计。状态 %d，储备 %d，忙碌 %d，承诺或冷却 %d，方向 %d，邻国 %d，经济条件 %d，船坞 %d。\n",note132["prep115"],note132["prep115 status"],note132["prep115 reserves"],note132["prep115 busy"],note132["prep115 commitment"],note132["prep115 direction"],note132["prep115 neighbour"],note132["prep115 economy"],note132["prep115 shipyard"]
  if (note132["stock128"])
    printf "储备复查未满足项（可重叠），能源收入 %d，能源库存 %d，基本开支 %d，舰用食物 %d，舰用矿物 %d，民用合金安全线 %d，舰用合金收入 %d，舰用合金库存 %d。\n",note132["stock128 energy_flow"],note132["stock128 energy_balance"],note132["stock128 subsistence"],note132["stock128 food_hulls"],note132["stock128 mineral_hulls"],note132["stock128 civilian_alloys"],note132["stock128 alloy_income"],note132["stock128 alloy_balance"]
  printf "签约回调 %d，四海协议菜单无选项 %d。两类记录相互独立。\n",pacts,empty
  printf "最近一局，最后四海记录 %s，最后主状态记录 %s。\n",last,(master ? master : "无")
  printf "民主制收到履约记录 %d，通过资格和证据检查 %d。重复提交不一定重新排队。\n",intake81,clear81
  printf "民主复议因选举延期 %d，再遇选举结束 %d，政体变化 %d，资格失效 %d，履约证据失效 %d，缺少旁证 %d。\n",defer81,busy81,regime81,eligible81,evidence81,links81
  printf "本版新局 %d，首个 AI 登记 %d，民主复议匿名记录，排队 %d、批准 %d。\n",start,registerAI,queue,vote
  if (note132["eligible97"] || note132["read97"] || note132["signed97"])
    printf "后续商约或科研协定，可考虑 %d，评分读取 %d，批准期内同一伙伴的签约回调 %d。按方向计，读取可能重复，未作因果归属。\n",note132["eligible97"],note132["read97"],note132["signed97"]
  if (note132["trade118"]+note132["science118"]+note132["vote118"]) {
    printf "民主复议具名记录，贸易送审 %d，科研送审 %d，内部批准 %d。与匿名记录不相加，批准不表示签约。\n",note132["trade118"],note132["science118"],note132["vote118"]
    if (vote!=note132["vote118"] || trade106!=note132["trade118"] || science106!=note132["science118"])
      print "具名与匿名复议日志条数不一致。请查决策报告按双方和日期配对的记录。"
  }
  printf "动员落空后的提名 %d，观察入选 %d，绑定宣称回读 %d（独立统计）。\n",prep130,follow130,seen130
  printf "调查到期仍缺资料且未匹配 %d，暂停已回读 %d，未确认 %d，旧格式或不明 %d，结案后条约情报有效 %d。\n",miss130,rest130,note132["retryMissing"],note132["retryLegacy"],terms130
  if (note132["route146"]) {
    print "谍报线人。TRY 是派遣请求，VERIFIED 表示同一行动确认类型和数量，END 区分结案与取消。报告标记仍需核对情报更新。"
    for (k146 in note132) if (k146 ~ /^146 /) printf "  %s %d\n",substr(k146,5),note132[k146]
  }
  if (note132["lost201"]) printf "取消征服动员时原授权已失效或无法确认 %d 次。\n",note132["lost201"]
  if (note132["route145"]) {
    printf "年度动员初筛通过 %d 次。HEARING 按每次未通过的首个原因统计，POOL 按邻国逐对统计。重算不能证明宣战。\n",note132["eligible145"]
    for (k145 in note132) if (k145 ~ /^145 /) printf "  %s %d\n",substr(k145,5),note132[k145]
  }
  if (note132["route144"]) {
    printf "普通调查按提名时预算条件统计，依次为提名数和同网同题创建数。原版 %d/%d、补充预算 10 至 19 级 %d/%d、达到 20 级 %d/%d。\n", note132["BID native"],note132["START native"],note132["BID growing"],note132["START growing"],note132["BID mature"],note132["START mature"]
    printf "补充预算暂停 %d/%d、余量或收入不足 %d/%d、其他派驻 %d/%d、其他限制 %d/%d、创建时无标记 %d。不能证明实际拨款，读档可能带入先前提名。\n", note132["BID paused"],note132["START paused"],note132["BID reserve"],note132["START reserve"],note132["BID shared"],note132["START shared"],note132["BID other"],note132["START other"],note132["START untracked"]
  }
  if (note132["cancelFleet"]+note132["cancelTreaties"]) printf "其中明确取消后暂缓军情 %d、条约 %d。\n",note132["cancelFleet"],note132["cancelTreaties"]
  if (note132["subBound"]+note132["subWon"]+note132["subLost"]) printf "附庸主攻绑定 %d，胜 %d、负 %d。胜负已计入计划进攻。\n",note132["subBound"],note132["subWon"],note132["subLost"]
  for (i137=0;i137<4;i137++) {
    k137=(i137<2 ? "build " : "upgrade ") (i137%2 ? "food " : "alloys ")
    if (refit137[k137 "eligible"]+refit137[k137 "signal_closed"]+refit137[k137 "budget_closed"])
      printf "战后%s（%s）四海条件未满足 %d、原预算未开放 %d、两项均满足 %d。仅在决定时检查，无法确认订单。\n",(i137<2?"补造":"升级"),(i137%2?"食物":"合金"),refit137[k137 "signal_closed"],refit137[k137 "budget_closed"],refit137[k137 "eligible"]
  }
  if (note132["food139"]) printf "生物舰补造可用基础食物预算 %d 次，已计入可用预算。\n",note132["food139"]
  if (note132["parallel156"]) printf "其他舰型升级期间仍选择补造 %d 次，未确认船坞开工。\n",note132["parallel156"]
  if (note132["join156"]) {
    printf "单舰战损交付记录 %d，请求前已归队 %d，对象或时机不符 %d，合编条件不符 %d，发令前撤销 %d。\n",note132["join156 delivery"],note132["join156 already"],note132["join156 unavailable"],note132["join156 incompatible"],note132["join156 interrupted"]
    printf "同星系合编请求 %d，观察到合并命令 %d，30 天后在原舰队 %d，未确认 %d。合并命令不含目标，归队也可能由原版促成。\n",note132["join156 request"],note132["join156 order"],note132["join156 returned"],note132["join156 unconfirmed"]
  }
  if (note132["refit141"]) {
    printf "复战中断待审 %d，提前受理新战损 %d，仅凭轨道环或巨型船坞进入补造优先 %d。\n",note132["refit141 interrupted before decision"],note132["refit141 new loss after interruption"],note132["refit141 alternate yard"]
    printf "至少两次同型战损 %d，复查仅一艘在役 %d，至少两艘在役 %d，选择补造 %d。优先期部分交付 %d，凑齐两艘 %d，含先前订单。\n",note132["refit141 two losses"],note132["refit141 one of two at review"],note132["refit141 two at review"],note132["refit141 pair priority"],note132["refit141 partial in priority"],note132["refit141 two in priority"]
  }
  if (edition!="") print "本局合集标识",edition
  if (note132["obs147"]==1) printf "已启用逐项观察。双方通过核对的宣称回调 %d，主攻与主防确认 %d。未覆盖全部国家，不能据此认定由四海促成。\n",note132["claim147"],note132["war147"]
  else if (note132["obs147"]>1) print "逐项观察标记重复，本段需复核。"
  if (note132["obs162"]==1) printf "已启用性格观察。新军情开头 %d 条，年度防御选择开头 %d 条。完整记录与缺项见决策报告。\n",note132["view162"],note132["year162"]
  else if (note132["obs162"]>1) print "性格观察标记重复，不能比较本段。"
  if (note132["navy143"]) {
    printf "补舰已扣费并收到材料，合金 %d 笔，食物 %d 笔。同国优先期内随后收到同类新舰 %d 次。每笔最多记一次，可能来自更早的订单。\n",note132["navy143 funded alloys"],note132["navy143 funded food"],note132["navy143 received"]
  }
  for (i149=0;i149<2;i149++) {
    key149=(i149?"navy149 truce ":"navy149 muster ")
    if (note132[key149 "samples"])
      printf "%s决定时取样 %d，战备依据均未满足 %d，仅其他依据成立 %d，本项符合且已有其他依据 %d，仅本项使战备成立 %d，选择器不一致 %d。另满足造舰权重 ×1.45 的国家条件 %d，窗口内下水事件 %d。乘数还需匹配舰材，取样不证明预算重算或下单，完工可能来自旧订单。\n",(i149?"战后戒备":"战前动员"),note132[key149 "samples"],note132[key149 "gated"],note132[key149 "other"],note132[key149 "overlap"],note132[key149 "additional"],note132[key149 "inconsistent"],note132[key149 "factor"],(i149?note132["navy149 truce launch"]:ships)
  }
  if (note132["navy149 truce refresh"]) printf "战后戒备请求本国战略重算 %d 次，未确认造舰下单。\n", note132["navy149 truce refresh"]
  if (note132["muster157"]) printf "动员时符合取消扩张期合金造舰降权的条件 %d 次，不能证明实际下单。\n", note132["muster157"]
  if (note132["purchase149"]) printf "付费采购时目标唯一，战前动员 %d，战后戒备 %d，目标未确认 %d。已计入下方成交，不能重复相加。\n",note132["purchase149 muster"],note132["purchase149 truce"],note132["purchase149 unbound"]
  for (i150=0;i150<2;i150++) {
    key150=i150?"delivery150 truce":"delivery150 muster"
    if (note132[key150]) printf "%s首艘合格军舰交付，已确认同目标采购在先 %d，未见本次专项采购凭据 %d，状态或付款存疑 %d，无法绑定 %d。可能是旧订单，不推断下单或归队。\n",(i150?"战后戒备":"战前动员"),note132[key150 " after_payment"],note132[key150 " no_receipt"],note132[key150 " uncertain"],note132[key150 " unbound"]
  }
  if (note132["relief151"]) {
    printf "游牧援军申请 %d，确认发布 %d，发布未确认 %d，即时贸易库存减少一万 %d，费用未确认 %d。受雇并加入原防守方 %d，结束未确认 %d。本土目击受雇舰队对原战敌方接战 %d，接战可同时确认参战，两项不可相加。\n",note132["relief151 request"],note132["relief151 issued"],note132["relief151 issue_unknown"],note132["relief151 trade_delta_minus_10000"],note132["relief151 cost_unknown"],note132["relief151 hired_and_joined"],note132["relief151 ended_unconfirmed"],note132["relief151 home_battle"]
  }
  if (note132["frontier150 additional"] + note132["frontier150 existing"]) {
    printf "已抽中的邻国依靠边疆利益才合格 %d 次，原条件已合格 %d 次。选中不代表动员或开战。\n",note132["frontier150 additional"],note132["frontier150 existing"]
  }
  if (note132["preflight150"]) {
    printf "备料阶段进入采购 %d 次，已计入采购尝试。原来的常规发展条件会拦下这些尝试。\n",note132["preflight150 preparing"]
    printf "动员复核前尝试采购 %d 次，同一目标已购合金 %d，食物 %d，矿物 %d，买前无法绑定 %d，购后无法绑定 %d。与正式动员分开统计。\n",note132["preflight150 before"],note132["preflight150 paid_alloys"],note132["preflight150 paid_food"],note132["preflight150 paid_minerals"],note132["preflight150 unbound_before"],note132["preflight150 unbound_paid"]
    printf "复核前已购入材料的提议，复核通过 %d，被打断 %d，目标不再合格 %d，仍未准备好 %d。失联和未到期可能缺少结果。\n",note132["preflight150 resumed"],note132["preflight150 preempted"],note132["preflight150 invalid"],note132["preflight150 unready"]
  }
  if (starts195 || note132["lots195"]) {
    for (k195=1;k195<=starts195;k195++) {
      i195=note132["start195 " k195]
      date195=note132["date195 " i195]
      payer195=note132["row195 " (i195+1)]
      if (note132["date195 " (i195+1)]!=date195 || !sub(/^SIHAI142 NAVY paid (alloys|food|minerals) country=/,"",payer195)) continue
      if (!length(payer195) || payer195 ~ /(^[[:space:]]|[[:space:]]$|[[:cntrl:]=]|\[|\]|^(不明帝国|Unknown Empire|<gone>)$)/) continue
      request195=note132["row195 " i195]
      if (request195!="SIHAI142 NAVY reason reserve" && request195!=("SIHAI142 NAVY reason reserve country=" payer195)) continue
      paid195++
      j195=i195+2
      receipt195=note132["row195 " j195]
      if (receipt195 ~ /^SIHAI227 LOT /) {
        if (note132["date195 " j195]!=date195) continue
        split(note132["row195 " (i195+1)],fields195," ")
        prefix195="SIHAI227 LOT " fields195[4] " "
        if (index(receipt195,prefix195)!=1) continue
        receipt195=substr(receipt195,length(prefix195)+1)
        pos195=index(receipt195," country=")
        if (!pos195 || substr(receipt195,pos195+9)!=payer195) continue
        if (split(substr(receipt195,1,pos195-1),fields195," ")!=4) continue
        if (substr(receipt195,1,pos195-1) ~ /[^0-9. ]/) continue
        amount195=fields195[2]-fields195[1]
        if ((amount195!=25 && amount195!=50 && amount195!=100) || fields195[3]+0<=fields195[4]+0) continue
        j195++
      }
      snapshot195=note132["row195 " j195]
      if (snapshot195 ~ /^SIHAI142 NAVY reserve /) {
        if (note132["date195 " j195]!=date195) continue
        j195++
      } else if (note132["obs147"]) continue
      else snapshot195=""
      if (note132["date195 " j195]!=date195 || note132["seen195 " date195 SUBSEP payer195]!=1) continue
      action195=note132["row195 " j195]
      suffix195=" country=" payer195
      if (action195==("SIHAI195 LOT short" suffix195)) {
        if (snapshot195!="" && snapshot195!=("SIHAI142 NAVY reserve short" suffix195)) continue
        short195++
      } else {
        if (snapshot195!="" && snapshot195!=("SIHAI142 NAVY reserve reached" suffix195)) continue
        if (action195==("SIHAI195 LOT held" suffix195)) {
          held195++
          line195=note132["row195 " (j195+1)]
          split(line195,fields195," ")
          key195=fields195[3]
          if (note132["date195 " (j195+1)]!=date195 || key195 !~ /^(runtime|budget|safety|policy|income|motive|yard|plan)$/ || line195!=("SIHAI195 HOLD " key195 suffix195)) key195="unknown"
          note132["held195 " key195]++
        } else if (action195==("SIHAI195 LOT promote" suffix195) && note132["date195 " (j195+1)]==date195 && note132["row195 " (j195+1)]==("SIHAI166 PUSH" suffix195)) {
          promote195++
          split(note132["row195 " (i195+1)],fields195," ")
          note132["promote195 " fields195[4]]++
          line195=note132["row195 " (j195+2)]
          prefix195="SIHAI166 FOLLOW push" suffix195 " target="
          if (note132["date195 " (j195+2)]==date195 && index(line195,prefix195)==1) {
            peer195=substr(line195,length(prefix195)+1)
            if (length(peer195) && peer195!=payer195 && peer195 !~ /(^[[:space:]]|[[:space:]]$|[[:cntrl:]=]|\[|\]|^(不明帝国|Unknown Empire|<gone>)$)/) defence195++
          }
        }
      }
    }
    linked195=short195+held195+promote195
    if (held195) printf "购后暂缓的首个限制，四海未就绪 %d，预算通道 %d，安全或财政 %d，任务冲突 %d，收入余量 %d，原动机 %d，船坞 %d，储备状态或时限 %d，未定位 %d。\n",note132["held195 runtime"],note132["held195 budget"],note132["held195 safety"],note132["held195 policy"],note132["held195 income"],note132["held195 motive"],note132["held195 yard"],note132["held195 plan"],note132["held195 unknown"]
    printf "储备补缺记录 %d 条，紧邻同日付款 %d 条。立即转动员 %d 次，仍未达线 %d 次，达线暂缓 %d 次。转动员已计入总数，不证明下单或造舰。\n",starts195,paid195,promote195,short195,held195
    if (promote195) printf "立即转动员按所购材料计，合金 %d、食物 %d、矿物 %d 次。其中具名防御回读 %d 次。\n",note132["promote195 alloys"],note132["promote195 food"],note132["promote195 minerals"],defence195
    printf "补缺记录中证据不全或冲突 %d 条，未配对的购后复核回执 %d 条。两项可能重合，旧版可能没有购后复核记录。\n",starts195-linked195,note132["lots195"]-linked195
  }
  if (note132["navy142"]) {
    printf "战后请求战略重算 %d 次。每次采购只计最终原因，补舰 %d，动员 %d，玩家预警 %d，战后戒备 %d，潜伏者 %d，警报 %d，常规军情 %d，动员复核前 %d，战后复核前 %d，储备补缺 %d。\n",note132["navy142 refresh requested"],note132["navy142 reason refit"],note132["navy142 reason muster"],note132["navy142 reason warning"],note132["navy142 reason truce"],note132["navy142 reason secret"],note132["navy142 reason alarm"],note132["navy142 reason intel"],note132["navy142 reason preflight"],note132["navy142 reason recovery"],note132["navy142 reason reserve"]
    if (note132["navy142 reason reserve"] || note132["navy142 reserve no_deal"] || note132["navy142 reserve no_snapshot"]) printf "观察版储备补缺回执，确认收支后达标 %d，确认收支后仍缺 %d，未成交 %d，无采购前记录 %d。库存达标不能证明已转入动员。\n",note132["navy142 reserve reached"],note132["navy142 reserve short"],note132["navy142 reserve no_deal"],note132["navy142 reserve no_snapshot"]
    if (note132["navy142 blocked"]) printf "未选补缺，机会已用或到期 %d，其他承诺 %d，待复核 %d，舰材不匹配 %d，缺口超过一批 %d，预算 %d，计划失效 %d，冷却 %d，其他市场条件 %d。\n",note132["navy142 blocked window"],note132["navy142 blocked priority"],note132["navy142 blocked review"],note132["navy142 blocked navy"],note132["navy142 blocked gap"],note132["navy142 blocked budget"],note132["navy142 blocked mandate"],note132["navy142 blocked cooldown"],note132["navy142 blocked market"]
    if (note132["navy142 blocked horizon"] || note132["navy142 blocked frontier_horizon"])
      printf "末批依据无法覆盖下次月检（旧规则），防御 %d，边疆 %d。\n",note132["navy142 blocked horizon"],note132["navy142 blocked frontier_horizon"]
    if (note132["navy142 blocked refresh"] || note132["navy142 blocked frontier_refresh"])
      printf "末批依据无法覆盖次日重算，防御 %d，边疆 %d。\n",note132["navy142 blocked refresh"],note132["navy142 blocked frontier_refresh"]
    printf "贸易减少且材料增加，合金 %d，食物 %d，矿物 %d。收支未证实 %d，观察版无采购前记录 %d，进入采购但未成交 %d。均非造舰订单。\n",note132["navy142 paid alloys"],note132["navy142 paid food"],note132["navy142 paid minerals"],note132["navy142 unknown"],note132["navy142 waiting no_snapshot"],note132["navy142 waiting no_deal"]
  }
  if (note132["station141"]) printf "星堡配装，安全条件未满足 %d，无可核对星堡 %d，请求重选 %d，同站首次读到该类部件 %d，未确认 %d，缺回读 %d。\n",note132["station141 blocked"],note132["station141 no_witness"],note132["station141 issued"],note132["station141 new_part"],note132["station141 unconfirmed"],note132["station141 issued"]-note132["station141 new_part"]-note132["station141 unconfirmed"]
  if (note132["retry_scheduled"]+note132["retry_admitted"]+note132["retry_exhausted"]+note132["retry_cancelled"])
    printf "战后延后 30 天 %d，再查通过 %d，仍未通过 %d，中断 %d。通过后仍可保留民用优先。\n",note132["retry_scheduled"],note132["retry_admitted"],note132["retry_exhausted"],note132["retry_cancelled"]
  if (note132["serving137"]+note132["missing137"]+note132["late137"])
    printf "复查仍有同类新舰 %d、未找到合格新舰 %d。新舰完工解除全国警告 %d。\n",note132["serving137"],note132["missing137"],note132["late137"]
  if (note132["MINE capital"]+note132["MINE colony"]+note132["MINE no_sample"]+note132["MINE improved"]) {
    printf "矿业取样首都 %d、其他星球 %d、无样本 %d。对象失效 %d、无需补给 %d、就业未增 %d、当地未改善 %d、全国未改善 %d。\n",note132["MINE capital"],note132["MINE colony"],note132["MINE no_sample"],note132["MINE missing"]+note132["MINE invalid"],note132["MINE no_shortage"],note132["MINE no_hire"],note132["MINE local_flat"],note132["MINE national_flat"]
    printf "矿业改善 %d，暂缓询价 %d、不因矿业暂缓 %d。后两项只统计进入选择的次数。\n",note132["MINE improved"],note132["MINE waited"],note132["MINE external"]
  }
  if (note132["field selected"]+note132["field arrival"]+note132["field completed"]+note132["field no arrival"]+note132["field interrupted at half year"]+note132["field interrupted at year end"]) {
    printf "科研船考察立项 %d、首次抵达 %d、连续性失效 %d、半年中断 %d、年末中断 %d、未抵达 %d、完成 %d。\n",note132["field selected"],note132["field arrival"],note132["field continuity lost"],note132["field interrupted at half year"],note132["field interrupted at year end"],note132["field no arrival"],note132["field completed"]
  }
  printf "玩家边境来函 %d，答复记录 %d，欢迎后通行邀请送达 %d。纯观察者阶段不验收玩家收件。\n",mail130,reply130,invite130
  if(readBudget155+readPatrol159+readPorts159+readFront155+readRatio155+readMin155)
    printf "配置求值记录，常规舰船预算 %d、机动防御 %d、星堡防御 %d、战时补舰 %d、舰种比例 %d、数量基数 %d。含重复求值或预览，无法据此确认订单。\n",readBudget155,readPatrol159,readPorts159,readFront155,readRatio155,readMin155
  if(paidPartial155+paidMissing155)
    printf "付费补料中，损失两艘补回一艘 %d、已交付但不在役 %d。\n",paidPartial155,paidMissing155
  printf "战局重算请求 %d，配装复查排期 %d、复查未通过 %d、偏好与冷却回读 %d。无法由此推断舰队调动或造舰订单。\n",war131,review131,expired131,locked131
  printf "四海操作后确认开境 %d，含电脑间通行。此前已开放的记录另计。\n",grants131
  for (key131 in checks131) printf "隔离观察 %s 共 %d 次，只表示当日条件。\n",key131,checks131[key131]
  if (note132["MARKET ticket"]) printf "月度采购看到提议 %d，本国状态允许 %d，允许后沿用原顺序 %d。\n",note132["MARKET ticket"],note132["MARKET permitted"],note132["MARKET original"]
  if (note132["public_only"]) printf "同一邻国仅复查可见军情，未取得新判断 %d。\n",note132["public_only"]
  if (note132["tight market"]+note132["tight wait"]+note132["tight ineligible"]+note132["tight consumed"]+note132["MARKET tight minerals"]) {
    printf "矿物答复后，申请提序 %d，等待 %d，条件不足 %d，已复核 %d，实际提前 %d。\n",note132["tight market"],note132["tight wait"],note132["tight ineligible"],note132["tight consumed"],note132["MARKET tight minerals"]
    printf "答复引起提序后，隔离观察贸易减少且矿物增加 %d，未证实 %d，读取不全 %d。\n",note132["MARKET exchanged minerals"],note132["MARKET unproven minerals"],note132["MARKET unreadable minerals"]
  }
  split("consumer_goods energy minerals",goods133," ")
  for (i133=1;i133<=3;i133++) {
    good133=goods133[i133]
    seen133=note132["MARKET signal " good133]+note132["MARKET quote " good133]+note132["MARKET urgent " good133]+note132["MARKET tight " good133]
    done133=note132["MARKET marked " good133]
    missing133=note132["MARKET unconfirmed " good133]
    if (seen133+done133+missing133) printf "采购提前 %s 共 %d，读到购买标志 %d、未确认 %d，提序数减回读数 %d。\n",good133,seen133,done133,missing133,seen133-done133-missing133
  }
  printf "胜败结算确认防守方 %d、进攻方 %d，身份不明 %d，战争对象不可用 %d。按双方分别记录。\n",note132["WAR defender"],note132["WAR attacker"],note132["WAR unresolved"],note132["WAR no_war"]
  printf "战后评价确认戒备 %d、抵抗 %d、多次遇袭 %d、进攻受挫 %d。沿用原版 %d、保留原反应 %d、缓和 %d，未确认写入或撤销 %d。含议和。\n",note132["OP applied wary"],note132["OP applied resolve"],note132["OP applied again"],note132["OP applied pride"],note132["OP stock"],note132["OP retained"],note132["OP reconciled"],note132["OP missing"]+note132["OP clear_failed"]
  printf "采纳玩家预警 %d，未过条件 %d、已有战备 %d、单独触发 %d、结果矛盾 %d。准将及以上首次交舰在决定前 %d、授权期内 %d，可能来自旧订单。\n",note132["DISPATCH granted"],note132["DISPATCH gated"],note132["DISPATCH overlap"],note132["DISPATCH additional"],note132["DISPATCH inconsistent"],note132["DISPATCH first_before"],note132["DISPATCH first_during"]
  printf "Stellar 启用或恢复 %d，政治冲击 %d，附庸改约后 90 天核验 %d。\n",stellar,dpe,ver
  printf "拒绝新通行承诺 %d，关联伙伴调查取消 %d，附庸复核撤销 %d。\n",veto,cancelled,reversed
  printf "附庸政局自主评估 %d，严重族群冲突 %d。\n",fork,clash
  printf "谍报安全检查未过，可重叠。主状态 %d，暂停 %d，欠料 %d，赤字 %d，储备紧张 %d。已有项目仍通过初筛 %d，宿敌获核实提名 %d。\n",state105,hold105,inputs105,deficit105,runway105,project105,rival105
  printf "接收方提交复议 %d。外交情报核实请求 %d，启动 %d，有效 %d，仍未知 %d，暂缓 %d。\n",passive89,request103,start103,current103,unknown103,defer103
  printf "现役舰队待命选中 %d，放弃 %d，无合适舰队 %d。90 天后仍适合 %d，不可用 %d，条件改变 %d，中断 %d。\n",hold99,decline99,missing99,ready99,lost99,changed99,stop99
  printf "秘密备战占用年度议程 %d，让位或冷却 %d。\n",masked81,yield81
  if (probe+navy81+income81+energy81+material81)
    printf "旧版匿名记录，舰容进入待命区间 %d 次。未满足的条件可重叠，能源收入 %d、能源库存 %d、造舰材料或其收入 %d。\n",navy81,income81,energy81,material81
  printf "合作意向 %d，半年复查中断 %d，伙伴失效 %d，其他事务优先 %d，准备不足 %d，造舰批准 %d，现役待命批准 %d。造舰窗口内首次观察到本国军舰完工 %d，不能推断下单原因。\n",maskIntent,watch990,watch991,watch992,watch993,watch994,bound99,watch995
  printf "定向情报复核 %d，已建交 AI 警戒记录 %d，玩家曝光通知记录 %d。各阶段独立计数。\n",target81,caution81,report81
  printf "抽签完成 %d，选中 %d，秘密备战计划 %d，曝光 %d。\n",draw,cast,plan,expose
  if (!(start && registerAI)) print "未确认本版新局和 AI 登记。"
  else if (draw==0) printf "开局授权 %d 次，尚未记录分配完成。请在第 4 天后复查，已切观察者可继续记录其他行为。\n",scheduled
  else if (empty113==1 && cast==0 && draw==1 && scheduled==1 && pref113+reserve113+compatible121==0) print "无合格的独立常规电脑帝国，未分配潜伏者。"
  else if (draw!=1 || scheduled!=1 || cast!=1 || pref113+reserve113+compatible121!=1 || empty113!=0) print "未确认仅一名潜伏者，候选不足或记录异常时不能用作身份测试。"
  print "按最近一局日志计数。零次可能尚未触发，计划不代表已造舰。"
}' "$logs/game.log"
if [[ "${2:-}" == --fleet ]]; then
  reader="$base/sihai-fleet"
  if [[ ! -f "$trial/user/mod/sihai_collection_462/events/sihai_fleet136.txt" ||
        ! -f "$reader" || ! -x "$reader" || -L "$reader" || -L "$logs/game.log" ]]; then
    print '未找到本轮专用舰队观察配置或本地读取器。'
    exit 1
  fi
  "$reader" < "$logs/game.log" || result=1
elif [[ "${2:-}" == --decisions ]]; then
  reader="$base/inspect/review_decisions.py"
  if [[ ! -f "$reader" || -L "$reader" || -L "$base/inspect" || -L "$logs/game.log" ]]; then
    print '未找到隔离测试专用决策报告工具或常规日志。'
    exit 1
  fi
  extra=()
  if [[ -f "$base/inspect/evidence_birth.py" ]]; then extra+=(--design-errors); fi
  python3 -B -E -s "$reader" "$logs/game.log" "${extra[@]}" || result=1
fi
exit "$result"
