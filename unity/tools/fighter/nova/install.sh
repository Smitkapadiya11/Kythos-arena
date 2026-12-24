#!/bin/bash
# finished files of one fighter into work/<name>/out  (run preview.sh first)
H=$(cd "$(dirname "$0")" && pwd -W); N=$(basename $H); K=C:/Users/you/Documents/KythosArena; O=$K/unity/work/$N; ID=$(cat $H/id.txt); F=$O/out; mkdir -p $F
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P $H/assemble.py -- $O $K/unity/old_look/fighters/$ID.fbx $F/$ID.fbx - 2>&1 | grep -E "Error|error|EXPORTED"
magick $O/tex.png -quality 95 $F/h_${ID}_${ID}_tex.jpg; magick $O/nrm.png -quality 95 $F/h_${ID}_${ID}_nrm.jpg; cp $O/mat.png $F/h_${ID}_${ID}_mat.png; cp $O/hair.png $F/h_${ID}_${ID}_hair.png
[ -f $F/portrait_tmp.png ] && magick $F/portrait_tmp.png -resize 512x512 $F/port_$ID.png && rm $F/portrait_tmp.png
ls -la $F
