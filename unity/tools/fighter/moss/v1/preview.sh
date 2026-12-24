#!/bin/bash
# build + pictures:  preview.sh   (run from anywhere; nobuild as argument skips the build)
H=$(cygpath -m "$(cd "$(dirname "$0")"; pwd)"); K=C:/Users/you/Documents/KythosArena; N=$(basename $H); ID=$(sed -n 's/^NAME, ID = "[a-z]*", "\([a-z]*\)".*/\1/p' $H/fig.py); O=$K/unity/work/$N; mkdir -p $O/pre $O/out
[ "$1" = nobuild ] || python $H/build.py $K/unity/sheets $O 2>&1 | grep -E "Error|error|line|TRIS|glove|eye scale"
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P $H/assemble.py -- $O $K/unity/old_look/fighters/$ID.fbx - $O/pre 2>&1 | grep -E "Error|error|line [0-9]|OLD"
cd $O/pre; magick montage b0.png b1.png b2.png b3.png b4.png -tile 5x1 -geometry 400x643+2+2 B.jpg; magick montage f0.png f1.png f2.png f3.png up.png chest.png hand.png eyes.png blink.png hand2.png shoe.png palm.png -tile 4x -geometry 480x480+2+2 H.jpg; magick montage p0.png p1.png p2.png p3.png -tile 4x -geometry 460x643+2+2 Q.jpg
