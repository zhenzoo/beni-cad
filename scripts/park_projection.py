from drive_fit import WORK
from support_transfer import *
from scipy.optimize import least_squares
from rig_motion import cast,rotate
from kinematics import STAND_HIP
from assembly_sources import *
import math
FOTO=TAPE/"reference/pull/03251.jpg"
STATIC=np.array([(72.39,-30.035,-16.),(72.39,30.035,-16.),(22.,-20.,-43.55),(22.,20.,-43.55),
 (65.65,17.86,23.59),(55.,-29.63,77.62),(55.,29.63,77.62),(54.67,0.,68.75),(-15.24,50.94,75.8)])
OBS=np.array([(197.,438.),(346.,446.),(280.,508.),(396.,517.),(327.,334.),(204.,182.),(368.,190.),(284.,204.),(509.,177.)])
TARGET=np.array([(491.,286.),(568.,452.),(657.,309.),(631.,189.),(631.,428.)])
def project(par,p):
    a,e,theta,d,f,u,v=par
    c,s=np.cos(a),np.sin(a)
    z=np.array([c*np.cos(e),s*np.cos(e),np.sin(e)])
    x=np.array([-s,c,0.])
    y=np.cross(z,x)
    r=np.array([x*np.cos(theta)+y*np.sin(theta),y*np.cos(theta)-x*np.sin(theta),z])
    xyz=p@r.T
    q=np.array([u,v])+np.asarray([1.,-1.])*xyz[:,:2]*f/(1.-xyz[:,2:]/d)
    if q.shape!=(len(p),2):raise AssertionError(q.shape)
    return q
def moving(h,b):
    k,w=knobs(h,b)
    x,z=k
    a,c=w
    sd=turn_xz(h-STAND_HIP,np.array([5.925,22.135]))
    return np.array([[x,85.06,z],[sd[0],85.55,sd[1]],[a,107.3,c],[a,96.57,c+40.],[a,96.57,c-40.]])
def scene(h,b):
    x,z=knobs(h,b)[1]
    pos=np.array([x/1000.,z/1000.,0.,h,b,0.])[:,None]
    hulls=reach(pos)
    xmin=min(p[0,3] for p in hulls.values())
    xmax=max(p[0,4] for p in hulls.values())
    return np.array([xmax-xmin,max(p[0,2] for p in hulls.values())-min(p[0,0] for p in hulls.values())])
def fit():
    start=np.array([.537,.089,.0,2162.,2.91,370.,370.])
    def residual(x):
        return (project(x,STATIC)-OBS).ravel()
    cam=least_squares(residual,start,bounds=([.18,-.25,-.083,450.,2.3,270.,280.],[.94,.48,.083,7500.,3.56,460.,486.]),loss="soft_l1",f_scale=6.)
    print("camera",np.round(cam.x,4), np.rint(residual(cam.x)),np.sqrt(np.mean(residual(cam.x)**2)),flush=True)
    def score(p):return (project(cam.x,moving(*p))-TARGET).ravel()
    yaw=least_squares(score,[-2.3,1.1],bounds=([-2.53,-.785],[0.,1.1344]),loss="soft_l1",f_scale=9.)
    h=np.linspace(-2.53,-1.68,1280)
    b=-np.arccos(np.clip((-165.+43.55+40.-70.*np.sin(h))/75.,-1,1))-h
    x,z=knobs(h,b)[1].T
    hq=reach(np.array(np.broadcast_arrays(x*.001,z*.001,0.,h,b,0.)))
    planes=np.column_stack([v[:,3] for v in hq.values()])
    maximum=np.column_stack([v[:,4] for v in hq.values()])
    sizes=maximum.max(1)-planes.min(1)
    ok=sizes<=166.001
    stowed=np.array([h,b]).T[ok]
    def losses(poses):return np.array([np.sqrt(np.mean(score(p)**2)) for p in poses])
    best=stowed[np.argmin(losses(stowed))]
    partial=least_squares(score,[-2.18,1.054],bounds=([min(stowed[:,0])+.018,-.785],[-1.73,1.1344]))
    tests={}
    for name,angles in [("initial",[-2.53,1.1344640138]),("reference",yaw.x),("length",partial.x),("storage",best),("limit",[-2.23,.991]),("match",[-2.22,1.0])]:
        points=project(cam.x,moving(*angles))
        size=scene(*angles)
        spread=np.linalg.norm(points-TARGET,axis=1)
        tests[name]=dict(angles=angles,projected=points,xy_mm=knobs(*angles)[1],errors=spread,point_rmse=float(np.sqrt(np.mean(spread**2))),per_axis_rmse=float(np.sqrt(np.mean((points-TARGET)**2))),length_height_mm=size)
        print(name,np.round(angles,4),np.round(knobs(*angles)[1],2),size,np.rint(spread),np.round(tests[name]["point_rmse"],2),flush=True)
    dump(TAPE/"park_projection.json",dict(source=sha(FOTO),crop=[680,275,840,570],body=STATIC,observations=OBS,targets=TARGET,projection=cam.x,fit=tests,
         assumptions="Single perspective fit from visible landmarks, no calibrated focus. EP4 frame 3251 is wake-up, not proof of final stow angles. Storage solves the height by wheel crest.",pose_count=len(stowed)))
if __name__=="__main__":fit()
