from torso_reference import REAR_REFERENCE,CONTACT_PITCH,CONTACT,BAT_Z

SCALE=(637.-465.)/(8*CONTACT_PITCH)
ORIGIN=(551.,295.+(BAT_Z+CONTACT)*SCALE)
MOUNT_PIXELS=[(351,375),(753,375),(552,855)]
PCB_PIXELS=[
    (310,296),(355,296),(355,316),(374,339),(407,339),(424,316),(424,275),
    (680,275),(680,316),(697,339),(730,339),(749,316),(749,296),(795,296),
    (800,423),(853,423),(856,715),(870,743),(874,933),(790,933),(780,896),
    (228,896),(232,721),(244,699),(249,424),(308,424)]
PORT_PIXELS={"L-HIP":(270,538),"L-KNEE":(270,617),"GIM":(836,551),"R-HIP":(836,630),"R-KNEE":(836,708)}
PIN_PIXELS=[(465+i*21.5,295) for i in range(9)]


def yz(point):
    x,y=point
    return (ORIGIN[0]-x)/SCALE,(ORIGIN[1]-y)/SCALE


PDB_MOUNTS=[yz(p) for p in MOUNT_PIXELS]
PDB_CONTOUR=[yz(p) for p in PCB_PIXELS]
PDB_MIN=tuple(min(q) for q in zip(*PDB_CONTOUR))
PDB_MAX=tuple(max(q) for q in zip(*PDB_CONTOUR))
PDB_W=PDB_MAX[0]-PDB_MIN[0]
PDB_H=PDB_MAX[1]-PDB_MIN[1]
PDB_Z_CENTER=(PDB_MAX[1]+PDB_MIN[1])*.5
PDB_T=1.2
PDB_X=-32.76
PDB_BACK=PDB_X-PDB_T
PDB_PIN_YZ=[yz(q) for q in PIN_PIXELS]
PDB_PORTS={k:yz(q) for k,q in PORT_PIXELS.items()}


def rear_laminate():
    import FreeCAD as App
    import Part
    poly=[App.Vector(PDB_X-PDB_T,y,z) for y,z in PDB_CONTOUR]
    board=Part.Face(Part.makePolygon(poly+[poly[0]])).extrude(App.Vector(PDB_T,0,0))
    edges=[e for e in board.Edges if e.BoundBox.XLength>PDB_T-.001]
    board=board.makeFillet(.45,edges)
    for y,z in PDB_MOUNTS:
        bore=Part.makeCylinder(1.20,PDB_T+.4,App.Vector(PDB_X-PDB_T-.20,y,z),App.Vector(1,0,0))
        board=board.cut(bore)
    return board
