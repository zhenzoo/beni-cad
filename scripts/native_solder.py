import sys,json,math
from candidate_mesh import WORK,read_module,App,Part,V
from collections import defaultdict


def check(job,key="BMS_Substrate"):
    doc,meta=read_module(job)
    board=meta["pcbs"]["boards"][key]
    prefix=key.removesuffix("Substrate")
    def parts(name):return list(doc.getObject(prefix+name).Shape.Solids)
    loc=V(*board["origin_mm"])
    u,v,w=(V(*k) for k in board["axes"])
    t=board["thickness_mm"]
    def point(x,y,z):return loc+u*x+v*y+w*z
    joints=parts("Joints")
    tips=parts("IC_Pins")+parts("End_Caps")
    terminals=parts("Interfaces")
    bonds=parts("Tails")
    posts=parts("Posts")
    foil=parts("Foil1")
    fshape=[p for p in meta["parts"] if p["id"]==prefix+"Foil1"][0]["detail"]["net_to_solid"]
    if len(foil)!=len(fshape):raise ValueError(key)
    nets=defaultdict(list)
    for s,n in zip(foil,fshape):nets[n].append(s)
    def find(at,solids):
        return [s for s in solids if s.BoundBox.isInside(at) and s.isInside(at,1.e-6,True)]
    boxes={id(s):s.BoundBox for s in tips+terminals}
    def near(a,b):
        return max(a.XMin-b.XMax,b.XMin-a.XMax,a.YMin-b.YMax,b.YMin-a.YMax,a.ZMin-b.ZMax,b.ZMin-a.ZMax)<1.e-5
    def attached(m,k):
        bb=k.BoundBox
        return [s for s in m if near(boxes[id(s)],bb) and k.distToShape(s)[0]<1.e-5]
    errors=[]
    rows=[]
    for p in board["pads"]:
        ref=p["ref"]+"."+str(p["pin"])
        def at(h):return point(p["x"],p["y"],h)
        c=find(at(t-.043),nets[p["net"]])
        if len(c)!=1:errors.append([ref,"foil",len(c)])
        if p["kind"] in ("test","terminal"):
            joint=find(at(t-.020),terminals)
            if p["kind"]=="terminal":
                links=find(at(t+.03),bonds)
                if len(links)!=1 or not attached(joint,links[0]):errors.append([ref,"tail"])
        else:
            joint=find(at(t+.023),joints)
            if len(joint)==1:
                links=attached(tips,joint[0])
                if len(links)!=1:errors.append([ref,"pin",len(links)])
        if len(joint)!=1:errors.append([ref,"joint",len(joint)])
        elif len(c)==1 and abs((joint[0].CenterOfMass-loc).dot(w)-t)>.06:errors.append([ref,"offset"])
        rows.append((ref,p["net"],p["kind"]))
    expected_vias=len(board["vias"])*len(board["dielectric"])
    if len(posts)!=expected_vias:errors.append(["via count",len(posts)])
    matches=set()
    h=t-.024
    for l,gap in enumerate(board["dielectric"]):
        h-=board["stack_copper"][l]
        for j,p in enumerate(board["vias"]):
            a=point(p["x"],p["y"],h-gap*.5)
            idx=l*len(board["vias"])+j
            if idx>=len(posts):continue
            plug=posts[idx]
            if (plug.CenterOfMass-a).Length>1.e-5 or abs(plug.Volume-math.pi*(p["drill"]*.5)**2*gap)>1.e-7:
                errors.append(["filled via",l,j])
            else:matches.add(idx)
        h-=gap
    fault=joints[0].copy()
    lost=attached(tips,fault)
    fault.translate(w*.88)
    neg=len(lost)==1 and not attached(tips,fault)
    if not neg:errors.append("lifted joint undetected")
    checks=dict(source=meta["sha256"],sites=rows,filled_spans=len(matches),negative_joint=neg,failures=errors,
        scope="Reopened copper and joint occupancy at pad centers, electrical termination contact, interlayer post centroid and volume. Not a solder wetting or dielectric withstand assessment.")
    print(len(rows),len(joints),len(tips),len(terminals),len(bonds),len(matches),len(errors),errors[:26],flush=True)
    (WORK/job/(prefix+"solder.json")).write_text(json.dumps(checks,indent=1),encoding="utf8")
    App.closeDocument(doc.Name)
    if errors:raise RuntimeError("Solder interfaces")


if __name__=="__main__":
    check(*sys.argv[1:])
