from head_skin import *

BASE="Head_Prime_Carrier"
CORE="Head_Prime_Barrel"
VIS="Head_Prime_Escutcheon"
IMAGER="PCB_Sensor_Core"
CUT="Head_Prime_IR"
FRONT=54.93
OD=5.118
import json,math
from pathlib import Path
OPT=json.loads((Path(__file__).resolve().parent/"mfg_parts/optics/Prime.json").read_text("utf8"))
REAR=6.108
GLASS=OPT["elements"]
MOLD=(18.537,13.892,1.05)
INNER=(15.22,11.578,.682)
BRACKET="Head_Prime_Shroud"

def sag_edge(end,r,co,back):
    a,b,c,d=co
    power=[end+a,0.,b-a,0.,c-b,0.,d-c,0.,-d]
    points=[V(sum(power[j]*math.comb(i,j)/math.comb(8,j) for j in range(i+1)),i*r/8.,0.) for i in range(9)]
    curve=Part.BezierCurve()
    curve.setPoles(points[::-1] if back else points)
    return curve.toShape()

def lens_piece(x0,x1,r,s0,s1,od,rf):
    lo=sag_edge(x0,r,s0,False)
    hi=sag_edge(x1,rf,s1,True)
    points=[V(x0,r,0.),V(x0,od,0.),V(x1,od,0.),V(x1,rf,0.)]
    seg=[lo]+[Part.makeLine(a,b) for a,b in zip(points,points[1:])]+[hi,Part.makeLine(V(x1+s1[0],0.,0.),V(x0+s0[0],0.,0.))]
    q=Part.Face(Part.Wire(seg)).revolve(O,X,360.)
    q.translate(V(0.,0.,CAM))
    return q

def ring(x,end,ro,ri):
    return xring(x,end,0.,CAM,ro,ri)

def camera(b):
    b.scope="Head_Imager"
    f=shell_camera(41.57,44.05,21.765,21.783,2.523)
    f=f.cut(sweep(41.37,0.,CAM,6.382,3.3))
    for n,(a,c) in enumerate([(-1,1),(1,1),(-1,-1),(1,-1)]):
        y,z=9.3*a,CAM+9.3*c
        post=sweep(40.27,y,z,1.395,4.37)
        f=f.fuse(post).cut(sweep(39.96,y,z,.711,5.1))
        b.put("Head_Prime_M14_"+str(n+1),cam_bolt(39.49,y,z,1.4,5.,-X,1.21,.673,.945),
           "感光板 M1.4×5 紧固钉","BLACK_OXIDE","从感光板背面交叉拧入镜座",[IMAGER,BASE],"prime_screw","fastener_bolted",travel=(-9.,0.,0.))
    b.put(BASE,f.removeSplitter(),"感光板四点安装座","BLACK_ALU","黑色阳极氧化，四角精加工垫肩，中心孔定位",[CORE,IMAGER],"prime_base","fastener_bolted")
    g=shell_camera(40.27,41.57,13.12,10.177,1.195).cut(shell_camera(40.11,41.72,11.221,8.881,.296))
    b.put("Head_Prime_Pad",g,"感光区围框","MICRO_PU","黑色闭孔泡棉，避开感光芯片与电容",[BASE,IMAGER],"prime_base","clamped")
    b.put(CUT,shell_camera(41.114,41.57,10.816,8.493,.373),"红外截止片","OPTICAL_GLASS","双面减反射，侧缘封胶",[CORE,BRACKET],"prime_ir","adhesive_bonded")
    bridge=ring(41.57,GLASS[0][0],6.376,5.906)
    b.put(BRACKET,bridge,"后组止口","BLACK_ALU","内圈磨砂消光，端部定位后组肩台",[CORE,CUT],"prime_ir","clamped")
    dz=OPT['extension_mm']
    q=ring(GLASS[0][0],GLASS[3][0],6.376,REAR+.018)
    q=q.fuse(ring(GLASS[3][0],47.784,6.376,OD+.018)).fuse(ring(47.784,54.138+dz,5.622,OD+.018))
    b.put(CORE,q.removeSplitter(),"主摄消光镜筒","BLACK_ALU","后装三片大口径组，前组外径缩阶，末端压圈固定",[VIS,BASE],"prime_barrel","adhesive_bonded",
          dimension=dict(AxisHeight=CAM,RearOD=12.752))
    for i,e in enumerate(GLASS):
        x0,x1,r,s0,s1=e
        k="Head_Prime_Glass_"+str(i+1)
        od=REAR if i<3 else OD
        rf=r
        if i==6:
            f=OPT["front_land"]
            x1,rf,s1=f["edge_mm"],f["clear_mm"],f["coefficients"]
        obj=b.put(k,lens_piece(x0,x1,r,s0,s1,od,rf),"主摄镜片 "+str(i+1),"OPTICAL_GLASS","非球面模压，双面减反射，肩台消光",[CORE],"prime_glass","clamped",
           travel=((i-3.)*5.65,0.,0.),index=i,dimension=dict(EdgeThickness=x1-x0,ClearRadius=r,OuterClearRadius=rf),axis="X",sag_mm=[s0,s1],
           kind="optical_element",ior=OPT["refractive_index"][i])
        obj.addProperty("App::PropertyFloat","IndexD","Optical").IndexD=OPT["refractive_index"][i]
        obj.addProperty("App::PropertyFloatList","ObjectCoefficients","Optical").ObjectCoefficients=s1
        obj.addProperty("App::PropertyFloatList","ImageCoefficients","Optical").ImageCoefficients=s0
        if i:
            lo=GLASS[i-1][1]
            clear=max(r,GLASS[i-1][2])+.062
            if i==5:
                start,top=OPT["stop_x"]-.017,OPT["stop_x"]+.017
                b.put("Head_Prime_Iris",ring(start,top,OD,OPT["aperture"]),"固定光阑","BLACK_OXIDE","蚀刻黑化，两侧隔圈夹紧",[CORE],"prime_iris","clamped",
                    aperture_model=OPT["calibration"],dimension=dict(PupilBore=2.*OPT["aperture"]))
                pieces=[ring(lo,start,OD,clear),ring(top,x0,OD,clear)]
            else:pieces=ring(lo,x0,REAR if i<=3 else OD,clear)
            b.put("Head_Prime_Shim_"+str(i),pieces,"镜片隔圈 "+str(i),"LCP_SOCKET","消光环支撑镜片端部平肩，避开有效口径",[CORE,k],"prime_shim","clamped",index=i)
    lip0=OPT["front_land"]["edge_mm"]
    retainer=ring(lip0,54.138+dz,OD,4.328).fuse(ring(54.138+dz,54.177+dz,5.08,4.328))
    retainer=retainer.cut(Part.makeCone(4.341,4.623,.118,V(lip0-.003,0.,CAM),X))
    b.put("Head_Prime_Ferrule",retainer.removeSplitter(),
          "前组压圈","BLACK_OXIDE","端面压紧，微点胶固持",[CORE,k],"prime_border","clamped",True)
    lip=shell_camera(50.93,FRONT,*MOLD).cut(shell_camera(50.51,55.25,*INNER))
    lip=radial_ends(lip,50.93,FRONT,.102,.139)
    b.put(VIS,lip,"主摄窗外框","LCP_SOCKET","深色低反光边框，背面止口定位，窗口胶接",[TOP,CORE],"prime_window","adhesive_bonded",True)
    band=shell_camera(50.97,54.668,*INNER).cut(sweep(50.61,0.,CAM,5.624,4.4))
    b.put("Head_Prime_FaceSeat",ring(54.138+dz,54.177+dz,5.622,5.087),"外圈承座","BLACK_ALU","轴向预紧，前端嵌入亮边环",[CORE,VIS],"prime_border","clamped")
    b.put("Head_Prime_Window",band.removeSplitter(),"主摄窗金属面板","BLACK_ALU","微喷砂，两道亮边，齐壳安装",[CORE,VIS],"prime_window","adhesive_bonded",True)
    b.put("Head_Prime_Bright",radial_ends(ring(54.177+dz,54.391+dz,5.623,5.418),54.177+dz,54.391+dz,.053,.066),
          "外圈切边","STEEL_BEARING","镜面切削后钝化",[VIS],"prime_window","clamped",True)
    b.put("Head_Prime_Top",ring(54.177+dz,54.295+dz,5.416,5.084),"外圈消光环","GROMMET","镜片与外饰圈间压接挡尘",[VIS],"prime_window","clamped",True)
    rim=ring(54.177+dz,54.293+dz,5.083,4.584).cut(Part.makeCone(4.599,4.967,.124,V(54.173+dz,0.,CAM),X))
    b.put("Head_Prime_Lip",rim,
        "内圈斜面","BLACK_ALU","消光处理，避免鬼影",[VIS,CORE],"prime_border","clamped",True)
    ribbon=shell_camera(53.182,54.313,18.69,14.05,1.13).cut(shell_camera(53.,54.52,*MOLD))
    b.put("Head_Prime_Seal",ribbon,"主摄窗密封胶线","BOND_FILM","装配周边控胶，避开光路",[TOP,VIS],"prime_window","adhesive_bonded")
    b.checks["optics"]=dict(front=FRONT,optical_center=[40.462,0.,CAM],elements=GLASS,OD=OD,group_od=[REAR,OD],prescription=OPT,source="E.2 1/1.3 type 155 degree F2.8. Derived aspheres and mechanical model.")

def build(b):
    b.trace="KpopRC Ds3sKpndzTA 91, 538 s. Beni ZH V1.1 E.2."
    b.assumption="Derived optical barrel. Seven fitted aspheres, sensor holder, coatings and fastening hypothesized. No OEM prescription or distortion calibration."
    camera(b)
