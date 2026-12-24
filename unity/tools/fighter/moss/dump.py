"""blender -b --factory-startup -P dump.py -- <models folder> <id> <out npz>   base body, eyes, shoes, suit with weights and uv"""
import sys,bpy,numpy as np
K,ID,out=sys.argv[-3:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=f"{K}/h_{ID}.glb")
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE'); arm.data.pose_position='REST'; bpy.context.view_layer.update()
names=[b.name for b in arm.data.bones]; D=dict(names=names,head=np.array([arm.matrix_world@b.head_local for b in arm.data.bones]),tail=np.array([arm.matrix_world@b.tail_local for b in arm.data.bones]),parent=np.array([names.index(b.parent.name) if b.parent else -1 for b in arm.data.bones]))
for key,pre in(("body","Human"),("eyes","Human.low-poly"),("shoes","Human.shoes"),("hair","Human.short"),("suit","Human.male_")):
    o=next(o for o in bpy.data.objects if (o.name==pre if key=="body" else o.name.startswith(pre))); W=np.zeros((len(o.data.vertices),len(names)))
    for v in o.data.vertices:
        for g in v.groups:
            n=o.vertex_groups[g.group].name
            if n in names: W[v.index,names.index(n)]=g.weight
    X=np.array([o.matrix_world@v.co for v in o.data.vertices]); D[key+"_X"]=X; D[key+"_W"]=W/np.maximum(W.sum(1,keepdims=True),1e-9); D[key+"_F"]=np.array([list(p.vertices)+[-1]*(4-len(p.vertices)) for p in o.data.polygons]); uv=np.zeros((len(X),2))
    for l in o.data.loops: uv[l.vertex_index]=o.data.uv_layers.active.data[l.index].uv
    D[key+"_UV"]=uv; print("PART",key,o.name,X.shape,len(o.data.polygons),X.min(0).round(3),X.max(0).round(3))
np.savez(out,**D)
print("J",{n:tuple(np.round(h,3)) for n,h in zip(names,D["head"]) if n in ("head","neck_01","upperarm_l","lowerarm_l","hand_l","thigh_l","calf_l","foot_l","spine_03","pelvis")})
