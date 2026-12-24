# The name of the game as a snowed-in enamel sign, on a transparent background.   blender -b -P logo.py -- <font.ttf> <ribbon font.ttf> <out.png> [samples] [width]
import bpy, sys, random, math
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; font,font2,out=a[:3]; samples=int(a[3]) if len(a)>3 else 48; width=int(a[4]) if len(a)>4 else 1400
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=samples; sc.cycles.use_denoising=True; sc.render.film_transparent=True
random.seed(5)
def mat(n,col,rough,metal=0,emit=0,sss=0,coat=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; b.inputs['Coat Weight'].default_value=coat; b.inputs['Subsurface Weight'].default_value=sss
    if emit: b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=emit
    return m
red=mat('red',(.50,.006,.014),.42,coat=.25); gold=mat('gold',(.95,.60,.22),.24,1); snow=mat('snow',(.93,.96,1),.75,sss=.25); snow.node_tree.nodes['Principled BSDF'].inputs['Subsurface Radius'].default_value=(.05,.07,.1); cream=mat('cream',(.95,.88,.74),.5); green=mat('green',(.01,.10,.065),.45); warm=mat('warm',(1,.62,.22),.3,emit=9)
F=bpy.data.fonts.load(font); F2=bpy.data.fonts.load(font2)
def text(s,size,y,z,ex,bev,off,m,f=F,res=6,x=0):
    c=bpy.data.curves.new(s,'FONT'); c.body=s; c.font=f; c.size=size; c.align_x='CENTER'; c.extrude=ex; c.bevel_depth=bev; c.bevel_resolution=3; c.offset=off; c.resolution_u=res; c.space_character=1.10 if size>.5 else 1.03; c.materials.append(m)
    o=bpy.data.objects.new(s,c); sc.collection.objects.link(o); o.rotation_euler=(math.pi/2,0,0); o.location=(x,y,z); bpy.context.view_layer.update(); return o
def cap(o,amount):
    dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); M=o.matrix_world; pts=[]
    tris=[]; me.calc_loop_triangles()
    for t in me.loop_triangles:
        n=(M.to_3x3()@t.normal).normalized()
        if n.z<.72: continue
        p=[M@me.vertices[i].co for i in t.vertices]; tris.append((p,(p[1]-p[0]).cross(p[2]-p[0]).length/2))
    for p,ar in tris:
        k=ar*amount; 
        for _ in range(int(k)+(random.random()<k%1)):
            u,v=random.random(),random.random()
            if u+v>1: u,v=1-u,1-v
            pts.append(p[0]+(p[1]-p[0])*u+(p[2]-p[0])*v)
    top=max(q.z for q in pts); pts=[q for q in pts if q.z>top-.16 or random.random()<.12]
    mb=bpy.data.metaballs.new('snow'); mb.resolution=.022; mb.render_resolution=.016; mb.threshold=.35; ob=bpy.data.objects.new('snow',mb); sc.collection.objects.link(ob)
    for q in pts:
        e=mb.elements.new(); low=.55 if q.z<top-.16 else 1; big=.5+.5*math.sin(q.x*5.1+q.z*3)*math.sin(q.x*2.3+1); e.radius=(.064+.045*big*random.random())*low; e.co=q+Vector((0,-.012,-.002+.022*big))
        if random.random()<.03: 
            for h in range(4): e=mb.elements.new(); e.radius=.046-.007*h; e.co=q+Vector((0,-.05-.02*random.random(),-.035*h))
    mb.materials.append(snow)
rows=[('SNOW',0,1.02,1.0),('FIGHT',0,.12,1.0)]
for s,x,z,size in rows:
    text(s,size*1.18,.02,z,.10,.03,.026,gold,x=x); f=text(s,size*1.18,-.075,z,.10,.022,-.012,red,x=x); b=text(s,size*1.18,-.02,z,.13,.03,.018,gold,x=x); cap(b,900); bpy.data.objects.remove(b)
# ribbon with the promise
import bmesh
def ribbon(z,w,h,y):
    bm=bmesh.new(); n=60; V=[]
    for i in range(n+1):
        x=-w/2+w*i/n; b=-.10*math.cos(x/w*math.pi)+0; V.append((bm.verts.new((x,y-.12*math.cos(x/w*math.pi),z+b)),bm.verts.new((x,y-.12*math.cos(x/w*math.pi),z+b+h))))
    for i in range(n): bm.faces.new((V[i][0],V[i+1][0],V[i+1][1],V[i][1]))
    me=bpy.data.meshes.new('ribbon'); bm.to_mesh(me); o=bpy.data.objects.new('ribbon',me); sc.collection.objects.link(o); me.materials.append(green); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.03
    for q in (-1,1):
        bm=bmesh.new(); x0=q*(w/2-.22); x1=q*(w/2+.34); p=[(x0,y+.10,z-.10),(x1,y+.10,z-.06),(x1-q*.13,y+.10,z-.06+h/2),(x1,y+.10,z-.06+h),(x0,y+.10,z-.10+h)]; bm.faces.new([bm.verts.new(v) for v in p]); me=bpy.data.meshes.new('tail'); bm.to_mesh(me); o=bpy.data.objects.new('tail',me); sc.collection.objects.link(o); me.materials.append(green); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.03
ribbon(-.36,3.1,.36,-.2)
c=text('ONE MORE THROW',.27,-.37,-.262,.012,.004,0,cream,F2)
c.data.space_character=1.12; bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(c.evaluated_get(dg)); o=bpy.data.objects.new('t',me); sc.collection.objects.link(o); o.matrix_world=c.matrix_world; bpy.data.objects.remove(c)
for v in me.vertices: x=v.co.x; v.co.y+=-.10*math.cos(x/3.1*math.pi); v.co.z+=.12*math.cos(x/3.1*math.pi)-.12
def area(loc,size,e,col):
    l=bpy.data.lights.new('l','AREA'); l.size=size; l.energy=e; l.color=col; o=bpy.data.objects.new('l',l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector((0,0,.6))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-2.5,-4,4.5),3,330,(1,.9,.78)); area((3.5,-3,1.2),2,120,(.55,.75,1)); area((0,2.5,3.5),4,260,(.6,.8,1)); area((0,-6,5),3,60,(1,.85,.7))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.35,.42,.6,1); w.node_tree.nodes['Background'].inputs[1].default_value=.55
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=4.5; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); co.location=(0,-10,.82-.0); co.rotation_euler=(math.pi/2-.0,0,0); sc.camera=co
sc.render.resolution_x=width; sc.render.resolution_y=int(width*.62); sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.render.filepath=out; bpy.ops.render.render(write_still=True)
