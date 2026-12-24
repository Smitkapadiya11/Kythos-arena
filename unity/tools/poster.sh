#!/bin/bash
# the photo behind the opening screen:  poster.sh <out folder> <evening|night>
mkdir -p "$1"; cd C:/Users/you/Documents/KythosArena/unity/SnowFight/Build/Win && timeout 80 ./SnowFight.exe -poster "$1" -mood $2 -screen-fullscreen 0 -screen-width 1600 -screen-height 800 -logFile "$1/run.log" >/dev/null 2>&1; grep -nE "Exception" "$1/run.log" | sort | uniq -c | head; ls "$1"
