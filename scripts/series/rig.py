from __future__ import annotations
from dataclasses import replace
import numpy as np
from scipy.spatial import cKDTree
from stage_mesh import ensure, map_points
from studio_render import tr
from kinematics import DRIVE, PITCH, REST, closure
from belt_motion import RollingBelt, belt_uv
from rig_motion import motion_frames, carrier_offset, punched_centers


def local(g,key):
    u,v=g.vertex_span[key]
    return map_points(np.linalg.inv(g.origins[key]),g.v[u:v,:3])


class Limb:
    def __init__(self,g,side=1):
        self.g=g
        self.side=side
        self.suffix="_Left" if side==1 else "_Right"
        self.code=7 if side==1 else 8
        joints=g.manifest["joint_defaults"]
        self.h0,self.k0=joints["l1_stand_rad"],joints["l2_stand_rad"]
        self.frame=g.origins[g.lookup["Central_Hip_Motor_Bracket"]]
        ref=motion_frames(self.h0,self.k0,base=self.frame,side=side)
        self.entry={}
        self.mask=(g.modules==self.code)|((g.modules==6)&g.select(lambda k,r:k.endswith(self.suffix)))
        for i in np.flatnonzero(self.mask):
            name=g.rows[i]["motion"]
            if name in ref:
                self.entry.setdefault(name,[]).append(i)
        self.initial={}
        for name,ids in self.entry.items():
            err=np.max(np.abs(g.origins[ids]-ref[name]))
            ensure(err<1e-6,(name,g.names[ids[np.argmax(np.max(np.abs(g.origins[ids]-ref[name]),axis=(1,2)))]],err))
            self.initial[name]=np.linalg.inv(ref[name])
        self.initial_state=closure(self.k0)
        self.teeth=g.lookup["Hip_Timing_Belt_Teeth"+self.suffix]
        self.coil=g.lookup["Knee_Coil"+self.suffix]
        self.tool=None
        self.helix=None

    def bend(self,s,h):
        g=self.g
        i=self.teeth
        u,v=g.vertex_span[i]
        if self.tool is None:
            points=local(g,i)
            normal=g.v[u:v,3:6].copy()
            expected=belt_uv(np.arange(DRIVE.teeth)*PITCH+DRIVE.travel(self.h0))[0]
            _,number=cKDTree(expected).query(points[:,[0,2]])
            order=np.argsort(number)
            offsets=np.r_[0,np.cumsum(np.bincount(number))]
            ensure(len(set(number))==DRIVE.teeth,"missing tooth geometry")
            self.tool=RollingBelt(points[order],offsets,self.h0),order,normal[order]
        track,order,normals=self.tool
        moved,n=track.moved(h,normals)
        xy=g.v[u:v].copy()
        xy[order,:3]=map_points(g.origins[i],moved)
        xy[order,3:6]=n
        s.streams[i]=xy
        s.metrics["travel_mm"]=DRIVE.travel(h)-DRIVE.travel(self.h0)

    def wind(self,s,state):
        g=self.g
        i=self.coil
        u,v=g.vertex_span[i]
        if self.helix is None:
            pts=local(g,i)
            gap=self.initial_state.spring_length-REST.spring_length
            target=replace(REST,spring_length=REST.spring_length+1.)
            corrected=pts.copy()
            for _ in range(28):
                corrected=pts-gap*carrier_offset(corrected,target)
            ensure(abs(corrected+gap*carrier_offset(corrected,target)-pts).max()<.015,"helix phase")
            self.helix=carrier_offset(corrected,target)@g.origins[i,:3,:3].T
        xy=g.v[u:v].copy()
        xy[:,:3]+=self.helix*(state.spring_length-self.initial_state.spring_length)
        s.streams[i]=xy

    def pose(self,s,h,k,spin=0.,root=None,compress=None,exact=True):
        f=motion_frames(h,k,travel=compress,spin=spin,side=self.side,base=self.frame if root is None else root)
        for kind,ids in self.entry.items():
            s.transform[ids]=f[kind]@self.initial[kind]
        state=closure(k,compress)
        pins=punched_centers(f,self.side)
        err=max(np.linalg.norm(pins[x]-pins[y]) for x,y in (("crank","connector"),("output","output_seat"),
                ("anchor","socket"),("tip","lug"),("hinge","knuckle")))
        s.metrics.update(hip_rad=h,knee_rad=k,closed_mm=err,spring_mm=state.spring_length)
        ensure(err<.0001,("detached pin",err))
        if exact and s.opacity[self.teeth]>.001 and abs(h-self.h0)>1e-8:
            self.bend(s,h)
        if exact and s.opacity[self.coil]>.001 and abs(k-self.k0)>1e-8:
            self.wind(s,state)
        return f
