#!/bin/bash
# build + pictures of one fighter:  <name>/preview.sh   (run from anywhere)
H=$(cd "$(dirname "$0")" && pwd -W); N=$(basename $H); K=C:/Users/you/Documents/KythosArena; O=$K/unity/work/$N; ID=$(cat $H/id.txt); mkdir -p $O/pre
[ "$1" = "-n" ] || python -W ignore $H/build.py $K/unity/sheets $O/base.npz $O 2>&1 | grep -E "Error|error|line|TRIS|neck|glove|hair"
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P $H/assemble.py -- $O $K/unity/old_look/fighters/$ID.fbx - $O/pre 2>&1 | grep -E "Error|error|line [0-9]|OLD|ARM"
cd $O/pre; magick montage b0.png b1.png b2.png b3.png b4.png -tile 5x1 -geometry 400x643+2+2 B.jpg; magick montage f0.png f1.png f2.png f3.png up.png chest.png hand.png eyes.png -tile 4x -geometry 480x480+2+2 H.jpg; magick montage p0.png p1.png p2.png p3.png p4.png feet.png blink.png -tile 4x -geometry 480x600+2+2 P.jpg
