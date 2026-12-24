from clearance_fix import remake,newdoc,group,finish
from assembly_sources import *
from shop import Part,V,O,Y,compound,coil
from roll_joint import active_body
from suspension import rod_part
from kinematics import SPRING_TOTAL,SPRING_WIRE,COIL_D,SEAT,closure
from timing_drive import belt_segment,PITCH,BELT_ORIGIN,BELT_WIDTH,DRIVE
from leg_loom import spine,CORE,OUTSIDE
from candidate_mesh import polygons
import MeshPart
import time,sys,math
def bend(knee):
    for raw,(part,title,mat,desc) in active_body(knee).items():
        yield "Knee_"+raw,part,dict(knee_rad=knee)
    l=closure(knee).spring_length
    wire=coil(SPRING_TOTAL,SPRING_WIRE*.5,COIL_D*.5,l)
    wire.translate(V(SEAT,0,0))
    yield "Knee_Coil",rod_part(wire),dict(span_mm=l)
def belt(hip):
    dy=DRIVE.travel(hip)
    y0=BELT_ORIGIN+.028
    y1=BELT_ORIGIN+BELT_WIDTH-.028
    teeth=compound(belt_segment(i*PITCH+dy,y0,y1) for i in range(DRIVE.teeth))
    if len(teeth.Solids)!=DRIVE.teeth:raise ValueError("lost tooth")
    yield "Hip_Timing_Belt_Teeth",teeth,dict(travel_mm=dy)
def rail(p,ctrl):
    base,radii=spine(p,2.53)
    m=len(p)-5
    if len(base.Edges)!=2*len(p)-3:raise ValueError("straight segment")
    fixed=base.Edges[:2*m]
    q=(V(*p[-4])+V(*p[-5]))*.5
    last=fixed[-1]
    close=last.valueAt(last.LastParameter)
    if (q-V(*ctrl[0])).Length>1.e-6:raise ValueError("splice")
    poly=Part.BSplineCurve()
    kn=len(ctrl)-2
    poly.buildFromPolesMultsKnots([V(*v) for v in ctrl],[4]+[1]*(kn-2)+[4],list(np.linspace(0.,1.,kn)),False,3)
    span=np.linspace(0.,1.,kn)
    return Part.Wire(fixed+[Part.makeLine(close,q)]+[poly.toShape(a,b) for a,b in zip(span,span[1:])])
def lead(row,ctrl):
    r=row["detail"]
    p=r["design_guide"] if "design_guide" in r else r["guide"]
    t=r["net"]
    wire=rail(p,ctrl)
    q=V(*p[0])
    axis=(V(*p[1])-q).normalize()
    def ring(x):return Part.Wire(Part.makeCircle(x,q,axis))
    rc,ro=CORE[t],OUTSIDE[t]
    core=wire.makePipeShell([ring(rc)],True,False)
    face=Part.makeFace([ring(ro),ring(rc)],"Part::FaceMakerBullseye")
    jacket=wire.makePipe(face)
    expected=math.pi*(ro**2-rc**2)*wire.Length
    if not jacket.isValid() or not jacket.Solids or abs(jacket.Volume/expected-1.)>.001:
        jacket=wire.makePipeShell([ring(ro)],True,False).cut(core)
    if abs(core.Volume/(math.pi*rc**2*wire.Length)-1.)>.001:raise ValueError((t,"core volume"))
    if not core.isValid() or not jacket.isValid() or len(core.Solids)!=1 or len(jacket.Solids)!=1 or abs(jacket.Volume/expected-1.)>.002:raise ValueError((t,wire.Length,"sweep"))
    l=r.get("design_length_mm",r["length_mm"])
    if abs(wire.Length-l)>.002:raise ValueError((l,wire.Length,"extension"))
    return core,jacket,dict(fixed_route=p[:-4],poles=ctrl,end=ctrl[-1],length_mm=wire.Length,section="Cubic BSpline",pole_frame="base",terminal_axis="Y")
def display_mesh(part,k):
    if not k.startswith("Knee_Spool_"):return polygons(part,k)
    m=MeshPart.meshFromShape(Shape=part.cleaned(),LinearDeflection=.00155,AngularDeflection=.064,Relative=False)
    pts,faces=m.Topology
    v=np.array([tuple(u) for u in pts],dtype=np.float32)
    f=np.array(faces,dtype=np.int32)
    s=v[f].astype(float)
    vol=np.einsum("ij,ij->i",np.cross(s[:,1],s[:,2]),s[:,0]).sum()/6.
    if abs(vol/part.Volume-1.)>.008:raise ValueError(("spool volume",k,vol,part.Volume))
    print(k,"mesh",len(f),round(vol,6),flush=True)
    return v,f,None
def execute(job,posture,items,trial=False):
    start=time.monotonic()
    doc,root,reg=newdoc()
    pieces={k:v for k,(j,v) in installed()[0].items()}
    h,b=posture
    print("pose",h,b,flush=True)
    groups={}
    def add(key,shape,info):
        row=pieces[key]
        dest=row["parent_group"]
        if dest not in groups:groups[dest]=group(doc,dest,root)
        remake(reg,groups[dest],row,shape,dict(row["detail"],**info))
        print(key,round(shape.Volume,6),round(time.monotonic()-start,1),flush=True)
    if "drives" in items:
        for raw,shape,update in [*bend(b),*belt(h)]:
            for hand in MIRROR:
                part=shape.copy() if hand=="Left" else shape.mirror(O,Y)
                add(raw+"_"+hand,part,update)
    if "feeds" in items:
        bank=get(AS_BUILT/(items[items.index("feeds")+1]+".json"))
        if abs(bank["angle"]-h)>1.e-6:raise ValueError("different feed attitude")
        for hand in MIRROR:
            for net,ctrl in bank["curves"][hand].items():
                base="Knee_Drop_"+net+"_"
                k=base+hand
                core,jacket,d=lead(pieces[k],ctrl)
                add(k,core,d)
                add(base+"Cover_"+hand,jacket,d)
    finish(doc,reg.items,dict(boards={},board_count=0),job,{},set(),start,sampler=display_mesh)
    dump(WORK/job/"pose.json",dict(hip=h,knee=b,overrides=[r["id"] for r in reg.items]))
if __name__=="__main__":
    name=sys.argv[1]
    posture=get(AS_BUILT/"physical.json")["shots"]["standard"]["poses"]["upright"]["joints_rad"]
    execute(name,posture,sys.argv[2:])
