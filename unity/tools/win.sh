#!/bin/bash
# setup + laptop build + automatic match with pictures:  win.sh <method> <shots folder> <every s> <count> [game args]
S="C:/Users/you/AppData/Local/Temp/claude/s/131682019290/scratchpad"; P="C:/Users/you/Documents/KythosArena/unity/SnowFight"; M=$1 O=$2 E=$3 N=$4; shift 4
if [ "$M" != none ]; then "/c/Program Files/Unity/Hub/Editor/6000.7.1f1/Editor/Unity.exe" -batchmode -quit -projectPath "$P" -executeMethod SnowFight.EditorTools.Setup.$M -logFile "$S/win.log" || { grep -nE "error CS|Exception:|Shader error|BUILD" "$S/win.log" | sort -u -k2 | head -30; exit 1; }
grep -nE "Shader error|Shader warning.*SnowFight|BUILD " "$S/win.log" | sort -u -k2 | head; fi
mkdir -p "$O"; rm -f "$O"/s*.png; cd "$P/Build/Win" && timeout 80 ./SnowFight.exe -autopilot -shots "$O" $E $N -screen-fullscreen 0 -screen-width 1600 -screen-height 720 -logFile "$S/run.log" "$@" >/dev/null 2>&1; grep -nE "Exception|Shader.*(not supported|error)" "$S/run.log" | sort | uniq -c | head
