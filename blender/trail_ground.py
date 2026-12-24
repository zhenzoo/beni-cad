from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

U = .01


def fade(x,a,b):
    g = np.clip((x-a)/(b-a),0.,1.)
    return g*g*(3.-2.*g)


def band(x,a,b,d):
    return fade(x,a,a+d)*(1.-fade(x,b-d,b))


def lane(x):
    v = np.asarray(x,dtype=float)-2800.
    def wave(period,offset=0.):
        return np.sin((v+offset)*np.pi*2./period)
    a = (2.5*wave(360.)+1.3*wave(236.,17.))*band(x,440.,1750.,160.)
    b = (4.*wave(420.)+1.6*wave(278.,8.)+.6*wave(146.))*band(x,1650.,2820.,180.)
    c = (8.7*wave(499.)+3.6*wave(301.,104.)+1.05*wave(173.,70.))*band(x,2800.,5140.,210.)
    return a+b+c


def species(x,y):
    v = x+22.*np.sin(y*.05)+34.*np.cos(y*.031)+12.*np.sin(x*.04-y*.1)
    first = band(v,220.,1820.,153.)
    last = band(v,2540.,5440.,181.)
    track = fade(np.abs(np.abs(y)-99.),8.,21.)
    mud = fade(v,1580.,1750.)*(1.-fade(v,2610.,2810.))
    green = np.maximum(first,last)*(1.-mud)
    edge = 1.-fade(np.abs(y),332.,541.)
    return green*edge,mud*edge,track


def rug(x,y):
    v = 1.8*np.sin(y*.061+x*.034)+2.7*np.sin(y*.037-x*.057)+1.4*np.sin(.066*x)
    return lane(x)+v*fade(np.abs(y),115.,204.)*band(x,355.,5340.,110.)


def mottling(x,y):
    return .9+.12*np.sin(.018*x+.07*y)+.08*np.sin(.21*x-.05*y)+.14*np.cos(.059*x+.043*y)+.08*np.sin(.033*x-.18*y)


def surface(title,scale,strength,rough,contact=True):
    m = bpy.data.materials.new(title)
    m.use_nodes = True
    nodes,link = m.node_tree.nodes,m.node_tree.links.new
    p = nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = .205
    def math(op,a,b=None):
        z = nodes.new("ShaderNodeMath")
        z.operation = op
        for k,s in enumerate([a,b]):
            if s is None:
                continue
            if type(s) in [int,float]:
                z.inputs[k].default_value = s
            else:
                link(s,z.inputs[k])
        return z.outputs[0]
    vc = nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "Albedo"
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Roughness"].default_value = .702
    noise.inputs["Detail"].default_value = 4.
    link(nodes.new("ShaderNodeTexCoord").outputs["Object"],noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = .012
    link(noise.outputs["Fac"],bump.inputs["Height"])
    link(bump.outputs["Normal"],p.inputs["Normal"])
    grain = math("ADD",.26,math("MULTIPLY",1.4,noise.outputs["Fac"]))
    hidden = []
    if contact:
        geo = nodes.new("ShaderNodeNewGeometry")
        point = nodes.new("ShaderNodeSeparateXYZ")
        link(geo.outputs["Position"],point.inputs[0])
        x,y = point.outputs[0],point.outputs[1]
        if title=="Field / loam":
            studio = bpy.data.objects["Studio • floor"].active_material.node_tree.nodes["Principled BSDF"]
            old = studio.inputs["Alpha"].links[0].from_node
            reach = nodes.new("ShaderNodeVectorMath")
            reach.operation = "LENGTH"
            link(geo.outputs["Position"],reach.inputs[0])
            fog = nodes.new("ShaderNodeMapRange")
            fog.interpolation_type = "SMOOTHERSTEP"
            for key in ("From Min","From Max","To Min","To Max"):
                fog.inputs[key].default_value = old.inputs[key].default_value
            link(reach.outputs["Value"],fog.inputs["Value"])
            link(fog.outputs["Result"],p.inputs["Alpha"])
            weight = math("SUBTRACT",1.,vc.outputs["Alpha"])
            for key,b in (("Roughness",rough),("Coat Weight",0.),("Specular IOR Level",.205),("Metallic",0.)):
                a = studio.inputs[key].default_value
                link(math("ADD",b,math("MULTIPLY",float(a-b),weight)),p.inputs[key])
            p.inputs["Coat Roughness"].default_value = studio.inputs["Coat Roughness"].default_value
            link(math("ADD",.00012,math("MULTIPLY",.01188,vc.outputs["Alpha"])),bump.inputs["Distance"])
            link(math("ADD",.158,math("MULTIPLY",.152,vc.outputs["Alpha"])),bump.inputs["Strength"])
        def falloff(x,y,w,h):
            a,b = math("DIVIDE",x,w),math("DIVIDE",y,h)
            return math("EXPONENT",math("MULTIPLY",-1.,math("ADD",math("MULTIPLY",a,a),math("MULTIPLY",b,b))))
        def depth():
            a = nodes.new("ShaderNodeValue")
            hidden.append(a.outputs[0])
            return a.outputs[0]
        disc = falloff(x,math("SUBTRACT",math("ABSOLUTE",y),.99),.194,.127)
        body = falloff(math("SUBTRACT",x,depth()),y,1.012,.922)
        grain = math("MULTIPLY",grain,math("SUBTRACT",1.,math("MULTIPLY",disc,depth())))
        grain = math("MULTIPLY",grain,math("SUBTRACT",1.,math("MULTIPLY",body,depth())))
    c = nodes.new("ShaderNodeVectorMath")
    c.operation = "SCALE"
    link(vc.outputs["Color"],c.inputs[0])
    link(grain,c.inputs["Scale"])
    link(c.outputs[0],p.inputs["Base Color"])
    return m,hidden


def geometry(sc,name,pts,faces,tint,mat,soft=False):
    p = bpy.data.meshes.new(name)
    n = len(faces)
    k = faces.shape[1]
    p.vertices.add(len(pts))
    p.vertices.foreach_set("co",np.ascontiguousarray(U*pts,dtype="f4").ravel())
    p.loops.add(k*n)
    p.loops.foreach_set("vertex_index",np.ascontiguousarray(faces,dtype="i4").ravel())
    p.polygons.add(n)
    p.polygons.foreach_set("loop_start",np.arange(n,dtype="i4")*k)
    if soft:
        p.polygons.foreach_set("use_smooth",np.ones(n,dtype=bool))
    p.update(calc_edges=True)
    attr = p.color_attributes.new(name="Albedo",type="FLOAT_COLOR",domain="POINT")
    color = np.ones((len(pts),4),dtype="f4")
    if tint.ndim==2 and tint.shape[1]==4:
        color[:] = tint
    else:
        color[:,:3] = tint
    attr.data.foreach_set("color",color.ravel())
    o = bpy.data.objects.new(name,p)
    sc.collection.objects.link(o)
    p.materials.append(mat)
    return o


def substrate(sc,m,rng):
    x = np.r_[-2960.,-1750.,-1110.,-780.,-570.,-335.,-120.,np.arange(0.,5611.,2.),5900.,6370.,7040.,8800.,10900.]
    y = np.r_[-3400.,-1110.,-960.,-620.,np.arange(-560.,-130.,13.),np.arange(-130.,131.,6.5),np.arange(144.,561.,13.),620.,960.,1110.,3400.]
    X,Y = np.meshgrid(x,y)
    u,v = X.ravel(),Y.ravel()
    z = rug(u,v)
    grass,earth,trail = species(u,v)
    colors = np.array([.032,.041,.054])*np.ones((len(u),1))
    base = np.stack([.076+.008*trail,.110+.029*trail,.032+.004*trail],axis=-1)
    mix = (.95+.28*trail)[:,None]*np.array([.216,.116,.058])
    colors = colors*(1.-grass-earth)[:,None]+base*grass[:,None]+mix*earth[:,None]
    amount = np.clip(earth+grass,0.,1.)
    colors *= (1.+amount*(mottling(u,v)*(.88+.25*rng.random(len(u)))-1.))[:,None]
    colors = np.column_stack([colors,amount])
    z -= .05*(1.-fade(np.abs(v),320.,410.))
    p = np.arange(X.size,dtype="i4").reshape(X.shape)[:-1,:-1].ravel()
    faces = p[:,None]+np.array([0,1,len(x)+1,len(x)])
    return geometry(sc,"Track • turf and sand",np.array([u,v,z]).T,faces,colors,m,True)


def blades(sc,mat,rng):
    n = 354000
    x = rng.uniform(240.,5450.,n)
    y = rng.uniform(-487.,487.,n)
    g,_,track = species(x,y)
    use = (g*(.46+.54*track)>rng.random(n))&(np.abs(y)<424.)
    x,y,g,track = x[use],y[use],g[use],track[use]
    n = len(x)
    p = np.column_stack([x,y,rug(x,y)-.52])
    ang = rng.uniform(0.,6.28318,n)
    direction = np.column_stack([np.cos(ang),np.sin(ang),np.zeros(n)])
    width = direction*rng.uniform(.27,.98,(n,1))
    height = (rng.uniform(3.6,12.,n)+3.3*np.sin(.077*x+.013*y))*(.17+.83*track)*(.75+.25*g)
    bend = np.column_stack([rng.uniform(-1.9,5.2,n),rng.uniform(-2.2,2.2,n),np.zeros(n)])
    mid = p+.26*bend
    mid[:,2] += .58*height
    top = p+bend
    top[:,2] += height
    pts = np.stack([p-width,p+width,mid+.61*width,mid-.61*width,top],axis=1).reshape(-1,3)
    triangles = np.array([[0,1,2],[0,2,3],[3,2,4]])
    faces = (5*np.arange(n)[:,None,None]+triangles).reshape(-1,3)
    straw = rng.random(n)>.936
    base = np.where(straw[:,None],[.31,.23,.082],[.126,.243,.042])
    light = (.47+.93*rng.random(n))*mottling(x,y)
    hue = base*light[:,None]
    hue[:,0] *= rng.uniform(.72,1.36,n)
    tint = (hue[:,None,:]*np.array([.36,.34,.86,.8,1.37])[None,:,None]).reshape(-1,3)
    return geometry(sc,"Track • blades",pts,faces,tint,mat)


def grit(sc,m,rng):
    n = 19800
    x = rng.uniform(1490.,2930.,n)
    y = rng.uniform(-424.,424.,n)
    _,dirt,track = species(x,y)
    ok = dirt>rng.random(n)
    x,y,track = x[ok],y[ok],track[ok]
    n = len(x)
    r = np.minimum(6.5,.45+rng.exponential(1.14,n))*(.36+.64*track)
    a = np.arange(5)[None,:]*np.pi*.4+rng.uniform(0.,6.28,(n,1))
    d = r[:,None]*rng.uniform(.83,1.21,(n,5))
    ox,oy = np.cos(a)*d,np.sin(a)*d*.76
    origin = np.column_stack([x,y,rug(x,y)-.19])
    ring = np.stack([ox,oy,d*rng.uniform(.09,.38,(n,5))],axis=2)
    upper = np.stack([r*.14,r*-.11,r*rng.uniform(.44,.85,n)],axis=1)
    pts = (origin[:,None,:]+np.concatenate([ring,upper[:,None,:]],axis=1)).reshape(-1,3)
    ids = np.array([[i,(i+1)%5,5] for i in range(5)])
    faces = (6*np.arange(n)[:,None,None]+ids).reshape(-1,3)
    colors = np.where(rng.random((n,1))<.26,[.151,.124,.102],[.287,.182,.101])
    tint = np.repeat(colors*rng.uniform(.62,1.35,(n,1)),6,axis=0)
    return geometry(sc,"Track • gravel",pts,faces,tint,m,True)


def block(sc,m,name,lo,hi,col,radius):
    low,high = np.asarray(lo),np.asarray(hi)
    pts = np.array([[u,v,w] for w in (0,1) for v in (0,1) for u in (0,1)])
    verts = pts*(high-low)+low
    faces = np.array([[0,2,3,1],[4,5,7,6],[0,1,5,4],[1,3,7,5],[3,2,6,7],[2,0,4,6]])
    o = geometry(sc,name,verts,faces,np.array(col),m)
    bevel = o.modifiers.new("Cast edge","BEVEL")
    bevel.width = U*radius
    bevel.segments = 3
    bevel.harden_normals = True
    return o


class Course:
    def __init__(self,sc,lip,wall):
        rng = np.random.default_rng(349)
        ground,a = surface("Field / loam",88.,.31,.805)
        turf,b = surface("Field / grass",37.,.088,.71)
        stone,c = surface("Field / clay",53.,.22,.82)
        concrete,d = surface("Edge / limestone",47.,.39,.74)
        panel,_ = surface("Wall / cast",21.,.36,.71,False)
        self.exposure = [a,b,c,d]
        self.plants = [substrate(sc,ground,rng),blades(sc,turf,rng),grit(sc,stone,rng)]
        self.edge = [block(sc,concrete,"Kerb • top",(lip+91.,-900.,-7.),(wall+2200.,900.,80.),(.19,.198,.204),1.26)]
        for k in range(-2,3):
            y = k*355.
            self.edge.append(block(sc,concrete,"Kerb • face",(lip,y-177.,-5.),(lip+90.5,y+177.,80.),(.286,.284,.268),2.35))
        self.wall = [block(sc,panel,"Wall • stone",(wall,-1710.,79.),(wall+120.,1010.,735.),(.092,.115,.136),2.2)]
        self.fixed = self.plants+self.edge+self.wall
        self.lip = lip
        self.x = wall
        self.light = bpy.data.lights.new("Wall return",type="AREA")
        self.light.shape = "RECTANGLE"
        self.light.size,self.light.size_y = 3.05,2.44
        self.light.specular_factor = .46
        self.light.color = (1.,.965,.924)
        self.light.use_shadow = False
        lamp = bpy.data.objects.new("Wall • bounce",self.light)
        sc.collection.objects.link(lamp)
        lamp.location = Vector((-1.4,-3.5,4.65))
        lamp.rotation_euler = (Vector((.02,0.,1.95))-lamp.location).to_track_quat("-Z","Y").to_euler()

    def update(self,row):
        x = row["xy"][0]
        self.light.energy = 136.*float(fade(x,self.x-660.,self.x-84.))
        for o in self.fixed:
            o.location.x = -U*x
        for group,hidden in [(self.edge,x<self.lip-2100.),(self.wall,x<self.x-2300.),
                             (self.plants[1:],x>6350.)]:
            for ob in group:
                if ob.hide_render!=hidden:
                    ob.hide_render = ob.hide_viewport = bool(hidden)
        for cx,tire,base in self.exposure:
            cx.default_value = U*row["base"][0]
            tire.default_value = .84*np.exp(-max(0.,min(row["bottom"]))/3.1)
            base.default_value = .54*np.exp(-max(0.,row["base"][2]-row["ground"]-84.)/114.)
