from pathlib import Path
import math,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts")]
from feature_timeline import DATA,MASTER,get,sha,dump,AS_BUILT
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial.transform import Rotation
from scipy.spatial import ConvexHull

CAT=AS_BUILT/"studio02"
SCREWS=("Fastener_","Hip_Belt_Tensioner_","Hip_Crown_Fasteners_","Hip_Flange_Screws_","Thigh_Service_Screw_","Wheel_Drive_Screws_","Wheel_Hub_Return_Screws_","Wheel_Hub_Seat_Screws_","Stereo_Bridge_Screws","Head_FanScrews","Head_Yaw_PCB_Bolts")
def fastener(k):
    return k.startswith(SCREWS) or (k.startswith("Head_Post") and k.endswith("_M2")) or (k.startswith("Head_Eye") and k.endswith("_M16")) or (k.startswith("Head_Bed") and k.endswith("_Screw"))

def components(v,i):
    a=i.flatten()
    b=i[:,[1,2,0]].flatten()
    n,j=connected_components(coo_matrix((np.ones(len(a)),(a,b)),shape=(len(v),len(v))),directed=False)
    for g in range(n):
        keep=np.nonzero(j==g)[0]
        faces=i[j[i[:,0]]==g]
        if not len(faces):continue
        yield keep,np.searchsorted(keep,faces)

def geom(k,drawing):
    with np.load(CAT/drawing["parts"][k]["file"]) as data:
        return data["v"].astype(float),data["i"].astype("i4")

def basis(axis,up):
    q=np.asarray(axis,float)
    q/=np.linalg.norm(q)
    p=np.cross(q,up)
    p/=np.linalg.norm(p)
    return np.array([p,q,np.cross(p,q)])

def prepare_bolts(parts,drawing):
    hardware=[]
    arrays={}
    for k,p in parts.items():
        if not fastener(k):continue
        v,i=geom(k,drawing)
        groups=list(components(v,i))
        if len(groups)!=p["solid_count"]:raise ValueError((k,len(groups),p["solid_count"]))
        if k=="Stereo_Bridge_Screws":
            heads=[g for g,t in groups if np.ptp(v[g,0])>2.]
            shafts=[g for g,t in groups if np.ptp(v[g,0])<2.]
            new=[]
            for head in heads:
                a=v[head]
                pos=.5*(a.max(0)+a.min(0))
                same=[g for g in shafts if np.linalg.norm(.5*(v[g,:2].max(0)+v[g,:2].min(0))-pos[:2])<.04]
                if len(same)!=1:raise ValueError((k,pos))
                idx=np.sort(np.concatenate([head,same[0]]))
                tri=i[np.isin(i[:,0],idx)]
                new.append((idx,np.searchsorted(idx,tri)))
            groups=new
        if sum(len(t) for g,t in groups)!=len(i):raise ValueError(k)
        n=0
        for g,t in groups:
            a=v[g]
            if k.startswith("Head_Bed"):axis=p["explode"]
            elif k=="Stereo_Bridge_Screws":axis=[0.,0.,1.]
            else:axis=np.eye(3)[np.argmax(np.ptp(a,axis=0))]
            r=basis(axis,[0.,1.,0.] if abs(axis[1])<.1 else [0.,0.,1.])
            b=a@r.T
            y=b[:,1]
            ext=np.ptp(y)
            side1=np.ptp(b[y<y.min()+ext*.266,0])
            side2=np.ptp(b[y>y.max()-ext*.266,0])
            if side2>side1:
                b[:,[0,1]]*=-1.
            b[:,:2]-=(b[:,:2].max(0)+b[:,:2].min(0))*.5
            b[:,2]-=b[:,2].min()
            w,h,z=np.ptp(b,axis=0)
            if abs(w-z)>.1*w:raise ValueError(("round",k,w,h,z))
            n+=1
            tag="B%03d"%len(hardware)
            hardware.append(dict(key=k,id=tag,num=n,w=w,h=h,z=z))
            arrays[tag+"v"]=b.astype("f4")
            arrays[tag+"i"]=t.astype("i4")
    hardware.sort(key=lambda x:(-round(x["h"]*2.),-round(x["w"]*5.),x["key"]))
    rows=[]
    total=sum(o["w"]+1.48 for o in hardware)
    count=6
    weight=np.cumsum([o["w"]+1.48 for o in hardware])
    stops=[0]+[int(np.argmin(abs(weight-total/count*j)))+1 for j in range(1,count)]+[len(weight)]
    for i,j in zip(stops[:-1],stops[1:]):
        rows.append(hardware[i:j])
    for b in rows:
        b.sort(key=lambda x:(-round(x["w"]*4.),-round(x["h"]*2.),x["key"]))
    width=max(sum(o["w"]+1.18 for o in row) for row in rows)
    height=sum(max(o["h"] for o in row)+2.17 for row in rows)
    y=-height*.5
    for j,row in enumerate(rows):
        margin=(width-sum(o["w"] for o in row))/len(row)
        x=-width*.5
        for obj in row:
            obj.update(row=j,at=[x+.5*(margin+obj["w"]),y+.5*obj["h"]+1.08,0.])
            x+=obj["w"]+margin
        y+=max(o["h"] for o in row)+2.17
    np.savez(DATA/"screws.npz",**arrays)
    print("fasteners",len(hardware),round(width,2),round(height,2),[len(b) for b in rows],flush=True)
    return dict(hardware=hardware,w=width,h=height,geometry=sha(DATA/"screws.npz"),solids=sum(parts[k]["solid_count"] for k in parts if fastener(k)))

def placement(k,r):
    mod=int(r["top_module"].split("_")[1])
    m=r["motion"]
    side="L" if k.endswith("_Left") or mod==7 else "R"
    y=side+"Y"
    def face(label,a="up"):return (label,a)
    def arm(label,a=y):return (side+"."+label,a)
    if fastener(k):return face("fixings")
    if mod==1:
        if k.startswith(("Mondo","Front_Torso")):return face("shell")
        if k.startswith("Rear_"):return face("base","down")
        if k.startswith("USB_"):return face("usb")
        return face("bumper","front")
    if mod==2:
        if k.startswith(("Battery_Pack_Housing","Battery_Pack_ORing","Battery_Indicator","Battery_Power","Battery_Key","Battery_SOC")):return face("cover","back")
        if k.startswith(("Cell","Pack_Bridge","Pack_Tap","Pack_Clamp","Pack_Flex","Pack_Separator")):return face("cells","back")
        if k.startswith(("BMS_","Battery_Link")):return face("bms","back")
        return face("tray","back")
    if mod==3:
        if k.startswith("Hip_"):return arm("bearing")
        if k.startswith("Stereo_Seal_"):return face("eye_"+k.split("_")[-1],"front")
        if k.startswith("USB_"):return face("usb")
        if k.startswith(("Dock_Charging","Dock_Isolator")):return face("port","down")
        if k.startswith(("PDB_","Dock_Insert","Dock_Plunger","Dock_Block")):return face("cradle","back")
        if k.startswith("Neck") or k.startswith("Yaw_"):return face("neck")
        if k.startswith("Panel_"):return face("o-ring")
        if k.startswith(("Main_","Base_Cushion","USB_")):return face("frame")
        return face("dock","back")
    if mod==4:
        if k.startswith(("Stereo_","PCB_EyeCam","PCB_Pair","PCB_IMU","Vision_","Inertial_")):
            if m in ("eye_Left","eye_Right"):return face(m,"front")
            return face("stereo","down")
        if k.startswith(("USB_","PCB_Charge","Charging_Edge")):return face("charge")
        if k.startswith(("Knee_Drop","Hip_Drop","Feed_Clamp")):return arm("harness","up")
        if k.startswith("Gimbal_In"):return face("loom","RY")
        return face("power","back")
    if mod==5:
        if m in ("cowl_upper","cowl_lower"):return face(m,"up" if m=="cowl_upper" else "down")
        if k.startswith(("Head_Side","Head_Cup","Head_RearLap")):return face("lap")
        if k.startswith(("Head_Fin","Head_Eye","Head_Diffuser","PCB_Eye")):
            if "Fin" in k:return face(k[:9],"RY" if "FinR" in k else "LY")
            return face("eyeR" if "EyeR" in k or k.endswith("R") else "eyeL","front")
        if k.startswith("PCB_Sensor"):return face("Sensor","front")
        if k.startswith("PCB_"):return face(k.split("_")[1])
        if k.startswith("Head_Prime"):return face("prime","front")
        if k.startswith("Head_X5"):return face("cooler")
        if k.startswith("Head_ISP"):return face("cold")
        if k.startswith("Head_RF"):return face("antenna")
        if k.startswith("Head_Fan"):return face("fan")
        if k.startswith("Head_Yaw"):
            if m=="yaw_rotor":return face("turn")
            if "Wire" in k or "Sleeve" in k:return face("yaw-wire","LY")
            return face("stator")
        if k.startswith("Head_MicroSD"):return face("sd")
        if k.startswith("Head_Speaker"):return face("speaker","back")
        if k.startswith("Head_Accessory"):return face("accessory")
        if k.startswith("Head_Flex"):return face("flex","front")
        if k.startswith("Head_Mic"):return face("sound","down")
        if k.startswith("Head_Bed"):return face("support")
        return face("cap")
    if mod==6:
        if k=="Central_Hip_Motor_Bracket":return face("carrier")
        if k.startswith("Hip_ESC_"):return arm("foc","LY" if y=="RY" else "RY")
        if k.startswith(("Hip_Rotor","Hip_Pinion")):return arm("rotor")
        return arm("motor")
    if mod in (7,8):
        if k.startswith("Wheel_"):
            if k.startswith("Wheel_Standard_"):return arm("tire")
            if k.startswith("Wheel_ESC_"):return arm("controller","LY" if y=="RY" else "RY")
            if k.startswith(("Wheel_Hub_Motor","Wheel_Hub_Stator","Wheel_Star")):return arm("windings")
            if k.startswith(("Wheel_Quick","Wheel_Index","Wheel_Hub_Rotor","Wheel_Hub_Adhesive")):return arm("hub","LY" if y=="RY" else "RY")
            return arm("wheel")
        if k.startswith("Hip_Timing"):return arm("belt")
        if k.startswith(("Hip_Driven","Hip_Pulley")):return arm("pulley")
        if k.startswith("Hip_"):return arm("joint")
        if k.startswith(("Knee_Pass","Knee_Terminal","Knee_Phase","Knee_Transfer","Knee_Spool")):return arm("prop","front")
        if k.startswith("Shin_"):return arm("shin")
        if k.startswith("Thigh_"):
            if k.startswith(("Thigh_Carrier","Thigh_Return")):return arm("subframe")
            return arm("skin")
        if k.startswith("Knee_ESC"):return arm("knee-drive","LY" if y=="RY" else "RY")
        if k.startswith(("Knee_Stator","Knee_Motor","Knee_Rotor","Knee_Coaxial")):return arm("knee")
        if k.startswith(("Knee_Ring","Knee_Annulus","Knee_Key","Knee_Bond","Knee_Planet","Knee_Sun","Knee_Gear","Knee_Carrier")):return arm("planet")
        return arm("spring")
    raise ValueError(k)

def planes():
    return {k:np.array(a,float) for k,a in dict(up=[[1,0,0],[0,1,0],[0,0,1]],down=[[-1,0,0],[0,1,0],[0,0,-1]],front=[[0,1,0],[0,0,1],[1,0,0]],back=[[0,-1,0],[0,0,1],[-1,0,0]],RY=[[1,0,0],[0,0,1],[0,-1,0]],LY=[[-1,0,0],[0,0,1],[0,1,0]]).items()}

def isolate(parts,drawing):
    scene=drawing["pose"]
    tables=planes()
    groups={}
    for k,p in parts.items():
        name,direction=placement(k,p)
        if name=="fixings":continue
        group=groups.setdefault(name,dict(face=direction,keys=[],lo=[],hi=[]))
        if group["face"]!=direction:raise ValueError((name,k,direction))
        group["keys"].append(k)
        m=np.asarray(scene["global_mm"][scene["pegs"][k]])
        v,_=geom(k,drawing)
        end=(v@m[:3,:3].T+m[:3,3])@tables[direction].T
        group["lo"].append(end.min(0))
        group["hi"].append(end.max(0))
    for name,obj in groups.items():
        lo=np.min(obj.pop("lo"),axis=0)
        hi=np.max(obj.pop("hi"),axis=0)
        size=hi-lo
        obj.update(center=[*(.5*(hi+lo))[:2],lo[2]],size=size.tolist(),basis=tables[obj.pop("face")].tolist())
    return groups


CORE=[
    "Head_FinL cowl_upper eyeL Sensor+prime eyeR cowl_lower Head_FinR",
    "antenna UWB CPU ISP cooler+cold fan Mic1+Mic2+Mic3+Fan sound speaker sd+charge",
    "support turn stator Yaw+Encoder cap flex neck accessory+yaw-wire",
    "shell frame usb base",
    "bumper o-ring stereo+(eye_Left,loom,eye_Right) carrier port fixings",
    "cover cells tray bms power cradle dock"
]
LEG=[
    "skin foc",
    "subframe knee-drive",
    "belt pulley planet",
    "motor knee joint",
    "harness spring",
    "bearing prop rotor",
    "shin wheel controller",
    "tire hub windings"
]
def arrange(groups,fix):
    sizes={k:o["size"] for k,o in groups.items()}
    sizes["fixings"]=[fix["w"],fix["h"],max(o["z"] for o in fix["hardware"])]
    slots={}
    def assemble(spec,w,h,cx,prefix):
        rows=[]
        invert=prefix=="R."
        for row in spec:
            buckets=[]
            for col in row.split()[::-1 if invert else 1]:
                cells=[]
                for cluster in col.split("+"):
                    tags=[prefix+k for k in cluster.strip("()").split(",")]
                    ww=sum(sizes[k][0] for k in tags)+6.*(len(tags)-1)
                    hh=max(sizes[k][1] for k in tags)
                    cells.append((ww,hh,tags))
                buckets.append((max(t[0] for t in cells),sum(t[1] for t in cells)+5.*(len(cells)-1),cells))
            rows.append((sum(t[0] for t in buckets),max(t[1] for t in buckets),buckets))
        gap=(h-sum(t[1] for t in rows))/(len(rows)-1.)
        if gap<7.:raise ValueError(("height",prefix,gap))
        y=h*.5
        for ww,hh,items in rows:
            gutter=(w-ww)/(len(items)-1.)
            if gutter<7.:raise ValueError(("width",prefix,ww,gutter))
            x=cx-.5*w
            for breadth,tall,block in items:
                v=y-.5*(hh-tall)
                for dx,dy,labels in block:
                    u=x+.5*(breadth-dx)
                    for k in labels:
                        if k in slots:raise ValueError(k)
                        slots[k]=[u+.5*sizes[k][0],v-.5*dy,0.]
                        u+=sizes[k][0]+6.
                    v-=dy+5.
                x+=breadth+gutter
            y-=hh+gap
    assemble(CORE,476.,579.,0.,"")
    assemble(LEG,193.,579.,-348.,"L.")
    assemble(LEG,193.,579.,348.,"R.")
    if set(slots)!=set(sizes):raise ValueError(set(slots)^set(sizes))
    distance=999.
    for k,a in slots.items():
        for b,y in slots.items():
            if k>=b:continue
            space=np.abs(np.array(a[:2])-y[:2])-.5*(np.array(sizes[k][:2])+sizes[b][:2])
            distance=min(distance,np.linalg.norm(np.maximum(space,0.)))
            if space.max()<4.99:raise ValueError((k,b,space))
    print("placement",len(slots),round(distance,2),slots["fixings"])
    return dict(grid=slots,clearance=distance)

def build():
    parts={x["id"]:x for x in get(MASTER)["parts"] if x["variant"]!="offroad"}
    drawing=get(CAT/"catalog.json")
    data=dict(model=sha(MASTER),catalog=sha(CAT/"catalog.json"),source=sha(Path(__file__)),bolts=prepare_bolts(parts,drawing))
    data["groups"]=isolate(parts,drawing)
    data.update(arrange(data["groups"],data["bolts"]))
    dump(DATA/"knoll.json",data)
    print(len(data["groups"]),sum(len(v["keys"]) for v in data["groups"].values()))

if __name__=="__main__":build()
