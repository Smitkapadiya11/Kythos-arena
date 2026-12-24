import cv2,numpy as np,sys
sys.argv=["x","C:/Users/you/Documents/KythosArena/unity/sheets"]
src=open("C:/Users/you/Documents/KythosArena/unity/tools/fighter/build.py").read(); a=src.index("def figure"); b=src.index("def spread"); SH=sys.argv[1]
exec(src[a:b].replace("bolt_","{who}_").replace('f"{SH}/{who}_{n}.png"','f"{SH}/{who}_{n}.png"'))
for who,bx,fr in(("nova",(270,150,414,290),(260,470,660,930)),("zipp",(270,150,414,300),(245,480,650,950))):
    im,m=figure("body"); hd=cv2.imread(f"{SH}/{who}_head.png"); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)[60:420,200:480]; f=cv2.cvtColor(hd,cv2.COLOR_BGR2GRAY)[fr[1]:fr[3],fr[0]:fr[2]]; best=(-1,)
    for k in np.arange(3.0,4.4,.02):
        t=cv2.resize(f,None,fx=1/k,fy=1/k,interpolation=cv2.INTER_AREA); r=cv2.matchTemplate(g,t,cv2.TM_CCOEFF_NORMED); _,v,_,p=cv2.minMaxLoc(r)
        if v>best[0]: best=(v,k,p[0]+200,p[1]+60)
    print(who,"head/body scale",best,"-> body x of head x0,y0",fr[:2])
    cv2.imwrite(f"{SH}/../work/{who}/mb.png",m*255)
    for r in list(range(70,1480,30)):
        v=np.flatnonzero(np.diff(np.r_[0,m[r],0])).reshape(-1,2); print(r,[(int(a),int(b)) for a,b in v if b-a>8 and a<1960])
