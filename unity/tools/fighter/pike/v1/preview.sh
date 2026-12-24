#!/bin/bash
K=C:/Users/you/Documents/KythosArena; O=$K/unity/work/pike; D=$K/unity/tools/fighter/pike; cd $D
python build.py $K/unity/sheets base.npz $O 2>&1 | grep -E "Error|error|line|TRIS|landmark|neck|glove|base eye|eyelid" 
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P assemble.py -- $O $K/unity/old_look/fighters/pincer.fbx ${1:--} $O/pre 2>&1 | grep -E "Error|error|line [0-9]|OLD|ARM|EXPORTED"
cd $O/pre; magick montage b0.png b1.png b2.png b3.png b4.png p0.png p1.png -tile 7x1 -geometry 300x482+2+2 B.jpg; magick montage f0.png f1.png f2.png f3.png up.png chest.png hand.png eyes.png blink.png hips.png -tile 5x -geometry 380x380+2+2 H.jpg
magick montage q0.png q1.png q2.png q3.png boot.png boot2.png crotch.png front.png hnd.png hnd2.png collar.png b1.png -tile 4x -geometry 440x440+2+2 Q.jpg
cd ..; magick pre/f0.png pre/collar.png pre/chest.png +append -resize 1500x z.jpg
