from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from field_studio import card_move

def design(name,f,n):
    p=f/(n-1.)
    lift=0.
    fan=0.
    yaw=0.
    slip=0.
    if name=="isp":
        v=curve(f,(0,(-125.,22.,32.,0.,177.,43.,114.,1145.,566.)),
            (11,(-110.,33.,25.,0.,177.5,44.,112.,1180.,571.)),
            (29,(-57.,63.,4.,0.,178.,46.,91.,1206.,544.)),
            (47,(-50.,67.,2.,0.,179.,28.,91.,1196.,537.)))
    elif name=="x5":
        v=curve(f,(0,(-162.,14.,-10.,4.,186.,48.,121.,1166.,572.)),
            (13,(-157.,21.,-6.,3.,187.,48.,121.,1166.,564.)),
            (31,(-104.,59.,6.,1.31,194.,64.,103.,1210.,559.)),
            (45,(-87.,67.,6.,1.31,194.61,39.,108.,1210.,540.)),
            (53,(-86.,68.,6.,1.31,194.72,35.,111.,1210.,539.)))
        lift=54.*ease(f,7.,28.)
        fan=f*math.pi/14.
    elif name=="keep":
        v=curve(f,(0,(164.,3.,-11.,1.,182.,101.,106.,1111.,539.)),
            (9,(158.,-5.,-21.,2.,181.5,75.,116.,1118.,537.)),
            (22,(139.,-23.,-32.23,0.,179.7,44.,128.,1129.,540.)),
            (41,(136.,-24.,-41.74,1.64,179.37,37.6,135.,1115.,540.)))
        slip=96.+59.*p
    elif name=="yaw":
        v=curve(f,(0,(-11.,28.,13.66,0.,150.,69.,101.,1218.,532.)),
            (11,(-17.,40.,13.66,0.,155.,57.,106.,1198.,538.)),
            (27,(-35.,62.,13.66,0.,161.,48.,122.,1203.,533.)),
            (41,(-48.,66.,13.66,0.,161.,47.,124.,1198.,537.)))
        yaw=math.radians(-15.+59.*ease(f,0.,16.)-88.*ease(f,17.,39.))
    else:raise ValueError(name)
    return dict(view=v.__dict__,pan=yaw,lift=lift,fan=fan,slip=slip)

def render_scene(a):
    shots=batch(a,design)
    stage=Stage(a)
    body=stage.visible_body()
    sensor=stage.include("PCB_Sensor_","Head_Flex_Image")
    isp=stage.include("PCB_ISP_")
    cpu=stage.include("PCB_CPU_")
    sink=stage.include("Head_X5")
    pair=stage.include("Head_Flex_Bridge","Head_ISP","Head_Fan","PCB_Fan_")|cpu|isp|sensor
    microphones=stage.include("PCB_Mic","Head_Flex_Mic","Head_Mic1_","Head_Mic2_","Head_Mic3_")
    card=stage.include("Head_MicroSD_")
    yaw=stage.include("PCB_Yaw_","PCB_Encoder_","Head_Yaw_Winding","Head_Yaw_Stator","Head_Yaw_Insulation","Head_Yaw_Magnet","Head_Yaw_Wire","Head_Yaw_Sleeve","Head_Yaw_PCB_Bolts","Head_Yaw_Standoff","Head_Yaw_Bearing1_","Head_Yaw_Sensing","Head_Hall")
    stage.free(body|card|sensor|pair|microphones|sink|yaw)
    keys={k:stage.parts[k]["motion"] for k in stage.assets}
    physical={k for k in pair if keys[k]=="head_rotor"}
    sd={k for k in card if keys[k] in ("sd_cap","sd_card")}
    axis=stage.anchor("Head_Yaw_Rim")
    cooler=stage.anchor("Head_FanShaft")
    home=stage.ref
    stage.floor.hide_render=True
    if len(sd)!=4:raise ValueError(("slot",sd))
    if any(abs(c-b)>.003 for c,b in zip(axis[:2],stage.anchor("Head_Yaw_Stator")[:2])):raise ValueError("yaw shaft")
    current=None
    def draw(row,dt):
        nonlocal current
        name=row["group"]
        f=row["local"]
        view=View(**row["view"])
        if current!=name:
            stage.lighting(-.665)
            if name in ("isp","x5"):
                stage.box("Fill",(-72.,-104.,214.),(6.,0.,182.),21.,98.,43.)
                stage.box("Rim",(73.,103.,215.),(16.,0.,184.),38.,126.,29.)
                stage.box("Key",(-70.,55.,343.),(8.,0.,191.),61.,173.,122.)
                stage.box("Top",(93.,-68.,240.),(13.,0.,184.),19.,35.,134.)
                stage.bars["Key"].data.specular_factor=.362
            elif name=="keep":
                stage.lighting(-.875)
                stage.box("Fill",(-177.,-109.,217.),(-21.,0.,181.),39.,65.,148.)
                stage.box("Rim",(-70.,56.,94.),(-39.,1.,174.),14.,51.,35.)
            elif name=="yaw":
                stage.box("Rim",(12.,96.,212.),(13.66,0.,157.),27.,86.,19.)
                stage.box("Key",(98.,-52.,206.),(13.66,0.,157.),38.,91.,59.)
            current=name
        if name=="isp":
            stage.set(sensor|isp)
        elif name=="x5":
            stage.set(pair|microphones|(sink if f<29 else set()))
            top=translate(0.,0.,row["lift"])
            for k in sink:stage.assets[k].matrix_world=top@home[k]
            roll=pivot(cooler,row["fan"])
            for k in physical:stage.assets[k].matrix_world=roll@home[k]
        elif name=="keep":
            stage.set(body|card|isp)
            for k in sd:
                base=home[k]
                stage.assets[k].matrix_world=base@card_move(stage.parts[k],row["slip"])
        elif name=="yaw":
            stage.set(yaw)
            rot={0.:Matrix.Identity(4)}
            for k in yaw:
                m=head_yaw(stage.parts[k]["document"],stage.parts[k])
                if m not in rot:rot[m]=pivot(axis,m*row["pan"])
                stage.assets[k].matrix_world=rot[m]@home[k]
        else:raise ValueError(name)
        extra=dict(azimuth=row["pan"],fan=row["fan"],slip=row["slip"],lift=row["lift"])
        if name=="isp":extra["flex"]=view.project(stage.anchor("Head_Flex_Image"))
        if name=="x5":extra["bridge"]=view.project(stage.anchor("Head_Flex_Bridge"))
        stage.stamp(row,view,extra)
    stage.start(shots,[Path(__file__),ROOT/"blender/field_studio.py",ROOT/"blender/product_studio.py"],draw)

if __name__=="__main__":render_scene(options())
