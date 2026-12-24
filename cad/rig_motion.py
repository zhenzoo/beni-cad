import math
import numpy as np
from dataclasses import dataclass
from axis_ratio import register,pin_pos,N as PLANETS
from kinematics import (DRIVE, REST, STAND_HIP, STAND_KNEE, PIN_Y, ARM, L1, L2, SEAT, closure,
                        turn, add, PITCH, SPRING_WIRE, SPRING_TOTAL)


def move(x=0.,y=0.,z=0.):
    m=np.eye(4)
    m[:3,3]=(x,y,z)
    return m


def rotate(angle):
    c,s=math.cos(angle),math.sin(angle)
    return np.array([[c,0.,-s,0.],[0.,1.,0.,0.],[s,0.,c,0.],[0.,0.,0.,1.]])


def about(center,angle):
    x,z=center
    return move(x,0,z)@rotate(angle)@move(-x,0,-z)


def from_pins(source,target,angle):
    return move(target[0],0,target[1])@rotate(angle)@move(-source[0],0,-source[1])


def xyz(frame,v):
    return (frame @ np.array([*v,1.]))[:3]


def cast(frame,points):
    x=np.asarray(points)
    return x@frame[:3,:3].T+frame[:3,3]


def race_ratio(rolling_radius,pitch_radius,outer_fixed=True):
    return .5*(1.0+(-1. if outer_fixed else 1.)*rolling_radius/pitch_radius)


def motion_frames(hip,knee,travel=None,spin=0.,side=1,base=None):
    if base is None:
        base=move()
    state=closure(knee,travel)
    ha=hip-STAND_HIP
    ka=knee-STAND_KNEE
    origin=base@move(0.,side*48.,0.)
    arm=origin@rotate(hip)
    lower=arm@move(-L1,side*24.,0.)@rotate(knee)
    wheel=lower@move(0.,side*8.,-L2)
    carrier=arm@from_pins(REST.proximal,state.proximal,state.angle-REST.angle)
    extension=arm@from_pins(REST.distal,state.distal,state.angle-REST.angle)
    crank=arm@rotate(state.theta-REST.theta)
    follower=arm@about((-L1,0),ka)
    motor=base@about(DRIVE.axis,ha*DRIVE.ratio)
    k=register(ka)
    planets={"planet"+str(i+1):crank@about(pin_pos(i),k["planet_own"]-ka) for i in range(PLANETS)}
    return {
        **planets,"knee_motor":arm@rotate(k["knee_motor"]),
        "knee_motor_cage":arm@rotate(k["knee_motor"]*race_ratio(1.1905,6.)),
        "base":base,"knee_feed":base@rotate(ha),"driver":motor,"belt":base,"driver_cage":base@about(DRIVE.axis,ha*DRIVE.ratio*race_ratio(.6,3.5)),
        "thigh":arm,"pulley":arm,"hip_case":origin@rotate(STAND_HIP),
        "hip_balls":origin@rotate(STAND_HIP+ha*race_ratio(1.9845,23.)),
        "crank":crank,"rod":carrier,"coil":carrier,"slider":extension,
        "coupler":arm@from_pins(REST.input_pin,state.input_pin,0.),
        "rocker":follower,"crank_cage":arm@rotate((state.theta-REST.theta)*race_ratio(1.1905,6.)),
        "knee_balls":arm@about((-L1,0),ka*race_ratio(1.1905,6.,False)),
        "shin":lower,"wheel":wheel@rotate(spin-hip-knee+STAND_HIP+STAND_KNEE),
        "hub":lower@about((0.,-L2),spin-hip-knee+STAND_HIP+STAND_KNEE),
        "hub_balls":lower@about((0.,-L2),(spin-hip-knee+STAND_HIP+STAND_KNEE)*race_ratio(1.1905,6.,False)),
        "input":base,"upper_frame":origin,"lower_frame":lower,
    }


def belt_point(s,y,depth=0.):
    x,z,_,_=DRIVE.point(s,depth)
    return x,y,z


def moving_tooth(index,hip):
    s=index*PITCH
    x,z,a,_=DRIVE.point(s)
    u,v,b,_=DRIVE.point(s+DRIVE.travel(hip))
    return from_pins((x,z),(u,v),b-a)


def carrier_offset(points,state):
    base=np.array([REST.proximal[0],0.,REST.proximal[1]])
    axis=np.array([math.cos(REST.angle),0.,math.sin(REST.angle)])
    normal=np.array([-axis[2],0.,axis[0]])
    raw=points-base
    pos=raw@axis-SEAT-SPRING_WIRE/2
    dy=np.abs(raw[:,1])-PIN_Y
    dz=raw@normal
    s=(np.arctan2(dy,-dz)%(2*math.pi))/(2*math.pi)
    turn_index=np.rint(pos/((REST.spring_length-SPRING_WIRE)/SPRING_TOTAL)-s)
    u=np.clip((turn_index+s)/SPRING_TOTAL,0.,1.)
    return (np.outer(u,axis)*(state.spring_length-REST.spring_length)).astype(points.dtype)


def punched_centers(frames,side=1):
    return {
        "crank":xyz(frames["crank"],(REST.input_pin[0],PIN_Y*side,REST.input_pin[1])),
        "connector":xyz(frames["coupler"],(REST.input_pin[0],PIN_Y*side,REST.input_pin[1])),
        "output":xyz(frames["coupler"],(REST.output_pin[0],PIN_Y*side,REST.output_pin[1])),
        "output_seat":xyz(frames["rocker"],(REST.output_pin[0],PIN_Y*side,REST.output_pin[1])),
        "anchor":xyz(frames["thigh"],(REST.proximal[0],PIN_Y*side,REST.proximal[1])),
        "socket":xyz(frames["rod"],(REST.proximal[0],PIN_Y*side,REST.proximal[1])),
        "tip":xyz(frames["slider"],(REST.distal[0],PIN_Y*side,REST.distal[1])),
        "lug":xyz(frames["rocker"],(REST.distal[0],PIN_Y*side,REST.distal[1])),
        "hinge":xyz(frames["thigh"],(-L1,24.*side,0.)),
        "knuckle":xyz(frames["shin"],(0.,0.,0.)),
    }
