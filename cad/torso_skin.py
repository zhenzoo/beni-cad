from shop import Part,App,V,O,X,Y,Z,box,cylinder,ring,span,compound,section,smooth_sides,round_edges,fused
from pack_shell import curve,surface,cuboid
from torso_reference import *
from functools import lru_cache

WALL=2.10
SIDEHOLE=29.78
PANEL_GAP=.19


def profiles(m):
    a=(BASE+m,29.8,25.58,-43.04,24.1,13.45)
    b=(-24.31+.38*m,FRONT-m,SHOULDER-m,-80.76+m,33.74-m,24.55)
    c=(16.32-.22*m,FRONT-m,SHOULDER-m,-80.76+m,33.74-m,24.55)
    d=(ROOF-m,33.1,24.55,-37.38,23.64-m*.23,14.05)
    lower=[a,
           (BASE+m,35.8,29.,-49.55,26.5,15.91),
           (BASE+m,39.52,31.62,-53.96,27.55,17.6),
           (-34.71+.93*m,55.1-m*.25,38.45-m*.82,-69.01+m*.2,30.58-m*.83,21.65),
           (-30.47+.79*m,FRONT-m,SHOULDER-m,-80.76+m,33.74-m,24.55),
           (-27.69+.49*m,FRONT-m,SHOULDER-m,-80.76+m,33.74-m,24.55),b]
    upper=[c,
           (19.05-.17*m,FRONT-m,SHOULDER-m,-80.76+m,33.74-m,24.55),
           (22.41-.16*m,FRONT-m,SHOULDER-m,-80.76+m,33.74-m,24.55),
           (29.03-.48*m,56.73-.66*m,35.75-m*.85,-60.31+m,31.54-m*.81,22.21),
           (ROOF-m,41.,28.8,-44.62,26.09-.49*m,16.01),
           (ROOF-m,36.62,26.37,-40.78,24.72-.33*m,15.11),d]
    return [lower,[b,c],upper]


def xy(p):
    z,x,w,end,t,f=p
    f+=.044*(x-33.)+.24*(w-41.4) if x>66. else .038*(x-33.)
    dx=14.+.31*(x-33.)
    u=x-dx
    v=-19.
    right=[[(x,f),(x,f+.29*(w-f)),(x,f+.645*(w-f)),(u+dx*.708,w),(u+dx*.38,w),(u,w)],
           [(u,w),(v,w)],
           [(v,w),(v+.23*(end-v),w),(v+.445*(end-v),w),(end+.03*(v-end),t+.55*(w-t)),(end,t+.28*(w-t)),(end,t)]]
    if u<=v or t>=w or w<=f:raise ValueError(p)
    neg=[[(xx,-yy) for xx,yy in q[::-1]] for q in reversed(right)]
    return [[(xx,yy,z) for xx,yy in segment] for segment in [[(x,-f),(x,f)],*right,[(end,t),(end,-t)],*neg]]


def envelope(m=0.):
    bands=profiles(m)
    faces=[Part.Face(Part.Wire([curve(segment) for segment in xy(p)])) for p in (bands[0][0],bands[-1][-1])]
    for piece in bands:
        nets=zip(*(xy(p) for p in piece))
        for net in nets:faces.append(surface(net))
    sh=Part.makeShell(faces)
    if not sh.isClosed():raise ValueError("Profile is not closed")
    solid=Part.makeSolid(sh)
    if solid.Volume<0:solid.reverse()
    if not solid.isValid():raise ValueError("Invalid shoulder blend")
    return solid


def shell_bands():
    outer=envelope()
    inner=envelope(WALL)
    return outer.cut(inner)


def panel_tool(offset):
    pts=[(-104.,16.91+offset),(-41.,16.91+offset),(-32.38,17.21+offset),(-10.62+offset,10.74+offset),
         (-10.62+offset,-60.),(-104.,-60.)]
    p=section(pts,-56.,56.)
    return round_edges(p,2.3,lambda e:e.BoundBox.YLength>110. and e.CenterOfMass.x>-40. and e.CenterOfMass.z>1.)


def pan_tool(offset):
    n=-14.99+offset
    k=-22.08+offset
    pts=[(-70.,-23.+offset),(-17.,-23.+offset),(24.1,n),(33.5+offset,n),
         (35.93+offset,-16.96+offset),(36.36+offset,k),(55.71,k),
         (60.72,-25.58+offset),(87.,-25.58+offset),(87.,-70.),(-70.,-70.)]
    p=section(pts,-63.,63.)
    return round_edges(p,1.81,lambda e:e.BoundBox.YLength>122. and 29.<e.CenterOfMass.x<64.)


def hip_tool():
    return cylinder(0.,0.,SIDEHOLE,-62.,62.)


def bay_hole():
    return cuboid(-109.,-31.39,-42.1,BAY_WALL+.235,31.39,35.84,1.93,X)


def pocket():
    return cuboid(-90.,-56.,BAT_Z-16.47,-61.97,56.,BAT_Z+16.47,2.31,Y)


def port_cuts(s):
    return s.cut(bay_hole()).cut(pocket())


def camera_sleeve():
    p=V(60.32,0.,0.)
    segments=[[(60.32,0.,0.),(60.32,9.05,0.)],
              [(60.32,9.05,0.),(62.62,8.97,0.),(67.6,8.74,0.),(70.53,8.49,0.),
              (71.65,8.39,0.),(TIP,8.12,0.),(TIP,7.01,0.)],
              [(TIP,7.01,0.),(TIP,0.,0.)],[(TIP,0.,0.),tuple(p)]]
    body=Part.Face(Part.Wire([curve(q) for q in segments])).revolve(O,X,360.)
    body.translate(V(0.,FRONT_LENS[1],FRONT_LENS[2]))
    return body


def lens_access(part):
    opt=FRONT_LENS
    inner=Part.makeCylinder(6.18,29.1,V(45.31,opt[1],opt[2]),X)
    seat=Part.makeCylinder(6.588,1.685,V(TIP-1.38,opt[1],opt[2]),X)
    bored=Part.makeCylinder(6.83,18.,V(42.24,opt[1],opt[2]),X)
    collar=camera_sleeve()
    for side in [1,-1]:
        pod=collar if side>0 else collar.mirror(O,Y)
        part=part.fuse(pod)
        for tool in (inner,seat,bored):part=part.cut(tool if side>0 else tool.mirror(O,Y))
    return part


def valid(shape,name,expected=1):
    if shape.isNull() or not shape.isValid() or len(shape.Solids)!=expected:
        raise ValueError((name,"solids",len(shape.Solids),"valid",shape.isValid(),"volumes",[s.Volume for s in shape.Solids]))
    return shape


def panels(progress=lambda *args:None):
    raw=valid(shell_bands(),"torso")
    progress("skin",raw)
    naked=port_cuts(raw.cut(hip_tool()))
    progress("bay",naked)
    gap=PANEL_GAP*.5
    tray=naked.common(panel_tool(-gap).fuse(pan_tool(-gap)))
    progress("tray",tray)
    nose=naked.cut(panel_tool(gap)).cut(pan_tool(gap))
    progress("upper",nose)
    nose=lens_access(nose)
    progress("optics",nose)
    return valid(nose,"front"),valid(tray,"belly")
