import math,json
from pathlib import Path
from shop import V,O,X,Y,Z,Part,box,section,compound,cylinder,round_edges
from leg_power import perimeter,block,land,panel,circle

FOLDER=Path(__file__).resolve().parent/"mfg_parts"


def perimeter_round(b,depth):
    x,y=b["width"]*.5,b["height"]*.5
    r=b["corner"]
    k=1./math.sqrt(2)
    p=V(x-r,depth,y)
    head=p
    edges=[]
    for sign,t in [(1,1),(1,-1),(-1,-1),(-1,1)]:
        c=V(sign*(x-r),depth,t*(y-r))
        mid=c+V(sign*r*k,0,t*r*k)
        if sign*t>0:
            q=c+V(r*sign,0,0)
            n=V(x*sign,depth,-(y-r)*t)
        else:
            q=c+V(0,0,r*t)
            n=V(-(x-r)*sign,depth,y*t)
        edges.extend([Part.Arc(p,mid,q).toShape(),Part.makeLine(q,n)])
        p=n
    assert p.distanceToPoint(head)<1.e-7
    return Part.Wire(edges)


def assemble(b,record):
    t=b["thickness"]
    y=-t+.024
    glass=[]
    barrels=[]
    for l,cu in enumerate(b["layers"]):
        pieces=[]
        labels=[]
        for p in b["copper"]:
            if p['layer']!=l:continue
            s=panel(perimeter(p["boundary"],y),[perimeter(q,y) for q in p["cutouts"]],cu)
            if not s.isValid():raise ValueError(("Invalid foil",l,p["net"],p["boundary"][:2]))
            pieces.append(s)
            labels.append(p["net"])
        record("Foil"+str(l+1),"铜箔 L"+str(l+1),"CU_ED",compound(pieces),"内外层图形转移与蚀刻",dict(layer=l+1,thickness_mm=cu,net_to_solid=labels))
        y+=cu
        if l==len(b["layers"])-1:break
        sep=b["stack_daylight"][l]
        holes=[circle(p["x"],p["y"],p["drill"]*.5,y) for p in b["vias"]]
        glass.append(panel(perimeter_round(b,y),holes,sep))
        barrels.extend(cylinder(p["x"],p["y"],p["drill"]/2,y,y+sep) for p in b["vias"])
        y+=sep
    if abs(y+.024)>1e-6:raise ValueError(y)
    record("Substrate","玻纤板芯与半固化片","PCB_GLASS",compound(glass),"Tg170 FR-4 多层定位压合",
           dict(finished_thickness=t,dielectric=b["stack_daylight"],width=b["width"],height=b["height"]))
    if barrels:record("Posts","铜填导通孔","CU_ED",compound(barrels),"钻孔、沉铜、填孔及磨平",dict(count=len(b["vias"]),drill=.18))
    holes=[perimeter(land(q,.032),-t) for q in b["pads"]]
    top=panel(perimeter_round(b,-t),holes,.024)
    base=panel(perimeter_round(b,-.024),[],.024)
    record("Mask","感光绿油","SOLDER_GREEN",compound([top,base]),"感光阻焊，焊盘开窗",dict(expansion=.032,base=.024))
    fins=[];tips=[];fillets=[];tails=[]
    seat=-t-.07
    for p in b["pads"]:
        if p["kind"] in ("test","terminal"):
            fins.append(section(land(p),-t+.016,-t+.024))
            if p["kind"]=="terminal":tails.append(section(land(p,-.025),-t-.095,-t+.016))
            continue
        fillets.append(section(land(p,-.009),seat,-t+.024))
        if p['ref'][0] not in "RTCL":
            tips.append(section(land(p,-.028),seat-.076,seat))
    record("Joints","回流焊层","SAC305",compound(fillets),"钢网印刷，焊膏回流",dict(height_mm=.094,sites=len(fillets)))
    if tails:record("Tails","接线焊层","SAC305",compound(tails),"端子带预镀锡，热压焊接",dict(height_mm=.111,sites=len(tails)))
    if fins:record("Interfaces","端子与测试点","ENIG",compound(fins),"镍底浸金",dict(thickness_mm=.008))
    if tips:record("IC_Pins","器件焊端与散热盘","TIN_PLATE",compound(tips),"预镀锡焊端",dict(count=len(tips)))
    term=[]
    for p in b["parts"]:
        x,z,a,h,tall=[p[k] for k in ("u","v","du","dv","height")]
        y=seat-tall
        ref=p["ref"]
        k=ref[0]
        mat={"C":"SMD_MLCC","L":"CONN_IVORY","R":"METAL_FILM","U":"IC_PACKAGE","Q":"IC_PACKAGE",
             "S":"LCP_SOCKET","D":"IC_PACKAGE","T":"FERRITE_MN","F":"SMD_MLCC"}.get(k)
        if k in "UQDFS":
            model=block(x,z,a,h,y,seat-.076)
            model=round_edges(model,min(.082,.04*min(a,h)),lambda e:e.BoundBox.YLength>.14)
            if k in "UQ":
                sign=1 if p["angle"]==0 else -1
                pz=z+sign*(h/2-.34)
                if p["pkg"]=="SON 3.3":pz=z-sign*(h/2-.34)
                model=model.cut(cylinder(x-sign*(a/2-.34),pz,.126,y-.05,y+.074))
            if k=="D":
                ink=block(x,z-h*.32 if p["angle"]==90 else z,a*.91 if p["angle"]==90 else .21,.22 if p["angle"]==90 else h*.8,y-.012,y)
                if p["angle"]!=90:ink.translate(V(a*.31,0,0))
                else:ink.translate(V(0,0,h*.64))
                record(ref+"_Line","阴极线","BOARD_INK",ink,"激光标印",dict(ref=ref))
            if k=="S":
                q=block(x,z,a+.1,h+.1,y-.1,y+.42)
                model=model.cut(q)
                record(ref+"_Leaf","轻触开关压板","NI_STEEL",block(x,z,a-.24,h-.1,y+.322,y+.42),"包边压合",dict(ref=ref))
                record(ref+"_Key","轻触开关触头","PC_ABS_CHARCOAL",cylinder(x,z,.91,y,y+.322),"按压触发",dict(ref=ref))
        elif k in "RTCL":
            vertical=p["angle"]==90
            d=min(a,h)*.26
            da,db=(0.,d) if vertical else (d,0.)
            model=block(x,z,a-2*da,h-2*db,y+.036,seat-.03)
            for sign in (-1,1):
                px=x+sign*(a-d)/2 if not vertical else x
                pz=z+sign*(h-d)/2 if vertical else z
                term.append(block(px,pz,a if vertical else d,d if vertical else h,y,seat))
            if k=="L":
                epoxy=cylinder(x,z,.561,y-.068,y+.036)
                record(ref+"_Chip","电量指示灯发光面","SMD_EMITTER",epoxy,"树脂包封",dict(ref=ref))
        else:raise ValueError(("No package",ref))
        record(ref,p["label"]+" "+p["pkg"],mat,model,"SMT 贴装和回流",p)
    if term:record("End_Caps","端电极","TIN_PLATE",compound(term),"厚膜电极镍底镀锡",dict(ends=len(term)))
