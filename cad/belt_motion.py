import math
import numpy as np
from kinematics import DRIVE,PITCH


def belt_uv(arc):
    s=np.asarray(arc)%DRIVE.loop
    big=s<DRIVE.big_arc
    straight=s<DRIVE.pinion_start
    small=s<DRIVE.pinion_end
    angle=np.where(big,DRIVE.entry+s/DRIVE.large,
        np.where(straight,DRIVE.exit,np.where(small,DRIVE.exit+(s-DRIVE.pinion_start)/DRIVE.small,DRIVE.entry)))
    normal=np.column_stack([np.cos(angle),np.sin(angle)])
    tangent=np.column_stack([-normal[:,1],normal[:,0]])
    offset=np.where(straight,0.,1.)[:,None]*np.array(DRIVE.axis)
    run=np.where(big,0.,np.where(straight,s-DRIVE.big_arc,np.where(small,0.,s-DRIVE.pinion_end)))
    base=offset+np.where(straight,DRIVE.large,DRIVE.small)[:,None]*normal+run[:,None]*tangent
    curvature=np.where(big,1./DRIVE.large,np.where(small & ~straight,1./DRIVE.small,0.))
    return base,normal,tangent,curvature


class RollingBelt:
    def __init__(self,points,offsets,initial_hip=None):
        if offsets is None or len(offsets)!=DRIVE.teeth+1 or offsets[-1]!=len(points):
            raise ValueError("Mismatch between belt segments and pitch")
        self.shape=points.shape
        self.rest=np.asarray(points)
        self.span=points[:,[0,2]].astype(np.float64)
        self.phase=0. if initial_hip is None else DRIVE.travel(initial_hip)
        pitch=np.repeat(np.arange(DRIVE.teeth),np.diff(offsets))*PITCH+self.phase
        s=pitch.copy()
        for _ in range(4):
            base,n,t,k=belt_uv(s)
            delta=self.span-base
            dy=np.sum(delta*n,axis=1)
            s+=np.sum(delta*t,axis=1)/(1.+dy*k)
        base,n,t,k=belt_uv(s)
        self.arc=s
        self.inside=np.sum((self.span-base)*n,axis=1)
        self.along=np.sum((self.span-base)*t,axis=1)
        self.reference=n
        self.width=float(np.max(np.abs(s-pitch)))
        if self.width>.55 or np.abs(self.along).max()>.00001:
            raise ValueError(("Nonuniform tooth pitch or order",self.width))

    def bent(self,travel,normals=None):
        base,n,t,k=belt_uv(self.arc+travel)
        out=self.rest.copy()
        out[:,[0,2]]=base+n*self.inside[:,None]
        if normals is None:
            return out
        c=(self.reference*n).sum(axis=1)
        s=self.reference[:,0]*n[:,1]-self.reference[:,1]*n[:,0]
        wire=normals.copy()
        wire[:,0]=normals[:,0]*c-normals[:,2]*s
        wire[:,2]=normals[:,0]*s+normals[:,2]*c
        return out,wire

    def moved(self,hip,normals=None):
        return self.bent(DRIVE.travel(hip)-self.phase,normals)
