from dataclasses import dataclass
from torso_skin import *
from hip_input import BASE_POINTS
from shop import polar
from datum_board import PDB_X,PDB_T,PDB_BACK,PDB_MOUNTS

PILOT=27.82
LINK_BOTTOM=-32.62
BUSH_BORE=26.0
BUSH_EDGE=42.5
DEPTH=35.50
ANCHOR=33.92
SHEAVE=36.25
FRONT_SHELL="Front_Torso_Shell"
REAR_SHELL="Rear_Service_Cover"
BELLY="Rear_Service_Cover"
BACKBONE="Main_Structural_Frame"
BRACKET="Central_Hip_Motor_Bracket"
RECEIVER="PDB_Cradle"
PDB="PDB_Carrier_Board"
BAY="Battery_Bay_Housing"
BOSS_R=2.77


def vtuple(v):
    return tuple(round(q,5) for q in v)


def axial(r,p,axis,a,b):
    if b<=a:raise ValueError((r,p,a,b))
    return Part.makeCylinder(r,b-a,p+a*axis,axis)


def turn_key(d,inside,outside,lobes=6):
    points=[]
    for n in range(lobes*6):
        t=math.tau*n/(lobes*6.)
        r=d*(.364+.049*math.cos(lobes*t))
        points.append(V(r*math.cos(t),inside,r*math.sin(t)))
    c=Part.BSplineCurve()
    c.interpolate(Points=points,PeriodicFlag=True)
    return Part.Face(Part.Wire(c.toShape())).extrude(V(0.,outside-inside,0.))


def button_screw(d,l,hr,ht):
    shaft=cylinder(0.,0.,d*.49,-l,.045)
    shaft=shaft.makeChamfer(.135,[e for e in shaft.Edges if e.BoundBox.YMax<-l+.001])
    face=cylinder(0.,0.,hr,0,ht)
    face=round_edges(face,ht*.37,lambda e:e.BoundBox.YMin>ht-.001)
    face=round_edges(face,.068,lambda e:e.BoundBox.YMax<.001)
    tip=turn_key(d,ht*.36,ht+.25)
    return shaft.fuse(face).cut(tip).removeSplitter()


@dataclass(frozen=True)
class Screw:
    label:str
    piece:str
    seat:tuple
    direction:tuple
    length:float
    grip:float
    diameter:float=2.
    radius:float=1.82
    height:float=1.30
    receiver:str=BACKBONE
    exposed:bool=True

    def segment(self,r,a,b):
        return axial(r,V(*self.seat),V(*self.direction),a,b)

    def pilot(self):
        return self.segment(self.diameter*.502,-self.length-.21,-self.grip+.64)

    def bore(self):
        return self.segment(self.diameter*.5+.14,-self.grip-.24,.12).fuse(self.segment(self.radius+.25,0.,9.))

    def driver(self):
        return self.segment(.76*self.diameter,self.height+.06,35.)

    def boss(self):
        return self.segment(BOSS_R,-self.grip,.003)

    def part(self):
        q=button_screw(self.diameter,self.length,self.radius,self.height)
        q.Placement=App.Placement(V(*self.seat),App.Rotation(Y,V(*self.direction)))
        return q

    def report(self):
        return dict(seat=self.seat,axis=self.direction,diameter=self.diameter,length=self.length,
            head_d=2*self.radius,head_h=self.height,drive="six lobe",clearance_d=self.diameter+.28,
            thread_pitch=.45 if self.diameter==2.5 else .4,thread_type="metric major envelope",
            nominal_engagement=self.length-self.grip,grip=self.grip,secured=self.piece,
            tap=self.receiver,body_inferred=True)


def frame_mounts():
    studs=[]
    for j,(x,y) in enumerate(BASE_POINTS):
        studs.append(Screw("Motor_Deck_"+str(j+1),BRACKET,(x,y,-25.4),(0,0,1),6.,3.6,2.5,2.619,1.65,exposed=False))
    for sign,side in [(1,"Left"),(-1,"Right")]:
        for k,(x,y,seat,stop,shell,l) in enumerate([
            (52.67,12.25,-33.81,-32.03,BELLY,4.5),
            (38.96,32.98,-34.79,-32.36,BELLY,5.),
            (-17.88,32.62,-35.76,LINK_BOTTOM,REAR_SHELL,6.),
            (-22.15,17.,-38.48,LINK_BOTTOM,REAR_SHELL,8.)]):
            studs.append(Screw(f"Base_{k+1}_{side}",shell,(x,y*sign,seat),(0,0,-1),l,stop-seat))
        for k,(x,z) in enumerate(FLANK_STUDS):
            seat=39.71 if k==0 else 39.59
            studs.append(Screw(("Front" if k==0 else "Rear")+"_Side_"+side,
                BELLY if k==0 else REAR_SHELL,(x,sign*seat,z),(0,sign,0),6.,seat-36.95))
    return studs


def barrel():
    f=ring(0,0,PILOT-.005,24.82,ANCHOR,SHEAVE)
    cap=ring(0,0,COLLAR_RADIUS-.135,24.82,SHEAVE,43.05)
    s=f.fuse(cap).cut(cylinder(0,0,BUSH_BORE,DEPTH,45.)).removeSplitter()
    return round_edges(s,.12,lambda e:e.BoundBox.YMin>43.047 and e.BoundBox.XLength>57.)


def shoulder():
    race=ring(0,0,COLLAR_RADIUS-.18,22.31,43.05,45.56)
    race=round_edges(race,.671,lambda e:e.BoundBox.YMin>45.55 and e.BoundBox.XLength>57.)
    race=round_edges(race,.2,lambda e:e.BoundBox.YMin>45.55 and e.BoundBox.XLength<46.)
    return race


def washer():
    return ring(0,0,25.95,24.57,42.50,43.05)


def outrigger():
    c=cylinder(0,0,29.54,ANCHOR,SHEAVE)
    e=cuboid(-21.42,ANCHOR,-31.81,29.9,SHEAVE,-18.13,2.15,Y)
    legs=[span((0.,0.),(x,z),29.36,3.32,ANCHOR,SHEAVE) for x,z in FLANK_STUDS]
    socket=[cylinder(x,z,3.32,33.38,36.95) for x,z in FLANK_STUDS]
    part=fused([c,e,*legs,*socket])
    part=part.cut(cylinder(0.,0.,PILOT,33.27,SHEAVE+.88))
    for x,z,r in [(23.84,-25.05,3.45),(-16.38,-27.56,1.56)]:
        part=part.cut(cylinder(x,z,r,33.45,37.1))
    return part


def subframe():
    plate=cuboid(-29.18,-34.52,LINK_BOTTOM,32.07,34.52,-29.75,2.46,Z)
    rim=cuboid(29.42,-22.28,-32.03,55.5,22.28,-29.,2.4,Z)
    a=outrigger()
    leaf=cuboid(22.21,21.23,-32.36,42.63,34.38,-29.26,2.91,Z)
    v=cuboid(30.15,22.98,-32.36,41.75,35.15,-29.21,2.21,Z)
    tab=Part.makeCylinder(2.56,3.,V(38.96,32.98,-32.36))
    beam=fused([leaf,v,tab])
    support=fused([plate,rim,beam,beam.mirror(O,Y),a,a.mirror(O,Y)])
    for x0,x1,y0,y1 in [(-24.5,-9.1,-11,11),(-11.5,9.8,14,29.25),(-11.5,9.8,-29.25,-14),
                       (-5.,11.,-11.,11.),(14.78,28.,-27.6,-3.1),(14.78,28.,3.1,27.6),
                       (37.82,48.12,-17.42,17.42)]:
        support=support.cut(cuboid(x0,y0,-33.,x1,y1,-28.,2.26,Z))
    for ss in frame_mounts():
        support=support.cut(ss.pilot())
    return valid(support.removeSplitter(),BACKBONE)


def board_mounts():
    bolts=[]
    for k,(y,z) in enumerate(PDB_MOUNTS):
        bolts.append(Screw(f"PDB_{k+1}",PDB,(PDB_BACK-.24,y,z),(-1,0,0),5.,PDB_T+.24,
                    2.,2.35,1.38,"PDB_Insert_"+str(k+1),False))
    for k,(y,z) in enumerate([(y,BAT_Z+zs) for y in (-27.,27.) for zs in (-24.87,24.87)]):
        bolts.append(Screw("Dock_"+str(k+1),BAY,(REAR+49.,y,z),(-1,0,0),8.,4.04,2.,1.9,1.32,
                    "Dock_Insert_"+str(k+1),False))
    return bolts


def ring_insert(length):
    p=cylinder(0,0,1.59,0.,length)
    p=p.cut(cylinder(0.,0.,1.004,-.23,length+.19))
    for y in (.74,length-.94):
        p=p.cut(ring(0.,0.,1.65,1.418,y,y+.28))
    p.rotate(O,Z,-90)
    return p


def bracket_posts():
    side=cuboid(-39.82,31.14,-29.49,-29.08,33.28,25.27,.98,Y)
    strips=[side,side.mirror(O,Y)]
    base=cuboid(-32.76,-32.11,-32.31,-29.,32.11,-28.39,.78,X)
    strips+=[base]
    for y,z in PDB_MOUNTS:
        if z>0:
            st=span((abs(y),z),(32.15,22.6),3.28,1.128,-32.485,-28.97)
            st.rotate(O,Z,-90)
            strips.append(st if y<0 else st.mirror(O,Y))
        else:
            st=span((-y,z),(0.,-29.7),3.31,1.295,-32.455,-28.97)
            st.rotate(O,Z,-90)
            strips.append(st)
    posts=[]
    inserts=[]
    for k,s in enumerate(board_mounts()):
        b=V(*s.seat)+X*s.grip
        t=4.02 if k<3 else 4.32
        posts.append(axial(3.129,b,X,0.,t+.055))
        obj=ring_insert(t)
        obj.translate(b)
        inserts.append(obj)
        if k>=3:
            delta=1 if b.y>0 else -1
            f=span((-b.y,b.z),(-delta*32.21,b.z),3.05,1.015,b.x+.55,b.x+t)
            f.rotate(O,Z,-90)
            strips.append(f)
    structure=fused(strips+posts)
    for k,ss in enumerate(board_mounts()):
        v=V(*ss.seat)+X*ss.grip
        structure=structure.cut(axial(1.59,v,X,-.15,4.56))
    structure=structure.cut(cuboid(-29.18,-34.52,LINK_BOTTOM,32.07,34.52,-29.75,2.46,Z))
    return valid(structure.removeSplitter(),RECEIVER),inserts


def pierce(shape,group):
    pins=[s for s in frame_mounts() if s.piece==group]
    pads=[s.boss() for s in pins]
    v=shape.multiFuse(pads)
    v=v.cut(compound([s.bore() for s in pins]))
    return valid(v.removeSplitter(),group)


def fit_skin(parts,cb=lambda *args:None):
    face,aft=parts
    aft=pierce(aft,REAR_SHELL)
    cb("tray",aft)
    return face,aft
