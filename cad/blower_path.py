import math,numpy as np
X0,Y0=-10.97,-17.396
POLES=[35.-90.*i for i in range(4)]
RADIUS=.016
TURNS=22
BEND=.084
def local(alpha,r,t,z):
    c=math.cos(math.radians(alpha))
    s=math.sin(math.radians(alpha))
    return [c*r-s*t+X0,s*r+c*t+Y0,z]
def path():
    seq=[[.719+X0,1.596+Y0,76.268],[.719+X0,1.596+Y0,76.466]]
    for i,a in enumerate(POLES):
        y=.299*(-1)**i
        bottom=76.82
        top=79.514
        if i:
            seq.append(local(a+49.,2.37,0.,76.466))
        seq.append(local(a,1.556,y,76.466))
        for j in range(TURNS):
            r=1.556+.043*j
            seq.extend([local(a,r,y,top),local(a,r,-y,top)])
            if j==TURNS-1:break
            seq.extend([local(a,r,-y,bottom),local(a,r+.043,y,bottom)])
        seq.append(local(a,r,-y,76.466))
    seq+= [[.15+X0,1.844+Y0,76.466],[.15+X0,1.844+Y0,76.268]]
    return seq
