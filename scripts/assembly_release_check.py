from assembly_layout import *
import assembly_take as api
from dataclasses import replace
from drive_fit import WORK
import z3

def matrix_of(p,r,t):
    return p.ref[r.peg]@local(r,t,p.ref[r.peg])

def cable(p,ids,wire,at,plug):
    d=p.parts[wire]["detail"]
    route=np.array(d.get("guide") or d["fixed_route"],float)
    r=ids[wire]
    port=ids[plug]
    end=ids[at]
    points=np.array([route[0],d.get("end",route[-1])])
    centers=transformed(points,p.ref[r.peg])
    anchors=[transformed(centers[i:i+1],np.linalg.inv(p.ref[j.peg])) for i,j in enumerate((port,end))]
    standby=np.linalg.norm(np.diff(route,axis=0),axis=1).sum()
    worst=[0.,0.,0.]
    for t in np.unique(np.r_[np.linspace(0.,1.,201),.272,.398,.403,.458,.648,.691,.704,.709,.907,.939]):
        wires=transformed(points+offset(r,points,t),matrix_of(p,r,t))
        for i,j in enumerate((port,end)):
            other=transformed(anchors[i],matrix_of(p,j,t))[0]
            worst[i]=max(worst[i],np.linalg.norm(wires[i]-other))
        up=np.linalg.norm(np.diff(route+offset(r,route,t),axis=0),axis=1).sum()
        worst[2]=max(worst[2],abs(up-standby))
    return dict(plug=plug,remote=at,plug_drift_mm=float(worst[0]),solder_drift_mm=float(worst[1]),guide_length_delta_mm=float(worst[2]))

def screws(p):
    out={}
    for r,ks in p.table.items():
        if not r.fastener:continue
        a,b,l,axis,o,step,thread=r.fastener
        n=np.array(axis)
        o=np.array(o)
        e=p.ref[r.peg]
        peak=0.
        prior=-.00001
        for t in np.linspace(a,b,105):
            rot=local(r,t,e)
            off=transformed(o,rot)-o-e[:3,:3].T@shift(r,t)
            d=off@n
            if d<prior-1e-7:raise ValueError(("screw re-entry",ks))
            prior=d
            peak=max(peak,np.linalg.norm(off-d*n),np.linalg.norm(rot[:3,:3]@n-n))
            if t<=a+(b-a)*.58:
                v=turn(n,tau*d/step)
                peak=max(peak,np.linalg.norm(rot[:3,:3]-v))
        if abs(prior-l)>1e-6 or peak>1e-6:raise ValueError((ks,prior,l,peak))
        out[ks[0]]=dict(pitch_mm=step,thread_motion_mm=thread,length_mm=l,finish=float(a+.58*(b-a)),worst_axial_error=float(peak),members=ks)
    return out

def scheduled(p,bolts):
    m=p.ids
    first=lambda k,index=0:m[k].steps[index][0]
    limits={}
    def clear(name,a,b):
        limits[name]=[float(a),float(b)]
    for k,info in bolts.items():
        if "_Dock_" in k:b=first("Battery_Bay_Housing")
        elif "_Base_" in k or "_Side_" in k:b=min(first("Front_Torso_Shell"),first("Rear_Service_Cover"),first("Chest_Protection_Plate"))
        elif "_PDB_" in k:b=first("PDB_Blade_Carrier")
        elif "_Yaw_" in k:b=first("Head_Yaw_Rim")
        elif "_Motor_Deck_" in k:b=first("Hip_Drive_Motor_Left")
        elif "Service_Screw" in k:b=first("Thigh_Service_Hatch_"+k.split("_")[-1],-1)
        elif k.startswith("Head_Fin"):b=first(k.split("_Spindle")[0].split("_Grip")[0],-1)
        elif "_M16" in k:b=first(k[:9]+"_Mount",-1)
        elif k.startswith(("Head_Bed","Head_Eye")):b=first("Head_Cowl_Dorsal",-1)
        else:raise ValueError(("unknown mate",k))
        clear(k,info["finish"],b)
    clear("withdraw card after cap",m["Head_MicroSD_Cover"].steps[-1][1],first("Head_MicroSD_Card",-1))
    clear("pack after latch",.062,first("Battery_Pack_Housing"))
    clear("squeeze before rim",.46,first("Wheel_Standard_Tread_Left",-1))
    clear("wire before leg",.398,first("Knee_Drop_Solder_Left"))
    clear("wire before hip",.398,first("Hip_Drive_Motor_Right"))
    clear("wire before head",.398,first("Head_Yaw_Rim"))
    clear("ribbon before stereo",.402,first("Stereo_Bridge"))
    clear("ribbon before eyes",.73,first("Head_EyeR_Mount",-1))
    clear("mic before cowl",.798,first("Head_Cowl_Dorsal",-1))
    def early(d):
        x=z3.Real("disassembly_time")
        test=z3.Solver()
        test.add(x>=0,x<=1,z3.Or(*[z3.And(x>=b,x<a) for a,b in d.values()]))
        rc=test.check()
        return str(rc)
    bad={k:v for k,v in limits.items() if v[1]<v[0]}
    counter={**limits,"wire before leg":[.398,.353]}
    if early(limits)!="unsat" or early(counter)!="sat":raise ValueError(("sequence",bad))
    return limits

def run():
    doc=get(STAGE/"layout.json")
    p=Plan(tuple(doc["spacing"]))
    s=p.apply(0.)
    assembly={k:transformed(p.corners[k],p.ref[r.peg]) for k,r in p.ids.items()}
    delta=max(float(abs(assembly[k]-s[k]).max()) for k in s)
    if delta>1e-7 or len(s)!=get(PANEL)["variants"]["standard"]["members"]:raise ValueError("home pose")
    tests={}
    for side in ["Left","Right"]:
        for role in ["A","B","GND","VM"]:
            for a in ["Hip","Knee"]:
                k=a+"_Drop_"+role+"_"+side
                tests[k]=cable(p,p.ids,k,a+"_Drop_Solder_"+side,"PDB_Port_"+side[0]+"_"+a.upper()+"_Crimp")
    for role in ["A","B","GND","VM"]:
        k="Gimbal_In_"+role
        next_k="Head_Yaw_Wire_In_"+role
        a=p.parts[k]["detail"]["guide"][-1]
        b=p.parts[next_k]["detail"]["guide"][0]
        if np.linalg.norm(np.subtract(a,b))>1e-5:raise ValueError(("detached feed",a,b))
        tests[k]=cable(p,p.ids,k,next_k,"PDB_Port_GIM_Crimp")
    changed=dict(p.ids)
    k="Gimbal_In_A"
    changed[k]=replace(changed[k],steps=((.459,.691,0.,0.,88.),(.714,.901,0.,0.,-9.)))
    changed["PDB_Port_GIM_Crimp"]=replace(changed["PDB_Port_GIM_Crimp"],steps=changed[k].steps+changed["PDB_Port_GIM_Crimp"].steps[-1:])
    before=cable(p,changed,k,"Head_Yaw_Wire_In_A","PDB_Port_GIM_Crimp")
    if before["solder_drift_mm"]<15:raise ValueError("lost negative")
    worst=max(max(t["plug_drift_mm"],t["solder_drift_mm"]) for t in tests.values())
    strain=max(t["guide_length_delta_mm"] for t in tests.values())
    print("Wires",len(tests),"anchor delta",worst,"guide delta",strain,"old error",before,flush=True)
    if worst>.001 or strain>.03:raise ValueError({k:t for k,t in tests.items() if max(t["plug_drift_mm"],t["solder_drift_mm"])>.001 or t["guide_length_delta_mm"]>.03})
    bolts=screws(p)
    limits=scheduled(p,bolts)
    clearances={}
    for line in PORTS:
        k="PDB_Port_"+line
        opened=p.apply(.399,lambda a:a in [k,k+"_Latch",k+"_Crimp"])
        margin=opened[k][:,0].min()-max(opened[a][:,0].max() for a in [k+"_Latch",k+"_Crimp"])
        if margin<=0:raise ValueError((k,margin))
        clearances[k]=float(margin)
    print("Cable plug to socket envelope",clearances,"timing",len(limits),"screws",len(bolts),"return",delta)
    dump(STAGE/"release_audit.json",dict(source=sha(PANEL),take=sha(Path(api.__file__)),schedule=sha(STAGE/"layout.json"),fasteners=bolts,intervals=limits,earlier_motion="unsat",early_leg="sat",endpoints=tests,previous=before,plug_clearance_mm=clearances,return_max_mm=delta,members=len(p.ids),groups=len(p.table),scope="Timing, kinematic references, routed control polygon, port axis boxes. No flexible strain proof or manufacturing clearance certificate."))
if __name__=="__main__":run()
