import math
from functools import lru_cache
from shop import V,O,X,Y,Z,Part,polar,cylinder,ring,box,smooth_sides,compound,orient_xz,sector,fused

RACES = {
    "6808":(40.,52.,7.,21,3.969,"6808-dgbb-sr"),
    "688ZZ":(8.,16.,5.,9,2.381,"688a-esm-md"),
    "688AVV":(8.,16.,5.,9,2.381,"688avv-esm-md"),
    "MR95ZZ":(5.,9.,3.,8,1.2,"mr95-esm-md")
}


def repeat(part,count,center=(0.,0.),start=0.):
    return compound(orient_xz(part.copy(),center,start+i*math.tau/count) for i in range(count))


@lru_cache(12)
def radial_bearing(size):
    d,D,w,n,dw,_=RACES[size]
    mid=(d+D)/4
    ball=dw*.5
    gap=ball*.60
    groove=Part.makeTorus(mid,ball+.008,V(0,0,0),Y)
    inner=smooth_sides(ring(0,0,mid-gap,d/2.,-w/2,w/2),min(.15,ball*.15)).cut(groove)
    outer=smooth_sides(ring(0,0,D/2.,mid+gap,-w/2,w/2),min(.15,ball*.15)).cut(groove)
    balls=repeat(Part.makeSphere(ball,V(mid,0,0)),n)
    punches=repeat(Part.makeSphere(ball*1.053,V(mid,0,0)),n)
    cage=ring(0,0,mid+ball*.121,mid-ball*.121,-ball*1.235,ball*1.235).cut(punches)
    if len(cage.Solids)!=1:
        raise ValueError(("Disconnected cage",size,len(cage.Solids)))
    shield_thick=min(.25,(w/2-ball)*.38)
    slot=w/2-shield_thick*.55
    seals=compound([ring(0,0,mid+gap-.02,mid-gap+.02,-slot,-slot+shield_thick),
                    ring(0,0,mid+gap-.02,mid-gap+.02,slot-shield_thick,slot)])
    return outer,inner,balls,cage,seals


def add_bearing(a,prefix,size,center,rotations,mounts,keys=None):
    d,D,w,n,dw,url=RACES[size]
    out,inside,cage=rotations
    support,shaft=mounts
    group = keys or (prefix+"_Outer_Race",prefix+"_Inner_Race",prefix+"_Balls",prefix+"_Cage",prefix+"_Shields")
    cap="双侧密封圈" if size=="6808" else "双面防尘盖"
    desc=[
        ("轴承外圈",out,[support,group[2]],"外圈定位肩"),
        ("轴承内圈",inside,[shaft,group[2]],"轴颈与端面配合"),
        ("轴承钢珠",cage,[group[0],group[1],group[3]],f"{n} × Ø{dw:g} mm"),
        ("轴承保持架",cage,[group[2]],"内外滚道间分隔滚珠"),
        (cap,out,[group[0]],"嵌入外圈槽口")]
    for key,part,(title,motion,targets,mount) in zip(group,radial_bearing(size),desc):
        shp=part.copy()
        shp.translate(V(*center))
        material="SILICONE_SEAL" if key==group[4] and size in ("6808","688AVV") else "STEEL_BEARING"
        a.add(key,shp,size+" "+title,material,motion,f"{d:g} × {D:g} × {w:g} mm · {mount}",targets,
            joint="press_fit_bearing" if material=="STEEL_BEARING" else "elastomer_seal",
            source="https://www.nsk.com/engineering/"+url+".html",
            confidence="catalog envelope and ball complement, assumed Beni fit and groove geometry",
            detail={"role":title,"series":size,"center":center,"pitch_radius_mm":(d+D)/4,
                "ball_count":n,"ball_diameter_mm":dw,"dimensions_mm":[d,D,w]})
    return group


def copper_turn(radial,half_width,half_chord,corner,wire_radius):
    a,b=half_width,half_chord
    r=corner
    rt=r/math.sqrt(2.)
    def p(y,z):
        return V(radial,y,z)
    pts=[
        p(-a+r,-b),p(a-r,-b),p(a,-b+r),p(a,b-r),
        p(a-r,b),p(-a+r,b),p(-a,b-r),p(-a,-b+r)]
    mid=[
        p(a-r+rt,-b+r-rt),p(a-r+rt,b-r+rt),
        p(-a+r-rt,b-r+rt),p(-a+r-rt,-b+r-rt)]
    edges=[]
    for i in range(4):
        edges.append(Part.makeLine(pts[i*2],pts[i*2+1]))
        edges.append(Part.Arc(pts[i*2+1],mid[i],pts[(i*2+2)%8]).toShape())
    path=Part.Wire(edges)
    profile=Part.Wire(Part.makeCircle(wire_radius,pts[0],Y))
    return path.makePipeShell([profile],True,False)


@lru_cache(6)
def armature(bore,root,shoe,radius,slot_width,stack,nslots,npoles,gap,
             magnet,wire_d,turns,angle_frac=.89):
    arc=math.tau/nslots
    outer_shoe=sector(0,0,shoe,radius,-arc*.445,arc*.445,-stack/2,stack/2)
    tooth=box(root-.28,-stack/2,-slot_width*.5,shoe+.20,stack/2,slot_width*.5)
    element=tooth.fuse(outer_shoe).removeSplitter()
    core=ring(0,0,root,bore,-stack/2,stack/2).fuse(repeat(element,nslots)).removeSplitter()
    if len(core.Solids)!=1:
        raise RuntimeError("Open magnetic circuit")
    coil_group=[]
    h=stack/2+wire_d*.68
    w=slot_width/2+wire_d*.68
    first=root+wire_d*.78
    end=math.sqrt((shoe-.18)**2-(w+wire_d*.6)**2)-wire_d*.52
    pitch=(end-first)/(turns-1)
    if pitch < wire_d*1.025:
        raise ValueError(("Turns do not fit",pitch,wire_d,turns))
    bend=wire_d*.8
    first_wire=copper_turn(first,h,w,bend,wire_d/2)
    for i in range(turns):
        turn=first_wire.copy()
        turn.translate(V(i*pitch,0,0))
        coil_group.append(turn)
    winding=repeat(compound(coil_group),nslots)
    psi=math.pi/npoles*angle_frac
    tile=sector(0,0,radius+gap,radius+gap+magnet,-psi,psi,-stack*.5-.23,stack*.5+.23)
    magnets=repeat(smooth_sides(tile,.085),npoles,start=math.pi/(npoles*2))
    return core,winding,magnets


def machine_parts(center,kind):
    args={
        "hip":(5.22,6.54,10.52,11.57,2.59,9.1,9,12,.38,1.00,.41,7),
        "knee":(9.06,11.08,17.21,18.77,3.2,9.9,12,14,.42,1.36,.56,9),
        "hub":(8.07,10.53,16.23,17.42,3.0,8.9,12,14,.40,1.35,.52,9),
    }
    parts=[]
    for template in armature(*args[kind]):
        p=template.copy()
        p.translate(V(*center))
        parts.append(p)
    return parts


def d_shaft(radius,plane,y0,y1):
    return cylinder(0,0,radius,y0,y1).cut(box(plane,y0-.1,-radius-.2,radius+.2,y1+.1,radius+.2))


def vented_plate(x,z,r,inner,radial_in,radial_out,slots,arc_ratio,y0,y1,phase=0.):
    disc=ring(0,0,r,inner,y0,y1)
    half=math.pi*arc_ratio/slots
    opening=sector(0,0,radial_in,radial_out,-half,half,y0-.3,y1+.3)
    edges=[e for e in opening.Edges if e.BoundBox.YLength>.99*(y1-y0)]
    opening=opening.makeFillet(min(.82,(radial_out-radial_in)/4),edges)
    disc=disc.cut(repeat(opening,slots,start=phase))
    disc.translate(V(x,0,z))
    return disc
