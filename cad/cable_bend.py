from rig_motion import rotate
from kinematics import STAND_HIP
import numpy as np

class Terminal:
    def __init__(self,node_table):
        self.angles,self.power=node_table["angles"],node_table["power"]
        self.ends=node_table["end"]
        self.V,self.w,self.free=node_table["V"],node_table["w"],node_table["indices"]
        self.length=node_table["length"]
        self.shape=node_table["basis"]
    def __call__(self,h):
        if not self.angles[0]-1.e-9<=h<=self.angles[-1]+1.e-9:raise ValueError(("outside solved interval",h))
        index=max(0,min(len(self.angles)-2,np.searchsorted(self.angles,h)-1))
        a,b,c,d=self.power[:,index]
        x=h-self.angles[index]
        p=((a*x+b)*x+c)*x+d
        delta=self.ends@rotate(h-STAND_HIP)[:3,:3].T-p[:,-1]
        p[:,-2:]+=delta[:,None,:]
        for i in range(5):
            derivative=self.V@p
            speed=np.linalg.norm(derivative,axis=2)
            error=speed@self.w-self.length
            if np.abs(error).max()<1.e-7:break
            normal=self.V.T@(derivative*(self.w/speed)[:,:,None])
            gradient=normal.reshape(4,-1)[:,self.free]
            correction=error/np.sum(gradient**2,axis=1)
            p.reshape(4,-1)[:,self.free]-=gradient*correction[:,None]
        if abs(error).max()>.0001:raise ValueError("extension")
        return p
    def trace(self,h):
        return self.shape@self(h)
