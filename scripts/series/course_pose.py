from __future__ import annotations
from dataclasses import replace
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from scipy.interpolate import CubicSpline
from itertools import product
from episode import *
from wheel_motion import TIRES,SWING,seam
from stunt import anchor,Travel
from leap_framing import lift,hull,minimum,margins
from course_studio import stage


def protected(t):
    return sum(gate(t,a,b,w) for a,b,w in ((0.,14.4,2.),(23.,56.9,2.),(59.,66.,1.9),(68.,93.8,2.1),
        (102.3,119.3,2.),(125.4,156.,2.4),(165.,253.1,3.),(277.,284.,2.8),(295.8,335.,2.4),(336.,350.,2.4)))


def pose(d,rig,t):
    q,a,floor,state=d.state(t,rig)
    variant,pinch,away,rise=d.swap(t)
    radius=40.+10.*variant
    if 53.92<t<70. or t>=333.65:
        q[1]=.001*(radius+23.*rise)
    base=anchor(*q[2:5],[0.,0.,q[1]*1.e3])
    k=gate(t,277.,319.,2.6)
    offset=k*(rig.lock[:3,3]+[0.,0.,10.]-base[:3,3])
    return q,a,floor,state,base,offset,variant,pinch,away,rise,radius


class Blocking:
    def __init__(self,film):
        self.f=film
        g=film.g
        rig=film.rig
        self.aim=g.origins[g.lookup["Head_Yaw_Shaft"]][:3,3]
        self.head=hull(g,g.body&g.off&film.neck)
        self.body=hull(g,g.body&g.off&~film.neck&rig.root)-rig.lock[:3,3]
        self.vertex=np.array(list(product((-17.,17.),(-93.,93.),(-18.,18.))))
        u=np.linspace(0.,2.*np.pi,36,endpoint=False)
        self.roller=np.c_[np.tile(np.cos(u),2),np.repeat([-1.,1.],len(u)),np.tile(np.sin(u),2)]
        times=np.linspace(0.,film.runtime,int(film.runtime*7.)+1)
        data=[]
        targets=[]
        for t in times:
            cam=along(t,*film.track).calculate()
            pts=self.points(pose(film.d,rig,t))
            data.append((cam,pts))
            vertical=(pts-cam.aim)@cam.axes[1]
            targets.append(.82*.5*(vertical.max()+vertical.min())/cam.axes[1,2])
        dz=gaussian_filter1d(targets,2.42)
        log=np.array([max(0.,np.log(minimum(lift(c,z).calculate(),v)/c.span)) for (c,v),z in zip(data,dz)])
        span=gaussian_filter1d(maximum_filter1d(log,7),2.77)
        self.adjust=CubicSpline(times,np.c_[dz,span])

    def points(self,p):
        q,a,floor,state,base,offset,v,pinch,away,rise,radius=p
        h=axis_angle((0.,0.,1.),np.deg2rad(a),self.aim)
        top=self.head@h[:3,:3].T+h[:3,3]-self.f.rig.lock[:3,3]
        m=base[:3,:3]
        root=base[:3,3]+offset
        lower=offset+[0.,0.,q[1]*1.e3]
        tire=self.roller*[radius,109.+away,radius]+lower
        knee=root+m@[-70.*np.cos(q[3]),0.,-70.*np.sin(q[3])]
        cloud=[np.vstack([top,self.body])@m.T+root,tire,knee+self.vertex]
        if state is not None:
            j=state[1]
            if 254.<=j<298.:
                cloud.append(np.array([[-99.,-95.,0.],[77.,-95.,0.]]))
        return np.vstack(cloud)

    def camera(self,s,t,p):
        weight=protected(t)
        dz,ds=weight*self.adjust(t)
        c=lift(s.cam,dz)
        s.cam=replace(c,span=c.span*np.exp(ds))
        if weight>.999:
            margin=margins(s.cam,self.points(p))
            ensure(margin>17.,("outside subject",t,margin))
            s.metrics["subject_margin_px"]=float(margin)


def prepare(f):
    g=f.g
    f.rig=Travel(g)
    f.neck=f.head|f.roles("yaw_rotor")
    f.yaw_axis=g.origins[g.lookup["Head_Yaw_Shaft"]][:3,3]
    f.seats=g.starts("Fastener_Yaw_")
    f.shock=g.starts("Head_Yaw_")|f.seats
    f.movers=g.named("Thigh_Return_Shell_Left","Head_Cowl_Ventral","Head_Cowl_Dorsal")
    f.shell_l=g.named("Thigh_Return_Shell_Left")
    f.branch=g.starts("Thigh_Hip_Inlay","Knee_Hinge","Shin_Metal_Link")
    f.grips=g.starts("Wheel_Standard_Grip_","Wheel_OffRoad_Grip_")
    f.rubber=g.starts("Wheel_Standard_Tread","Wheel_OffRoad_Tread")
    f.covers=(g.body&g.off&g.std)
    f.tread=[a&g.body for a in f.rig.tires]
    f.wheel_swap=[]
    for tyre,mask in zip(TIRES,f.tread):
        for i in np.flatnonzero(mask):
            name=g.names[i]
            f.wheel_swap.append((tyre,i,name,1 if name.endswith("_Left") else -1,np.linalg.inv(g.origins[i])))
    ensure(len(f.wheel_swap)>23 and f.seats.sum()==3 and f.shell_l.sum()==1,"wheel assembly")
    shell=g.lookup["Front_Torso_Shell"]
    lo,hi=g.vertex_span[shell]
    samples=g.v[lo:hi,:3]
    tip=samples[samples[:,0]>np.max(samples[:,0])-.0001]
    f.front_hit=tip[np.argmin(tip[:,1])]
    f.front_seat=shell
    f.blocking=Blocking(f)


def release(s,f,p,t):
    q,a,floor,state,base,offset,v,pinch,away,rise,r=p
    if rise<.000001:
        return
    g=f.g
    s.mark(f.grips,.72*pinch,WARM)
    s.mark(f.rig.snaps,.78*pinch,ICE)
    for tyre,i,name,side,inverse in f.wheel_swap:
        free=s.transform[i]@g.origins[i]
        local=seam(tyre,name,pinch,away,0.,side)
        s.transform[i]=free@local@inverse
        test=np.linalg.inv(free)@s.transform[i]@g.origins[i]
        err=np.rad2deg(np.arctan2(test[2,0],test[0,0]))
        target=(-1. if "_Grip_A_" in name else 1. if "_Grip_B_" in name else 0.)*SWING*pinch
        ensure(abs(err-target)<.0001 and abs(test[1,3]-side*away)<.0001,"release stroke")
    exchange=gate(t,60.9,65.9,.71)+gate(t,339.24,342.06,.75)
    if exchange>.0001:
        s.shift(f.tread[0],[-52.*v*exchange,0.,56.*v*exchange])
        s.shift(f.tread[1],[48.*(1.-v)*exchange,0.,16.*(1.-v)*exchange])
    s.metrics.update(grip_deg=SWING*pinch,axial_mm=away)


def move(f,s,t):
    d=f.d
    g=f.g
    p=pose(d,f.rig,t)
    q,a,floor,state,base,offset,v,pinch,away,rise,r=p
    f.blocking.camera(s,t,p)
    s.limit=.465+.084*gate(t,54.,68.,2.)+.064*gate(t,281.,298.,2.)
    hit=gate(t,251.3,278.9,4.8)
    fold=gate(t,280.7,298.6,3.6)
    joint=gate(t,106.7,128.9,5.)+.32*gate(t,155.,170.,4.)
    exchange=gate(t,56.,70.1,2.7)+gate(t,333.,347.4,3.65)
    s.show(f.covers,(1.-.8*hit)*(1.-.82*fold),2,(.58*hit+.51*fold+.16*joint))
    s.show(f.tread[0],(1.-v)*(1.-.82*hit),0)
    s.show(f.tread[1],v*(1.-.82*hit)*(1.-.76*fold),1)
    s.mark(f.branch,.58*joint,ICE)
    s.mark(f.rubber,.17*gate(t,88.,104.,3.),WARM)
    s.mark(f.grips,.18*exchange,ICE)
    s.mark(g.starts("Wheel_Standard_Index_"),.71*gate(t,10.,37.,4.),WARM)
    if hit>0.:
        s.show(f.shock&~f.seats,hit*.66,1)
        s.show(f.seats,hit,0)
        s.mark(f.seats,.87*hit,WARM if t<266. else ICE)
    if fold>0.:
        probe=gate(t,287.49,292.1,.79)
        s.show(f.movers,(1.-fold)*g.body[f.movers].astype(float)+fold*(.91-.55*probe),2)
        s.show(f.shell_l,fold*(.96-.6*probe),1)
        s.mark(f.shell_l,.76*fold,HOT)
        s.mark(f.movers&~f.shell_l,.35*fold,ICE)
    shifted=f.rig.motion(s,q,radius=r,floor=floor,origin=tr(*offset))
    if abs(a)>.0000001:
        s.transform[f.neck]=s.transform[f.neck]@axis_angle((0.,0.,1.),np.deg2rad(a),f.yaw_axis)
        tmask=f.roles("yaw_cage")
        s.transform[tmask]=s.transform[tmask]@axis_angle((0.,0.,1.),np.deg2rad(a*.5),f.yaw_axis)
    if 288.2<t<291.2:
        amount=gate(t,288.27,291.16,.58)
        if amount>.0001:
            ensure(abs(a-14.)<1.e-5 and abs(q[3]-d.fold["hip"])<1.e-6,"intersection detached")
            s.show(g.shared,amount,0)
            s.mark(g.shared,.91,(1.,.79,.12))
            s.props[g.shared,0]=.8
            s.transform[g.shared]=shifted
    release(s,f,p,t)
    if state is not None:
        road=gate(t,68.8,247.,2.86)
        stage(s,q[0]*1.e3,np.array([base[0,3],0.,q[1]*1.e3]),d.lip,road)
        j=state[1]
        if 215.3<t<222.8:
            mat=s.transform[f.front_seat]
            s.nose=mat[:3,:3]@f.front_hit+mat[:3,3]
            gap=d.wall-q[0]*1.e3-s.nose[0]
            ensure(gap>-.002 and (abs(j-330.)>1.e-7 or abs(gap)<.002),("nose",j,gap))
            s.metrics["front_shell_gap_mm"]=gap
        s.metrics.update(reference_frame=j,wall_clearance_mm=state[3],minimum_z_mm=state[4],road_mm=floor)
        if j<207.:
            s.metrics.update(live_mm=float(d.cf(j)[2]),locked_mm=float(d.fixed(j)[2]))
        if j>=226 and j<=240:
            s.metrics["updated_gap_mm"]=float(np.interp(j,np.arange(len(d.sky)),d.a["prior_clearance"]-d.a["clearance"]))
    if t<55.:
        speed=d.road(t)
        s.metrics.update(velocity_mps=speed[7],energy_J=speed[9],wheel_error_mps=float(abs(speed[7]+.04*speed[8])))
    if 277.<t<319.:
        s.ground=1.-gate(t,277.,319.,2.6)
        if 284.3<t<295.:
            s.metrics["intersect_mm3"]=float(np.interp(a,d.angles[:,0],np.sum(d.angles[:,1:],axis=1)))
    s.metrics.update(wheel_radius_mm=r,yaw_deg=a)
    return p,shifted
