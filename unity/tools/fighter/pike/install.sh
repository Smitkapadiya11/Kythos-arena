#!/bin/bash
# writes the finished files of pike to work/pike/out
K=C:/Users/you/Documents/KythosArena; O=$K/unity/work/pike; F=$O/out; D=$K/unity/tools/fighter/pike; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; mkdir -p $F
"$B" -b --factory-startup -P $D/assemble.py -- $O $K/unity/old_look/fighters/pincer.fbx $F/pincer.fbx - 2>&1 | grep -E "Error|error|EXPORTED"
magick $O/tex.png -quality 95 $F/h_pincer_pincer_tex.jpg; magick $O/nrm.png -quality 95 $F/h_pincer_pincer_nrm.jpg; cp $O/mat.png $F/h_pincer_pincer_mat.png; cp $O/hair.png $F/h_pincer_pincer_hair.png
[ -f $D/portrait.py ] && "$B" -b --factory-startup -P $D/portrait.py -- $F $F/port_pincer.png 2>&1 | grep -E "Error|error|MESH"
ls -la $F
