from __future__ import annotations
from dataclasses import replace
from itertools import product
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from scipy.spatial import ConvexHull
from episode import along,ensure,gate,np,ramp
from stunt import anchor


def hull(g,sel):
    part=g.bounds[sel].astype(float)
    corners=np.asarray(list(product((0.,1.),repeat=3)))
    xyz=(part[:,:1]+corners*(part[:,1:]-part[:,:1])).reshape(-1,3)
    return xyz[ConvexHull(xyz).vertices]


def margins(cam,xyz):
    all_points=cam.calculate().project(xyz)
    lo=all_points.min(axis=0)
    hi=all_points.max(axis=0)
    return float(min(lo[0]-686.,1920.-hi[0],lo[1],1080.-hi[1]))


def minimum(cam,xyz):
    u,v,z=((xyz-cam.aim)@cam.axes.T).T
    return np.max(np.maximum.reduce([v/(.5625*(cam.cy-.066)),-v/(.5625*(.937-cam.cy)),
        u/(.976-cam.cx),-u/(cam.cx-.382)])+z/cam.f)


def lift(cam,z):
    return replace(cam,aim=(*cam.aim[:2],cam.aim[2]+z))


class Framing:
    def __init__(self,film):
        self.rig=film.rig
        self.head=hull(film.g,film.main&self.rig.root)
        self.upper=self.head-self.rig.lock[:3,3]
        theta=np.linspace(0.,np.pi*2,40,endpoint=False)
        self.rings=np.concatenate([np.c_[np.cos(theta)*40.,np.full_like(theta,y),np.sin(theta)*40.] for y in (-108.,-85.,85.,108.)])
        self.knuckles=np.asarray(list(product((-19.,19.),(-92.,92.),(-19.,19.))))
        times=np.linspace(0.,film.runtime,int(12*film.runtime)+1)
        data=[]
        raw=[]
        for t in times:
            cam=along(t,*film.track).calculate()
            d,x,q=film.phase(t)
            if t<1.9:
                q=self.rig.idle+(q-self.rig.idle)*ramp(t,0.,1.76)
            w=gate(t,275.95,296.1,3.1)
            pts=self.points(q,-154.*w)
            if w>.00001:
                pts=np.vstack([pts,self.points(film.low.value(x),154.*w)])
            floor=max(gate(t,a,b,1.2) for a,b in ((2.,10.1),(17.8,24.5),(29.,34.),(71.5,86.5),(100.,113.),
                (119.,147.),(202.5,209.),(210.,221.),(239.,247.6),(270.,276.4),(282.,294.)))
            if floor>.0001:
                z=(1.-floor)*max(0.,pts[:,2].min())
                pts=np.vstack([pts,[[i,j,z] for i in (-154.,154.) for j in (-100.,100.)]])
            data.append((cam,pts))
            v=(pts-cam.aim)@cam.axes[1]
            raw.append(.8*.5*(v.max()+v.min())/cam.axes[1,2])
        dz=gaussian_filter1d(raw,4.1)
        ds=np.array([max(0.,np.log(minimum(lift(c,a).calculate(),p)/c.span)) for (c,p),a in zip(data,dz)])
        ds=gaussian_filter1d(maximum_filter1d(ds,11),3.6)
        self.follow=CubicSpline(times,np.c_[dz,ds])
        old=along(5.5,*film.track)
        points=self.points(film.phase(5.5)[2],0.)
        self.before=margins(old,points)
        self.after=margins(self.move(old,5.5),points)
        ensure(self.before<0.<self.after,("lost head test",self.before,self.after))

    @staticmethod
    def weight(t):
        return sum(gate(t,a,b,w) for a,b,w in ((0.,40.,2.),(46.,155.2,2.6),(201.,224.,2.4),(232.2,251.,2.35),(269.,310.,2.4)))

    def points(self,q,offset):
        wheel=np.array([offset,0.,q[1]*1000.])
        base=anchor(*q[2:5],wheel)
        hip=base[:3,3]
        knee=hip+base[:3,:3]@[-70.*np.cos(q[3]),0.,-70.*np.sin(q[3])]
        return np.vstack([self.upper@base[:3,:3].T+hip,self.rings+wheel,self.knuckles+knee])

    def move(self,cam,t):
        dz,ds=self.follow(t)*self.weight(t)
        return replace(lift(cam,dz),span=cam.span*np.exp(ds))

    def validate(self,s,t,basis,q,offset,twin=None):
        if self.weight(t)<.999:
            return
        pts=[self.head@basis[:3,:3].T+basis[:3,3],self.rings+[offset,0.,q[1]*1000.]]
        if twin is not None:
            pts.append(self.points(twin,-offset))
        if 128.25<t<141.7 or 212.4<t<219.85:
            pts.append(np.array([[-154.,-96.6,0.],[-154.,-96.6,q[1]*1000.-40.]]))
        pad=margins(s.cam,np.vstack(pts))
        ensure(pad>=18.,("subject cut",t,pad))
        s.metrics["subject_margin_px"]=pad
