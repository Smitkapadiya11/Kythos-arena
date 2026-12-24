#!/bin/bash
# finish.sh <name>: refined files in work/<name> -> the complete set in work/<name>/out (never into the Unity project)
T=$(cygpath -m "$(cd "$(dirname "$0")/.."; pwd)"); K=C:/Users/you/Documents/KythosArena/unity; N=$1; declare -A I=([bolt]=bolt [tank]=tanko [moss]=mossbot [pike]=pincer [zipp]=zipp [nova]=glimmer); ID=${I[$N]}; O=$K/work/$N; F=$O/out; A=$T/$N/assemble.py; [ $N = bolt ] && A=$T/assemble.py; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; mkdir -p $F
"$B" -b --factory-startup -P $A -- $O $K/old_look/fighters/$ID.fbx $F/$ID.fbx $O/pre/port_old.png 2>&1 | grep -E "Error|error|EXPORTED"
magick $O/tex.png -quality 95 $F/h_${ID}_${ID}_tex.jpg; magick $O/nrm.png -quality 95 $F/h_${ID}_${ID}_nrm.jpg; cp $O/mat.png $F/h_${ID}_${ID}_mat.png; cp $O/hair.png $F/h_${ID}_${ID}_hair.png
"$B" -b --factory-startup -P $T/common/portrait.py -- $ID $O/mesh.npz $F $F/port_$ID.png 2>&1 | grep -E "Error|MESH|PORTRAIT"
