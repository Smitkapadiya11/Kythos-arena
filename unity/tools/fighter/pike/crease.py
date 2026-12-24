import cv2,numpy as np
d=np.load("../../../work/pike/mesh.npz"); V,F,U,part,N=d["V"],d["F"],d["U"]*[3072,2048],d["part"],d["N"]; n=np.zeros((700,900,3),np.uint8); L=np.array([.5,-.6,.6]); L/=np.linalg.norm(L)
for f in F:
    if part[f[0]]!="head": continue
    q=U[f]-[320,150]; cv2.fillPoly(n,[q.astype(int)],(255*max(0,(N[f].mean(0)@L)),)*3)
cv2.imwrite("../../../work/pike/crease.jpg",n)
