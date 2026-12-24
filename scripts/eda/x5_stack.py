import argparse
import json
import math
from pathlib import Path

import FreeCAD as App
import Part

from coupon import dump, require
from package_shapes import bounds, match, signature


V = App.Vector
GAP = 3.
ORIGIN = (20.,58.)
SOCKETS = ["J1","J2","J3"]


def measured(folder, meta, evidence, native):
    z = native["measured_mm"]+native["outer_copper_mm"]
    verify = Part.read(str(folder/"output"/"X5Bench-installed.step"))
    all_parts = {"Board": Part.read(str(folder/"output"/"X5Bench.step"))}
    stock = [signature(s) for s in verify.Solids]
    for ref,q in meta["placement"].items():
        if not q["model"]:
            continue
        model = Part.read(str(folder/"models"/(q["model"]+".step")))
        x,y = q["anchor"]
        model.translate(V(x,meta["height"]-y,native["z_mount_mm"]))
        for s in model.Solids:
            stock.remove(signature(s))
        model.translate(V(0,0,-native["export_z_allowance_mm"]))
        all_parts[ref] = model
    require(stock == [signature(all_parts["Board"].Solids[0])], "KiCad component positions")
    require(len(all_parts) == native["population"]+1, "KiCad part count")
    holes = sorted((p["x"], p["y"], p["hole"][-1]) for p in evidence["pads"] if p["kind"]=="np_thru_hole")
    return z,all_parts,holes


def project(shape, datum):
    a,b,c,d,e,f = bounds(shape)
    return a-ORIGIN[0], ORIGIN[1]-d, e-datum, b-a, d-c, f-e


def across(a,b):
    u,v,_,w,h,_ = a
    x,y,_,dx,dy,_ = b
    return math.hypot(max(x-u-w,u-x-dx,0), max(y-v-h,v-y-dy,0))


def spacer_distance(x,y,parts):
    return min(across((x,y,0,0,0,0),r) for r in parts)


def interface(profile, envelope, projections, holes):
    facts = profile["mechanical"]
    require(len(envelope)==facts["count"]-1 and len(holes)==4, "incomplete projection")
    mounts = []
    for x,y,dia in facts["holes"]:
        h = min(holes,key=lambda c: math.dist(c[:2],(ORIGIN[0]+x,ORIGIN[1]-y)))
        delta = math.dist(h[:2],(ORIGIN[0]+x,ORIGIN[1]-y))
        require(delta < .001 and dia == 2.5 and h[2] == 2.7, "mounting drift")
        top = spacer_distance(x,y,[r for r in envelope if r[2]>0])
        bottom = spacer_distance(x,y,[r for r in envelope if r[2]<0])
        carrier = spacer_distance(x,y,projections.values())
        free = min(top,bottom,carrier)-2.
        require(free>0., "washer envelope blocked")
        mounts.append(dict(xy=[x,y],delta_mm=delta, radial_mm=free, top_radius_mm=top,
                           bottom_radius_mm=bottom, carrier_radius_mm=carrier))
    seat = []
    hdr = set()
    for ref, expected in zip(SOCKETS, facts["header"]):
        match_rows = [j for j,r in enumerate(envelope) if math.dist(expected["size"],r[3:]) < .001 and
                      math.dist(expected["xy"],[r[0]+r[3]/2,r[1]+r[4]/2])<.001]
        require(len(match_rows)==1, ("mating pair not located",ref))
        hit = match_rows[0]
        hdr.add(hit)
        x,y,z,w,h,t = projections[ref]
        delta = [expected["xy"][0]-x-w/2,expected["xy"][1]-y-h/2]
        require(math.hypot(*delta)<.015, ("mating offset",ref))
        require((w>h)==(ref!="J3"), "rotation")
        seat.append(dict(ref=ref,delta_mm=delta,center_error_mm=math.hypot(*delta),height=t,
                         roof_clearance_mm=GAP-z-t))
    bottom = [i for i,t in enumerate(envelope) if i not in hdr and t[2]<-.001]
    closest = []
    for ref,b in projections.items():
        x,y,w0,w,h,t = b
        if ref in SOCKETS or x>=55 or y>=40 or x+w<=0 or y+h<=0:
            continue
        pairs = [(i,envelope[i]) for i in bottom if across(b,envelope[i])<1.e-6]
        j,near = min(pairs,key=lambda e:e[1][2]) if pairs else (None,None)
        offset = (near[2] if near else 0)-w0-t
        closest.append(dict(ref=ref,opposing_bbox_mm=near, nominal_mm=GAP+offset, low_profile_mm=1.5+offset))
    require({r["ref"] for r in closest}=={"R16","R17","R18"},"module shadow")
    gap = min(c["nominal_mm"] for c in closest)
    short = min(c["low_profile_mm"] for c in closest)
    over = GAP-max(-envelope[i][2] for i in bottom)-max(projections[c["ref"]][5] for c in closest)
    require(gap>over>0 and short>0 and over-1.5<0, "overlap projection and worst envelope")
    require(short < .1+.1+.05 and gap > .1+.1+.05, "assembly height sensitivity")
    return dict(contacts=seat, local=closest, mount=mounts, projection_count=len(bottom),
                minimum_mm=gap, conservative_mm=over, reduced_mm=short, margin_budget_mm=.25,
                spacer="960030010", bore_mm=2.2, spacer_OD_mm=4., spacer_tolerance_mm=.1,
                m2_nominal_radial_mm=.1, m25_module_nominal_radial_mm=0.,
                joint_release=False, concerns=["DF40 multiple rigid mating sets","unverified pad coplanarity",
                                              "spacer tolerance vs engagement","tightening load and insulation"])


def model(folder, facts, datum, parts, checks):
    doc = App.newDocument("X5Stack")
    spec = doc.addObject("App::VarSet","Stack")
    for k,h in [("Gap",GAP),("CarrierFace",datum),("ModuleThickness",1.6),
                ("SpacerOD",4.),("SpacerID",2.2),("PinDiameter",2.)]:
        spec.addProperty("App::PropertyLength",k,"Geometry")
        setattr(spec,k,h)
    group = {k:doc.addObject("App::DocumentObjectGroup", k) for k in ["Fixture","Module","Spacer","Gauge"]}
    active = []
    def register(o,kind):
        group[kind].addObject(o)
        active.append(o)
        return o
    for key, stock in parts.items():
        f = doc.addObject("Part::Feature","PCB_"+key)
        f.Label = "X5Bench / "+key
        f.Shape = stock
        register(f,"Fixture")
    def box(name,x,y,h,a,b,c):
        f = doc.addObject("Part::Box", name)
        f.Length,f.Width,f.Height = a,b,c
        f.Placement = App.Placement(V(ORIGIN[0]+x,ORIGIN[1]-y-b,0),App.Rotation())
        f.setExpression("Placement.Base.z",f"Stack.CarrierFace + Stack.Gap + ({h:.7f} mm)")
        return f
    def cylinder(name,x,y,radius,height,z):
        f=doc.addObject("Part::Cylinder",name)
        f.Placement=App.Placement(V(ORIGIN[0]+x,ORIGIN[1]-y,0),App.Rotation())
        for key,val in [("Radius",radius),("Height",height),("Placement.Base.z",z)]:
            f.setExpression(key,val)
        return f
    def cut(name,a,b):
        f=doc.addObject("Part::Cut",name)
        f.Base,f.Tool=a,b
        a.Visibility=b.Visibility=False
        return f
    base=box("Outline",0,0,0,55,40,1.6)
    base.setExpression("Height","Stack.ModuleThickness")
    doc.recompute()
    rim=doc.addObject("Part::Fillet","Corners")
    rim.Base=base
    rim.Edges=[(k,2.54,2.54) for k,e in enumerate(base.Shape.Edges,1) if abs(e.Length-1.6)<1e-5]
    base.Visibility=False
    for i,(x,y,d) in enumerate(facts["holes"],1):
        h=cylinder("Bore",x,y,"1.25 mm","Stack.ModuleThickness + 2 mm",
                   "Stack.CarrierFace + Stack.Gap - 1 mm")
        rim=cut("Drill",rim,h)
        a=cylinder("Boss",x,y,"Stack.SpacerOD / 2","Stack.Gap","Stack.CarrierFace")
        b=cylinder("Core",x,y,"Stack.SpacerID / 2","Stack.Gap + 2 mm","Stack.CarrierFace - 1 mm")
        p=register(cut("Stand",a,b),"Spacer")
        p.Label=f"960030010 nominal / {i}"
        pin=cylinder("Probe",x,y,"Stack.PinDiameter / 2",
                     "Stack.CarrierFace + Stack.Gap + Stack.ModuleThickness + 2 mm","-1 mm")
        register(pin,"Gauge").Label=f"M2 shank gauge / {i}"
    register(rim,"Module").Label="55 x 40 module envelope"
    cases = facts["packages"]+facts["header"]
    for i,q in enumerate(cases,1):
        x,y=q["xy"]
        w,h,t=q["size"]
        zz=q["z"]+facts["board"][-1]
        if zz<0:
            zz=min(zz,-t)
        elif zz<1.601:
            zz=1.6
        p=box("OutlinePart",x-w/2,y-h/2,zz,w,h,t)
        tag="X5" if w==h==16 else "Header" if q in facts["header"] else "Component"
        register(p,"Module").Label=f"{tag} envelope / {i}"
    for entry in checks["local"]:
        if entry["opposing_bbox_mm"]:
            xyz=entry["opposing_bbox_mm"]
            p=box("Underside",*xyz)
            register(p,"Module").Label="Over "+entry["ref"]
    doc.recompute()
    require(all(o.Shape.isValid() and o.Shape.Volume>0 for o in active), "assembly shape")
    name=folder/"output"/"X5Stack.FCStd"
    doc.saveAs(str(name))
    App.closeDocument(doc.Name)
    return name


def replay(folder, checks, generate, profile, stock):
    target=folder/"output"/"X5Stack.FCStd"
    doc=App.openDocument(str(target))
    def state():
        doc.recompute()
        bodies=[o for g in ["Fixture","Module","Spacer","Gauge"] for o in doc.getObject(g).Group]
        expect = (len(stock)+len(profile["packages"])+len(profile["header"])+1+
                  sum(bool(c["opposing_bbox_mm"]) for c in checks["local"])+2*len(checks["mount"]))
        require(len(bodies)==expect and all(o.Visibility and o.Shape.isValid() for o in bodies),
                ("assembly features",len(bodies)))
        return bodies
    bodies=state()
    sig=[signature(o.Shape) for o in bodies]
    board=next(o for o in bodies if o.Label=="55 x 40 module envelope")
    h=board.Shape.BoundBox.ZMin
    match([board.Shape.Volume],[(55*40-(4-math.pi)*2.54**2-4*math.pi*1.25**2)*1.6],"module bores")
    doc.Stack.Gap=3.21
    state()
    match([board.Shape.BoundBox.ZMin-h],[.21],"standoff motion")
    doc.Stack.Gap=GAP
    state()
    require(sig==[signature(o.Shape) for o in bodies],"restored assembly changed")
    pairs=0
    primary=[]
    secondary=[]
    for s in bodies:
        if s.Name.startswith("PCB_"):
            primary.append(s)
        else:
            secondary.append(s)
    for n,part in enumerate(secondary):
        for q in [*primary,*secondary[:n]]:
            m=part.Shape.BoundBox.intersected(q.Shape.BoundBox)
            if m.isValid() and min(m.XLength,m.YLength,m.ZLength)>1.e-6:
                pairs+=1
                overlap=part.Shape.common(q.Shape).Volume
                require(overlap<1.e-6, ("assembly collision",part.Label,q.Label,overlap))
    require(pairs>10, "no fit pairs tested")
    step=target.with_suffix(".step")
    out=Part.makeCompound([o.Shape for o in bodies])
    if generate:
        out.exportStep(str(step))
    q=Part.read(str(step))
    require(q.isValid() and len(q.Solids)==len(out.Solids), "stack readback")
    def chunks(model):
        return sorted([(*bounds(s),s.Volume) for s in model.Solids], key=lambda v: tuple(round(t,5) for t in v))
    differences = [[abs(x-y) for x,y in zip(a,b)] for a,b in zip(chunks(q),chunks(out))]
    dim = max(max(r[:-1]) for r in differences)
    vol = max(r[-1] for r in differences)
    require(dim<1.e-6 and vol<1.e-6 and abs(out.Volume-q.Volume)<1.e-5, ("STEP delta", dim, vol))
    checks.update(max_delta_mm=dim,max_delta_mm3=vol)
    checks.update(native_features=len(bodies), solids=len(q.Solids),intersections_checked=pairs,
                  perturb_mm=.21, size_mm=[q.BoundBox.XLength,q.BoundBox.YLength,q.BoundBox.ZLength])
    App.closeDocument(doc.Name)


def main():
    ap=argparse.ArgumentParser()
    for key in ("folder","profile","meta","board","mechanical","envelope","output"):
        ap.add_argument(key,type=Path)
    ap.add_argument("--build",action="store_true")
    a=ap.parse_args()
    def read(p):
        return json.loads(p.read_bytes())
    profile=read(a.profile)
    z,stock,holes=measured(a.folder,read(a.meta),read(a.board),read(a.mechanical))
    q=interface(profile,read(a.envelope),{k:project(s,z) for k,s in stock.items() if k!="Board"},holes)
    if a.build:
        model(a.folder,profile["mechanical"],z,stock,q)
    replay(a.folder,q,a.build,profile["mechanical"],stock)
    dump(a.output,q)
    print(q["solids"],q["intersections_checked"],q["minimum_mm"])


if __name__=="__main__":
    main()
