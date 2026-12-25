import sys; sys.path.insert(0,"C:/Users/ezraw/openmind/spriglet/art/tools"); sys.dont_write_bytecode=True
from scene_kit import *
SKIN="#f69a80"
def glass(name,col,alpha,rough=.15):
    m=paint(name,col,rough); b=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    b.inputs["Alpha"].default_value=alpha; b.inputs["Specular IOR Level"].default_value=.6
    m.surface_render_method="BLENDED"; m.use_backface_culling=True; return m
GLIT=("#e07c62","#ee8d70","#fba88b","#ffd3bf")          # one color family: his own skin, only lighter toward the tips
CEN=Vector((0,0,.150))
def tail_mid(tail,swing):
    L=.50*tail
    return lambda t: Vector((-.085-.11*math.sin(math.pi*min(t,1)*.62)*tail**.5,-L*t**1.15,.115+swing*(.21*t*t-.04*math.sin(math.pi*t))*tail**.3))
def melt(o,tail,swing):
    """let the skin itself rise into the tail, and fade its paint into the tail's root color"""
    mid=tail_mid(tail,swing); v=np.array([tuple(q.co) for q in o.data.vertices]); d=v-np.array(CEN); r=np.linalg.norm(d,axis=1); u=d/r[:,None]
    big=set(max(islands(o.data),key=len)); near=np.zeros(len(v),bool)
    for part in islands(o.data):
        if len(part)>1000: near[part]=True
    t=next(k/200 for k in range(200) if (mid(k/200)-CEN).length>.215); a=np.array((mid(t)-CEN).normalized())
    ang=np.arccos(np.clip(u@a,-1,1)); w=np.exp(-(ang/.40)**2)*near
    v=np.array(CEN)+u*(r+.085*w)[:,None]
    o.data.normals_split_custom_set_from_vertices([(0,0,0)]*len(v)); o.data.vertices.foreach_set("co",v.astype(np.float32).ravel()); o.data.update()
    # the ink shell is a second skin: tuck it inside where the tail begins, so no line crosses the join
    bigs=sorted((p for p in islands(o.data) if len(p)>1000),key=lambda p:np.linalg.norm(v[p]-np.array(CEN),axis=1).mean())
    if len(bigs)>1:
        q=np.array(bigs[-1]); v[q]-=u[q]*(.009*P.smooth(.45,.75,w[q]))[:,None]; o.data.vertices.foreach_set("co",v.astype(np.float32).ravel()); o.data.update()
    k=np.clip(P.smooth(.05,.60,w),0,1); lay=o.data.color_attributes.new("melt","FLOAT_COLOR","POINT"); c=srgb(GLIT[0])
    lay.data.foreach_set("color",np.column_stack([np.tile(c[:3],(len(v),1)),k]).astype(np.float32).ravel())
    for m in o.data.materials:
        n=m and m.node_tree and m.node_tree.nodes.get("spriglet_texture")
        if not n: continue
        ns,l=m.node_tree.nodes,m.node_tree.links; b=next(q for q in ns if q.type=="BSDF_PRINCIPLED")
        at,mx=ns.new("ShaderNodeVertexColor"),ns.new("ShaderNodeMix"); at.layer_name="melt"; mx.data_type="RGBA"
        l.new(at.outputs["Alpha"],mx.inputs["Factor"]); cin=[q for q in mx.inputs if q.type=="RGBA"]; l.new(n.outputs["Color"],cin[0]); l.new(at.outputs["Color"],cin[1])
        l.new(next(q for q in mx.outputs if q.type=="RGBA"),b.inputs["Base Color"])
def shimmer(name,rough=.22):
    """vertex colours, pearly sheen and thousands of tiny sparkles"""
    m=natural(name,rough,.02,60); t,l=m.node_tree.nodes,m.node_tree.links
    b=next(n for n in t if n.type=="BSDF_PRINCIPLED"); b.inputs["Specular IOR Level"].default_value=.7
    co,mix=t.new("ShaderNodeTexCoord"),t.new("ShaderNodeMath"); mix.operation="ADD"
    for k,(scale,cut,size) in enumerate(((95,.72,.30),(210,.80,.36))):
        v=t.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value=scale; l.new(co.outputs["Object"],v.inputs["Vector"])
        sep=t.new("ShaderNodeSeparateColor"); l.new(v.outputs["Color"],sep.inputs["Color"])
        a,d,p=(t.new("ShaderNodeMath") for _ in range(3)); a.operation,d.operation,p.operation="GREATER_THAN","LESS_THAN","MULTIPLY"
        l.new(sep.outputs[0],a.inputs[0]); a.inputs[1].default_value=cut
        l.new(v.outputs["Distance"],d.inputs[0]); d.inputs[1].default_value=size
        l.new(a.outputs[0],p.inputs[0]); l.new(d.outputs[0],p.inputs[1]); l.new(p.outputs[0],mix.inputs[k])
    b.inputs["Emission Color"].default_value=(1,.97,.88,1)
    g=t.new("ShaderNodeMath"); g.operation="MULTIPLY"; g.inputs[1].default_value=.75; l.new(mix.outputs[0],g.inputs[0]); fade,vc=t.new("ShaderNodeMath"),t.new("ShaderNodeVertexColor"); fade.operation="MULTIPLY"; vc.layer_name="tint"
    l.new(g.outputs[0],fade.inputs[0]); l.new(vc.outputs["Alpha"],fade.inputs[1]); l.new(fade.outputs[0],b.inputs["Emission Strength"])
    return m
def ramp(cols,t):
    c=[srgb(q) for q in cols]; t=min(max(t,0),.9999)*(len(c)-1); i=int(t); return lerp(c[i],c[i+1],t-i)
GLOW=paint("glint","#ffffff",.3,1.0)
def glint(at,r):
    n=8; e=math.radians(14); up=Vector((-math.sin(e),0,math.cos(e))); out=Vector((math.cos(e),0,math.sin(e)))
    pts=[Vector(at)+out*.02+(Vector((0,1,0))*math.cos(TAU*i/n)+up*math.sin(TAU*i/n))*(r if i%2==0 else r*.20) for i in range(n)]
    add("glint",[Vector(at)+out*.021]+pts,[(0,1+i,1+(i+1)%n) for i in range(n)],GLOW,ink=0)
def fantail(pose,tail,swing,cols):
    """a chubby root that opens into a rippling double fan, like a fancy goldfish"""
    L=.50*tail; mid=tail_mid(tail,swing)
    def frame(t):
        f=(mid(t+.01)-mid(t-.01) if t>.01 else mid(.02)-mid(0)).normalized(); s=f.cross(Vector((0,0,1))).normalized(); return f,s,s.cross(f)
    def core(t,a):
        q=t*.55; f,s,up=frame(q); k=(1-t**1.6)**1.1+.02
        return mid(q)-s*.070*k*math.cos(a)+up*.070*k*math.sin(a)
    root=grid("tadroot",24,24,core,shimmer("tadroot",.8),lambda p:ramp(cols,max(0,-p.y/L-.30)*1.1),pose,ink=0,close=True)
    for q in range(len(root.data.vertices)):
        lay=root.data.color_attributes["tint"]; c=lay.data[q].color; lay.data[q].color=(*c[:3],float(P.smooth(.34,.75,-root.data.vertices[q].co.y/L)))
    NU,NV=46,61; v,uv=[],[]
    for i in range(NU):
        for j in range(NV):
            w=2*j/(NV-1)-1; u=i/(NU-1); a=abs(w)
            reach=.76+.36*a**1.4-.26*a**7+.018*math.cos(w*20)
            t=.22+(reach-.22)*u; f,s,up=frame(t)
            wide=(.071+.112*tail**.35*float(P.smooth(.26,.95,t)))*(1+.05*math.sin(9*u))
            v.append(mid(t)+up*w*wide+s*(.016*u*math.sin(w*9+u*3))); uv.append((u,w))
    f=[(i*NV+j,(i+1)*NV+j,(i+1)*NV+j+1,i*NV+j+1) for i in range(NU-1) for j in range(NV-1)]
    m=shimmer("tadfin",.2); m.use_backface_culling=False
    o=add("tadfin",v,f,m,ink=0); lay=o.data.color_attributes.new("tint","FLOAT_COLOR","POINT")
    for k,(u,w) in enumerate(uv):
        c=ramp(cols,max(0,mid(.22+(.76+.36*abs(w)**1.4-.26*abs(w)**7-.22)*u).y/-L-.30)*1.35); ray=.5+.5*math.cos(w*20); c=lerp(c,(1,1,1,1),.22*ray*u); edge=max(0,(u-.93)/.07); lay.data[k].color=(*lerp(c,(1,1,1,1),.45*edge)[:3],float(P.smooth(.30,.78,-v[k].y/L)))
    o.matrix_world=pose
    rim=[v[j] for j in range(NV)][::-1][:0]+[v[i*NV] for i in range(NU)]+[v[(NU-1)*NV+j] for j in range(NV)]+[v[i*NV+NV-1] for i in reversed(range(NU))]
    r=tube("finrim",rim,.0016,paint("finline","#a8553f"),0,6); r.matrix_world=pose
    sc=pose.to_scale().x
    for u,w,q in ((.80,-.55,.030),(.70,.52,.018),(.93,.62,.034),(.97,-.88,.018),(.80,.02,.016)):
        glint(pose@v[int(u*(NU-1))*NV+int((w+1)/2*(NV-1))],q*(.5+.5*sc)*tail**.3)
def tadpole(at,yaw,scale,tail=1.0,eyes="girl",legs=False,swing=1.0,tilt=0):
    before=set(bpy.data.objects)
    pose=spriglet("tad",str(EYES/"tp_body"),EYES/f"{eyes}.png",0,at,yaw,scale,eye_grow=1.12)
    if tilt: pose=pose@Matrix.Rotation(math.radians(tilt),4,"Y")
    for o in set(bpy.data.objects)-before:
        if o.type!="MESH": continue
        link=o.get("spriglet_link")
        if link=="spriglet_tail": bpy.data.objects.remove(o); continue
        o.matrix_world=pose
        if link=="spriglet_body":
            v=np.array([tuple(q.co) for q in o.data.vertices]); gone=[i for part in islands(o.data) if len(part)<1000 for i in part]
            d=v-[0,0,.165]; r=np.linalg.norm(d,axis=1); u=d/r[:,None]
            ell=1/np.sqrt((u[:,0]/.168)**2+(u[:,1]/.200)**2+(u[:,2]/.158)**2)      # round underside, no thighs
            w=1-P.smooth(.12,.24,v[:,2]); v=np.array([0,0,.165])+u*(r*(1-w)+ell*w)[:,None]
            o.data.normals_split_custom_set_from_vertices([(0,0,0)]*len(v))
            o.data.vertices.foreach_set("co",v.astype(np.float32).ravel())
            b=bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table()
            bmesh.ops.delete(b,geom=[b.verts[i] for i in gone],context="VERTS"); b.to_mesh(o.data); b.free(); melt(o,tail,swing)
    fantail(pose,tail,swing,GLIT)
    if legs:
        skin=paint("foot","#f3805f")
        for s in (1,-1):
            f=pose@Matrix.Translation((.105,.092*s,.014))@Matrix.Rotation(.30*s,4,"Z")
            for y,x in ((-.024,.026),(0,.038),(.024,.026)):
                o=ball("toe",skin,(0,0,0),(.028,.0165,.0150)); o.matrix_world=f@Matrix.Translation((x,y,0))
            o=ball("heel",skin,(0,0,0),(.044,.036,.022)); o.matrix_world=f@Matrix.Translation((-.008,0,.004))
    return pose
WATER=glass("water","#8fd3d6",.62); FOAM=paint("ripple","#e9fbf6",.4)
def pearl(name,rimcol,lo,hi):
    m=glass(name,"#ffffff",.2,.08); t,l=m.node_tree.nodes,m.node_tree.links; b=next(n for n in t if n.type=="BSDF_PRINCIPLED")
    lw=t.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value=.5
    for out,stops in (("Base Color",((0,"#eafaff"),(.40,"#bfeaf2"),(.60,"#b9c8ff"),(.76,"#f2a9e2"),(1,rimcol))),("Alpha",((0,lo),(.42,lo*2.2),(.68,.62),(1,hi)))):
        r=t.new("ShaderNodeValToRGB"); e=r.color_ramp.elements
        while len(e)<len(stops): e.new(.5)
        for q,(p,c) in zip(e,stops): q.position=p; q.color=srgb(c) if isinstance(c,str) else (c,c,c,1)
        l.new(lw.outputs["Facing"],r.inputs["Fac"]); l.new(r.outputs["Color"],b.inputs[out])
    b.inputs["Emission Color"].default_value=(1,1,1,1); b.inputs["Emission Strength"].default_value=.06
    return m
JELLY=pearl("jelly","#6fc3e6",.12,.98); LINE=paint("jline","#7fb3cf")
CUP=natural("cup",.45,.12,34); SC=paint("sc","#fff1d8")
def pond(y,r=.30,h=.15):
    prof=[(r*.40,0)]+[(r*(.40+.68*math.sin(math.pi/2*t)),h*(1-math.cos(math.pi/2*t))) for t in [i/12 for i in range(1,13)]]+[(r*1.05,h*1.10),(r*.99,h*1.06),(r*.96,h*.80),(.001,h*.35)]
    o=lathe("cup",prof,CUP,(0,y,0),64); tint(o,lambda p:(srgb("#ffe6c4") if (p.x**2+p.y**2)**.5<.985*r*(.40+.68*math.sin(math.acos(max(-1,1-p.z/h)))) else lerp(srgb("#c23a2a"),srgb("#e2604a"),p.z/h)))
    for a,k,w in ((-.95,.50,.026),(-.52,.78,.020),(-.22,.36,.032),(.10,.74,.022),(.38,.42,.028),(.72,.72,.024),(1.05,.45,.026)):
        zz=h*k; q=r*(.40+.68*math.sin(math.acos(1-k))); d=Vector((math.cos(a),math.sin(a),0)); ball("wart",SC,Vector((0,y,zz))+d*(q+.004),(w,w*.85,.008),d*(k+.15)+Vector((0,0,-(1-k)*.8)),ink=.0014)
    z=h*.90
    add("water",[(0,y,z)]+[(r*math.cos(TAU*i/64),y+r*math.sin(TAU*i/64),z) for i in range(64)],[(0,1+i,1+(i+1)%64) for i in range(64)],WATER,ink=0)
    return z
def ripple(x,y,z,r):
    tube("ripple",[(x+r*math.cos(TAU*i/60),y+r*math.sin(TAU*i/60),z+.001) for i in range(61)],.0022,FOAM,0)
def lily(x,y,z,r,flower=False,turn=0):
    pad=paint("pad","#9dbb58"); n=40; a0=turn+.22; pts=[(x+r*math.cos(a0+(TAU-.44)*i/n),y+r*math.sin(a0+(TAU-.44)*i/n),z+.004) for i in range(n+1)]
    add("pad",[(x,y,z+.003)]+pts,[(0,1+i,2+i) for i in range(n)],pad,ink=0)
    tube("padrim",pts,.0045,paint("padrim","#86a346"),.0012)
    if flower: blossom(Matrix(),(x,y,z+.012),(0.25,0,1),r*.55)
E0=math.radians(14); UP=Vector((-math.sin(E0),0,math.cos(E0))); OUTV=Vector((math.cos(E0),0,math.sin(E0)))
def bubble(x,y,z,q,wob=0):
    n=lathe("jelly",[(q*max(math.sin(math.pi*i/48),1e-4)*(1+wob*math.cos(math.pi*i/48)),-q*math.cos(math.pi*i/48)*(1-abs(wob)*.4)) for i in range(49)],JELLY,(x,y,z),72,0)
    c=Vector((x,y,z)); sh=paint("shine","#ffffff",.3,.7); Y=Vector((0,1,0))
    def arc(a0,a1,r,w): tube("shine",[c+OUTV*q*1.02+(Y*math.cos(a)+UP*math.sin(a))*q*r for a in [a0+(a1-a0)*i/20 for i in range(21)]],lambda t:q*w*math.sin(math.pi*min(max(t,.02),.98))**.6,sh,0)
    tube("jring",[c+(Y*math.cos(TAU*i/90)+UP*math.sin(TAU*i/90))*q*1.0 for i in range(91)],.0014,LINE,0)
    arc(2.05,2.75,.80,.040); arc(2.92,3.02,.80,.032); arc(5.35,5.75,.86,.016)
def leafpad(x,y,z,r,turn=0,buds=True):
    """a round lily leaf with a raised rim, a notch at the side and veins"""
    pad=natural("pad",.6,.12,30); n,m=72,12; v=[]
    for j in range(m+1):
        for i in range(n+1):
            a=turn+.16+(TAU-.32)*i/n; q=r*j/m; v.append((x+q*math.cos(a),y+q*math.sin(a),z+.004+.020*(j/m)**4*(r/.2)))
    f=[(j*(n+1)+i,(j+1)*(n+1)+i,(j+1)*(n+1)+i+1,j*(n+1)+i+1) for j in range(m) for i in range(n)]
    o=add("pad",v,f,pad,ink=0)
    def col(p):
        d=math.hypot(p.x-x,p.y-y)/r; a=math.atan2(p.y-y,p.x-x)-turn
        vein=max(0,math.cos(a*11))**24*(d<.93)*min(1,d*2); return lerp(lerp(srgb("#a9cc62"),srgb("#7fae4a"),d**2),srgb("#d3e795"),.7*vein+.6*(d>.93))
    tint(o,col); tube("padrim",[v[m*(n+1)+i] for i in range(n+1)],.0030,paint("padrim","#4f7a35"),0)
def lotus(x,y,z,s):
    a,b=paint("lotus","#ffd0e2",.6),paint("lotus2","#ffb0cf",.6)
    for ring,(n,tilt,q,mm) in enumerate(((8,.28,1.0,b),(7,.62,.86,a),(5,1.0,.66,a))):
        for i in range(n):
            t=TAU*(i+.5*ring)/n; d=Vector((math.cos(t)*math.cos(tilt),math.sin(t)*math.cos(tilt),math.sin(tilt)))
            o=ball("lp",mm,(0,0,0),(s*.23*q,s*.08,s*.52*q),ink=.0014); o.matrix_world=Matrix.Translation(Vector((x,y,z+s*.08))+d*s*.42*q)@d.to_track_quat("Z","X").to_matrix().to_4x4()
    ball("lh",paint("lh","#ffd35c"),(x,y,z+s*.26),(s*.13,)*3)

# --- the catching pond: throw the net while his eyes are up. Free, two catches a week ---
bpy.data.objects["floor"].data.materials[0]=paint("meadow","#cfdc8e")
RX,RY=.62,.86
def ell(k,a): return Vector((RX*k*math.cos(a)*(1+.05*math.sin(3*a+1)),RY*k*math.sin(a)*(1+.04*math.sin(2*a)),0))
wm=natural("pondwater",.12,.03,14); v=[(0,0,.030)]+[tuple(ell(q/10,TAU*i/96)+Vector((0,0,.030))) for q in range(1,11) for i in range(96)]
fc=[(0,1+i,1+(i+1)%96) for i in range(96)]+[(1+96*g+i,1+96*(g+1)+i,1+96*(g+1)+(i+1)%96,1+96*g+(i+1)%96) for g in range(9) for i in range(96)]
tint(add("pondwater",v,fc,wm,ink=0),lambda p: lerp(srgb("#4f9fb0"),srgb("#a6dcd6"),(math.hypot(p.x/RX,p.y/RY))**3))
rng=random.Random(5); stone=natural("stone",.85,.35,40)
for i in range(30):
    a=TAU*i/30+rng.uniform(-.04,.04); q=ell(1.05,a); z=rng.uniform(.045,.075); o=ball("stone",stone,(q.x,q.y,z*.55),(rng.uniform(.065,.085),rng.uniform(.085,.11),z),(rng.uniform(-.2,.2),rng.uniform(-.2,.2),1)); c=rng.choice(("#cfc3b0","#bfb6aa","#ddd0b8","#b3b0a6"))
    tint(o,lambda p,c=c: srgb(c))
grass(9,[(-.70,-.55),(-.80,.10),(-.66,.62),(-.55,.86),(-.35,-1.02),(.45,1.0)])
for y,h in ((.50,.62),(.60,.74),(.70,.56),(-.62,.58),(-.72,.68)):                 # reeds
    x=-.66; tube("reed",[(x,y,0),(x-.01,y+.01,h*.6),(x-.03,y+.03,h)],.007,paint("reed","#7f9c45")); tube("cattail",[(x-.012,y+.012,h*.66),(x-.024,y+.024,h*.92)],.021,paint("cattail","#8a5a34"),.0016,14)
def ring(x,y,r): tube("ripple",[(x+r*.8*math.cos(TAU*i/60),y+r*math.sin(TAU*i/60),.032) for i in range(61)],.0026,FOAM,0)
spriglet("wild","p_hide" if False else "body_BC01_PT02",EYES/"boy.png",9,(.06,.10,-.165),4,1.0); ring(.10,.10,.225); ring(.12,.10,.29)
leafpad(.30,-.42,.032,.17,turn=2.6); leafpad(-.18,-.50,.032,.13,turn=4); leafpad(.10,.60,.032,.12,turn=1); lotus(-.17,-.49,.045,.13); lotus(.12,.61,.045,.085)
for x,y,q in ((.30,.34,.014),(.34,.38,.009),(.26,.40,.011),(.22,-.10,.010)): bubble(x,y,.036+q*.6,q)
# net, swinging down from the right
hoop,wood=paint("hoop","#c98b4a",.6),natural("handle",.75,.4,30,(1,1,.1)); C=Vector((.10,.50,.62)); ax=Vector((.35,-.45,-.80)).normalized(); e1=ax.orthogonal().normalized(); e2=ax.cross(e1); R=.185
tube("hoop",[C+(e1*math.cos(TAU*i/60)+e2*math.sin(TAU*i/60))*R for i in range(61)],.0095,hoop,.0018,10)
cord=paint("cord","#fff6e4",.8)
def bag(a,t): return C-ax*(.27*t)+(e1*math.cos(a)+e2*math.sin(a))*R*math.sqrt(max(1-t**2.2,0))
for i in range(18):
    for s in (1,-1): tube("cord",[bag(TAU*i/18+s*t*1.1,t) for t in [k/14 for k in range(15)]],.0022,cord,.0006,5)
side=max((e1*math.cos(TAU*k/90)+e2*math.sin(TAU*k/90) for k in range(90)),key=lambda q:q.y+.35*q.z); o=tube("handle",[C+side*R,C+side*(R+.30)+Vector((0,.02,.02)),C+side*(R+.62)+Vector((0,.05,.05))],.0135,wood,.0018,12); tint(o,lambda p: srgb("#a9713f"))
for y,z,q in ((-.12,.33,.022),(.33,.30,.016),(.12,.40,.014)): glint((.3,y,z),q)
scene.eevee.taa_render_samples=48
shoot("pond",(0,.06,.24),0,24,2.25,(1500,1000))
print("rendered")
