from __future__ import annotations
import json
import numpy as np
from stage_mesh import ROOT,WORK,read,digest,ensure
from exhibits import HERE,Inserts
from archive_stack import NAMES,BOARDS,HISTORY,SHEETS

FITTED=WORK/"sensor-native.npz"
ANALYSIS=WORK/"board-stack.json"
PAIR=("D5_WCK1_t_A","D5_WCK1_c_A")
DIFF=("XUSB+","XUSB-")
IMAGE=("CLK+","CLK-")


def files():
    return [HISTORY,FITTED,ANALYSIS,SHEETS/"flow_timing.json",
        *(BOARDS/(k+".json") for k in (*NAMES,"Yaw","Encoder")),
        *(BOARDS.parent/(k+".json") for k in ("bc2","foc_8323_left","foc_8323_right","head_packages")),
        *(HERE/(k+".py") for k in ("archive_leg","archive_stack","solve_sensor","solve_stack","stack_geometry")),
        *(ROOT/"cad"/(k+".py") for k in ("head_card","head_profile","industrial","shop","params")),
        *(ROOT/"scripts"/(k+".py") for k in ("head_native","head_binding","head_copper","head_process","head_floorplan",
        "head_basket","head_route","board_proof","flow_timing","evb_survey","build_module"))]


def sub(key):
    return "PCB_"+key+"_"


def xyz(board,u,v,w):
    r=np.stack(np.broadcast_arrays(u,v,w),axis=-1)
    if board["orient"]=="X":
        loc=r[...,[2,0,1]]
    else:
        ensure(board["orient"]=="Z","board datum")
        loc=r[...,[1,0,2]]*[-1.,1.,1.]
    return np.asarray(board["loc"])+loc


class Map:
    def __init__(self,g,code):
        self.key=code
        self.id=sub(code)
        self.b=b=read(BOARDS/(code+".json"))
        self.lift=g.sensor["lift"] if code in ("CPU","ISP") else 0.
        self.org=g.origins[g.lookup[self.id+"Core"]][:3,3]+[0.,0.,self.lift]
        self.root=self.org+np.asarray(b["loc"])
        ensure(np.max(abs(self.root-g.centers[g.lookup[self.id+"Core"]]))<.012,(code,self.root,g.centers[g.lookup[self.id+"Core"]]))
        self.foil=np.asarray(b["foil_z"])
        self.axis=np.array([1.,0.,0.]) if b["orient"]=="X" else np.array([0.,0.,1.])
        self.pieces={p["ref"]:p for p in b["parts"]}
        self.pads={(p["ref"],str(p["pin"])):p for p in b["pads"]}
        self.trace={}
        for q in b["routes"]:
            a=np.asarray(q["pts"])
            points=self.loc(a[:,0],a[:,1],q["layer"])
            self.trace.setdefault(q["net"],[]).append((q["layer"],points))
        self.vias=b["vias"]

    def at(self,x,y,h):
        return xyz(self.b,x,y,h)+self.org

    def loc(self,x,y,layer):
        return self.at(x,y,self.foil[layer])

    def pad(self,ref,pin):
        p=self.pads[ref,str(pin)]
        return self.loc(p["x"],p["y"],p["layer"])

    def link(self,ref):
        p=self.pieces[ref]
        return np.array([self.pad(ref,i+1) for i in range(p["pins"])])

    def post(self,index):
        v=self.vias[index]
        return self.loc(v["x"],v["y"],[v["lo"],v["hi"]])


def attach(g):
    g.audit=read(ANALYSIS)
    z=g.audit
    packet=np.load(HISTORY)
    g.history=info=json.loads(str(packet["meta"]))
    cad=np.load(FITTED)
    g.sensor=fc=json.loads(str(cad["summary"]))
    ensure(z["history"]==fc["history"]==digest(HISTORY),"build attribution")
    ensure(z["designs"]==read(SHEETS/"flow_timing.json")["input_hashes"],"circuit attribution")
    for k,h in z["designs"].items():
        path=BOARDS/(k+".json") if k in (*NAMES,"Yaw","Encoder") else BOARDS.parent/(k+".json")
        ensure(digest(path)==h,k)
    g.panels={k:Map(g,k) for k in ("CPU","ISP","Sensor")}
    s=g.panels["Sensor"]
    ensure(fc["board"]==z["designs"]["Sensor"],"camera registration")
    ensure(z["negative"]["missing_via"]["removed"]==fc["via"],"via")
    key=s.id+"Core"
    add=Inserts(g)
    add.add("example_via",s.id+"Vias",cad["filled_v"],cad["filled_i"],g.origins[g.lookup[key]])
    vol=[]
    g.coverage=[]
    for suffix in ("Vias",):
        base=s.id+suffix
        add.add("native_"+suffix,base,packet[suffix+"v"],packet[suffix+"i"],g.origins[g.lookup[key]])
    for i in range(8):
        suffix="Copper_"+str(i+1).zfill(2)
        v=packet[suffix+"v"]
        f=packet[suffix+"i"]
        rec=fc["records"][s.id+suffix]
        idx=g.lookup[s.id+suffix]
        bounds=np.array([v.min(0),v.max(0)])+s.org
        row=g.rows[idx]
        ensure(rec["faces"]==row["face_count"]==len(f.reshape(-1,3)),"reopened sheet")
        ensure(abs(row["volume_mm3"]-rec["artwork_mm3"])<1.e-7 and np.max(abs(np.ptp(v,axis=0)-row["dims_mm"]))<1.e-5,"retained geometry")
        g.coverage.append(dict(name=suffix,display=int(g.commands[idx,0]//3),actual=rec["faces"],proxy_bounds_delta=float(np.max(abs(bounds-g.bounds[idx])))))
        add.add("native_"+suffix,s.id+suffix,v,f,g.origins[g.lookup[key]])
        vol.append([rec["artwork_mm3"],rec["source_mm3"],rec["integral_mm3"],rec["volume"],rec["local_mm3"]])
    g.vol=np.asarray(vol)
    ensure(np.max(abs(g.vol[:,1]-g.vol[:,2]))<1.e-6 and np.max(abs(g.vol[:,0]-g.vol[:,2]))<.003,"facet volumes")
    ensure(np.max(abs(g.vol[:,3]-g.vol[:,2]))>.01,"raw discrepancy")
    add.apply()
    via=s.post(fc["via"])
    ensure(np.max(abs(g.centers[g.lookup["example_via"]]-np.mean(via,axis=0)))<.001,"via datum")
    for i in range(8):
        name="Copper_"+str(i+1).zfill(2)
        v=packet[name+"v"]
        bounds=np.array([v.min(0),v.max(0)])+s.org
        ensure(np.max(abs(bounds-g.bounds[g.lookup["native_"+name]]))<.00002,"display original mesh")
    for k,rows in info["ref"].items():
        mem=next(q for q in rows["rows"] if q["pkg"].startswith("BGA200"))
        ensure(np.allclose(z["ram"][k],[mem["x"],mem["y"]]),"RDK")
    for board in g.panels.values():
        for k in ("U1","U2"):
            if k not in board.pieces:
                continue
            component=board.pieces[k]
            v=board.loc(component["u"],component["v"],0)
            offset=v-g.centers[g.lookup[board.id+k+"_Case"]]
            ensure(np.linalg.norm(offset-board.axis*(offset@board.axis))<.021,(board.key,k,offset))
    ensure(len(s.link("JF"))==27 and len(g.panels["CPU"].link("JI"))==28,"two interconnects")
    n=g.panels["ISP"]
    ensure(z["land"]["chip"]==n.pieces["U4"]["label"] and n.pieces["U4"]["label"]=="ACT88760","stencil")
    ensure(len(z["stats"])==9 and z["parts"]==827 and z["limits"]==351,"head reference count")
    ensure(all(t["islands"]==t["reachable"] for t in z["stats"].values()),"unrouted")
    ensure(all(p.is_file() for p in files()),[str(p.name) for p in files() if not p.is_file()])


def evidence(g):
    return dict(cad=g.sensor,measurements=g.vol.tolist(),networks=g.audit,step_origin=g.audit["ram"],sheets=g.coverage,
                placements=g.history["static"][:3],tuning=g.history["tune"],thermal=g.history["thermal"],
                source_cards={k:g.audit["designs"][k] for k in NAMES})
