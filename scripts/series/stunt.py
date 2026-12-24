from __future__ import annotations
import math
import numpy as np
from rig import Limb
from rig_motion import move,rotate,cast
from kinematics import wheel_center
from stage_mesh import ensure
from studio_render import axis_angle

LEFT=1
RIGHT=-1


def anchor(angle,h,b,wheel,yaw=0.):
    x,z=wheel_center(h,b)
    off=cast(rotate(angle),np.array([x,0.,z]))
    base=move(*wheel)
    if yaw:
        base=base@axis_angle((0.,0.,1.),yaw)
    return base@move(*(-off))@rotate(angle)


class Travel:
    def __init__(self,g):
        self.g=g
        self.left=Limb(g,LEFT)
        self.right=Limb(g,RIGHT)
        self.limbs=[self.left,self.right]
        self.legs=self.left.mask|self.right.mask
        self.rise=np.linalg.inv(self.left.frame)
        self.root=~self.legs
        self.shell=self.root&g.body
        self.spin=g.starts("Wheel_Index_Dot_")
        self.tires=[g.starts("Wheel_"+ty+"_") for ty in ("Standard","OffRoad")]
        self.snaps=g.named("Wheel_Quick_Plate_Left","Wheel_Quick_Plate_Right")
        self.idle=np.array([0.,g.manifest["joint_defaults"]["std_wheel_r_mm"]*.001,0.,self.left.h0,self.left.k0,0.])
        self.lock=self.left.frame.copy()
        self.both=[g.lookup["Wheel_Standard_Tread_"+side] for side in ("Left","Right")]
        ensure(np.linalg.norm(self.left.frame-self.right.frame)<1.e-7,"axle origin")
        ensure(all(sum(len(ids) for ids in limb.entry.values())==limb.mask.sum() for limb in self.limbs),"detached geometry")
        ensure(not (self.left.mask&self.right.mask).any(),"shared parts")
        ensure(np.max(abs(anchor(*self.idle[2:5],[0.,0.,self.idle[1]*1.e3])-self.lock))<1.e-3,"home joint frame")

    def motion(self,s,q,offset=0.,spins=None,wheel=None,yaw=0.,radius=40.,floor=0.,exact=True,origin=None):
        if wheel is None:
            wheel=np.array([offset,0.,q[1]*1.e3])
        if spins is None:
            spins=[q[5],q[5]]
        a,h,b=q[2:5]
        base=anchor(a,h,b,wheel,yaw)
        if origin is not None:
            base=origin@base
        s.transform[self.root]=base@self.rise
        err=0.
        pin=0.
        for limb,w in zip(self.limbs,spins,strict=True):
            frames=limb.pose(s,h,b,float(w-a),base,exact=exact)
            target=np.asarray(wheel)+np.array([-math.sin(yaw),math.cos(yaw),0.])*80.*limb.side
            if origin is not None:
                target=cast(origin,target)
            err=max(err,float(np.linalg.norm(frames["wheel"][:3,3]-target)))
            pin=max(pin,s.metrics["closed_mm"])
            point=cast(frames["wheel"],[0.,limb.side*16.6,0.])
            color=point-[0.,0.,floor+radius]
            if limb.side==LEFT:
                s.left=tuple(color)
            else:
                s.right=tuple(color)
        ensure(err<1.e-5 and pin<1.e-4,("rig",err,pin))
        s.pivot=(float(wheel[0]),float(wheel[1]))
        s.density=math.exp(-.014*max(0.,wheel[2]-floor-radius))
        s.level=floor
        s.metrics.update(closed_mm=pin,wheel_error_mm=err,axle_mm=list(wheel),pitch_rad=a,travel_m=q[0],wheel_rad=spins[0])
        return base
