# zoomed crop with a pixel grid:  grid.py img x0 y0 x1 y1 zoom step out
import sys,cv2,numpy as np
f,x0,y0,x1,y1,z,st,o=sys.argv[1:]; x0,y0,x1,y1,st=map(int,(x0,y0,x1,y1,st)); z=float(z)
im=cv2.imread(f)[y0:y1,x0:x1]; im=cv2.resize(im,None,fx=z,fy=z,interpolation=cv2.INTER_CUBIC if z>1 else cv2.INTER_AREA)
for v in range((x0//st+1)*st,x1,st):
    x=int((v-x0)*z); cv2.line(im,(x,0),(x,im.shape[0]),(0,255,0) if v%(st*2)==0 else (0,160,0),1); 
    if v%(st*2)==0: cv2.putText(im,str(v),(x+1,11),0,.4,(0,0,255),1)
for v in range((y0//st+1)*st,y1,st):
    y=int((v-y0)*z); cv2.line(im,(0,y),(im.shape[1],y),(0,255,0) if v%(st*2)==0 else (0,160,0),1); cv2.putText(im,str(v),(1,y-1),0,.4,(0,0,255),1)
cv2.imwrite(o,im)
