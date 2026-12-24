from drive_fit import WORK
from course_audit import tseries
from support_transfer import *
import cv2,sys
sys.path.insert(0,str(WORK.parents[2]/"blender"))
from shot_design import View,ease,mix,camera_path
from rig_motion import move,cast,rotate
from kinematics import wheel_center,STAND_HIP,STAND_KNEE
from assembly_sources import TAPE,meshes,catalog,sha,dump,get
RATE=24
END=480
CUTS=[0,64,91,120,157,247,321,363,442,END]
STARTS=dict(start="contact03u",roll="rollin02",bend="bend02",soft="eco05_trace",high="take20_trace",run="sprint02",recover="contact03b")
HALF=get(TAPE/"bend02.json")["track_m"]*500.
RADIUS=40.
def tread_art():
    job,r,v,i,_=next(meshes(catalog()[0],keep=lambda k,j,r:k=="Wheel_Standard_Tread_Left"))
    p=v.astype("f8")
    radii=np.linalg.norm(p[:,[0,2]],axis=1)
    alpha=np.arctan2(p[:,2],p[:,0])+STAND_HIP+STAND_KNEE+math.pi/2.
    image=np.zeros((240,2072),dtype=np.uint8)
    u=(alpha/(2*np.pi)%1.)*2048
    y=240*(.5-(p[:,1]+80.-HALF)/26.)
    select=np.min(radii[i],axis=1)>RADIUS-.94
    ix=i[select]
    level=np.clip((np.mean(radii[ix],axis=1)-RADIUS+.88)*1.85,0.,1.)
    coords=np.stack([u,y],axis=1)[ix]
    coords[:,:,0]+=2048.*np.round((coords[:,0,0:1]-coords[:,:,0])/2048.)
    coords[:,:,0]+=12
    coords=np.rint(coords).astype("i4")
    for j in np.argsort(level):
        s=round(255*level[j])
        if s:cv2.fillConvexPoly(image,coords[j],s,cv2.LINE_8)
    img=np.maximum(image[:,12:-12],np.pad(image[:,:12],((0,0),(2036,0))))
    img[:,:12]=np.maximum(img[:,:12],image[:,-12:])
    tile=cv2.GaussianBlur(img,(7,7),1.26)
    if np.mean(tile)<5. or np.mean(tile)>205.:raise ArithmeticError("contact mask")
    if not cv2.imwrite(str(TAPE/"contact.png"),tile):raise OSError()
    print("tread",np.mean(tile),np.count_nonzero(select),flush=True)
@lru_cache(None)
def tape(key):
    tag=STARTS[key]
    p,m=tseries(tag)
    t=p["t"]
    entry={k:p[k] for k in ("q","t","xy","psi","wheel","v","air","cog") if k in p}
    if key in ("soft","high"):
        top=reach(entry["q"])["tread"][:,0]
        entry["apex"]=float(t[np.argmax(top)])
        js=np.flatnonzero(entry["air"])
        entry["lift"]=float(t[js[0]])
        entry["land"]=float(t[js[-1]])
        entry["peak"]=float(np.max(top))
        entry["current"]=float(m["electrical"]["peak_A"]) if "peak_A" in m["electrical"] else float(np.max(p["I"]))
    return entry
def view(a,e,x,z,h,l=77.,u=1130.,v=548.):
    return View(a,e,(x,0.,z),h,u,v,l)
def read_flight(name,t):
    data=tape(name)
    base=data["t"]
    r=float(np.clip(t,0.,base[-1]))
    q=np.array([np.interp(r,base,p) for p in data["q"]])
    v=np.interp(r,base,data["v"][0]) if "v" in data else 1.3
    if name in ("soft","high","run"):
        x=v*(t-r)
        q[0]+=x
        q[5]-=x*1000./RADIUS
    if name=="bend":
        xy=[np.interp(r,base,p)*1.e3 for p in data["xy"]]
        yaw=float(np.interp(r,base,data["psi"]))
        spin=[np.interp(r,base,p) for p in data["wheel"]]
    else:xy,yaw,spin=[q[0]*1000.,0.],0.,[q[5]]*2
    seg=np.asarray([q.copy(),q.copy()]).T
    seg[5]=spin
    levels=heights(reach(seg))
    air=name in ("soft","high") and data["lift"]<=t<=data["land"]
    dz=np.min(levels)
    if not air or dz<0.:q[1]-=dz/1000.
    wheels=levels[-1]+1000.*(q[1]-seg[1])
    if np.min(wheels)<-1e-6:raise ArithmeticError("below ground")
    return q,float(v),xy,yaw,spin,air,wheels
def track_time(f,name):
    data=tape(name)
    if name=="start":return max(0.,min((f-12.)/RATE,data["t"][-1]))
    if name=="roll":return min((f-64.)/RATE,data["t"][-1])
    if name=="bend":return min((f-91.)/RATE,data["t"][-1])
    if name=="soft":return data["apex"]+(f-138.)/RATE
    if name=="high":return data["apex"]+(min(0.,f-176.)+max(0.,f-227.))/RATE
    if name=="run":
        if f<=317:return (f-247.)/RATE
        return 70./RATE+((f-317.)*.023+1.5*(1.-(1.-min(1.,(f-317.)/3.))**2)*.977+max(0.,f-356.)**2*.056)/RATE
    return max(0.,min((f-374.)/RATE,data["t"][-1]))
def direct(f):
    if f<64:
        key="start"
        v=camera_path(f,[(0,view(-76.,15.,-6.,71.,239.,84.,1170.)),(12,view(-72.,14.,-6.,71.,243.,82.,1160.)),(38,view(-53.,12.,-1.,92.,281.,77.,1160.)),(59,view(-37.,9.,5.,109.,314.,72.,1188.)),(64,view(-36.,9.,5.,109.,314.,72.,1188.))])
        hd=-16.*ease(f,46,59)+6.*ease(f,59,66)
    elif f<91:
        key="roll"
        v=camera_path(f,[(64,view(-79.,7.,-1.,55.,179.,89.,1178.,519.)),(77,view(-87.,11.,13.,73.,231.,93.,1125.,507.)),(91,view(-115.,24.,16.,104.,345.,76.,1175.))])
        hd=-10.+15.*ease(f,64,85)
    elif f<120:
        key="bend"
        v=view(-126.+17.*ease(f,92,118),42.+15.*ease(f,95,120),6.,88.,406.,76.,1179.,535.)
        hd=5.+13.*ease(f,91,100)-18.*ease(f,102,119)
    elif f<157:
        key="soft"
        v=view(-92.+15.*ease(f,120,157),7.,8.,179.,479.,97.,1186.,547.)
        hd=0.
    elif f<247:
        key="high"
        v=camera_path(f,[(157,view(-108.,7.,4.,115.,321.,79.,1135.)),(163,view(-105.,7.,6.,125.,340.,82.,1150.)),(175,view(-95.,4.,5.,210.,535.,117.,1182.)),(227,view(-26.,9.,10.,213.,554.,90.,1195.)),(233,view(-25.,9.,6.,181.,496.,83.,1182.)),(241,view(-29.,12.,-2.,99.,301.,76.,1148.)),(247,view(-32.,12.,3.,109.,309.,75.,1148.))])
        hd=0.
    elif f<363:
        key="run"
        hd=0.
        v=camera_path(f,[(247,view(-33.,12.,5.,109.,311.,75.,1148.)),(267,view(-61.,8.,3.,108.,342.,71.,1160.)),(292,view(-102.,4.,18.,90.,312.,80.,1189.)),(315,view(-78.,4.,26.,88.,283.,70.,1130.)),(319,view(-76.,4.,25.,91.,290.,72.,1146.)),(352,view(-31.,8.,19.,98.,293.,66.,1165.)),(357,view(-29.,8.,19.,98.,293.,66.,1165.)),(363,view(-30.,9.,-23.,100.,312.,69.,1340.))])
    elif f<442:
        key="recover"
        hd=0.
        v=camera_path(f,[(363,view(-64.,13.,-29.,107.,346.,80.,1156.)),(393,view(-82.,9.,-92.,90.,318.,91.,1196.)),(403,view(-82.,9.,-92.,90.,318.,91.,1196.)),(425,view(-60.,9.,-19.,105.,346.,78.,1173.)),(442,view(-51.,10.,-21.,109.,328.,79.,1171.))])
    else:
        key="recover"
        hd=-22.*ease(f,442,460)+16.*ease(f,461,477)
        v=camera_path(f,[(442,view(-29.,7.,-24.,114.,292.,78.,1167.)),(479,view(-24.,8.,-26.,110.,290.,82.,1156.))])
    t=float(track_time(f,key))
    q,speed,xy,yaw,spin,air,wheels=read_flight(key,t)
    x=xy[0] if key in ("start","recover") else 0.
    if 363<=f<442:
        cx,cz=wheel_center(q[3],q[4])
        root=x-turn_xz(q[2],np.array([cx,cz]))[0]
        center=.67*root+.33*x-22.*ease(q[2],.4,1.96)
        v=View(v.az,v.elevation,(center,0.,v.target[2]),v.height_mm,1170.,v.v,v.lens)
    wheel=[x,0.,q[1]*1000.]
    result=dict(f=int(f),group=key,source=STARTS[key],clock_s=t,q=q.tolist(),yaw=yaw,head=math.radians(hd),wheel=wheel,spin=spin,xy=xy,speed=speed,view=v.__dict__,air=bool(air),bottom=wheels.tolist())
    if key in ("soft","high"):
        data=tape(key)
        result.update({k:data[k] for k in ("lift","land","peak","current","apex")})
    return result
def build():
    seq=[direct(j) for j in range(END)]
    docs={k:sha(TAPE/(name+".npz")) for k,name in STARTS.items()}
    bend=tape("bend")
    roads={}
    for s in [1,-1]:
        psi=bend["psi"]
        dx,dy=bend["xy"]*1.e3
        x=dx-s*HALF*np.sin(psi)
        y=dy+s*HALF*np.cos(psi)
        angle=bend["wheel"][0 if s==1 else 1]
        roads[s]=np.stack([x,y,angle,psi],-1)[::4]
    tracks={}
    for k in ("soft","high"):
        d=tape(k)
        a=d["air"].astype(bool)
        x=d["q"][0]*1000.
        tracks[k]=[float(x[a][0]),float(x[a][-1]),float((d["q"][5]+x/RADIUS)[a][-1])]
        print(k,tracks[k],d["current"],d["peak"])
    print("frame range",len(seq),seq[176]["bottom"],seq[317]["speed"],"min",min(min(row["bottom"]) for row in seq))
    dump(TAPE/"timeline.json",dict(version=sha(Path(__file__)),half=HALF,radius=RADIUS,curve=roads,tracks=tracks,src=docs,rows=seq,fps=RATE))
if __name__=="__main__":
    if "tread" in sys.argv:tread_art()
    build()
