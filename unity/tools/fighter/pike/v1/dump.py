import sys,bpy,numpy as np
K,out=sys.argv[-2],sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=K+"/models/h_pincer.glb")
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE'); arm.data.pose_position='REST'; bpy.context.view_layer.update()
names=[b.name for b in arm.data.bones]; D=dict(names=names,head=np.array([arm.matrix_world@b.head_local for b in arm.data.bones]),tail=np.array([arm.matrix_world@b.tail_local for b in arm.data.bones]),parent=np.array([names.index(b.parent.name) if b.parent else -1 for b in arm.data.bones]))
for key,obs in(("body","Human"),("eyes","Human.low-poly"),("shoes","Human.shoes06"),("hair","Human.afro01"),("suit","Human.female_casualsuit01")):
    o=bpy.data.objects[obs]; W=np.zeros((len(o.data.vertices),len(names)))
    for v in o.data.vertices:
        for g in v.groups:
            n=o.vertex_groups[g.group].name
            if n in names: W[v.index,names.index(n)]=g.weight
    X=np.array([o.matrix_world@v.co for v in o.data.vertices]); D[key+"_X"]=X; D[key+"_W"]=W/np.maximum(W.sum(1,keepdims=True),1e-9); D[key+"_F"]=np.array([list(p.vertices)+[-1]*(4-len(p.vertices)) for p in o.data.polygons]); print(key,X.shape,X.min(0).round(3),X.max(0).round(3))
np.savez(out+"/base.npz",**D)
for n,h in zip(names,D["head"]):
    if not n.endswith("_l"): print("J",n,np.round(h,3))
