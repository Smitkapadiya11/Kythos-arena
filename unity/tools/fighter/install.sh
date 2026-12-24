#!/bin/bash
# puts a built fighter into the Unity project:  install.sh <id>
K=C:/Users/you/Documents/KythosArena; O=$K/unity/work/$1; F=$K/unity/SnowFight/Assets/Game/Fighters
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P $K/unity/tools/fighter/assemble.py -- $O $K/unity/old_look/fighters/$1.fbx $F/$1.fbx - 2>&1 | grep -E "Error|error|EXPORTED"
magick $O/tex.png -quality 95 $F/h_$1_$1_tex.jpg; magick $O/nrm.png -quality 95 $F/h_$1_$1_nrm.jpg; cp $O/mat.png $F/h_$1_$1_mat.png

[ -f $O/hair.png ] && cp $O/hair.png $F/h_$1_$1_hair.png
