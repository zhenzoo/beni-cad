from pathlib import Path
from collections import Counter
import re
import json
import math
from head_packages import SOURCE,p

def parse(stp):
    src=stp.read_text("latin1")
    kv={k:v.strip() for k,v in re.findall(r'#(\d+)\s*=\s*([^;]+);',src) if v.startswith(("CARTESIAN_POINT","DIRECTION","AXIS2_PLACEMENT_3D","PRODUCT","NEXT_ASSEMBLY","CONTEXT_DEPENDENT","ITEM_DEFINED","(REPRESENTATION","( REPRESENTATION","REPRESENTATION_RELATIONSHIP"))}
    ids=lambda k:re.findall(r"#(\d+)",kv[k])
    def trip(k):return [float(n.strip()) for n in kv[k].split('(')[-1].split(')')[0].split(',')]
    def name(key):
        for _ in range(6):
            if kv[key].startswith("PRODUCT("):return kv[key].split("'")[1]
            key=ids(key)[0]
        raise KeyError(key)
    data=[]
    for k,v in kv.items():
        if not v.startswith("CONTEXT_DEPENDENT"):continue
        sg,prod=ids(k)
        a,b=ids(ids(prod)[-1])
        origin,shape=name(a),name(b)
        transform=ids(sg)[-1]
        axes=ids(transform)
        pos=[]
        for ax in axes:
            if not kv[ax].startswith("AXIS2_"):raise ValueError(kv[ax][:134])
            pos.append([trip(j) for j in ids(ax)])
        data.append([origin,shape,pos])
    return data

def confirm():
    for stp in [p/"RDK X5 Module V1P2 3D.stp",p/"RDK_X5_LPDDR4_4266MHz_V1P0_pcb.stp"]:
        q=parse(stp)
        print(stp.stem,len(q),Counter(x[0] for x in q).most_common(5))
        print([r for r in q if "BGA565" in r[1]][:3])
        print([r for r in q if "C0201" in r[1]][:2])
def reference(file):
    raw=parse(file)
    group,name,(base,(xyz,normal,axis))=next(r for r in raw if "BGA565" in r[1])
    center=round(math.degrees(math.atan2(axis[1],axis[0])))
    theta=math.radians(180-center)
    c,s=math.cos(theta),math.sin(theta)
    def convert(pos):
        x,y=pos[0]-xyz[0],pos[1]-xyz[1]
        return round(c*x-s*y,5),round(s*x+c*y,5)
    out=[]
    for key,part,(origin,(point,up,direction)) in raw:
        if key!=group:continue
        label=part.removesuffix("_ASM")
        if not re.match("^[RC]0[24]0[12]$",label) and not label.startswith("BGA"):continue
        x,y=convert(point)
        ang=round(math.degrees(math.atan2(direction[1],direction[0])))+180-center

        if any(abs(i)>.00001 for i in origin[0]):raise ValueError("step origin")
        out.append(dict(x=x,y=y,pkg=label,angle=ang%360,side=5 if up[2]<0 else 0))
    return out

def export():
    d={}
    for key,n in [("module","RDK X5 Module V1P2 3D.stp"),("evb","RDK_X5_LPDDR4_4266MHz_V1P0_pcb.stp")]:
        rows=reference(p/n)
        mem=next(x for x in rows if x["pkg"].startswith("BGA200"))
        if abs(mem["x"]+16.82)>.01 or abs(mem["y"]-.306)>.01:raise ValueError(mem)
        d[key]={"file":n,"ram":mem,"rows":rows}
        subset=[x for x in rows if x['pkg'][0]=="C" and x['side']==5 and -22<x['x']<8 and abs(x["y"])<8]
        print(key,len(rows),mem,Counter(x['pkg'] for x in subset))
    (SOURCE/"reference_backside.json").write_text(json.dumps(d,indent=1),encoding="utf8")
    return d

if __name__=="__main__":export()
