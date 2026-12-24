from torso_frame import *
from pack_shell import soft_volume,drill
from math import sin,cos,pi

MARK_POS=V(65.736,17.86,23.68)
MARK_ROT=App.Rotation(Y,-49.1)
BED=-42.53
COVER="Chest_Protection_Plate"
NECK_HOLES=[polar(18.7,q*math.tau/3.) for q in range(3)]


def badge_axis(q):
    q.Placement=App.Placement(MARK_POS,MARK_ROT).multiply(q.Placement)
    return q


def badge(face):
    slot=cuboid(-.36,-7.88,-1.98,3.11,7.88,1.98,1.765,X)
    flat=cuboid(-.36,-7.805,-1.93,.324,7.805,1.93,1.72,X)
    flat=round_edges(flat,.28,lambda e:e.BoundBox.XMin>.322)
    bits=[]
    def stem(y,z,t=.98):
        return cuboid(.324,y-.235,z,.348,y+.235,z+t,.061,X)
    def ringlet(y):
        return drill(.324,.348,y,-.136,.821).cut(drill(.30,.38,y,-.136,.38))
    def letter(y,duo):
        a=[]
        for q in range(1+duo):
            cy=y+q*1.262
            f=drill(.324,.348,cy,.005,.849).cut(drill(.31,.37,cy,.005,.389))
            a.append(f.cut(box(.29,cy-1.,-1.32,.36,cy+1.,-.09)))
            a.append(stem(cy-.618,-.899,1.60 if q==0 else 1.01))
        a.append(stem(cy+.618,-.899))
        return fused(a)
    bits+=[letter(-5.06,1),ringlet(-1.91),letter(.018,0),ringlet(4.076)]
    bits.append(ringlet(2.009).fuse(stem(2.587,-.88,2.10)).removeSplitter())
    ink=compound(bits)
    ink.scale(1.08)
    ink.translate(V(-.324*.08,.46,0))
    cut=face.cut(badge_axis(slot))
    return cut,badge_axis(flat),badge_axis(ink)


def front_roof(body):
    body=body.cut(axial(13.61,O,Z,36.,49.))
    pegs=[]
    nose=[]
    for x,y in NECK_HOLES:
        p=V(x,y,0.)
        pegs.append(axial(2.744,p,Z,39.51,42.2))
        nose.append(axial(1.11,p,Z,36.,49.))
    body=body.multiFuse(pegs).cut(compound(nose))
    return valid(body,"upper pilot")


def chest_guard():
    blank=envelope(-1.68)
    skin=blank.cut(envelope(-.285))
    a=section([(11.51,-55.),(11.51,-33.),(31.20,-20.),(36.1,22.),(30.31,51.),
        (85.,51.),(85.,-55.)],-49.,49.)
    skin=skin.common(a)
    for sign in (1,-1):
        cut=Part.makeCylinder(9.008,21.,V(55.,sign*FRONT_LENS[1],FRONT_LENS[2]),X)
        skin=skin.cut(cut)
        skin=skin.cut(cuboid(12.31,sign*20.-4.055,-48.,31.55,sign*20.+4.055,-32.78,2.06,Z))
    skin=skin.cut(badge_axis(cuboid(-.75,-8.34,-2.45,4.3,8.34,2.45,1.95,X)))
    return valid(skin,COVER)


def underplate(s):
    anchors=DOCK_POINTS
    loft=soft_volume([(0.,5.8,10.11,1.23),(.36,5.68,9.95,1.209),
                      (1.92,5.05,9.313,1.27),(2.43,3.56,7.85,1.64),(2.51,1.08,5.46,.91)])
    loft.rotate(O,Y,90.)
    loft.translate(V(-15.4,0.,-39.91))
    rear=cuboid(-51.8,-24.36,BED,-34.06,24.36,-39.815,2.94,Z)
    rear=round_edges(rear,.646,lambda e:e.BoundBox.ZMax<BED+.001)
    pads=[]
    plinths=[loft,rear]
    for x,y in PAD_POINTS:
        a=x-7.23
        b=x+7.23
        if x>0:
            plinths.append(cuboid(a-1.36,y-3.64,BED,b+1.36,y+3.64,-39.66,2.54,Z))
        pad=cuboid(a,y-2.505,BED-1.02,b,y+2.505,BED,1.88,Z)
        pads.append(round_edges(pad,.369,lambda e:e.BoundBox.ZMax<BED-.99))
    steel=[]
    seal=[]
    sockets=[]
    for x,y in anchors:
        c=V(x,y,0.)
        head=axial(1.981,c,Z,-40.39,-39.54)
        head=round_edges(head,.179,lambda e:e.BoundBox.ZMax<-40.389)
        head=head.fuse(axial(1.08,c,Z,-39.66,-35.79))
        steel.append(head)
        tool=axial(2.375,c,Z,-43.,-35.9)
        pad=axial(2.375,c,Z,-40.27,-37.21).cut(axial(1.08,c,Z,-41.,-36.)).cut(axial(1.981,c,Z,-41.,-39.54))
        seal.append(pad)
        sockets.append(tool)
    board=s.multiFuse(plinths).cut(compound(sockets)).removeSplitter()
    return valid(board,"skids"),pads,steel,seal


def cap_core():
    cover=soft_volume([(-77.74,27.12,11.74,5.9),(-77.74,28.3,12.61,6.37),
        (-77.21,29.31,13.46,6.47),(-76.14,29.91,13.81,6.68),
        (-73.67,30.,13.87,6.7),(-66.11,30.12,14.52,6.95),
        (-46.24,29.7,16.04,6.27)])
    cover.translate(V(0.,0.,28.22))
    aperture=cuboid(-87.,-26.99,4.,-39.,26.99,35.91,4.54,X)
    cover=cover.cut(aperture)
    cover=cover.cut(envelope(-.16))
    return cover


def hood():
    a=cap_core()
    inside=cuboid(-74.74,-27.89,16.,-33.85,27.89,39.74,3.41,X)
    a=a.cut(inside)
    return valid(a,"USB cover")


def mount_hood():
    seat=soft_volume([(-77.11,28.49,11.58,6.15),(-75.71,29.5,12.54,6.48),
                      (-73.,29.94,12.94,6.66),(-60.,30.06,13.31,6.74),(-42.3,29.86,14.52,6.4)])
    seat.translate(V(0.,0.,26.51))
    core=cuboid(-77.95,-26.894,1.,-40.,26.894,35.85,4.84,X)
    seat=seat.cut(core)
    return seat


def trim_set(face,aft):
    v,tab,ink=badge(front_roof(face))
    q,feet,contacts,gaskets=underplate(aft)
    return dict(front=v,belly=q,mark=tab,ink=ink,pads=feet,posts=contacts,seals=gaskets,
                flap=hood(),optional=chest_guard())
