import bpy,sys
K=sys.argv[-1]; R=[]
for f in ("/unity/old_look/fighters/pincer.fbx","/unity/work/pike/out/pincer.fbx"):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=K+f); a=next(o for o in bpy.data.objects if o.type=="ARMATURE"); m=next(o for o in bpy.data.objects if o.type=="MESH"); R.append({b.name:(a.matrix_world@b.matrix_local,b.parent.name if b.parent else None) for b in a.data.bones}); print("CK",a.name,m.name,len(a.data.bones),[len([g for g in v.groups]) for v in m.data.vertices].count(0),max(len(v.groups) for v in m.data.vertices))
A,B=R; print("CK same",list(A)==list(B),all(A[k][1]==B[k][1] for k in A),max((abs(x-y)) for k in A for r,s in zip(A[k][0],B[k][0]) for x,y in zip(r,s)))
