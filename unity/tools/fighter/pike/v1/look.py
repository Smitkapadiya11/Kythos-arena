import numpy as np,cv2,sys
d=np.load("base.npz"); X=np.concatenate([d["body_X"],d["eyes_X"]]); n0=len(d["body_X"]); F=np.concatenate([d["body_F"],np.where(d["eyes_F"]>=0,d["eyes_F"]+n0,-1)]); T=np.array([[f[0],f[k],f[k+1]] for f in F for k in range(1,(f>=0).sum()-1)])
n=np.cross(X[T[:,1]]-X[T[:,0]],X[T[:,2]]-X[T[:,0]]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
def view(ax,s,d0,x0,x1,z0,z1,k,L):
    im=np.full((int((z1-z0)*k),int((x1-x0)*k),3),220,np.uint8); a=np.stack([(X[:,ax]*s-x0)*k,(z1-X[:,2])*k],1); dep=X@d0; vis=(n@d0)>0
    for t in np.flatnonzero(vis)[np.argsort(dep[T[vis]].mean(1))]:
        c=60+180*max(0,n[t]@L); c=(c,c,c) if T[t,0]<n0 else (c,c*.5,c*.3); cv2.fillPoly(im,[np.round(a[T[t]]*16).astype(np.int32)],c,8,4)
    for g in np.arange(np.ceil(x0*100)/100,x1,.01): cv2.line(im,(int((g-x0)*k),0),(int((g-x0)*k),im.shape[0]),(0,200,0) if round(g*100)%5 else (0,0,255),1); cv2.putText(im,"%d"%round(g*100),(int((g-x0)*k)+1,10),0,.35,(255,0,0),1)
    for g in np.arange(np.ceil(z0*100)/100,z1,.01): y=int((z1-g)*k); cv2.line(im,(0,y),(im.shape[1],y),(0,200,0) if round(g*100)%5 else (0,0,255),1); cv2.putText(im,"%d"%round(g*100),(0,y-1),0,.35,(255,0,0),1)
    return im
L=np.array([.4,-.6,.7]); L/=np.linalg.norm(L); a=view(0,1,np.array([0,-1.,0]),-.09,.09,1.42,1.67,4000,L); L2=np.array([-.6,-.4,.6]); b=view(1,1,np.array([-1.,0,0]),-.16,.07,1.42,1.67,4000,L2); cv2.imwrite(sys.argv[1],np.hstack([a,b]))
