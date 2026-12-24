#!/bin/bash
# build + pictures of one fighter:  preview.sh <id>
K=C:/Users/you/Documents/KythosArena; O=$K/unity/work/$1; mkdir -p $O/pre; cd $K/unity/tools/fighter
python build.py $K/unity/sheets base_male.npz $O 2>&1 | grep -E "Error|error|line|TRIS|match|jaw|glove"
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P assemble.py -- $O $K/unity/old_look/fighters/$1.fbx - $O/pre 2>&1 | grep -E "Error|error|line [0-9]|OLD|ARM"
cd $O/pre; magick montage b0.png b1.png b2.png b3.png b4.png -tile 5x1 -geometry 400x643+2+2 B.jpg; magick montage f0.png f1.png f2.png f3.png up.png chest.png hand.png eyes.png blink.png -tile 4x -geometry 480x480+2+2 H.jpg
