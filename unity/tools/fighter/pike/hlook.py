import numpy as np,cv2,sys
exec(open("look.py").read().split("L=np.array")[0])
names=[str(n) for n in d["names"]]; J=dict(zip(names,d["head"])); unit=lambda v:v/np.linalg.norm(v)
h0=J["hand_l"]; f=unit(J["middle_01_l"]-h0); ac=J["index_01_l"]-J["pinky_01_l"]; bk=-unit(np.cross(f,ac)); ac=unit(ac-f*(ac@f)); X0=X.copy(); Fr=np.stack([ac,-bk,f],1); 
X=(X0-h0)@Fr; keep=(np.abs(X)<.25).all(1)&(X[:,2]>-.06); T=T[keep[T].all(1)]; n=np.cross(X[T[:,1]]-X[T[:,0]],X[T[:,2]]-X[T[:,0]]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
L=np.array([.4,-.6,.5]); a=view(0,-1,np.array([0,1.,0]),-.09,.09,-.06,.2,4000,L*[1,-1,1]); b=view(0,1,np.array([0,-1.,0]),-.09,.09,-.06,.2,4000,L); print("joints",{k:((J[k+"_l"]-h0)@Fr*1000).round().tolist() for k in ("thumb_01","thumb_03","index_01","middle_01","ring_01","pinky_01")})
cv2.imwrite(sys.argv[1],np.hstack([a,b]))
S=d["shoes_X"]; F=d["shoes_F"]; X=S; n0=9999; T=np.array([[f_[0],f_[k],f_[k+1]] for f_ in F for k in range(1,(f_>=0).sum()-1)]); T=T[(X[T,0]>0).all(1)]; n=np.cross(X[T[:,1]]-X[T[:,0]],X[T[:,2]]-X[T[:,0]]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
L=np.array([.4,-.6,.7]); cv2.imwrite(sys.argv[2],np.hstack([view(0,1,np.array([0,-1.,0]),.1,.26,-.02,.24,2000,L),view(1,1,np.array([1.,0,0]),-.22,.05,-.02,.24,2000,np.array([.7,-.2,.6]))])); print("boot tris",len(T)*2)
