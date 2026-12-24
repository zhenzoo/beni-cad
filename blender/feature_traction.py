from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from feature_drive import replace as rebuild,move_mesh
from feature_linkage import fixture
import module_transmission as m

def masks(stage):
    def right(*stems):
        return {k for k in stage.include(*stems) if k.endswith("_Right")}
    motor=right("Hip_Drive","Hip_Stator","Hip_Input","Hip_Rotor","Hip_Phase","Hip_Drop_Solder","Hip_ESC","Hip_Pinion","Hip_Belt_Tensioner")-right("Hip_Drive_Motor","Hip_Driven_")
    belt=right("Hip_Timing","Hip_Driven_Pulley","Hip_Crown","Hip_Pinion")
    joint=right("Knee_Sun","Knee_Annulus","Knee_Key_Pins","Knee_Planet","Knee_Carrier","Knee_Gear_Bearings","Knee_Bond","Knee_Coaxial_Motor_Rotor","Knee_Motor_Copper","Knee_Rotor_Magnets","Knee_Stator","Knee_Pilot")
    cage=right("Knee_Follower_Plate","Knee_Thrust_Washers","Knee_Ring_Spacer","Knee_Hollow_Spindle")
    arm=right("Knee_Hinge","Knee_Drive","Knee_Crank","Knee_Control","Knee_Coil","Knee_Link","Knee_Rocker","Knee_Spring","Knee_Slider","Knee_Anchor","Knee_Guide","Knee_Big","Knee_Small","Knee_Aft","Knee_Shaft","Knee_Bearing","Knee_Cage","Knee_Inner","Knee_Spacer","Knee_Recessed","Shin_Metal","Hip_Flange","Hip_Main_Bearing")
    shell=right("Thigh_","Knee_Shield","Knee_Recessed","Hip_Entry","Hip_Dust","Hip_Bearing","Hip_Race")
    tire=right("Wheel_Standard","Wheel_Quick","Wheel_Drive","Wheel_Index","Wheel_Hub","Wheel_Power","Shin_","Wheel_Star","Wheel_ESC")
    carrier=right("Thigh_Carrier","Thigh_Return","Thigh_Service_Insert","Hip_Flange","Hip_Bearing","Hip_Race")
    sleeves=right("Knee_Spring_Suspension","Knee_Guide_Seal","Knee_Guide_Collar")
    external=stage.visible_body()
    base=motor|belt|arm|cage|joint
    whole=base|shell|tire
    exposed=base|carrier|tire
    drive=motor|belt|right("Knee_Motor_Copper","Knee_Stator","Knee_Coaxial_Motor_Rotor","Knee_Rotor_Magnets")
    return dict(wide=external|whole,shell=whole,opened=exposed,drive=drive,covered=drive|joint|cage,
        gears=drive|joint,crank=arm|joint|cage,coil=(arm|joint|cage)-sleeves)

def blend_light(stage,level,point_mm,close):
    stage.lighting(-.648)
    x,y,z=point_mm
    w=1.-.25*close
    settings=[("Rim",(-60.,94.,97.),33.,90.,29.),("Fill",(38.,-93.,-47.),18.,87.,27.),
        ("Key",(47.,-93.,114.),37.,110.,89.),("Top",(93.,69.,25.),21.,42.,96.)]
    for tag,off,power,width,height in settings:
        light=stage.bars[tag]
        mat,e,sw,sh,spec=stage.initial[tag]
        dest=np.array([x,y,z])+np.array(off)*w
        stage.box(tag,dest,point_mm,power*w*w,width*w,height*w)
        direct=Matrix.LocRotScale(light.location,light.rotation_euler,light.scale)
        light.matrix_world=mat.lerp(direct,level)
        if level>.99999 and (light.location-Vector(dest)*U).length>.0001:raise ValueError(("light",tag))
        light.data.energy=mix(e,light.data.energy,level)
        light.data.size=mix(sw,light.data.size,level)
        light.data.size_y=mix(sh,light.data.size_y,level)
        if tag=="Fill":light.data.specular_factor=mix(spec,.35,level)

def gear_tone(stage,visible):
    for k in visible:
        if not k.startswith(("Knee_Annulus","Knee_Carrier_Plate","Knee_Sun","Knee_Planet")):continue
        obj=stage.assets[k]
        tone=(.114,.13,.151,1.) if k.startswith(("Knee_Annulus","Knee_Carrier_Plate")) else (.47,.48,.497,1.) if "Planet" in k else (.25,.303,.34,1.)
        for i,base in enumerate(obj.data.materials):
            mat=base.copy()
            tree=mat.node_tree
            pin=tree.nodes["Principled BSDF"].inputs["Base Color"]
            if pin.is_linked:
                original=pin.links[0].from_socket
                node=tree.nodes.new("ShaderNodeMixRGB")
                node.inputs[0].default_value=.745
                node.inputs[2].default_value=tone
                tree.links.new(original,node.inputs[1])
                tree.links.new(node.outputs[0],pin)
            else:pin.default_value=tone
            obj.data.materials[i]=mat

def instruments(stage):
    entries,files=fixture(stage.parts,m.rack()[4])
    belt=entries[m.TEETH]
    coil=entries[m.ELASTIC]
    teeth=rebuild(stage,m.TEETH,belt["v"],belt["i"])
    helix=rebuild(stage,m.ELASTIC,coil["v"],coil["i"])
    ghost=[]
    piston=stage.assets[m.BUMPER]
    for i,material in enumerate(piston.data.materials):
        mat=material.copy()
        mat.surface_render_method="BLENDED"
        if hasattr(mat,"use_transparency_overlap"):mat.use_transparency_overlap=False
        piston.data.materials[i]=mat
        ghost.append(mat.node_tree.nodes["Principled BSDF"].inputs["Alpha"])
    cache={}
    def update(phase,state,reduced):
        if m.TEETH in stage.visible and cache.get("t")!=phase:
            move_mesh(teeth,belt["track"].moved(phase))
            cache["t"]=phase
        if m.ELASTIC in stage.visible and cache.get("s")!=state:
            move_mesh(helix,coil["track"].points(state))
            cache["s"]=state
        for socket in ghost:socket.default_value=.095 if reduced else 1.
    return update,files

def sources():
    return [Path(__file__),Path(m.__file__),m.LAB/"drive.json",ROOT/"blender/feature_drive.py",
            ROOT/"cad/feature_linkage.py",ROOT/"cad/assembly_take.py",ROOT/"cad/rig_motion.py",
            ROOT/"cad/axis_ratio.py",ROOT/"cad/kinematics.py",ROOT/"cad/wheel_motion.py",ROOT/"cad/belt_motion.py",
            AS_BUILT/"take20_trace.npz",AS_BUILT/"launch14.npz"]

def jobs(a,n,plan,left,right):
    rows={group:[dict(group=group,local=i) for i in range(n)] for group in (left,right)}
    records=[]
    for row in selections(a,rows):
        state=plan(row["local"])
        layer=state["primary"] if row["group"]==left else state["overlay"]
        if layer:records.append(dict(row,mode=layer))
    if not records:raise ValueError("empty selection")
    return records

def run(a):
    spec=jobs(a,m.SAMPLES,m.profile,"driveA","driveB")
    stage=Stage(a)
    parts=masks(stage)
    update,verified=instruments(stage)
    dynamic=set.union(*(s for k,s in parts.items() if k!="wide"))
    stage.free(dynamic)
    gear_tone(stage,dynamic)
    fade=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    def draw(row,dt):
        i=row["local"]
        state=m.profile(i)
        v=state["camera"]
        sol=m.solution(state)
        snap=m.sightline(state,sol)
        layer=row["mode"]
        stage.set(parts[layer])
        illum=state["light"]
        point=(-3.+(v.target[0]+3.)*.955,-48.+(v.target[1]+48.)*.935,103.+(v.target[2]-103.)*.823)
        blend_light(stage,illum,point,.83*m.gate(i,(156.,185.),(209.,237.))+.93*m.gate(i,(250.,285.),(312.,340.)))
        stage.floor.hide_render=state["floor"]<.00001
        fade.inputs["To Min"].default_value=state["floor"]
        update(state["q"][3],snap["span_mm"],layer=="coil")
        addresses={}
        animated=dynamic&stage.visible
        for key in animated:
            code=stage.parts[key]["motion"]
            if key in (m.PANEL,m.FAST) or key.startswith(m.SHELLS) or code not in sol[0]:
                mat=matrix(m.mounted(key,state,sol))
            else:
                if code not in addresses:addresses[code]=matrix(sol[0][code])
                mat=addresses[code]
            stage.assets[key].matrix_world=mat
        viewable=[]
        diff=[]
        for k in snap["pixels"]:
            if k not in animated or k==m.ELASTIC:continue
            world=point_world(stage,k)
            projected=v.project(world)
            diff.append(float(np.linalg.norm(np.array(snap["pixels"][k])-projected)))
            viewable.append(k)
        if not diff or max(diff)>.04:raise ValueError(("projection mismatch",i,max(diff) if diff else "no point"))
        snap.update(layer=layer,visible=sorted(viewable),screen_error=max(diff))
        stage.stamp(row,v,snap)
    stage.start(spec,sources()+verified,draw)

def point_world(stage,k):
    return point(stage.assets[k].matrix_world,stage.fixed[k])

if __name__=="__main__":run(options())
