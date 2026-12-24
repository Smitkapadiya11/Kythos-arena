import numpy as np
d=dict(np.load("base.npz")); X=d["body_X"].astype(float); k=np.round(X*1e5).astype(int); _,i,inv=np.unique(k,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); F=d["body_F"]; F=np.where(F>=0,inv[F],-1)
tri=F[:,3]<0; bad=np.array([len(set(f[f>=0]))<3 for f in F]); d["body_X"]=X[i]; d["body_W"]=d["body_W"][i]; d["body_F"]=F[~bad]; print(len(X),"->",len(i),len(F),(~bad).sum()); 
for q in ("eyes","shoes"):
    X=d[q+"_X"].astype(float); _,i,inv=np.unique(np.round(X*1e5).astype(int),axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); F=d[q+"_F"]; d[q+"_X"]=X[i]; d[q+"_W"]=d[q+"_W"][i]; d[q+"_F"]=np.where(F>=0,inv[F],-1); print(q,len(X),len(i))
np.savez("base.npz",**d)
