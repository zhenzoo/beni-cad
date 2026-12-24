import math
from functools import lru_cache
from kinematics import DRIVE, PITCH, BELT_ORIGIN, BELT_WIDTH, STAND_HIP, DRIVEN, DRIVER
from shop import App,Part,V,O,Y,ring,cylinder,compound,box,polar,orient_xz
from rotary import d_shaft

LAND = -.218
BACK = .79
VALLEY = LAND
TIP = -.785
PULLEY_ROOT = -.973
CLEARANCE = .11


def arc(a,b,c):
    return Part.Arc(a,b,c).toShape()


def outer_pulley(n,pitch_radius,y0,y1,inner,phase):
    def v(s,alt):
        theta = s/pitch_radius+phase
        x,z = polar(pitch_radius+alt,theta)
        return V(x,y0,z)
    edges=[]
    for i in range(n):
        u = PITCH*i
        def tip(sign,t):
            edge=u+sign*.702
            center=v(edge,LAND-.16)
            theta=edge/pitch_radius+phase-sign*t
            return center+V(.16*math.cos(theta),0,.16*math.sin(theta))
        cap=math.pi*.51
        edges += [
            arc(tip(-1,0.),tip(-1,cap/2),tip(-1,cap)),
            arc(tip(-1,cap),v(u,PULLEY_ROOT),tip(1,cap)),
            arc(tip(1,cap),tip(1,cap/2),tip(1,0.)),
            arc(v(u+.702,LAND),v(u+1.,LAND),v(u+PITCH-.702,LAND))]
    outline=Part.Wire(edges)
    if not outline.isClosed():
        raise RuntimeError("Pitch does not close")
    wheel=Part.Face(outline).extrude(V(0,y1-y0,0))
    if inner:
        wheel=wheel.cut(cylinder(0,0,inner,y0-.05,y1+.05))
    return wheel


def path_vertex(s,y,depth):
    x,z,_,_=DRIVE.point(s,depth)
    return V(x,y,z)


def rubber_layer(y0,y1,depth1=VALLEY,depth2=BACK):
    c0,c1,c2 = DRIVE.big_arc,DRIVE.pinion_start,DRIVE.pinion_end
    def surface(offset,y,thickness):
        p=lambda s:path_vertex(s,y,offset)
        ring_path=Part.Wire([
            arc(p(0),p(c0/2),p(c0)),Part.makeLine(p(c0),p(c1)),
            arc(p(c1),p((c1+c2)/2),p(c2)),Part.makeLine(p(c2),p(0))])
        return Part.Face(ring_path).extrude(V(0,thickness,0))
    return surface(depth2,y0,y1-y0).cut(surface(depth1,y0-.1,y1-y0+.2))


def path_edges(s0,s1,y,offset):
    if s1<=s0:
        raise ValueError("Reversed travel")
    def v(s):
        return path_vertex(s,y,offset)
    sequence = [s0]
    for lap in range(math.floor(s0/DRIVE.loop),math.floor(s1/DRIVE.loop)+1):
        for k in (0.,DRIVE.big_arc,DRIVE.pinion_start,DRIVE.pinion_end):
            a=k+lap*DRIVE.loop
            if s0+1e-7<a<s1-1e-7:
                sequence.append(a)
    sequence.append(s1)
    edges=[]
    for first,last in zip(sequence,sequence[1:]):
        mid=(first+last)/2
        zone=DRIVE.point(mid)[3]
        if zone in (1,3):
            edges.append(Part.makeLine(v(first),v(last)))
        else:
            edges.append(arc(v(first),v(mid),v(last)))
    return edges


def belt_segment(s,y0,y1):
    def p(off,dep):
        return path_vertex(s+off,y0,dep)
    x0,x1,x2,x3,x4=(p(-.516,VALLEY),p(-.399,-.342),p(0,TIP),p(.399,-.342),p(.516,VALLEY))
    closing=path_edges(s-.516,s+.516,y0,VALLEY)
    for e in closing:
        e.reverse()
    wire=Part.Wire([
        arc(x0,p(-.443,-.265),x1),
        arc(x1,x2,x3),
        arc(x3,p(.443,-.265),x4),
        *closing[::-1]])
    return Part.Face(wire).extrude(V(0,y1-y0,0))


@lru_cache(1)
def belt_parts():
    y0= BELT_ORIGIN
    y1= y0+BELT_WIDTH
    layer=rubber_layer(y0,y1)
    teeth=compound(belt_segment(i*PITCH,y0+.028,y1-.028) for i in range(DRIVE.teeth))
    pinion=outer_pulley(DRIVER,DRIVE.small,y0-.5,y1+.5,None,DRIVE.pinion_phase)
    key=d_shaft(2.505,2.08,y0-1,y1+1)
    pinion=pinion.cut(key)
    pinion.translate(V(DRIVE.axis[0],0,DRIVE.axis[1]))
    output=outer_pulley(DRIVEN,DRIVE.large,y0-.5-48,y1+.5-48,23.2,DRIVE.entry-STAND_HIP)
    for part,count in [(pinion,1),(layer,1),(teeth,DRIVE.teeth),(output,1)]:
        if len(part.Solids)!=count or not part.isValid():
            raise ValueError(("Invalid timing part",count,len(part.Solids)))
    return pinion,layer,teeth,output


def add_loop(inputs,leg):
    pinion,base,teeth,_=belt_parts()
    inputs.add("Hip_Pinion",pinion.copy(),"髋轴金属主动带轮","STEEL_BEARING","driver",
        f"D 形钢轴 · {DRIVER} 齿 · {PITCH:g} mm 节距",["Hip_Drive_Shaft","Hip_Timing_Belt_Teeth"],
        source="kpopRC td_054 pinion angular harmonics",confidence="16 teeth visible, reconstructed tooth form",
        detail={"center_mm":DRIVE.axis,"pitch_mm":PITCH,"count":DRIVER,"phase":DRIVE.pinion_phase})
    leg.add("Hip_Timing_Belt",base.copy(),"髋部同步带背层","TIMING_BELT","belt",
        f"2M-210 · {BELT_WIDTH:g} mm 宽 · 名义中心距 {DRIVE.center:.3f} mm",
        ["Hip_Timing_Belt_Teeth","Hip_Belt_Tensioner"],joint="belt_meshed",
        source="kpopRC td_043 2M-210",confidence="pitch and length from marking, width inferred",
        detail={"pitch_mm":PITCH,"neutral_length_mm":DRIVE.loop,"y0":BELT_ORIGIN,"y1":BELT_ORIGIN+BELT_WIDTH,"print":"2M-210"})
    leg.add("Hip_Timing_Belt_Teeth",teeth.copy(),"同步带齿部","TIMING_BELT","belt",
        f"{DRIVE.teeth} 齿 · 与带背一体成形",["Hip_Timing_Belt","Hip_Pinion","Hip_Driven_Pulley"],
        joint="belt_meshed",source="kpopRC td_043",confidence="calculated pitch count and nominal engagement",
        detail={"pitch_mm":PITCH,"count":DRIVE.teeth,"same_part":"Hip_Timing_Belt_"+leg.label})
