from pack_bus import *
from params import MATERIALS


CELL_REF="Mondo I0982A outer limits, Molicel P22S envelope, CPSC Lee p.82, Purdue MTI CT 3502"
CELL_NOTE="Candidate 18650 architecture. No OEM cell identification, electrolyte chemistry, vent actuation or certification implied."


def lathe(profile):
    pts=[V(x,0,z) for x,z in profile]
    return Part.Face(Part.makePolygon(pts+[pts[0]])).revolve(O,Z,360)


def disk(r,a,b,x=0.,y=0.):
    return Part.makeCylinder(r,b-a,V(x,y,a),Z)


def washer(r,R,z0,z1):
    return disk(R,z0,z1).cut(disk(r,z0-.12,z1+.12))


def ventcap():
    cap=lathe([(0.,32.6),(3.62,32.6),(4.44,32.01),(7.58,32.01),(7.58,31.80),
                (4.33,31.80),(3.48,32.39),(0.,32.39)])
    holes=[]
    for j in range(4):
        a=math.radians(45+90*j)
        q=washer(4.83,6.09,31.61,32.17)
        p=lambda w:(8.*cos(w),8.*sin(w))
        tri=extrude_xy([(0.,0.),p(a-.243),p(a+.243)],31.6,32.21)
        s=q.common(tri)
        s=round_edges(s,.323,lambda e:e.BoundBox.ZLength>.31)
        holes.append(s)
    return cap.cut(compound(holes))


def rupture():
    s=lathe([(0.,30.11),(2.82,30.11),(4.38,30.97),(7.65,30.97),(7.65,30.76),(4.45,30.76),
             (2.89,29.91),(0.,29.91)])
    score=lathe([(4.84,31.12),(5.22,31.12),(5.03,30.88)])
    return s.cut(score)


def barrel():
    profile=[(0.,-32.6),(8.62,-32.6),(8.97,-32.41),(9.17,-32.08),(9.17,28.67),(8.58,29.31),
        (8.58,29.79),(9.17,30.16),(9.17,31.68),(8.81,32.10),(7.86,32.10),(7.86,31.88),
        (8.69,31.88),(8.94,31.58),(8.94,30.27),(8.35,29.9),(8.35,29.22),(8.94,28.58),
        (8.94,-31.96),(8.78,-32.19),(8.56,-32.35),(0.,-32.35)]
    return lathe(profile)


def wrap():
    profile=[(9.30,-32.06),(9.30,31.76),(8.88,32.23),(7.73,32.23),(7.73,32.10),
      (8.81,32.10),(9.17,31.68),(9.17,-32.08),(8.97,-32.41),(9.06,-32.50)]
    return lathe(profile)


def seal():
    return lathe([(6.01,30.22),(8.35,30.22),(8.77,30.48),(8.77,31.54),(8.49,31.88),
                (7.86,31.88),(7.86,32.1),(7.58,32.1),(7.58,31.8),(7.21,31.8),(7.21,31.17),
                (7.65,31.17),(7.65,30.76),(6.01,30.76)])


def pieces():
    yield "Can",barrel(),"负极拉深钢壳","NI_STEEL","拉深、缩颈、镀镍与卷边",["Bottom","Gasket"]
    yield "Core",washer(1.03,8.75,-32.06,28.16),"含吸附电解液卷芯","LIION_CELL","卷绕极片与隔膜，内部吸液等效体",["Jacket","Bottom","Top"]
    yield "Jacket",washer(8.75,8.94,-31.95,28.16),"卷芯外绝缘套","CELL_PP","隔膜包覆",["Can","Core"]
    yield "Bottom",washer(1.62,8.55,-32.35,-32.06),"底部绝缘片","CELL_PP","开孔垫片隔开壳底",["Core","Can"]
    yield "BottomTab",disk(1.56,-32.35,-32.06),"负极引出片焊区","CU_ED","穿绝缘片开口接触壳底",["Can","Core"]
    yield "Top",washer(1.46,8.94,28.16,28.46),"顶部绝缘片","CELL_PP","环面定位",["Core","Can"]
    yield "Tab",lathe([(0.,28.16),(1.34,28.16),(1.34,28.46),(2.67,28.46),(2.67,28.57),
                        (1.1,28.57),(1.1,29.57),(0.,29.57)]),"正极集流耳焊区","AL_CURRENT","端部焊接",["Core","Disc"]
    yield "Disc",disk(3.01,29.57,29.91),"断流接触盘","NI_STEEL","中心焊接",["Burst","Tab"]
    yield "Burst",rupture(),"泄压刻痕片","NI_STEEL","环向预制刻痕，外缘夹紧",["Disc","Gasket","Spacer"]
    yield "Spacer",washer(6.4,7.19,30.97,31.8),"封口导电压圈","NI_STEEL","正极盖板下压合",["Burst","Cap"]
    yield "Cap",ventcap(),"正极开窗盖","NI_STEEL","环压封口，四处排气开口",["Gasket","Spacer"]
    yield "Gasket",seal(),"封口绝缘圈","CELL_PP","钢壳口部卷封",["Can","Cap","Burst"]
    yield "Wrap",wrap(),"蓝色绝缘套膜","PET_SKIN","热缩包覆，正极端包边",["Can","Collar"]
    yield "Collar",washer(6.55,8.84,32.23,32.48),"正极绝缘环","INSULATOR_GREEN","模切后与套膜粘合",["Wrap"]


def cells(b):
    common=list(pieces())
    for i,(x,y,s) in enumerate(CELLS):
        prefix=f"Cell_{i+1}_"
        for name,part,title,mat,method,contacts in common:
            a=part.copy()
            if s<0:a.rotate(O,X,180.)
            a.translate(V(x,y,0))
            b.put(prefix+name,a,f"{i+1} 号电芯 · "+title,mat,method,[prefix+k for k in contacts],
                  "sealed_cell",evidence=CELL_REF,scope=CELL_NOTE,detail=dict(size="18650",positive_end=s,axis=[x,y],diameter=18.6,height=65.2))
