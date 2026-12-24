import sys,numpy as np,cv2
src=open("build.py",encoding="utf-8").read(); a=src.index("# ---------------------------------------------------------------- pictures"); b=src.index("def spread")
SH="C:/Users/you/Documents/KythosArena/unity/sheets"; W=sys.argv[1]
exec(src[a:b].replace("bolt_","pike_").replace("o[1368:][(np.ptp(s, 2) < 16)[1368:] & (s.min(2) > 150)[1368:]] = 0","o[1370:][(np.ptp(s, 2) < 16)[1370:] & (s.min(2) > 120)[1370:]] = 0"))
for n in ("body","head"):
    im,m=figure(n); np.save(W+f"/m_{n}.npy",m)
    print(n)
    for r in (list(range(100,1460,20)) if n=="body" else range(220,1100,40)):
        v=np.flatnonzero(np.diff(np.concatenate([[0],m[r],[0]]))).reshape(-1,2); print(r,[(int(x),int(y)) for x,y in v if y-x>8 and x<2050])
im=cv2.imread(SH+"/pike_body.png"); 
def grid(im,x0,y0,x1,y1,k,step,out):
    c=cv2.resize(im[y0:y1,x0:x1],None,fx=k,fy=k,interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC)
    for x in range((x0//step+1)*step,x1,step): cv2.line(c,(int((x-x0)*k),0),(int((x-x0)*k),c.shape[0]),(0,255,0) if x%(step*5) else (0,0,255),1); cv2.putText(c,str(x),(int((x-x0)*k)+1,10),0,.33,(255,0,0),1)
    for y in range((y0//step+1)*step,y1,step): cv2.line(c,(0,int((y-y0)*k)),(c.shape[1],int((y-y0)*k)),(0,255,0) if y%(step*5) else (0,0,255),1); cv2.putText(c,str(y),(0,int((y-y0)*k)-1),0,.33,(255,0,0),1)
    cv2.imwrite(W+"/"+out,c)
hd=cv2.imread(SH+"/pike_head.png"); grid(hd,240,420,640,960,2,20,"g_f.png"); grid(hd,1020,420,1520,1000,2,20,"g_s.png")
grid(im,220,300,520,720,2.6,20,"g_b.png"); grid(im,910,300,1160,720,2.6,20,"g_bs.png")
