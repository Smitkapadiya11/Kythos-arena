#!/bin/bash
# close-ups of hand, palm and face for both fighters:  closeup.sh <new out folder> [game args]
O="${1:?folder}"; shift; mkdir -p "$O/0" "$O/1"; cd "C:/Users/you/Documents/KythosArena/unity/SnowFight/Build/Win"
for w in 0 1; do for v in hand palm face; do timeout 60 ./SnowFight.exe -studio "$O/$w" $v -who $w -screen-fullscreen 0 -screen-width 480 -screen-height 480 -logFile "$O/$w$v.log" "$@" >/dev/null 2>&1 & done; wait; done
grep -hE "Exception|finger missing" "$O"/*.log | sort | uniq -c
for w in 0 1; do cd "$O/$w"; for v in hand palm; do magick montage $(ls $v*.png | awk 'NR%4==1') -tile 10x -geometry 300x300+1+1 ../$w$v.jpg & done; magick montage $(ls face*.png | awk 'NR%8==1') -tile 10x -geometry 300x300+1+1 ../${w}face.jpg & done; wait
cd "$O"; magick 0hand.jpg 0palm.jpg 1hand.jpg 1palm.jpg -append hands.jpg; magick 0face.jpg 1face.jpg -append faces.jpg; ls 0/*.png | wc -l
