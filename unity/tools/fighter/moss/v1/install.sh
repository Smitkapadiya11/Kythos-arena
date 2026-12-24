#!/bin/bash
# writes the finished fighter into work/<name>/out
H=$(cygpath -m "$(cd "$(dirname "$0")"; pwd)"); K=C:/Users/you/Documents/KythosArena; N=$(basename $H); ID=$(sed -n 's/^NAME, ID = "[a-z]*", "\([a-z]*\)".*/\1/p' $H/fig.py); O=$K/unity/work/$N; F=$O/out; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; mkdir -p $F
"$B" -b --factory-startup -P $H/assemble.py -- $O $K/unity/old_look/fighters/$ID.fbx $F/$ID.fbx $F/port_$ID.png 2>&1 | grep -E "Error|error|EXPORTED"
magick $O/tex.png -quality 95 $F/h_${ID}_${ID}_tex.jpg; magick $O/nrm.png -quality 95 $F/h_${ID}_${ID}_nrm.jpg; cp $O/mat.png $F/h_${ID}_${ID}_mat.png; cp $O/hair.png $F/h_${ID}_${ID}_hair.png; ls -la $F
