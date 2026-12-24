from dataclasses import replace
from functools import lru_cache
from math import dist
from camera_relay import Step, View, route, ease, reveal, monotone
from assembly_sources import WORK, get

STORY = WORK / "ears03" / "story"
OUTER = get(STORY.parent / "aperture.json")["units"]
PORT = tuple(OUTER[0]["outer_mm"])
MEMBRANE = tuple(OUTER[0]["diaphragm_mm"])
PLATE = View(-90.,0.,(49.51,0.,68.75),22.15,1210.,526.,162.)
SENSOR = View(0.,0.,(40.461,0.,68.75),14.6,1206.,536.,125.)
ISP = View(-9.,54.,(-11.5,.32,68.2),24.1,1176.,495.,127.)
CPU = View(15.,46.,(-7.24,1.38,83.),33.7,1185.,486.,112.)
ARRAY = View(0.,77.,(5.8,0.,91.),126.*1080./779.,1202.,449.5,205.*779./1080.)
MIC = View(0.,3.,(21.44,27.75,95.6),12.35,1183.,533.,158.)
SENSE = View(0.,.5,(21.445,27.36,91.998),2.14,1187.,536.,156.)
RETURN = View(1.,74.,(8.,0.,86.),141.,1174.,535.,122.)
LOW = View(-34.,-49.,(10.,0.,67.),117.,1178.,536.,103.)
LIGHTS = {
    "face":(-1.01,42.,1.61,.86,.978,.52,0.,.69,.32,.57),
    "slot":(-1.02,63.,-1.292,-.61,1.45,-.12,0.,.74,.56,1.72),
    "glass":(-.442,76.,-.04,.91,.815,.611,0.,.582,.316,1.41),
    "side":(-1.186,14.,1.78,-.94,1.426,.48,0.,.689,.606,1.41),
    "sensor":(-.896,28.,1.621,.73,.855,.549,0.,.684,.197,.46),
    "board":(-.856,54.,.28,1.04,1.36,-.124,0.,.783,.606,1.41),
    "top":(-.92,64.,1.43,-.52,1.33,.035,.121,.851,.771,1.91),
    "mic":(-.536,64.,1.43,-.52,1.33,.035,.121,.851,.771,1.91),
    "section":(-.678,78.,1.69,.71,1.22,.273,.221,.799,.771,1.91),
    "voice":(-.437,101.,1.311,-.166,-.13,.287,.129,.687,.609,1.301),
    "motor":(-.648,61.,.57,-1.28,1.04,-.063,0.,.499,.52,1.41)}


@lru_cache(None)
def record(f):
    return get(STORY/"shots"/f"{f:04}.json")


def old(f):
    return View(**record(f)["view"])


@lru_cache(None)
def passes():
    seq = []
    def motion(name, n, start, end, middle, layers, light, angle=0., final=False):
        keys = [(0,start), *middle, (n,end)]
        for j in range(1,n+int(final)):
            sides,w = reveal(layers,j)
            names,weight = reveal(light,j)
            fill = tuple(x+(y-x)*weight for x,y in zip(LIGHTS[names[0]],LIGHTS[names[-1]]))
            yaw = angle(j) if callable(angle) else angle
            seq.append(Step(name,j,float(j),route(j,keys),sides,w,yaw,0.,fill))
    motion("slot",72,old(71),old(72),[
        (23, View(9.,14.,(6.,0.,76.),151.,1162.,528.,90.)),
        (47, View(106.,10.,(2.,0.,74.),154.,1139.,525.,96.))],
        ("shell",),("face",(24,54,"slot")),lambda j:-23.1*(1.-ease(j,1,51)))
    motion("front",79,old(98),old(185),[
        (23,View(149.,-8.,(-10.,1.,73.),142.,1153.,543.,104.)),
        (47,View(71.,11.,(8.,0.,75.),141.,1195.,527.,97.)),
        (67,View(4.,7.,(18.,0.,73.),109.,1211.,537.,109.))],
        ("shell",),("slot",(24,62,"face")))
    motion("glass",40,old(218),old(219),[
        (18,View(-12.,5.,(51.,0.,68.6),26.,1099.,545.,123.))],
        ("shell",(6,24,"lens"),(25,38,"elements")),("face",(8,35,"glass")))
    motion("light",38,old(281),PLATE,[
        (14,View(-84.,2.,(49.,0.,68.68),26.7,1184.,530.,144.))],
        ("elements",(1,14,"lens"),(16,34,"cut")),("glass",(3,31,"side")),final=True)
    motion("sensor",48,PLATE,SENSOR,[
        (15,View(-87.,3.,(45.,0.,68.75),28.,1196.,532.,134.)),
        (34,View(-17.,5.,(40.5,0.,68.75),26.,1186.,529.,117.))],
        ("cut",(1,19,"pixel")),("side",(3,32,"sensor")),final=True)
    motion("chip",85,SENSOR,ISP,[
        (19,View(-20.,12.,(40.,0.,68.75),36.,1172.,535.,107.)),
        (38,View(-74.,31.,(26.,0.,67.),68.,1173.,541.,85.)),
        (53,View(-72.,48.,(6.,0.,66.),74.,1192.,521.,87.)),
        (69,View(-23.,61.,(-8.,0.,66.),49.,1182.,521.,109.))],
        ("pixel",(16,32,"image"),(53,68,"isp")),("sensor",(12,56,"board")),final=True)
    motion("stack",69,ISP,CPU,[
        (20,View(-17.,32.,(-9.,0.,67.),57.,1147.,541.,105.)),
        (34,View(-30.,10.,(-10.,0.,73.),67.,1182.,532.,93.)),
        (51,View(-2.,31.,(-8.,0.,81.),52.,1186.,526.,104.))],
        ("isp",(15,28,"bridge"),(41,57,"cpu")),("board",),final=True)
    motion("skin",64,CPU,ARRAY,[
        (18,View(5.,56.,(-7.,0.,82.),66.,1180.,542.,106.)),
        (40,View(-8.,59.,(5.,0.,78.),148.,1187.,529.,107.))],
        ("cpu",(8,21,"whole"),(25,45,"shell"),(50,62,"array")),("board",(24,49,"top")),final=True)
    motion("hole",84,ARRAY,old(591),[
        (17, View(3.,74.,(12.,9.,89.),124.,1168.,512.,112.)),
        (40, View(6.,72.,(21.,27.,97.),25.,1168.,530.,110.)),
        (52, View(3.,71.,PORT,9.4,1191.,535.,128.)),
        (67, View(-2.,65.,(21.44,27.75,97.6),10.1,1192.,530.,121.))],
        ("array",(56,74,"mic")),("top",(49,80,"mic")))
    motion("tube",40,old(591),MIC,[
        (15, View(-6.,24.,(21.44,27.68,95.6),14.5,1163.,531.,129.))],
        ("mic",(7,29,"bore")),("mic",(8,34,"section")),final=True)
    motion("membrane",50,MIC,SENSE,[
        (15,View(0.,1.,(21.445,27.69,94.4),9.7,1184.,527.,151.)),
        (32,View(0.,.6,(21.445,27.52,92.57),4.01,1185.,510.,155.))],
        ("bore",),("section",),final=True)
    motion("surface",79,SENSE,RETURN,[
        (21,View(0.,1.,(21.445,27.66,94.6),9.4,1185.,542.,149.)),
        (37,View(-7.,20.,(21.44,27.75,95.6),15.61,1172.,528.,140.)),
        (53,View(-11.,64.,(21.44,27.75,98.),27.5,1174.,524.,109.))],
        ("bore",(25,39,"mic"),(43,60,"shell")),("section",(30,65,"face")),final=True)
    motion("speaker",82,RETURN,old(683),[
        (25,View(-34.,31.,(6.,0.,72.),137.,1175.,538.,101.)),
        (46,LOW),
        (64,View(-24.,-54.,(30.5,0.,58.),46.,1183.,533.,106.))],
        ("shell",(63,79,"voice")),("face",(48,72,"voice")))
    motion("yaw",80,old(683),old(721),[
        (19, View(-21.,-48.,(30.,0.,58.),50.,1160.,539.,113.)),
        (37, View(-28.,-46.,(1.,0.,62.),114.,1176.,526.,95.)),
        (56, View(-24.,-11.,(0.,0.,56.),92.,1183.,534.,100.))],
        ("voice",(3,22,"shell"),(43,62,"motor")),("voice",(15,35,"face"),(44,74,"motor")),
        lambda j:-10.*ease(j,16,44))
    motion("close",56,old(790),old(791),[
        (20,View(-11.,24.,(0.,0.,58.),99.,1193.,566.,108.)),
        (39,View(13.,12.,(7.,0.,72.),124.,1155.,539.,101.))],
        ("motor",(9,34,"shell")),("motor",(8,33,"face")),-14.2)
    return tuple(seq)


def verify():
    from math import hypot
    stations = {}
    for s in passes():
        stations.setdefault(s.name,[]).append(s)
        if s.name == "hole" and 37<=s.j<=67:
            x,y = s.view.project(PORT)
            if not (1045<x<1340 and 315<y<605):
                raise ValueError(("inlet aim",s.j,x,y))
        if s.name == "membrane" and s.j>=32:
            x,y = s.view.project(MEMBRANE)
            if not (965<x<1570 and 390<y<920):
                raise ValueError(("MEMS",s.j,x,y))
        if len(s.faces)>2 or not 0<=s.weight<=1:
            raise ValueError("layers")
    for key, group in stations.items():
        for a,b in zip(group,group[1:]):
            va,vb = a.view,b.view
            spin = abs(va.az-vb.az)
            travel = dist(va.target,vb.target)/min(va.height_mm,vb.height_mm)
            if spin>6.1 or abs(va.elevation-vb.elevation)>5.1 or abs(va.height_mm/vb.height_mm-1.)>.151 or travel>.079:
                raise ValueError((key,b.j,spin,travel,va.height_mm/vb.height_mm))
    if len(OUTER)!=3 or abs(dist(PORT,MEMBRANE)-OUTER[0]["depth_mm"])>.00001:
        raise ValueError("acoustic axis")
    if abs(dist(OUTER[0]["outer_mm"],OUTER[1]["outer_mm"])-55.5)>.003:
        raise ValueError("pair spacing")
    return {k:len(g) for k,g in stations.items()}
