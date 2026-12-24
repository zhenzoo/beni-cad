from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from feature_linkage import TEETH,ELASTIC,AXLE,fixture,matrices,errors,closure
from functools import lru_cache

REG=DATA/"drive.json"

@lru_cache(1)
def guide():return get(REG)
def design(name,f,n):
    if name=="switch":
        v=curve(f,(0,(114.,12.,35.,-3.,103.,45.,126.,1219.,560.)),
                (15,(114.,12.,35.,-3.,103.,45.,126.,1219.,560.)),
                (32,(102.,6.,33.,-2.,101.,36.,101.,1208.,544.)),
                (49,(53.,14.,42.,-11.,109.,54.,99.,1193.,542.)))
    elif name=="belt":
        v=curve(f,(0,(-42.,15.,42.,-22.,110.,67.,108.,1181.,524.)),
                 (15,(-78.,4.,30.,-23.,109.,82.,116.,1188.,537.)),
                 (29,(-87.,3.,30.,-23.,109.,81.,121.,1194.,533.)),
                 (43,(-96.,6.,46.,-28.,118.,47.,117.,1194.,531.)),
                 (54,(-97.,4.,45.,-28.,118.,46.,111.,1194.,531.)),
                 (62,(-93.,4.,13.66,-31.,108.,64.,115.,1194.,531.)))
    elif name=="gear":
        v=curve(f,(0,(-93.,4.,13.66,-31.,108.,64.,115.,1194.,531.)),
                (14,(-97.,9.,13.66,-38.,107.9,43.,111.,1196.,541.)),
                (34,(-87.,4.,13.66,-38.,107.9,36.,130.,1196.,541.)),
                (50,(-76.,11.,13.66,-38.,107.9,39.,130.,1196.,541.)))
    elif name=="spring":
        v=curve(f,(0,(-87.,5.,-12.,-65.,103.,94.,122.,1188.,519.)),
                 (15,(-90.,1.,-12.,-65.,101.,89.,121.,1194.,511.)),
                 (40,(-93.,1.,-15.,-65.,94.,71.,120.,1185.,531.)),
                 (61,(-98.,6.,-19.,-65.,93.,103.,117.,1177.,511.)))
    elif name=="hub":
        if f<21:
            v=curve(f,(0,(121.,18.,0.,-66.,40.,71.,113.,1191.,541.)),
                 (10,(104.,11.,0.,-65.,40.,57.,113.,1190.,534.)),
                 (20,(96.,6.,0.,-65.,40.,56.,119.,1190.,532.)))
        else:
            v=curve(f,(21,(-114.,13.,0.,-74.,40.,72.,108.,1190.,542.)),
                 (35,(-92.,3.,0.,-74.,40.,66.,108.,1190.,542.)),
                 (54,(-76.,8.,0.,-75.,40.,96.,92.,1178.,536.)))
    else:raise ValueError(name)
    row=guide()["sequence"][name][f].copy()
    if (row.pop("local"),row.pop("group"))!=(f,name):raise ValueError("incorrect timing")
    return dict(row,view=v.__dict__)

def replace(stage,k,v,i):
    obj=stage.assets[k]
    original=obj.data
    mesh=bpy.data.meshes.new("Action  /  "+k)
    mesh.from_pydata((v*U).tolist(),[],i.tolist())
    for m in original.materials:mesh.materials.append(m)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth",np.ones(len(i),dtype=bool))
    mesh.set_sharp_from_angle(angle=math.radians(32.))
    obj.data=stage.full[k]=mesh
    return mesh
def move_mesh(obj,points):
    obj.vertices.foreach_set("co",(points*U).astype("f4").ravel())
    obj.update()

def render_scene(a):
    selected=batch(a,design)
    master=guide()
    stage=Stage(a)
    for path,sign in master["sources"].items():
        if sha(ROOT/path)!=sign:raise ValueError(("trace change",path))
    stage.floor.hide_render=True
    def choose(*names):return {k for k in stage.include(*names) if k.endswith("_Right")}
    motor=choose("Hip_Drive","Hip_Stator","Hip_Input","Hip_Rotor_Magnets","Hip_Phase","Hip_ESC","Hip_Drop_Solder","Hip_Pinion","Hip_Belt_Tensioner")-choose("Hip_Drive_Motor","Hip_Driven_")
    hip=choose("Hip_Timing","Hip_Driven_Pulley","Hip_Pinion","Hip_Crown","Hip_Drive","Hip_Stator","Hip_Input","Hip_Rotor","Hip_Phase","Hip_Belt_Tensioner","Hip_ESC")-choose("Hip_Drive_Motor")
    sun=choose("Knee_Sun","Knee_Annulus","Knee_Key_Pins","Knee_Planet","Knee_Carrier","Knee_Gear_Bearings","Knee_Bond","Knee_Coaxial_Motor_Rotor","Knee_Motor_Copper","Knee_Rotor_Magnets","Knee_Stator","Knee_Pilot")
    cage=choose("Knee_Follower_Plate","Knee_Thrust_Washers","Knee_Ring_Spacer","Knee_Hollow_Spindle")
    arm=choose("Knee_Hinge","Knee_Drive","Knee_Crank","Knee_Control","Knee_Coil","Knee_Lin","Knee_Rocker","Knee_Spring","Knee_Slider","Knee_Anchor","Knee_Guide","Knee_Big","Knee_Small","Knee_Aft","Knee_Shaft","Knee_Bearing","Knee_Cage","Knee_Inner","Knee_Spacer","Knee_Recessed","Shin_Metal","Hip_Flange","Hip_Main_Bearing")
    cylinder=choose("Knee_Spring_Suspension","Knee_Guide_Seal")
    wheel=choose("Wheel_Hub_","Wheel_ESC","Wheel_Star","Shin_Metal","Shin_Hub")
    cap=choose("Wheel_Hub_Cowl","Wheel_Hub_Back_Cap","Wheel_Hub_Rotor_Cup","Wheel_Hub_Return_Screws")
    sets=hip|motor|sun|cage|arm|wheel
    entries,files=fixture(stage.parts,master["home"])
    track=entries[TEETH]["track"]
    coil=entries[ELASTIC]["track"]
    geometry=replace(stage,TEETH,entries[TEETH]["v"],entries[TEETH]["i"])
    wire=stage.assets[ELASTIC].data
    if len(wire.vertices)!=len(entries[ELASTIC]["v"]):wire=replace(stage,ELASTIC,entries[ELASTIC]["v"],entries[ELASTIC]["i"])
    stage.free(sets)
    piston=stage.assets["Knee_Slider_Right"]
    fading=[]
    for i,material in enumerate(piston.data.materials):
        m=material.copy()
        m.surface_render_method="BLENDED"
        if hasattr(m,"use_transparency_overlap"):m.use_transparency_overlap=False
        piston.data.materials[i]=m
        fading.append(m.node_tree.nodes["Principled BSDF"].inputs["Alpha"])
    for k in choose("Knee_Annulus","Knee_Carrier_Plate","Knee_Sun","Knee_Planet"):
        if k not in sets:continue
        obj=stage.assets[k]
        for j,base in enumerate(obj.data.materials):
            mat=base.copy()
            node=mat.node_tree.nodes["Principled BSDF"]
            if k.startswith(("Knee_Annulus","Knee_Carrier_Plate")):
                tone=(.106,.128,.157,1.)
            elif k.startswith("Knee_Planet"):
                tone=(.434,.449,.475,1.)
            else:
                tone=(.26,.309,.345,1.)
            pin=node.inputs["Base Color"]
            if pin.is_linked:
                original=pin.links[0].from_socket
                remix=mat.node_tree.nodes.new("ShaderNodeMixRGB")
                remix.inputs[0].default_value=.735
                remix.inputs[2].default_value=tone
                mat.node_tree.links.new(original,remix.inputs[1])
                mat.node_tree.links.new(remix.outputs[0],pin)
            else:pin.default_value=tone
            obj.data.materials[j]=mat
    stage.lighting(-.73)
    current=None
    def draw(row,dt):
        nonlocal current
        name=row["group"]
        f=row["local"]
        q=row["q"]
        view=View(**row["view"])
        world=matrices(name,q,master["base"],master["home"])
        if max(errors(q,world))>1.e-6:raise ValueError("misalignment")
        if current!=name:
            stage.lighting(-.64)
            x,y,z=view.target
            focus=view.target
            w=1. if name!="gear" else .69
            stage.box("Rim",(x-60.*w,y+94.*w,z+97.*w),focus,33.*w*w,90.*w,29.*w)
            stage.box("Fill",(x+38.*w,y-93.*w,z-47.*w),focus,18.*w*w,87.*w,27.*w)
            stage.box("Key",(x+47.*w,y-93.*w,z+114.*w),focus,37.*w*w,110.*w,89.*w)
            stage.box("Top",(x+93.*w,y+69.*w,z+25.*w),focus,21.*w*w,42.*w,96.*w)
            if name=="switch":stage.box("Key",(41.,123.,161.),focus,29.,88.,65.)
            if name=="gear":
                stage.box("Top",(-18.,-114.,122.),focus,8.24,13.,93.)
                stage.box("Key",(31.,-106.,122.),focus,9.,43.,57.)
            if name=="hub":
                stage.box("Rim",(-24.,12.,74.),focus,24.,91.,47.)
            stage.bars["Fill"].data.specular_factor=.35
            current=name
        if name=="switch":stage.set(motor)
        elif name=="belt":
            stage.set(hip)
        elif name=="gear":stage.set(sun|hip|(cage if f<6 else set()))
        elif name=="spring":
            stage.set(arm|cage|sun if f<11 or f>54 else (arm|cage|sun)-cylinder)
            for channel in fading:channel.default_value=1.-.833*(ease(f,11.,18.)-ease(f,48.,55.))
            winding=coil.points(row["span"])
            move_mesh(wire,winding)
        elif name=="hub":stage.set(wheel if f>=49 else wheel-cap)
        else:raise ValueError(name)
        if TEETH in stage.visible:move_mesh(geometry,track.moved(q[3]))
        matrices_by_key={k:matrix(b) for k,b in world.items()}
        for k in stage.visible:
            m=stage.parts[k]["motion"]
            stage.assets[k].matrix_world=matrices_by_key[m]
        extra={k:row[k] for k in ("time","local_s","source","compression","force_N","motor_hip","motor_knee","travel","spin","q","span")}
        if name=="belt":
            p=point(matrices_by_key["pulley"],stage.fixed["Hip_Driven_Pulley_Right"])
            extra["rim"]=view.project(p+Vector((-25.,-3.,-1.1)))
        if name=="spring":
            extra["spring_tip"]=view.project(point(matrices_by_key["coil"],winding.mean(0)))
        if name=="hub":
            center=point(matrices_by_key["shin"],stage.fixed[AXLE])
            extra["motor"]=view.project(center+Vector((-15.,-4.,7.)))
            extra["chip"]=view.project(point(matrices_by_key["shin"],stage.fixed["Wheel_ESC_U1_Right"]))
        stage.stamp(row,view,extra)
    stage.start(selected,[Path(__file__),REG,ROOT/"cad/feature_linkage.py",ROOT/"cad/rig_motion.py",ROOT/"cad/belt_motion.py"]+files,draw)

if __name__=="__main__":render_scene(options())
