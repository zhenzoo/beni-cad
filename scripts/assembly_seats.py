from solid_contact import *
from pose_catalog import model
from functools import lru_cache

def measure():
    entries,docs,_,rec=model()
    lib=Library(entries,docs)
    lib.transforms=frames(*rec["joints_rad"])
    @lru_cache(40)
    def solid(n):
        return lib.extract(n)
    out=[]
    def pair(a,b,group):
        ai,bi=solid(a),solid(b)
        d,pts,_=ai.distToShape(bi)
        if not pts or abs((pts[0][0]-pts[0][1]).Length-d)>1.e-4 or not np.isfinite(d):raise ValueError((a,b,d))
        out.append(dict(a=a,b=b,gap_mm=d,witness=[list(x) for x in pts[0]],path=group))
        print(group,a,b,round(d,6),flush=True)
    for sign in ["Left","Right"]:
        def k(s):return "Wheel_"+s+"_"+sign
        for family in ["OffRoad","Standard"]:
            run=[family+"_Tire",family+"_Hub","Quick_Plate","Hub_Rotor_Cup"]
            pair(k(family+"_Hub"),k("Hub_Shaft"),"nonadjacent")
            for a,b in zip(run,run[1:]):pair(k(a),k(b),"quick")
            pair(k(family+"_Pivot"),k(family+"_Hub"),"pivot")
            for s in "AB":pair(k(family+"_Grip_"+s),k("Quick_Plate"),"jaw")
        for joint in ["Front","Rear"]:
            root="Hub_"+joint
            run=["Hub_Rotor_Cup",root+"_Outer_Race",root+"_Balls",root+"_Inner_Race","Hub_Shaft"]
            for a,b in zip(run,run[1:]):pair(k(a),k(b),"bearing")
        pair(k("Hub_Shaft"),"Shin_Metal_Link_"+sign,"fork")
    a=solid("Wheel_OffRoad_Hub_Left").copy()
    b=solid("Wheel_Quick_Plate_Left")
    a.translate(App.Vector(0,8,0))
    faulty=a.distToShape(b)[0]
    if faulty<=max(t["gap_mm"] for t in out if t["path"]=="quick"):raise ValueError("unseat test")
    data=dict(source={k:v["sha256"] for k,v in docs.items()},wheel=out,displaced_mm=faulty)
    dump(AS_BUILT/"hub_contacts.json",data)
if __name__=="__main__":measure()
