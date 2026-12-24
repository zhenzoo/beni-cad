from kinematics import L2
from leg_power import STATIONS


def hip_power():
    x,y,z=STATIONS["Hip"]
    out={}
    for i,net in enumerate("UVW"):
        xs=x+2.4-2.2*i
        dest=[(36.838,6.285),(37.567,9.917),(36.838,10.715)][i]
        h=[6.285,8.6,10.715][i]
        out[net]=[(xs,y-1.22,z+11.12),(xs,y-1.22,8.22+1.12*i),(xs,8.19,9.325+1.98*i),
                   (28.62-1.03*i,15.55,8.31+2.23*i),(30.07,19.116,h),
                   (dest[0],19.116,h),(dest[0],17.41,dest[1])]
    return out


DROP={"A":(-7.4,10.08,-1.928),"B":(-6.16,10.61,-.981),"GND":(-4.56,11.01,.108),"VM":(4.75,10.95,1.535)}


def phase_runs():
    out={}
    for i,label in enumerate("UVW"):
        src=2.4-2.2*i
        end=1.61*(1-i)
        out[label]=[(src,-9.232,-L2+10.941),(end,-9.232,-L2+16.205),(end,-4.603,-L2+16.205)]
    return out


def power_drop():
    out={}
    for label,(u,v,x) in DROP.items():
        y=-10.235
        a=dict(A=-4.94,B=-3.76,GND=-2.34,VM=3.17)[label]
        w,h,xt,zt=dict(A=(-1.28,4.51,-4.84,-17.39),B=(.91,4.51,-3.15,-17.39),
                    GND=(-1.17,2.72,-4.84,-19.45),VM=(1.09,2.72,-3.15,-19.45))[label]
        pts=[(u,-9.48,v-0.34-L2),(u,y,11.35-L2),(a,y,-60.97),(x,y,-56.52),
            (x,-6.14,-56.52),(x,-6.14,-51.58),(x,3.42,-48.18),(x,3.42,-40.5),(x,h,-36.),
            (w,h,-30.),(w,h,zt-2.65),(xt,h,zt),(xt,-2.07,zt)]
        out[label]=pts
    return out
