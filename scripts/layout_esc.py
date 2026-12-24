from pathlib import Path
import itertools
import math
import json
import subprocess

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
OUTPUT=ROOT/"cad/mfg_parts"
DATA=OUTPUT/"foc_8316.json"


def board():
    pads=[]
    parts=[]
    def pad(ref,j,net,x,y,a,b,kind="land"):
        pads.append(dict(ref=ref,pin=j,net=net,x=round(x,4),y=round(y,4),w=a,h=b,kind=kind))
    def body(ref,label,pkg,x,y,a,b,h,angle=0):
        parts.append(dict(ref=ref,label=label,pkg=pkg,u=x,v=y,du=a,dv=b,height=h,angle=angle))
    def chip(ref,label,pkg,x,y,a,b,h,v,u,ep,location,nets,rev=False):
        z=-1 if rev else 1
        body(ref,label,pkg,x,y,a,b,h,180 if rev else 0)
        i=0
        for (dx,dy),count in zip([(-1,0),(0,-1),(1,0),(0,1)],[v,u,v,u]):
            for j in range(count):
                t=(j-(count-1)/2)*location[-1]
                sx=x+z*(dx*location[0]-dy*t)
                sy=y+z*(dy*location[1]+dx*t)
                pad(ref,i+1,nets[i],sx,sy,*((location[2],location[3]) if dx else (location[3],location[2])))
                i+=1
        assert i==len(nets)
        pad(ref,i+1,"GND",x,y,*ep,"thermal")
    chip("U1","DRV8316R","RGF0040E",2.65,3.35,5,7,.91,12,8,(3.7,5.7),(2.4,3.4,.60,.25,.5),
        "NC1 GND V33 GND SW CPL CPH CP VM VM VM GND U U GND V V GND W W DIS FAULT WAKE NC24 AVDD GND HA EN HB EN HC EN SO DI CK CS AVDD IC IB IA".split(),True)
    chip("U2","STM32G431KBU","UFQFPN32",-4.35,1.75,5,5,.55,8,8,(3.45,3.45),(2.4,2.4,.78,.26,.5),
        "V33 NC2 NC3 NRST IA IB IC NC8 CS CK SO DI EN GND V33 GND V33 HA HB HC DIS DIR SWDIO SWCLK NC25 NC26 NC27 NC28 TX RX FAULT GND".split())
    chip("U3","THVD1450","DRB0008F",-5.8,-6.25,3.,3.,.91,4,0,(1.6,2.4),(1.40,0,.6,.3,.65),
        "RX DIR DIR TX GND A B V33".split())
    dims={"0402":(1.,.5,.49,.5,.53,.54),"0603":(1.6,.8,.78,.775,.80,.88),
          "0805":(2.,1.25,.98,.925,.90,1.34),"1206":(3.2,1.6,1.34,1.465,1.,1.63),
          "L30":(3.,3.,1.43,1.21,1.,2.62)}
    def smd(ref,label,pkg,x,y,p,n,rot=False):
        a,b,h,s,w,l=dims[pkg]
        body(ref,label,pkg,x,y,b if rot else a,a if rot else b,h,90 if rot else 0)
        for j,net in enumerate([p,n]):
            t=(2*j-1)*s
            pad(ref,j+1,net,x+(0 if rot else t),y+(t if rot else 0),l if rot else w,w if rot else l)
    smd("L1","47 µH","L30",9.45,-1.35,"SW","V33",True)
    smd("C1","22 µF 10 V","1206",11.9,-1.45,"GND","V33",True)
    smd("C2","1 µF 10 V","0402",-1.03,2.9,"GND","AVDD",True)
    smd("C3","47 nF 50 V","0402",6.25,3.22,"CPL","CPH",True)
    smd("C4","1 µF 16 V","0603",6.83,4.79,"CP","VM")
    for j in range(6):
        smd(f"C{j+5}","100 nF 50 V","0603",6.74+1.16*(j%3),6.78+2.55*(j//3),"VM","GND",True)
    smd("C11","10 µF 35 V","1206",10.94,4.67,"VM","GND",True)
    smd("C12","1 µF 10 V","0402",1.64,-1.25,"GND","AVDD")
    smd("C13","100 nF","0402",-7.64,3.53,"V33","GND",True)
    smd("C14","100 nF","0402",-1.52,-1.7,"GND","V33")
    smd("C15","1 µF","0402",-3.54,-1.74,"GND","V33")
    smd("C16","4.7 µF","0603",-5.98,-2.38,"V33","GND")
    smd("C17","100 nF","0402",-3.15,-5.79,"GND","V33",True)
    smd("C18","100 nF","0402",-8.30,2.18,"NRST","GND")
    smd("R1","5.1 kΩ","0402",-1.23,5.82,"FAULT","AVDD",True)
    smd("R2","5.1 kΩ","0402",.16,-1.75,"SO","V33",True)
    smd("R3","10 kΩ","0402",-2.61,5.89,"DIS","AVDD",True)
    smd("R4","12 kΩ","0402",-5.01,8.18,"WAKE","VM")
    smd("R5","4.7 kΩ","0402",-5.01,7.12,"GND","WAKE")
    smd("R6","10 kΩ","0402",-9.01,-6.41,"DIR","GND",True)
    smd("R7","120 Ω","0603",-2.19,-6.05,"A","B",True)
    smd("R8","10 kΩ","0402",-4.99,-3.71,"EN","GND")
    smd("R9","5.1 kΩ","0402",3.57,-1.33,"CS","V33")
    smd("C19","10 µF 35 V","1206",8.89,-5.84,"VM","GND")
    smd("C20","1 µF 10 V","0402",6.44,1.49,"GND","V33",True)
    smd("C21","4.7 µF","0603",4.38,-3.28,"V33","GND")
    smd("R10","10 kΩ","0402",-.43,-4.19,"VM","VS")
    smd("R11","1.8 kΩ","0402",-.43,-5.25,"GND","VS")
    smd("C22","10 nF","0402",-.43,-6.33,"GND","VS")
    next(q for q in pads if q['net']=='NC8')['net']='VS'
    for i,t in enumerate(("U","V","W")):
        pad("J2",i+1,t,2.4-i*2.2,11.52,1.51,2.41,"phase")
    for i,(x,y,t) in enumerate([(-4.56,11.01,"GND"),(-6.16,10.61,"B"),(-7.40,10.08,"A"),(4.75,10.95,"VM")]):
        pad("J1",i+1,t,x,y,1.01 if i in (1,2) else 1.68,1.84 if i in (1,2) else 2.34,"power" if i in (0,3) else "data")
    for i,t in enumerate(["V33","SWCLK","GND","SWDIO","NRST"]):
        pad("TP",i+1,t,-10.7,-3.55+1.57*i,1.,1.,"test")
    return dict(parts=parts,pads=pads,thickness=.76,radius=14.82,layers=[.035,.018,.018,.018,.018,.035],
                stack_daylight=[.085,.099,.202,.099,.085],routing_step_mm=.1,
                index="J1.1 return / J1.2 B / J1.3 A / J1.4 positive / J2.1 U / J2.2 V / J2.3 W",
                sources=["SLVSF16B, pp. 4–5, 14, 19, 22, 62–63, 83 and RGF0040E footprint",
                         "ST DS12589 UFQFPN32, STM32G431KB pin map", "TI SLLSEY3E DRB0008F",
                         "Open-INEB docs/hardware.md for addresses and UART only"],
                status="candidate circuit and layout, RS485 is a reconstruction, not verified against OEM circuitry")


def check(b):
    import shapely as sh
    def bounds(p):
        x,y,a,h=[p[k] for k in ("x","y","w","h")]
        return sh.box(x-a/2,y-h/2,x+a/2,y+h/2)
    def nm(q):return q["ref"]+"."+str(q["pin"])+":"+q["net"]
    def pack(p):return sh.box(p["u"]-p["du"]/2,p["v"]-p["dv"]/2,p["u"]+p["du"]/2,p["v"]+p["dv"]/2)
    out=[]
    for p in b["pads"]:
        if not sh.Point(0,0).buffer(b["radius"]-.2).contains(bounds(p)):out.append(("edge",nm(p)))
    for a,c in itertools.combinations(b["parts"],2):
        if pack(a).distance(pack(c))<.139:out.append(("body",a["ref"],c["ref"]))
    for p in b["parts"]:
        for q in b["pads"]:
            if p["ref"]!=q["ref"] and pack(p).distance(bounds(q))<.095:out.append(("land",p["ref"],nm(q)))
    geos=[bounds(p) for p in b["pads"]]
    for i,j in itertools.combinations(range(len(geos)),2):
        d=geos[i].distance(geos[j])
        if d<.108:out.append(("pins",nm(b["pads"][i]),nm(b["pads"][j]),round(d,3)))
    if out:raise ValueError(out)


def generate(b,order=None):
    pads=b["pads"]
    order=order or "U V W VM GND SW CPL CPH CP V33 AVDD A B SWDIO SWCLK".split()
    nets=order+sorted(set(p['net'] for p in pads)-set(order))
    lines=[str(len(pads))]
    for p in pads:
        lines.append(" ".join(map(str,[nets.index(p["net"]),0,p["x"],p["y"],p["w"],p["h"]])))
    for i,n in enumerate(nets):
        a=[(p["x"],p["y"]) for p in pads if p["net"]==n]
        taken=[a.pop(0)]
        while a:
            d,x,y=min((math.dist(x,y),x,y) for x in taken for y in a)
            a.remove(y)
            taken.append(y)
            w=.124
            if n in ("VM","GND","U","V","W"):
                w=.24 if d<1. else (.24 if n in ["U","V","W"] else .36)
            elif n in ("SW","V33","CP","CPL","CPH"):w=.2
            lines.append(" ".join(map(str,[i,*x,*y,w])))
    solver=[str(WORK/"smd3.exe"),"14.49","0","smd"] if b.get("side")=="Right" else [str(WORK/"router.exe")]
    job=subprocess.run(solver,input="\n".join(lines),text=True,capture_output=True,check=True)
    traces=[]
    vias=[]
    for line in job.stdout.splitlines():
        i,w,*coords=line.split()
        net=nets[int(i)]
        path=[]
        for row in coords:
            u,v,j=row.split(",")
            j=int(j)
            if path and j!=k:
                if len(path)>1:traces.append(dict(net=net,w=float(w),pts=path,layer=k))
                vias.append(dict(net=net,x=float(u),y=float(v),d=.20 if b.get("side")=="Right" else .36,drill=.10 if b.get("side")=="Right" else .18))
                path=[]
            k=j
            path.append([float(u),float(v)])
        if len(path)>1:traces.append(dict(net=net,w=float(w),pts=path,layer=k))
    for line in job.stderr.splitlines():
        print(nets[int(line.split()[1])],line)
    if job.stderr.strip():raise ArithmeticError("Incomplete escape",[nets[int(q.split()[1])] for q in job.stderr.splitlines()])
    vias=list({(v["x"],v["y"]):v for v in vias}.values())
    b.update(routes=traces,vias=vias)
    print(len(pads),len(nets),len(traces),len(vias),[(t["net"],t["w"],t["layer"]) for t in traces if t["net"] in "UVW"])


if __name__=="__main__":
    import time
    b=board()
    check(b)
    ts=time.time()
    generate(b)
    print("sec",round(time.time()-ts,2))
    DATA.write_text(json.dumps(b,indent=1,ensure_ascii=False),encoding="utf-8")
