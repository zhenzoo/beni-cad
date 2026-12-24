import math
from functools import lru_cache
from shop import Part,V,O,X,Y,Z,box,polar,cylinder,ring,sector,span,orient_xz,compound,fused,smooth_sides,round_edges
from industrial import meridian,axis_round
from rotary import repeat

BEAD=31.18
FACE=25.96
TREAD_COUNTS=((54,55,55,55,55,55,55,55,54),(36,37,37,37,36))
EVIDENCE="Mondo wheel_2.png, wheel_6.png, EP10 CN 77.0, 85.9, 92.75 s, kpopRC 501.74, 521.1, 528.27 s"


def blister(center,ry,rx,start):
    q=.55228475
    c=start+rx
    a,b=center-ry,center+ry
    return meridian([((c,a),(c+q*rx,a),(c+rx,center-q*ry),(c+rx,center)),
        ((c+rx,center),(c+rx,center+q*ry),(c+q*rx,b),(c,b)),
        ((c,b),(c-q*rx,b),(start,center+q*ry),(start,center)),
        ((start,center),(start,center-q*ry),(c-q*rx,a),(c,a))])


def contour(off):
    c=19.0 if off else 16.6
    r=47.35 if off else 39.12
    if off:
        parts=[
            ((BEAD,7.25),(34.6,6.68),(36.06,6.2),(38.25,6.2)),
            ((38.25,6.2),(44.02,6.2),(r,10.04),(r,c)),
            ((r,c),(r,27.58),(43.78,31.54),(39.4,31.54)),
            ((39.4,31.54),(33.78,31.54)),
            ((33.78,31.54),(31.96,31.54),(31.18,30.18),(31.18,25.75))]
        inner=blister(c,11.26,7.124,31.94)
        lumen=blister(c,10.82,6.684,32.38)
    else:
        parts=[
            ((BEAD,6.93),(33.10,6.38),(34.07,6.01),(35.14,6.01)),
            ((35.14,6.01),(38.57,6.01),(r,9.68),(r,c)),
            ((r,c),(r,23.56),(38.49,27.38),(35.11,27.38)),
            ((35.11,27.38),(33.29,27.38),(31.18,26.54),(31.18,25.75))]
        inner=blister(c,8.98,2.882,32.01)
        lumen=blister(c,8.56,2.462,32.43)
    parts.append((parts[-1][-1],parts[0][0]))
    rubber=meridian(parts)
    return rubber,inner,lumen


def stamp(off,row):
    if off:
        pos=[(19.,50.,0.),(24.96,49.28,14.7),(30.21,46.46,45.0)]
        length,width,height,r,rounding=5.4,4.33,4.28,1.32,.62
    else:
        pos=[(16.6,40.,0.),(18.87,39.984,1.58),(21.14,39.84,7.),(23.37,39.37,16.),(25.85,38.89,35.)]
        length,width,height,r,rounding=2.72,1.975,2.19,.43,.235
    y,radius,angle=pos[abs(row)]
    if row<0:
        angle=-angle
        y=(38 if off else 33.2)-y
    a=math.radians(angle)
    k=math.cos(a)
    delta=abs(math.sin(a))*(width/2-rounding)+rounding*(1-k)
    cap=box(-length,-width/2,-height/2,0,width/2,height/2)
    cap=round_edges(cap,r,lambda e:e.BoundBox.XLength>length-.01)
    cap=axis_round(cap,"X",0,rounding)
    cap.rotate(O,Z,angle)
    cap.translate(V(radius-delta-.006,y,0))
    return cap


def letters():
    def glyph(letter):
        def arch(x):
            hoop=ring(x,.51,.99,.25,31.54,31.97).cut(box(x-1,31.35,-1.5,x+1,32.15,.51))
            leg=box(x+.25,31.54,-1.46,x+.99,31.97,.55)
            return hoop.fuse(leg).removeSplitter()
        if letter in "od":
            mark=ring(0,0,1.52,.687,31.54,31.97)
            if letter=="d":
                mark=mark.fuse(box(.689,31.54,-1.42,1.483,31.97,2.75)).removeSplitter()
        else:
            mark=box(-1.024,31.54,-1.46,-.218,31.97,1.43)
            mark=mark.fuse(arch(.0))
            if letter=="m":
                mark=mark.fuse(arch(1.25))
                mark.translate(-X*.609)
            mark=mark.removeSplitter()
        return axis_round(mark,"Y",31.97,.058) if letter=="o" else mark
    row=[]
    for mark,ang in zip("mondo",[-17.25,-8.16,-.24,7.62,16.23]):
        shape=glyph(mark)
        shape.translate(Z*36.54)
        shape=shape.mirror(O,X)
        row.append(orient_xz(shape,(0.,0.),math.radians(ang)))
    for ang in (-36.8,36.8):
        a=math.radians(90+ang)
        sweep=math.radians(13.3)
        row.append(smooth_sides(sector(0,0,36.12,37.28,a-sweep,a+sweep,31.54,31.935),.113))
    return repeat(compound(row),2)


@lru_cache(2)
def tire(off):
    skin,tube,lumen=contour(off)
    blocks=[]
    counts=TREAD_COUNTS[int(off)]
    for k,count in enumerate(counts):
        row=k-len(counts)//2
        lug=stamp(off,row).cut(skin)
        if not lug.isValid() or len(lug.Solids)!=1:
            raise RuntimeError(("Tread",off,row,len(lug.Solids)))
        blocks.append(repeat(lug,count,start=(k%2)*math.pi/count))
    body=skin.cut(tube)
    return body,tube.cut(lumen),compound(blocks),letters() if off else None


def add_tire(a,off):
    q="Wheel_OffRoad_" if off else "Wheel_Standard_"
    name="越野轮" if off else "标准轮"
    kind="wheel_offroad" if off else "wheel_std"
    size=100 if off else 80
    counts=TREAD_COUNTS[int(off)]
    spec=dict(kind=kind,source=EVIDENCE,confidence="Contour, lettering and tread reference. Material, section, counts and pneumatic construction reconstructed.")
    body,tube,treads,marks=tire(off)
    a.add(q+"Tire",body.copy(),name+"胎体","RUBBER_TIRE","wheel","轮辋胎圈座定位，胎肩渐变至圆形胎冠",
        [q+"Hub",q+"Tube",q+"Tread"],joint="tyre_bead",detail={"nominal_diameter_mm":size,"section":"moulded casing","wheel_weight_reference_g":72 if off else None},**spec)
    a.add(q+"Tube",tube.copy(),name+"内胎","GROMMET","wheel","内胎嵌入胎体空腔",[q+"Tire"],joint="elastomer_seal",
        detail={"wall_at_axis_mm":.56 if off else .42},**spec)
    a.add(q+"Tread",treads.copy(),name+"交错模压胎块","RUBBER_TIRE","wheel","逐排沿胎冠法向起模，与胎体一体硫化",
        [q+"Tire"],joint="ground_contact",detail={"rows":counts,"same_part":a.full(q+"Tire"),"nominal_diameter_mm":size},**spec)
    if marks is not None:
        a.add(q+"Sidewall",marks.copy(),name+"模压侧标","RUBBER_TIRE","wheel","双向凸字与弧形分隔条",
            [q+"Tire"],joint="integral_moulded",detail={"same_part":a.full(q+"Tire"),"raised_mm":.43},load=False,**spec)
