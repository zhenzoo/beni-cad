from shop import *
from pathlib import Path
import sys,json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
W=ROOT/"deliveries/video1_frames/engineering"
Z0=77.62
Y0=29.63
CAM=68.75
EYES=21.492
PUPIL=18.69
LIFT=5.13
SLOT=67.04+LIFT
WHITE="PC_ABS_WHITE"
AMBER="PC_ABS_ORANGE"
BLACK="PC_ABS_CHARCOAL"

def sweep(x,y,z,r,length):
    return Part.makeCylinder(r,length,V(x,y,z),X)

def radial_ends(q,x0,x1,r0,r1):
    if r0:q=round_edges(q,r0,lambda e:e.BoundBox.XMax<x0+.0001)
    if r1:q=round_edges(q,r1,lambda e:e.BoundBox.XMin>x1-.0001)
    return q

def hull(t=0.):
    z0=55.69+t
    z1=97.67-t
    q=box(-45.4+t,-42.4+t,z0,49.4-t,42.4-t,z1)
    q=round_edges(q,9.76-t,lambda e:e.BoundBox.ZLength>10)
    q=round_edges(q,5.36-t,lambda e:e.BoundBox.ZMin>z1-.001)
    return round_edges(q,7.22-t,lambda e:e.BoundBox.ZMax<z0+.001)

def cups(t=0.):
    for i in (-1,1):
        x=7.67+t
        end=57.52-t
        q=sweep(x,i*Y0,Z0,EYES-t,end-x)
        yield radial_ends(q,x,end,3.91-t,1.74-min(t,1.55))

def portal(x,y,z,w,h,r):
    from industrial import rounded_profile
    poly=[(-w*.5,z-h*.5,r),(-w*.5,z+h*.5,r),(w*.5,z+h*.5,r),(w*.5,z-h*.5,r)]
    q=rounded_profile(poly,x)
    q.rotate(O,Z,-90.)
    q.translate(V(0,y,0))
    return q

def aperture(x,end,y,z,w,h,r):
    return Part.Face(portal(x,y,z,w,h,r)).extrude(X*(end-x))

def snout(t):
    coords=[(46.85-t,71.11,33.5,31.9,9.31),(49.4-t,69.55,26.65,22.11,5.23),
              (51.8-t,68.94,22.83,18.42,3.37),(54.55-t,68.75,21.6,17.12,2.61),
              (55.01-t,68.75,20.94,16.42,2.14)]
    return Part.makeLoft([portal(x,0.,z,w,h,r) for x,z,w,h,r in coords],True,False)

def housing(t=0.):
    cap=hull(t)
    for eye in cups(t):
        cap=cap.fuse(eye)
    return cap.fuse(snout(t)).removeSplitter()

def seam(gap):
    from industrial import casting
    points=[(-80,62.47+LIFT+gap,1.),(-22.5+gap,62.47+LIFT+gap,4.31),
        (-8.22+gap,77.8+gap,4.26),(50.09+gap,77.8+gap,1.992),
        (51.22+gap,57.47+gap,2.73),(71.,57.47+gap,2.),(71.,25.,2.),(-80.,25.,1.)]
    return casting(points,-63.,63.)

def vents():
    return [(i*y,z+LIFT,w,2.57) for i in (-1,1) for y,z,w in ((17.76,74.21,5.72),(6.96,74.21,12.04),(17.76,68.66,5.72))]

def throat(a):
    for s in [-1,1]:
        a=a.cut(sweep(52.97,s*Y0,Z0,PUPIL,8.))
    a=a.cut(shell_camera(44.,58.,18.69,14.05,1.13))
    a=a.cut(compound([aperture(-47.,-42.96,y,z,w,h,1.08) for y,z,w,h in vents()]))
    return a.cut(aperture(-47.,-42.73,0.,SLOT,23.62,5.67,1.22))

def divided(a):
    return a.cut(seam(.076)),a.common(seam(-.076))

def ear(start,end,thk=0.):
    contour=[(3.13,72.74),(-12.65,56.79),(-16.11,56.72),(-50.04,96.87),(-35.97,111.14)]
    q=section(contour,start,end)
    def area(e):return e.BoundBox.YLength>end-start-.05
    q=round_edges(q,2.51,area)
    return smooth_sides(q,1.1)

def screw(start,end):
    x,z=-15.24,75.8
    disk=cylinder(x,z,4.76,start,end)
    disk=smooth_sides(disk,.33)
    a=box(x-.625,end-1.28,z-5.,x+.625,end+.15,z+5.)
    a.rotate(V(x,0,z),Y,10.75)
    return disk.cut(a)

def mirror(s,a):
    return a if s>0 else a.mirror(O,Y)

def shell_camera(x,end,w,h,r):
    f=box(x,-w*.5,CAM-h*.5,end,w*.5,CAM+h*.5)
    return round_edges(f,r,lambda e:e.BoundBox.XLength>.25)

def envelope():
    a=throat(housing().cut(housing(1.42)))
    mold=Part.makeCylinder(22.68,9.11,V(0,0,46.58))
    yield "Neck_Crown",round_edges(mold,.54,lambda e:e.BoundBox.ZLength<.001),WHITE
    yield "Rear",aperture(-45.26,-44.11,0.,SLOT,23.3,5.35,1.09),WHITE
    for s in (-1,1):
        a=a.cut(cylinder(16.62,74.46,2.0,-57.,-51.79) if s==-1 else cylinder(16.62,74.46,2.0,51.79,57.))
    upper,lower=divided(a)
    yield "Upper",upper,WHITE
    yield "Lower",lower,WHITE
    yield "Frame",shell_camera(53.86,54.774,18.55,13.91,1.028),BLACK
    yield "Pupil",sweep(54.774,0.,CAM,5.24,.181),"OPTICAL_GLASS"
    for i in [-1,1]:
        side="L" if i>0 else "R"
        yield "Eye"+side,radial_ends(sweep(53.03,i*Y0,Z0,18.572,2.33),53.03,55.36,0.,.65),"LED_EYE_EMISSIVE"
        top=ear(42.57,50.45)
        top=top.cut(cylinder(-15.24,75.8,5.14,49.04,54.))
        yield "Fin"+side,mirror(i,top),AMBER
        yield "Seat"+side,mirror(i,screw(49.12,50.81)),AMBER
        yield "Side"+side,mirror(i,cylinder(16.62,74.46,1.59,52.84,54.01)),BLACK

def store(job):
    d=W/job
    d.mkdir(exist_ok=True)
    a=App.newDocument("Head_Envelope")
    data={}
    parts=[]
    for key,q,mat in envelope():
        if q.Volume<=0. or not q.isValid():raise ValueError(key)
        o=a.addObject("Part::Feature",key)
        o.Label=key
        o.Shape=q
        v,f=q.tessellate(.024)
        data[key+"v"]=np.array([list(p) for p in v],dtype="f4")
        data[key+"i"]=np.array(f,dtype="i4")
        parts.append(dict(id=key,material_key=mat))
        print(key,len(v),len(f),q.Volume,flush=True)
    a.recompute()
    a.saveAs(str(d/"silhouette.FCStd"))
    App.closeDocument(a.Name)
    a=App.openDocument(str(d/"silhouette.FCStd"))
    if len(a.Objects)!=len(parts) or not all(o.Shape.isValid() for o in a.Objects):raise RuntimeError(job)
    App.closeDocument(a.Name)
    (d/"outline.json").write_text(json.dumps(parts),"utf8")
    np.savez(d/"outline.npz",**data)
if __name__=="__main__":store(sys.argv[1])
