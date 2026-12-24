#!/bin/bash
# pictures of the menus without playing:  look.sh <out folder> <width> <height> <every s> <count> [game args]   (several can run at once)
O=$1 W=$2 H=$3 E=$4 N=$5; shift 5; mkdir -p "$O"; rm -f "$O"/s*.png; cd C:/Users/you/Documents/KythosArena/unity/SnowFight/Build/Win && timeout 90 ./SnowFight.exe -shots "$O" $E $N -screen-fullscreen 0 -screen-width $W -screen-height $H -logFile "$O/run.log" "$@" >/dev/null 2>&1; grep -nE "Exception|Shader.*(not supported|error)" "$O/run.log" | sort | uniq -c | head
