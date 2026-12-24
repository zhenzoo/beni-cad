from head_floorplan import *
import hashlib
from PIL import Image,ImageDraw,ImageFont
import numpy as np

JOIN=[
    ("BC","JX","CPU","JB",False),
    ("CPU","JI","ISP","JX",True),
    ("ISP","JF","Sensor","JF",True),
    ("CPU","JU","UWB","JX",True),
    ("CPU","JEL","EyeL","JE",True),
    ("CPU","JER","EyeR","JE",True),
    *[("CPU","JM"+str((1,0,2)[i]),"Mic"+str(i+1),"JP",False) for i in range(3)]]
DC=dict(BC=["PACK","V5","3V3"],CPU={
    "U8.7":"HEAD_5V","U9.7":"HEAD_3V3","U11.5":"AON","U4.25":"DDR_1V1",
    "U4.1":"IO_1V8","U4.6":"SOC_0V8","U4.15":"BPU_0V8","U4.16":"CORE_0V8",
    "U4.30":"PLL_0V8","U4.28":"USB_3V3","U4.27":"ANA_1V8","U6.F2":"PA_B"},
    ISP={"U4.A1":"A3_ADC","U4.A3":"A3_PLL","U4.A7":"ISP_IO","U4.A9":"LP5A","U4.I4":"AV_2V8","U4.H4":"CAM_1V8",
         "U4.B4":"A3_CORE","U4.G4":"A3_DSP","U4.C7":"LP5H","U4.F7":"LP5Q","U4.H2":"LP5L","U4.H8":"DV_1V2","U4.F5":"A3_AUX"})
SOURCE_TREE={"PACK":{"HEAD_5V":{"SOC_0V8":[],"BPU_0V8":[],"CORE_0V8":[],"IO_1V8":["CPU.U2.VDD1","CPU.U3.VCCQ","CPU.U6.DVDD","Mic1-3.U1.VDD"],
            "DDR_1V1":["CPU.U2.VDD2","CPU.U2.VDDQ"],"PA_B":["CPU.U6.PVDD"],"A3 rail set":"ISP.U4",
            "LED":["EyeL.U1","EyeR.U1"]},"HEAD_3V3":["CPU.U5","CPU.U3","UWB.U1","CPU.U7L","CPU.U7R","CPU.U7H","ISP.U3","ISP.JS"]},
    "V5":{"AON":["CPU.U4.VDDIO","CPU.U4.EN pullup"]},"3V3":["BC stereo and motion circuits"]}
DIRECTIONS={
    "camera":["scene","Sensor.U1","Sensor.JF","ISP.JF","ISP.U1","ISP.JX","CPU.JI","CPU.U1"],
    "encoded_media":["ISP.U1","ISP.JS"],"storage":["CPU.U1","CPU.U3"],"radio":["CPU.U1","CPU.U5","CPU.FL1 / FL2","CPU.JRF0 / JRF1"],
    "voice":[["Mic"+str(i+1)+".U1","Mic"+str(i+1)+".JP","CPU.JM"+str((1,0,2)[i]),"CPU.U1"] for i in range(3)],
    "playback":["CPU.U1","CPU.U6","CPU.JSP","speaker"],"ranging":["UWB.AN0-3","UWB.U1","UWB.JX","CPU.JU","CPU.U1"],
    "left":["CPU.U1","CPU.U7L","CPU.JB","BC.JX","BC.JL_HIP + JL_KNEE"],"right":["CPU.U1","CPU.U7R","CPU.JB","BC.JX","BC.JR_HIP + JR_KNEE"],
    "yaw":["CPU.U1","CPU.U7H","CPU.JB","BC.JX","BC.JGIM"]}
BRIDGE_SOURCE="open_ineb X5 OS and services xchip://, GPIO fastboot. USB 2 HS physical link and UART are hypotheses."
REFS=dict(storage="Micron 315b DS p9 H15 ZQ_A only. https://docs.amd.com/r/en-US/ug863-versal-pcb-design/Signals-and-Connections-for-LPDDR5/5x-Interfaces",
          stereo="SENSE01 pigtail from BC JF1 to 60-pin JX. Pin-level chassis copper source bc2.json.",
          audio="AW88166FCR datasheet pp2,5,11. AD=DVDD for 0x35. Speaker and PDM input separate.",
          charging="Schematic contacts from assembled power adapter, BC JGIM candidate branch pre-rotor over 26 AWG pair, pack feedback only via FPC",
          markers="Assumed TX/RX roles relative to their chip. No history of probe readings.")
def terminals(d,k,ref):
    pads=d[k]["pads"]
    a=sorted([p for p in pads if p["ref"]==ref and str(p["pin"]).isdigit()],key=lambda a:int(a["pin"]))
    if not a or [int(p["pin"]) for p in a]!=list(range(1,len(a)+1)):raise KeyError((k,ref))
    return [(k+"."+ref+"."+str(p["pin"]),p["net"]) for p in a]

def bridge(d):
    p=OUTPUT/"bc2.json"
    a={**d,"BC":json.loads(p.read_text("utf8"))}
    report=[]
    err=[]
    for j,(fr,fa,to,tb,rev) in enumerate(JOIN):
        x,y=terminals(a,fr,fa),terminals(a,to,tb)
        if rev:y.reverse()
        if len(x)!=len(y):err.append(["arity",fr,to])
        nets=[]
        for (l,u),(r,v) in zip(x,y):
            if u!=v and (j!=0 or u!="PACK" or v!="VSENSE"):err.append(["crossover",l,r,u,v])
            nets.append([l,r,u,v])
        report.append(dict(id="F"+str(1+j),terminals=nets,reversal=rev,
           form="60-pin double folded flex" if j==0 else "folded FPC",evidence="terminal pairing. Artwork continuity and mechanical mounting evaluated separately"))
    if "Yaw" in a:
        x=terminals(a,"Yaw","JV")
        form="gimbal driver pass-through JV to CPU JHV"
    else:
        x=terminals(a,"BC","JGIM")[::-1][:2]
        form="provisional supply before gimbal card"
    y=terminals(a,"CPU","JHV")
    if len(x)!=2 or len(y)!=2:raise ValueError("two feed wires")
    n=[]
    for j,(p,u) in enumerate(x):
        q,v=y[j]
        if u!=v:err.append(["power inversion",p,q,u,v])
        n.append([p,q,u,v])
    report.append(dict(id="HV",terminals=n,form=form,evidence="candidate"))
    return report,err

def audit(c):
    pins={p["ref"]+"."+str(p["pin"]):p["net"] for p in c["pads"]}
    expected=DC.get(c["id"],{})
    faults=[]
    for ref,n in expected.items():
        if pins.get(ref)!=n:faults.append(("rail",c['id'],ref,n,pins.get(ref)))
    for p in c["parts"]:
        k=p.get("provenance")
        if not k:continue
        row=CIRCUITS[k]
        pad=[q for q in c["pads"] if q["ref"]==p["ref"]]
        value={str(q["pin"]):q for q in pad}
        for t,fn in row.get("pins",{}).items():
            actual=value.get(t,{}).get("function")
            if actual!=fn:faults.append(("function",p["ref"],t,actual,fn))
            if unused(fn) and not value[t]["net"].startswith("OPEN_"):faults.append(("reserved",p["ref"],t))
        if p["height"]!=row["xyz"][2]:faults.append(("height",p["ref"]))
    return faults

def pack(c,p=None):
    x,y,z=c["loc"]
    t=c["thickness"]*.5
    if p is None:w,h=c["width"]*.5,c["height"]*.5;pos=(0.,0.,0.);sz=(w,h,t)
    else:
        a=p["height"]*.5
        pos=(p["u"],p["v"],(-1 if p["layer"] else 1)*(t+.045+a))
        sz=(p["du"]*.5,p["dv"]*.5,a)
    u,v,d=pos
    w,h,r=sz
    if c["orient"]=="Z":return (x-v,y+u,z+d,h,w,r)
    if c["orient"]=="X":return (x+d,y+u,z+v,r,w,h)
    raise ValueError(c["orient"])

def sweep(cards):
    out=[]
    mount=[]
    for k,c in cards.items():mount.append((k,[(k,pack(c))]+[(k+"."+p["ref"],pack(c,p)) for p in c["parts"]]))
    for (k,l),(j,r) in combinations(mount,2):
        a=np.asarray([p for n,p in l])
        b=np.asarray([p for n,p in r])
        dist=np.abs(a[:,None,:3]-b[None,:,:3])-a[:,None,3:]-b[None,:,3:]
        q=np.maximum(dist,0.)
        z=(q*q).sum(axis=-1)
        u,v=np.unravel_index(z.argmin(),z.shape)
        out.append([l[u][0],r[v][0],round(math.sqrt(z[u,v]),4)])
    return sorted(out,key=lambda p:p[2])

def diagram(cards):
    im=Image.new('RGB',(1960,1820),'#dadbd9')
    dr=ImageDraw.Draw(im)
    def face(sz=23):
        for name in ['arial.ttf','DejaVuSans.ttf']:
            try:return ImageFont.truetype(name,size=sz)
            except OSError:continue
        return ImageFont.load_default()
    def rect(cx,cy,rx,ry,fill,outline=None,r=1):dr.rounded_rectangle((cx-rx,cy-ry,cx+rx,cy+ry),r,fill,outline)
    for j,k in enumerate(("CPU","ISP")):
        c=cards[k]
        for i,l in enumerate([0,5]):
            scale=13.87
            cx,cy=490+980*i,464+j*893
            dr.text((28+i*980,12+j*893),k+"    /    "+("Top" if not i else "Bottom        mirrored"),font=face(),fill="#182125")
            def at(x,y):return cx+x*scale*(-1 if i else 1),cy-y*scale
            dr.polygon([at(*p) for p in c['outline']],fill="#10332a")
            for x,y,r in c["holes"]:
                a,b=at(x,y)
                for h,color in [(r+.525,'#a47844'),(r,'#dadbd9')]:
                    dr.ellipse([a-scale*h,b-scale*h,a+scale*h,b+scale*h],fill=color)
            for m in c["pads"]:
                if m["layer"]==l and m["kind"]!="limit":rect(*at(m["x"],m["y"]),m["w"]*scale*.5,m["h"]*scale*.5,'#e5bc75')
            for p in c["parts"]:
                if p['layer']!=l:continue
                x,y=at(p["u"],p["v"])
                a,b=p["du"]*.5*scale,p["dv"]*.5*scale
                color={"C":"#90704d","L":"#393433","FB":"#766756","R":"#2c2826"}.get(p.get("device"),"#222423")
                if p["pkg"] in ["ZIF","SD","IPEX","WIRE","FT","TAIL"]:color="#7d807e"
                if p["pkg"] in ["TP","IFA"]:color="#b88240"
                rect(x,y,a,b,color,"#b7b1a6" if p.get("device") else "#686865",min(a,b,3))
                if max(a,b)>18:
                    dr.text((x,y),p['label'] if min(a,b)>36 else p['ref'],font=face(15 if a>33 else 10),anchor="mm",fill='white')
    im.save(SOURCE/"layout.jpg",quality=95)

def build():
    f=SOURCE/"head_floorplan.json"
    cards=json.loads(f.read_text("utf8"))
    diagram(cards)
    links,problems=bridge(cards)
    edge=sweep(cards)
    if edge[0][2]<.18:problems+=edge[:3]
    ix={}
    for k,c in cards.items():
        problems+=audit(c)
        nets=defaultdict(list)
        for p in c["pads"]:
            if p["net"].startswith("OPEN_"):continue
            nets[p["net"]].append(p["ref"]+"."+p["pin"])
        ix[k]=dict(nets=nets,limits=c["interfaces"])
    bad=deepcopy(cards)
    for p in bad["CPU"]["pads"]:
        if p["ref"]=="JI" and p["net"] in ("XUSB+","XUSB-"):p["net"]="XUSB-" if p["net"]=="XUSB+" else "XUSB+"
    fail=bridge(bad)[1]
    if not (len(fail)==2 and all(x[0]=="crossover" for x in fail)):raise AssertionError(fail)
    print("wires",sum(len(r["terminals"]) for r in links),"closest",edge[:4],"crossover",fail,"faults",problems[:7])
    if problems:raise ValueError(problems)
    obj=dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),static_clearance_mm=edge,links=links,
        by_card=ix,source=REFS,roles=DIRECTIONS,rails=DC,dependencies=SOURCE_TREE,bridge=BRIDGE_SOURCE,
        boundary="Courtyards, component envelopes and pilot holes only. No fabrication files, measured timing, flex or full solid evidence in this check.",mutants=fail)
    (SOURCE/"binding.json").write_text(json.dumps(obj,indent=1),encoding="utf8")

if __name__=="__main__":build()
