import math
import FreeCAD as App
import Part
from shop import V, X, Y, Z, O, round_edges


def unit(x,z):
    return V(x,0,z).normalize()


def rounded_profile(corners,y,offset=0.):
    n=len(corners)
    area=sum(x*corners[(i+1)%n][1]-z*corners[(i+1)%n][0] for i,(x,z,r) in enumerate(corners))
    if abs(area)<1.e-8:
        raise ValueError("Zero profile winding")
    if area>0:
        corners=corners[::-1]
    bases=[V(x,y,z) for x,z,r in corners]
    arcs=[]
    for i,(x,z,r) in enumerate(corners):
        p=bases[i]
        u=(bases[i-1]-p).normalize()
        v=(bases[(i+1)%n]-p).normalize()
        side=1. if u.cross(v).y<0 else -1.
        half=.5*u.getAngle(v)
        bis=(u+v).normalize()
        center=p+bis*(r/math.sin(half))
        tangent=r/math.tan(half)
        pa=p+u*tangent
        pb=p+v*tangent
        scale=(r+side*offset)/r
        if scale<1.e-5:
            raise ValueError(("Rounded outline inverted",i,offset))
        arcs.append((center+(pa-center)*scale,center-bis*(r*scale),center+(pb-center)*scale))
    edges=[]
    for i,(pa,mid,pb) in enumerate(arcs):
        t=arcs[(i+1)%n][0]
        if (t-pb).dot(bases[(i+1)%n]-bases[i])<.00001:
            raise ValueError(("Trim overrun",i,(t-pb).Length))
        edges.append(Part.Arc(pa,mid,pb).toShape())
        edges.append(Part.makeLine(pb,t))
    return Part.Wire(edges)


def casting(corners,a,b,offset=0.,front=0.,back=0.):
    core=Part.Face(rounded_profile(corners,a,offset)).extrude(Y*(b-a))
    for ri,end in [(front,b),(back,a)]:
        if ri>0:
            core=round_edges(core,ri,lambda e:abs(e.BoundBox.YMin-end)<1e-5 and e.BoundBox.YLength<1.e-5)
    return core


def axis_round(shape,axis,value,radius):
    name=axis+"Min"
    length=axis+"Length"
    return round_edges(shape,radius,lambda e:abs(getattr(e.BoundBox,name)-value)<1.e-5 and getattr(e.BoundBox,length)<1.e-5)


def round_box(x0,y0,z0,x1,y1,z1,r):
    p=[(x0,z0,r),(x0,z1,r),(x1,z1,r),(x1,z0,r)]
    return casting(p,y0,y1)


def line(a,b):
    return Part.makeLine(V(*a),V(*b))


def arc(a,b,c):
    return Part.Arc(V(*a),V(*b),V(*c)).toShape()


def bezier(*points):
    curve=Part.BezierCurve()
    curve.setPoles([V(*p) for p in points])
    return curve.toShape()


def meridian(segments):
    edges=[]
    for row in segments:
        p=[(r,y,0.) for r,y in row]
        edges.append(line(*p) if len(p)==2 else bezier(*p))
    wire=Part.Wire(edges)
    if not wire.isClosed():
        raise ValueError("Open meridian")
    return Part.Face(wire).revolve(O,Y,360.)
