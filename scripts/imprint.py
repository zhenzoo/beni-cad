from pathlib import Path
from assembly_web import *
from kinematics import STAND_HIP,STAND_KNEE
import cv2,numpy as np
import base64
PROFILE={"OffRoad":1.32,"Standard":.57}

def ink(source,key,side):
    r=source[key]
    f=DATA.parent/"studio02"/r["drawing"]["file"]
    if sha(f)!=r["drawing"]["sha"]:raise ValueError(key)
    with np.load(f) as z:v,i=z["v"],z["i"]
    spoke=np.hypot(v[:,0],v[:,2])
    depth=PROFILE["OffRoad" if "OffRoad" in key else "Standard"]
    near=spoke.max()-depth
    lift=v[i][:,:,[0,2]].mean(1)
    use=(np.hypot(lift[:,0],lift[:,1])>near)&(spoke[i].min(1)>near-.13)
    triangles=i[use]
    h=1024
    w=8192
    ink=np.zeros((h,w),np.uint8)
    u=(np.arctan2(v[:,2],v[:,0])+STAND_HIP+STAND_KNEE+np.pi/2)/(2*np.pi)%1
    l=v[:,1]+side*80.
    base=side*(99. if "OffRoad" in key else 96.6)
    y=(.5-(l-base)/32.)*h
    a=u[triangles]
    a+=np.where((np.ptp(a,axis=1)>.5)[:,None]&(a<.5),1.,0.)
    polys=np.rint(np.stack([a*w,y[triangles]],2)).astype(np.int32)
    pressure=(np.clip((spoke[triangles].mean(1)-near)/depth,.0,1.)**.63*255.).astype("u1")
    for p,value in zip(polys,pressure):
        cv2.fillConvexPoly(ink,p,int(value))
        if p[:,0].max()>w-1:cv2.fillConvexPoly(ink,p-np.int32([w,0]),int(value))
    ink=cv2.resize(ink,(2048,256),interpolation=cv2.INTER_AREA)
    ink=cv2.GaussianBlur(ink,(5,5),.82)
    coverage=ink.mean()/255.
    if coverage<.025 or coverage>.88:raise ValueError((key,float(coverage)))
    print(key,len(polys),round(coverage,4))
    return ink

def run():
    source={a["id"]:a for a in get(PARTS)["parts"]}
    files={}
    for family in ("Standard","OffRoad"):
        f=DIRECTORY/("imprint_"+family+".png")
        images=[ink(source,"Wheel_"+family+"_Tread_"+s,i) for s,i in [("Left",1),("Right",-1)]]
        cv2.imwrite(str(f),np.vstack(images))
        files[family]=base64.b64encode(f.read_bytes()).decode("ascii")
    dump(DIRECTORY/"treads.json",dict(source=sha(PARTS),assumed_deflection_mm=PROFILE,textures=files))

if __name__=="__main__":run()
