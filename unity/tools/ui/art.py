# Draws the pictures the menus are made of: icons, knitted pattern, stitched borders, snow on top of buttons, light bulbs.   python art.py <folder ui>
import sys, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
O=sys.argv[1]+'/'; K=4; N=128*K
def icon(name, draw):
    im=Image.new('L',(N,N),0); d=ImageDraw.Draw(im); W=7*K
    s=lambda p:[(x*K,y*K) for x,y in p]
    class D:
        def line(_,*p,w=7):
            q=s(p); d.line(q,fill=255,width=int(w*K),joint='curve')
            for x,y in (q[0],q[-1]): r=w*K/2; d.ellipse((x-r,y-r,x+r,y+r),fill=255)
        def dot(_,x,y,r): d.ellipse(((x-r)*K,(y-r)*K,(x+r)*K,(y+r)*K),fill=255)
        def ring(_,x,y,r,w=7,a=0,b=360): d.arc(((x-r)*K,(y-r)*K,(x+r)*K,(y+r)*K),a,b,fill=255,width=int(w*K))
        def poly(_,*p,fill=255): d.polygon(s(p),fill=fill)
        def rect(_,x,y,X,Y,r=6,w=7): d.rounded_rectangle((x*K,y*K,X*K,Y*K),r*K,outline=255,width=int(w*K))
    draw(D()); a=im.resize((128,128),Image.LANCZOS); o=Image.new('RGBA',(128,128),(255,255,255,0)); o.putalpha(a); o.save(O+name+'.png')
def crouch(d): d.dot(70,30,12); d.line((64,48),(44,74),(74,82),(58,108)); d.line((60,54),(84,66),(96,56)); d.line((46,78),(34,106)); d.line((22,114),(106,114)); d.line((104,24),(104,42)); d.line((96,36),(104,44),(112,36),w=6)
def roll(d): d.ring(64,66,34,a=-60,b=215); d.poly((96,18),(100,48),(72,38)); d.dot(64,60,10); d.line((56,76),(72,80),w=9); d.line((20,114),(108,114))
def adrenaline(d): d.line((16,68),(38,68),(50,34),(68,100),(80,56),(88,68),(112,68))
def boulder(d): d.ring(74,62,38); d.ring(66,54,9,w=5); d.ring(88,72,6,w=5); d.line((8,50),(24,50)); d.line((4,68),(24,68)); d.line((12,86),(28,86)); d.line((20,112),(112,112))
def whiteout(d):
    d.ring(44,62,20,a=95,b=290); d.ring(70,48,24,a=185,b=350); d.ring(94,66,17,a=-85,b=95); d.line((42,82),(94,82)); d.line((30,98),(60,98),w=6); d.line((74,98),(100,98),w=6); d.line((46,112),(84,112),w=6)
def trap(d):
    d.poly((14,104),(30,56),(44,104)); d.poly((36,104),(62,24),(82,104)); d.poly((74,104),(98,50),(114,104)); d.line((10,112),(118,112))
def rush(d): d.dot(84,30,12); d.line((76,48),(54,78),(76,92),(66,116)); d.line((54,78),(28,96)); d.line((78,50),(102,62),(94,78)); d.line((8,40),(40,40)); d.line((4,58),(32,58)); d.line((10,76),(26,76))
def snowfall(d):
    for x,y in ((34,60),(64,76),(94,56)): d.line((x,y-42),(x,y-18),w=6); d.dot(x,y,11)
    d.ring(64,108,44,a=180,b=360,w=6) if False else d.line((18,108),(110,108)); d.dot(44,96,4); d.dot(84,94,4)
def globe(d): d.ring(64,64,46); d.line((18,64),(110,64),w=6); d.line((64,18),(64,110),w=6); 
def info(d): d.ring(64,64,46); d.dot(64,42,6); d.line((64,60),(64,88),w=9)
def lock(d): d.rect(30,58,98,108,8); d.ring(64,58,22,a=180,b=360); d.dot(64,82,7)
def book(d): d.line((64,34),(64,104)); d.line((64,34),(48,24),(18,24),(18,92),(48,92),(64,104),(80,92),(110,92),(110,24),(80,24),(64,34))
def out(d): d.line((56,26),(26,26),(26,102),(102,102),(102,72)); d.line((58,70),(102,26)); d.line((74,24),(104,24),(104,54))
def gear(d):
    for i in range(8): a=i*math.pi/4; d.line((64+34*math.cos(a),64+34*math.sin(a)),(64+46*math.cos(a),64+46*math.sin(a)),w=14)
    d.ring(64,64,37,w=13); d.ring(64,64,15,w=1)
def speed(d): d.ring(64,74,44,a=170,b=370); d.line((64,74),(88,48)); d.dot(64,74,8)
for n,f in dict(crouch=crouch,roll=roll,sp2_bolt=adrenaline,sp2_tanko=boulder,sp2_zipp=whiteout,sp2_mossbot=trap,sp2_pincer=rush,sp2_glimmer=snowfall,globe=globe,info=info,lock=lock,book=book,out=out,gear=gear,speed=speed).items(): icon(n,f)

# ---- knitted band: every stitch is a small V of wool ----
CREAM,RED,GREEN=(243,232,210),(166,26,38),(20,74,58)
rows=["................................","#...#...#...#...#...#...#...#...",".#.#.#.#.#.#.#.#.#.#.#.#.#.#.#.#","..#...#...#...#...#...#...#...#.","................................",
"......#...............#.........","......#..............###........","...#..#..#..........#####.......","....#.#.#............###........",".....###............#####.......","..#######..........#######......",".....###............#####.......","....#.#.#..........#######......","...#..#..#........#########.....","......#...............#.........","......#...............#.........",
"................................","..#...#...#...#...#...#...#...#.",".#.#.#.#.#.#.#.#.#.#.#.#.#.#.#.#","#...#...#...#...#...#...#...#...","................................"]
sw,sh=16,12; H=len(rows); im=np.zeros((H*sh,32*sw,3),np.float32)
yy,xx=np.mgrid[0:sh*3,0:sw]; u=(xx+.5)/sw*2-1
for j in range(H):
    for i in range(32):
        c=np.array(CREAM if rows[j][i]=='#' else RED,np.float32)*(1+.05*random.uniform(-1,1))
        for k in range(sw):
            x=(k+.5)/sw*2-1; ax=abs(x); top=j*sh+int((1-ax)*sh*.75)-2      # V: the arms go up to the sides
            for t in range(sh+3):
                y=(top+t)%(H*sh); v=t/(sh+2); edge=(1-abs(v*2-1)**3)*(1-abs(ax*2-1)**4*.55); fibre=.93+.07*math.sin((t*2.1+ax*9)); im[y,i*sw+k]=c*(.42+.62*edge)*fibre
Image.fromarray(np.clip(im,0,255).astype(np.uint8)).save(O+'knit.png')

# ---- stitched border, stretched by repeating the dash ----
n=96; k=4; a=Image.new('L',(n*k,n*k),0); d=ImageDraw.Draw(a); r=20*k; m=9*k
box=(m,m,n*k-m-1,n*k-m-1); solid=Image.new('L',a.size,0); ImageDraw.Draw(solid).rounded_rectangle(box,r,outline=255,width=int(2.6*k)); s=np.array(solid).astype(np.float32); Y,X=np.mgrid[0:n*k,0:n*k]/k
c=32; cut=np.ones_like(s)
midx=(X>c)&(X<n-c); midy=(Y>c)&(Y<n-c); per=16
cut[midx&(((X-c)%per)>per*.6)]=0; cut[midy&(((Y-c)%per)>per*.6)]=0
ang=np.degrees(np.arctan2(np.minimum(np.abs(Y-c),np.abs(Y-(n-c))),np.minimum(np.abs(X-c),np.abs(X-(n-c)))))
cor=((X<=c)|(X>=n-c))&((Y<=c)|(Y>=n-c)); cut[cor&((ang<14)|((ang>40)&(ang<50))|(ang>76))]=0
o=Image.new('RGBA',(n,n),(255,255,255,0)); o.putalpha(Image.fromarray((s*cut).astype(np.uint8)).resize((n,n),Image.LANCZOS)); o.save(O+'stitch.png')

# ---- snow lying on a button ----
def snow(name,w,h,seed):
    rnd=np.random.RandomState(seed); k=2; W,Hh=w*k,h*k; x=np.arange(W)/W; low=np.zeros(W)
    for f,am in ((3,.2),(5,.17),(9,.12),(17,.06)): low+=am*np.sin(2*np.pi*f*x+rnd.rand()*6.28)
    low=.42+low*.55; e=np.minimum(x,1-x)*W/(26*k); 
    for q in range(5):
        c=rnd.uniform(.08,.92); low=np.maximum(low,(.62+rnd.rand()*.3)*np.exp(-((x-c)*W/(9*k+rnd.rand()*8*k))**2))
    up=.16-.07*np.sin(np.pi*x)*1.2+.03*np.sin(2*np.pi*4*x+1); low=np.where(e<1,up+(low-up)*np.sqrt(np.clip(e,0,1)),low); y=(np.arange(Hh)/Hh)[:,None]
    a=np.clip((low[None]-y)*Hh/2,0,1)*np.clip((y-up[None])*Hh/2,0,1); depth=np.clip((y-up)/(np.maximum(low-up,.01)),0,1); shade=1-.30*depth**2.2; col=np.stack([shade*250,shade*252+3*depth,np.minimum(255,shade*255+26*depth)],-1)
    Image.fromarray(np.dstack([col,a*255]).clip(0,255).astype(np.uint8),'RGBA').resize((w,h),Image.LANCZOS).save(O+name+'.png')
snow('snow_a',512,64,3); snow('snow_b',512,64,8)

# ---- bulb: glass, bright middle, brass cap ----
n=64; k=4; im=Image.new('RGBA',(n*k,n*k),(0,0,0,0)); d=ImageDraw.Draw(im); d.rounded_rectangle((25*k,4*k,39*k,17*k),3*k,fill=(120,92,50,255))
for i in range(4): d.line((25*k,(7+i*3)*k,39*k,(6+i*3)*k),fill=(70,50,26,255),width=k)
im=im.resize((n,n),Image.LANCZOS); im.save(O+'cap.png')
Y,X=np.mgrid[0:n,0:n]; t=np.clip((Y-15)/44,0,1); w=np.sin(np.pi*np.clip(t,0,1)**.62)*13+.01; dx=np.abs(X-31.5); a=np.clip(w-dx+.5,0,1)*((Y>14)&(Y<60)); core=np.exp(-((X-31.5)/7)**2-((Y-34)/12)**2); hi=np.exp(-((X-26)/2.4)**2-((Y-28)/6)**2)
v=np.clip(.66+.5*core+.6*hi,0,1); Image.fromarray(np.dstack([v*255,v*255,v*255,a*255]).astype(np.uint8),'RGBA').save(O+'bulb.png')
