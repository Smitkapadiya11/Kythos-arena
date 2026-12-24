#!/bin/bash
# several copies play one match over the local network:  net.sh <out folder> <guests> <seconds> [args for all]   (LAG=ms LOSS=% for the guests)
S="C:/Users/you/AppData/Local/Temp/claude/s/131682019290/scratchpad"; P="C:/Users/you/Documents/KythosArena/unity/SnowFight"; O=$1 G=$2 T=$3; shift 3; mkdir -p "$O/h" "$O"/g{1,2,3,4,5,6,7,8,9}; cd "$P/Build/Win"
W="-screen-fullscreen 0 -screen-width 960 -screen-height 432 -autopilot"
timeout $T ./SnowFight.exe $W -host $G -name Hosty -who 0 -guid 1000 -shots "$O/h" 5 99 -logFile "$O/host.log" "$@" >/dev/null 2>&1 & sleep 3
for i in $(seq 1 $G); do timeout $((T-(${EARLY:-4}))) ./SnowFight.exe $W -join 127.0.0.1 -name Guest$i -who $i -guid $((1000+i)) -netlag ${LAG:-0} -netloss ${LOSS:-0} -shots "$O/g$i" 5 99 -logFile "$O/g$i.log" "$@" >/dev/null 2>&1 & sleep .4; done; wait; grep -cE "Exception" "$O"/*.log
