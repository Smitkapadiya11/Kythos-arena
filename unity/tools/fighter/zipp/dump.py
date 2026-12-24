import sys,bpy,numpy as np
K="C:/Users/you/Documents/KythosArena"; g,out=sys.argv[-2:]
SETS=dict(glimmer=(("body","Human"),("eyes","Human.low-poly"),("shoes","Human.shoes01"),("suit","Human.female_casualsuit02")),zipp=(("body","Human"),("eyes","Human.low-poly"),("shoes","Human.shoes03"),("suit","Human.female_sportsuit01")),bolt=(("body","Human"),))
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=K+f"/models/h_{g}.glb")
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE'); arm.data.pose_position='REST'; bpy.context.view_layer.update()
names=[b.name for b in arm.data.bones]; D=dict(names=names,head=np.array([arm.matrix_world@b.head_local for b in arm.data.bones]),tail=np.array([arm.matrix_world@b.tail_local for b in arm.data.bones]),parent=np.array([names.index(b.parent.name) if b.parent else -1 for b in arm.data.bones]))
for key,obs in SETS[g]:
    o=bpy.data.objects[obs]; W=np.zeros((len(o.data.vertices),len(names)))
    for v in o.data.vertices:
        for q in v.groups:
            n=o.vertex_groups[q.group].name
            if n in names: W[v.index,names.index(n)]=q.weight
    X=np.array([o.matrix_world@v.co for v in o.data.vertices]); D[key+"_X"]=X; D[key+"_W"]=W/np.maximum(W.sum(1,keepdims=True),1e-9); D[key+"_F"]=np.array([list(p.vertices)+[-1]*(4-len(p.vertices)) for p in o.data.polygons])
    uv=np.zeros((len(X),2)); l=o.data.uv_layers[0].data
    for lp in o.data.loops: uv[lp.vertex_index]=l[lp.index].uv
    D[key+"_UV"]=uv; print("PART",key,X.shape,X.min(0).round(3),X.max(0).round(3),uv.min(0).round(3),uv.max(0).round(3))
np.savez(out,**D)
