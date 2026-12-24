#!/bin/bash
# close-up pictures of the movement from two sides:  studio.sh <out folder>
O=$1; shift; mkdir -p "$O"; rm -f "$O"/*.png; cd "C:/Users/you/Documents/KythosArena/unity/SnowFight/Build/Win"
for v in front side; do timeout 70 ./SnowFight.exe -studio "$O" $v -screen-fullscreen 0 -screen-width 420 -screen-height 560 -logFile "$O/$v.log" "$@" >/dev/null 2>&1 & done; wait
grep -hE "Exception" "$O"/*.log | sort | uniq -c; cd "$O"; for v in front side; do magick montage $v*.png -tile 12x -geometry 210x280+1+1 -quality 90 $v.jpg & done; wait; ls *.png | wc -l
