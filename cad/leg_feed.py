import math
from kinematics import STAND_HIP,STAND_KNEE,L1,turn
from leg_power import STATIONS
from datum_board import PDB_X,PORT_PIXELS,yz
from cable_routes import DROP,power_drop,hip_power
from shop import Part,V,X,Y,Z,O,Assembly,cylinder,compound,section,span
from leg_loom import connect,rewrite,finish_point,CORE
from leg_power import panel,perimeter,board

STATES=("A","B","GND","VM")


def distribution(role,hip=STAND_HIP):
    hipside=role=="Hip"
    out={}
    bx,by,bz=STATIONS[role]
    dy,dz=yz(PORT_PIXELS["L-"+role.upper()])
    for i,net in enumerate(STATES):
        u,v,_=DROP[net]
        x,z=(bx+u,bz+v) if hipside else turn((u,v),hip)
        y=by-1.30 if hipside else by+48-1.30
        port=(dz+1.43*(i-1.5))
        zlevel=7.08+1.62*i if hipside else 16.21+1.64*i
        feed_y=1.375 if hipside else 4.206
        pts=[(PDB_X+.545,dy,port),(PDB_X+.545,feed_y,port),
             (-19.55-1.82*i,feed_y,port),(-12.36-1.85*i,feed_y,zlevel),
             (x,feed_y,zlevel),(x,y,z+.025)]
        if not hipside:
            pts[2]=(-21.35-1.92*i,feed_y,port)
            pts[3]=(-19.35-1.95*i,feed_y,zlevel)
        out[net]=pts
    return out


def axle_pass(knee=STAND_KNEE):
    out={}
    tails=power_drop()
    for i,net in enumerate(STATES):
        x,y,z=tails[net][-1]
        kx,kz=turn((x,z),knee)
        x1=-L1+kx
        z1=kz
        sy,sz=((-1.748,.22),(.04,1.54),(1.051,-2.23),(2.34,-.45))[i]
        px,pz=((-1.42,-.23),(-.55,.94),(.50,-1.04),(1.30,.4))[i]
        p=[(px,-38.75,pz),(px,21.4+sy,pz),(-8.8,23.34+sy,1.9+sz),
           (-37.8,23.34+sy,1.9+sz),(-46.75,23.2+sy,2.07+sz),
           (-49.3+sz*1.45,14.15+sy,.75+sz),(-49.6+sz*1.2,9.4+sy*.93,-6.8+sz),
           (x1+4.1,9.4+sy*.98,z1+1.8),(x1,13.12+sy*.74,z1),(x1,21.93,z1)]
        out[net]=p
    return out

def backplane(a,reg,retained,catalog):
    y=STATIONS["Knee"][1]
    points={"A":(-8.2,9.3),"B":(-6.2,10.6),"GND":(6.9,-3.3),"VM":(3.5,11.)}
    picks=axle_pass()
    back=[]
    base=[]
    foil=[]
    coat=[]
    joint=[]
    apertures=[]
    route={}
    for key,(x,z) in points.items():
        assert any(t["net"]==key and (t["x"],t["y"])==(x,z) for t in board()["vias"])
        a1,h,b1=picks[key][0]
        c=(a1,b1)
        r=.28 if key in ("A","B") else .48
        def blade(w,b,e):
            d=math.hypot(a1-x,b1-z)
            u=w*(b1-z)/d
            v=-w*(a1-x)/d
            return section([(x+u,z+v),(a1+u,b1+v),(a1-u,b1-v),(x-u,z-v)],b,e).fuse(
                cylinder(x,z,w,b,e)).fuse(cylinder(a1,b1,w,b,e)).removeSplitter()
        slot=cylinder(x,z,.17,y-.04,y+.08)
        apertures.append(cylinder(x,z,.18,y-.024,y+.02))
        base.append(blade(r+.115,y,y+.062).cut(slot))
        foil.append(blade(r,y+.062,y+.132))
        coat.append(blade(r+.115,y+.132,y+.181).cut(cylinder(a1,b1,r*.82,y+.124,y+.21)))
        back.append(cylinder(x,z,.148,y-.024,y+.062))
        joint.append(cylinder(a1,b1,CORE[key]*.96,y+.132,h))
        route[key]=dict(via=[x,z],target=[a1,h,b1],width_mm=r*2,thickness_mm=.070)
    name="Knee_ESC_Mask_"+a.label
    obj=reg.doc.getObject(name)
    old=obj.Shape.copy()
    mold=compound(apertures)
    if a.sign<0:mold=mold.mirror(O,Y)
    shape=old.cut(mold)
    if not shape.isValid() or abs(old.Volume-shape.Volume-4*math.pi*.18**2*.024)>.0001:raise ValueError("via exposure")
    obj.Shape=shape
    retained.remove(name)
    row=next(p for p in reg._old if p["id"]==name)
    row.update(volume_mm3=round(shape.Volume,4),mass_g=round(shape.Volume*.001*row["density_g_cm3"],4),
               face_count=len(shape.Faces),solid_count=len(shape.Solids))
    obj.Mass_g=row["mass_g"]
    row["detail"]["spindle_feed_windows_mm"]=points
    reg.items.append(row)
    plates=[
        ("Transfer_Base",base,"轴内引线柔板绝缘底膜","FPC_POLYIMIDE",["Knee_ESC_Mask"]),
        ("Transfer_Copper",foil,"轴内四路引线柔板露铜","CU_ED",["Knee_Transfer_Base"]),
        ("Transfer_Cap",coat,"轴内柔板覆盖膜与焊窗","FPC_POLYIMIDE",["Knee_Transfer_Copper"]),
        ("Transfer_Vias",back,"柔板与膝板背面搭接锡柱","SAC305",["Knee_ESC_L6","Knee_Transfer_Copper"]),
        ("Transfer_Joints",joint,"中空轴线束搭接锡柱","SAC305",["Knee_Transfer_Copper","Knee_Pass_VM"])]
    for name,shapes,label,mat,mates in plates:
        rewrite(a,"Knee_"+name,compound(shapes),label,mat,"thigh","柔板底部贴合，开窗搭接",mates,dict(net_to_solid=list(route),taps=route))
    catalog.boards["Knee_ESC_Substrate_"+a.label]["spindle_feed"]=route


def install_feed(a,retained,catalog):
    reg=a.reg
    c=Assembly(reg,reg.doc.getObject("Mod_06_Central_Hip_Motor_Module"),a.label,a.sign)
    for head in ("Hip_Phase_U","Hip_Phase_V","Hip_Phase_W"):
        for postfix in ("","_Cover"):
            label=head+postfix+"_"+a.label
            retained.remove(label)
            reg.doc.removeObject(label)
    reg.doc.recompute()
    connect(c,"Hip_Phase_",hip_power(),"base",["Hip_ESC_Interfaces","Hip_Drive_Winding"],"髋关节三相线",1.62)
    for role,cn in [("Knee","膝"),("Hip","髋")]:
        prefix=role+"_Drop_"
        drops=distribution(role)
        connect(c,prefix,drops,"base",[role+"_ESC_Interfaces"],cn+"关节输入线",2.15)
        joints=[]
        for k,p in drops.items():
            u,py,v=p[-1]
            joints.append(cylinder(u,v,CORE[k]*.954,py,py+.556))
        rewrite(c,prefix+"Solder",compound(joints),cn+"关节输入焊锡","SAC305","base","锡柱浸润导体",
            [role+"_ESC_Interfaces",prefix+"VM"],dict(net_to_solid=list(drops)))
    connect(a,"Knee_Pass_",axle_pass(),"thigh",["Knee_Transfer_Joints","Shin_Harness_Clamp"],"跨膝穿轴线束",2.15)
    backplane(a,reg,retained,catalog)
