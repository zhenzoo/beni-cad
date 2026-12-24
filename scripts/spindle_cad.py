from clearance_fix import *
from leg_power import STATIONS,FILE,panel,via_glass,circle,perimeter,land
from leg_feed import axle_pass
from leg_loom import CORE
from shop import cylinder,section,compound

def build(doc,root,reg,charts,job,side,sign):
    stamp=time.monotonic()
    d=get(WORK/job/"assembly.json")
    rows={r["id"]:r for r in d["parts"]}
    name="Knee_ESC_Substrate_"+side
    source=FILE.with_name("foc_knee_"+side.lower()+".json")
    b=get(source)
    source_digest=sha(FILE.with_name("foc_8323_"+side.lower()+".json"))
    parent=d["pcbs"]["boards"][name]
    if b["source_foc"]!=source_digest or b["parts"]!=parent["components"] or b["pads"]!=parent["pads"]:raise ValueError("package")
    g=group(doc,rows[name]["parent_group"],root)
    y=STATIONS["Knee"][1]
    def emit(stem,shape,meta):
        key="Knee_"+stem+"_"+side
        seed=rows[key] if key in rows else PRIOR[key]
        if sign==-1:shape=shape.mirror(O,Y)
        if not shape.isValid():raise ValueError(key)
        o=remake(reg,g,seed,shape,meta)
        print(key,len(shape.Solids),round(time.monotonic()-stamp,1),flush=True)
    points={k:tuple(v["via"]) for k,v in b["spindle_feed"].items()}
    picks=axle_pass()
    back=[]
    base=[]
    foil=[]
    coat=[]
    joint=[]
    apertures=[]
    route={}
    for key,(x,z) in points.items():
        if not any(t["net"]==key and (t["x"],t["y"])==(x,z) for t in b["vias"]):raise KeyError(key)
        a1,h,b1=picks[key][0]
        c=(a1,b1)
        r=.28 if key in ("A","B") else .48
        def blade(w,b,e):
            d=math.hypot(a1-x,b1-z)
            u=w*(b1-z)/d
            v=-w*(a1-x)/d
            return section([(x+u,z+v),(a1+u,b1+v),(a1-u,b1-v),(x-u,z-v)],b,e).fuse(
                cylinder(x,z,w,b,e)).fuse(cylinder(a1,b1,w,b,e)).removeSplitter()
        slot=cylinder(x,z,.17,y-.04,y+.08)
        apertures.append(cylinder(x,z,.18,y-.024,y+.02))
        base.append(blade(r+.115,y,y+.062).cut(slot))
        foil.append(blade(r,y+.062,y+.132))
        coat.append(blade(r+.115,y+.132,y+.181).cut(cylinder(a1,b1,r*.82,y+.124,y+.21)))
        back.append(cylinder(x,z,.148,y-.024,y+.062))
        joint.append(cylinder(a1,b1,CORE[key]*.96,y+.132,h))
        route[key]=dict(via=[x,z],target=[a1,h,b1],width_mm=r*2,thickness_mm=.070)
    if route!=b["spindle_feed"]:raise ValueError("feed")
    for tag,geoms in [("Base",base),("Copper",foil),("Cap",coat),("Vias",back),("Joints",joint)]:
        emit("Transfer_"+tag,compound(geoms),dict(net_to_solid=list(route),taps=route))
    top=panel(circle(0,0,b["radius"],-.024),[circle(x,11.84,.327,-.024) for x in (1.98,.20,-1.94)]+[circle(x,z,.18,-.024) for x,z in points.values()],.024)
    mask=[perimeter(land(q,.034),-.76) for q in b["pads"]]
    front=panel(circle(0,0,b["radius"],-.76),mask,.024)
    shift=V(0.,y,0.)
    mask=compound([front,top]).translated(shift)
    delta=rows["Knee_ESC_Mask_"+side]["volume_mm3"]-mask.Volume
    if abs(delta-4*math.pi*.18**2*.024)>.0001:raise ValueError(("apertures",delta))
    emit("ESC_Mask",mask,dict(expansion=.034,base=.024,phase_holes_mm=b["plated_feedthrough"],diameter_mm=.654,spindle_feed_windows_mm=points))
    glass=[]
    posts=[]
    zeta=-b["thickness"]+.024
    for i,t in enumerate(b["layers"]):
        pieces=[]
        nets=[]
        for p in b["copper"]:
            if p["layer"]!=i:continue
            pieces.append(panel(perimeter(p["boundary"],zeta),[perimeter(q,zeta) for q in p["cutouts"]],t))
            nets.append(p["net"])
        emit("ESC_L"+str(i+1),compound(pieces).translated(shift),dict(layer=i+1,thickness_mm=t,net_to_solid=nets))
        zeta+=t
        if i==len(b["layers"])-1:break
        thickness=b["stack_daylight"][i]
        glass.append(via_glass(b,zeta,thickness,True))
        posts.extend(cylinder(p["x"],p["y"],p["drill"]*.5,zeta,zeta+thickness) for p in b["vias"])
        zeta+=thickness
    if abs(zeta+.024)>.0000001:raise ValueError(zeta)
    emit("ESC_Substrate",compound(glass).translated(shift),dict(outer_r=b["radius"],finished_thickness=b["thickness"],dielectric=b["stack_daylight"]))
    emit("ESC_Posts",compound(posts).translated(shift),dict(count=len(b["vias"]),diameters_mm=sorted(set(t["drill"] for t in b["vias"])),net_to_solid=[p["net"] for p in b["vias"]]*5))
    charts[name]=dict(parent,**{k:b[k] for k in ["copper","vias","spindle_feed","plated_feedthrough","winding_interconnect","tap_verification"]},artwork_file=str(source.relative_to(ROOT).as_posix()),artwork_sha=sha(source))

def generate_knees(tag):
    start=time.monotonic()
    doc,root,reg=newdoc()
    boards={}
    build(doc,root,reg,boards,"esc03L","Left",1)
    build(doc,root,reg,boards,"esc02R","Right",-1)
    finish(doc,reg.items,dict(boards=boards,board_count=len(boards)),tag,{},set(),start)
    dump(WORK/tag/"replacement.json",[q["id"] for q in reg.items])
if __name__=="__main__":generate_knees(sys.argv[1])
