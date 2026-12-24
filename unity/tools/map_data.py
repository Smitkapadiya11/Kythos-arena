"""Map rules for Unity (x mirrored: Unity is left-handed) and ground masks: red trodden path, green ice, blue lava."""
import json, sys, cv2, numpy as np
R="C:/Users/you/Documents/KythosArena/"; d=json.load(open(R+"repo/godot/data/game_data.json",encoding="utf8"))["maps"]; A=R+"unity/SnowFight/Assets/Game/"
for k,m in d.items():
    w=[dict(x=-q["x"],z=q["z"],w=q["w"],d=q["d"],h=q["h"],walk=bool(q.get("walk"))) for q in m["walls"]]; zn=lambda t:[dict(x=-q["x"],z=q["z"],w=q["w"],d=q["d"],h=0,walk=False) for q in m["zones"] if q["kind"]==t]
    h=list(m["halos"]); h=h[7:] if k=="frostbyte" else h
    for i in range(0,len(h),7): h[i]=-h[i]
    o=dict(id=k,name=m["name"],twist=m["twist"],walls=w,ice=zn("ice"),lava=zn("lava"),bush=zn("bush"),halos=h,pickups=[dict(kind=["repair","overcharge","shield"].index(p["kind"]),x=-p["x"],z=p["z"]) for p in m["pickups"]],vents=[dict(x=-e["x"],z=e["z"]) for e in (m.get("erupts") or [])])
    json.dump(o,open(A+f"Maps/{k}.json","w"))
    p=cv2.imread(R+f"repo/godot/assets/arena/{k}_mask.png"); n=p.shape[0]
    if m["zones"] and zn("lava"):
        y,x=np.mgrid[0:n,0:n]; gx=(x+.5)/n*92-46; gz=(y+.5)/n*92-46; rng=np.random.default_rng(3); nz=cv2.GaussianBlur(rng.normal(0,1,(n,n)).astype(np.float32),(0,0),9); nz/=nz.std(); L=np.zeros((n,n))
        for q in m["zones"]:
            if q["kind"]!="lava": continue
            e=np.hypot(np.maximum(0,abs(gx-q["x"])-q["w"]/2+.9),np.maximum(0,abs(gz-q["z"])-q["d"]/2+.9))-.9+nz*.18; L=np.maximum(L,np.clip(.5-e*.9,0,1))
        p[...,0]=(L*255).astype(np.uint8); p[...,2]=(p[...,2]*(1-L)).astype(np.uint8)
    cv2.imwrite(A+f"Textures/{k}_mask.png",p); print(k,len(w),len(h)//7,p.reshape(-1,3).mean(0).round(1))
