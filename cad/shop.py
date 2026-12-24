import math
import FreeCAD as App
import Part

V = App.Vector
X = V(1,0,0)
Y = V(0,1,0)
Z = V(0,0,1)
O = V(0,0,0)


def polar(radius,angle):
    return radius*math.cos(angle),radius*math.sin(angle)


def cylinder(x,z,r,y0,y1):
    if min(r,y1-y0) <= 0:
        raise ValueError((r,y0,y1))
    return Part.makeCylinder(r,y1-y0,V(x,y0,z),Y)


def ring(x,z,r,inner,y0,y1):
    if not 0 < inner < r:
        raise ValueError((r,inner))
    return cylinder(x,z,r,y0,y1).cut(cylinder(x,z,inner,y0-0.2,y1+0.2))


def circle_edge(x,z,r,y):
    return Part.makeCircle(r,V(x,y,z),Y)


def box(x0,y0,z0,x1,y1,z1):
    return Part.makeBox(x1-x0,y1-y0,z1-z0,V(x0,y0,z0))


def orient_xz(shape,p,angle):
    shape.rotate(O,-Y,math.degrees(angle))
    shape.translate(V(p[0],0,p[1]))
    return shape


def round_edges(shape,radius,select=None):
    edges = [e for e in shape.Edges if select is None or select(e)]
    if not edges:
        raise ValueError("No edges selected for rounding")
    return shape.makeFillet(radius,edges)


def smooth_sides(shape,radius):
    return round_edges(shape,radius,lambda e:e.BoundBox.YLength < 1e-5)


def compound(parts):
    seq = list(parts)
    if not seq or any(p.isNull() for p in seq):
        raise ValueError("Empty subassembly")
    return seq[0] if len(seq)==1 else Part.makeCompound(seq)


def fused(parts):
    seq = list(parts)
    return seq[0].multiFuse(seq[1:]).removeSplitter() if len(seq)>1 else seq[0]


def section(points,y0,y1):
    v = [V(x,y0,z) for x,z in points]
    return Part.Face(Part.makePolygon(v+[v[0]])).extrude(V(0,y1-y0,0))


def span(a,b,r,s,y0,y1):
    d = math.dist(a,b)
    if not d>abs(r-s):
        raise ValueError("Taper exceeds length")
    angle = math.acos((r-s)/d)
    x,z = polar(r,angle)
    u,w = polar(s,angle)
    d0,d1 = V(x,y0,z), V(x,y0,-z)
    e0,e1 = V(d+u,y0,w),V(d+u,y0,-w)
    wire = Part.Wire([
        Part.makeLine(d0,e0),
        Part.Arc(e0,V(d+s,y0,0),e1).toShape(),
        Part.makeLine(e1,d1),
        Part.Arc(d1,V(-r,y0,0),d0).toShape()])
    blank = Part.Face(wire).extrude(V(0,y1-y0,0))
    return orient_xz(blank,a,math.atan2(b[1]-a[1],b[0]-a[0]))


def socket(x,z,af,y0,y1,phase=0):
    p = [polar(af/math.sqrt(3),phase+i*math.pi/3) for i in range(6)]
    return section([(x+a,z+b) for a,b in p],y0,y1)


def fastener(x,z,seat,direction,d,length,cap_r=None,cap_h=None,hex_af=None,relief=None):
    cr = cap_r or d*.87
    ch = cap_h or d*.65
    solid = smooth_sides(cylinder(0,0,cr,0,ch),min(ch/4,d*.08))
    solid = solid.cut(socket(0,0,hex_af or d*.8,ch*.38,ch+.25,math.pi/6))
    shaft = cylinder(0,0,d/2,-length,0.03)
    if relief:
        setback,width,cut = relief
        shaft = shaft.cut(ring(0,0,d/2+.2,d/2-cut,-setback-width,-setback))
    tip = -length
    shaft = shaft.makeChamfer(min(0.14,d*.08),[e for e in shaft.Edges if e.BoundBox.YMax < tip+.0001])
    p = solid.fuse(shaft).removeSplitter()
    if direction < 0:
        p.rotate(O,X,180)
    p.translate(V(x,seat,z))
    return p


def circlip(x,z,y0,y1,r_inner,r_outer,phase=0):
    base = ring(0,0,r_outer,r_inner,y0,y1)
    slit = box(0,y0-.3,-.34,r_outer+.3,y1+.3,.34)
    base = base.cut(slit)
    for s in [-1,1]:
        base = base.cut(cylinder(r_outer-.38,s*1.01,.22,y0-.3,y1+.3))
    return orient_xz(base,(x,z),phase)


def sector(x,z,r1,r2,a0,a1,y0,y1):
    def v(r,a):
        return V(x+r*math.cos(a),y0,z+r*math.sin(a))
    middle = (a0+a1)/2
    edges=[
        Part.makeLine(v(r1,a0),v(r2,a0)),
        Part.Arc(v(r2,a0),v(r2,middle),v(r2,a1)).toShape(),
        Part.makeLine(v(r2,a1),v(r1,a1)),
        Part.Arc(v(r1,a1),v(r1,middle),v(r1,a0)).toShape()]
    return Part.Face(Part.Wire(edges)).extrude(V(0,y1-y0,0))


def rotational(profile):
    v = [V(x,y,0) for x,y in profile]
    face = Part.Face(Part.makePolygon(v+[v[0]]))
    return face.revolve(O,X,360)


def coil(turns,wire_radius,mean_radius,length):
    stroke = length-2*wire_radius
    pitch = stroke/turns
    if pitch <= 2*wire_radius:
        raise ValueError("Spring at solid height")
    helix = Part.makeHelix(pitch,stroke,mean_radius)
    start = V(mean_radius,0,0)
    v = V(0,mean_radius,pitch/math.tau)
    profile = Part.Wire(Part.makeCircle(wire_radius,start,v))
    pipe = Part.Wire(helix.Edges).makePipeShell([profile],True,True)
    pipe.rotate(O,Y,90)
    pipe.translate(V(wire_radius,0,0))
    return pipe


class Assembly:
    def __init__(self,reg,group,label,sign):
        self.reg = reg
        self.group = group
        self.label = label
        self.sign = sign
        self.prefix = "左" if sign>0 else "右"

    def full(self,name):
        return name[1:] if name.startswith("/") else f"{name}_{self.label}"

    def add(self,key,shape,title,material,motion,mount,targets,*,joint="shaft_keyed_circlip",
            spec="locomotion",kind="drivetrain",case=False,load=True,refs=("REF-04","REF-12"),
            source="kpopRC Ds3sKpndzTA",confidence="reconstructed",out=(0,18,0),detail=None):
        if self.sign<0:
            shape = shape.mirror(O,Y)
        name = self.full(key)
        mates = [self.full(k) for k in targets]
        self.reg.add_part(self.group,name,shape,zh_name=self.prefix+title,subsystem=kind,material=material,
            mount=mount,spec_anchor=spec,explode=(out[0],self.sign*out[1],out[2]),is_outer_shell=case,
            ref_ids=list(refs),joint_type=joint,mating_targets=mates,load_bearing=load)
        metadata = dict(motion=motion,evidence=source,confidence=confidence,detail=detail or {})
        self.reg.items[-1].update(metadata)
        obj = self.reg.objs[name]
        obj.addProperty("App::PropertyString","KinematicGroup","Motion").KinematicGroup = motion
        obj.addProperty("App::PropertyString","EvidenceSource","Engineering").EvidenceSource = source
        obj.addProperty("App::PropertyString","EvidenceScope","Engineering").EvidenceScope = confidence
        return name
