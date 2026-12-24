#!/bin/bash
# show.sh <name> <suffix: - for the new files, _b for the plain build> <sets> [out prefix]
K=C:/Users/you/Documents/KythosArena/unity; declare -A ID=([bolt]=bolt [tank]=tanko [moss]=mossbot [pike]=pincer [zipp]=zipp [nova]=glimmer [dbg]=tanko); P=${4:-$K/work/$1/pre/s$2}
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P $K/tools/fighter/common/show.py -- $K/work/$1 "-$2" $K/old_look/fighters/${ID[$1]}.fbx $P $3 2>&1 | grep -E "Error|error|line [0-9]|FRAME"
