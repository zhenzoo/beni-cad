from pathlib import Path
import sys,math,bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_traction import Stage,options,sources,jobs
from feature_macro import point,matrix,U
import module_entry as t
import numpy as np

def sets(stage):
    ordinary=stage.visible_body()
    front={k for k,p in stage.parts.items() if t.src.active(k,"standard")}
    module=lambda k:int(stage.parts[k]["top_module"].split("_")[1])
    def role(k):return stage.parts[k]["motion"]
    def isboard(k):
        if role(k) not in ("card_CPU","card_ISP","card_Sensor","card_EyeR","card_EyeL","card_posts",
            "ribbon_Image","ribbon_Bridge","ribbon_LightL","ribbon_LightR","card_saddle","head_sink","isp_sink"):return False
        if ("_Copper_" in k or k.endswith("_Vias")) and not k.startswith("PCB_ISP_Copper_01"):return False
        return True
    stack={k for k in front if module(k)==5 and isboard(k)}
    sensor={k for k in stack if role(k)=="card_Sensor"}
    trunk={k for k in front if module(k) in (1,2,3,4) or module(k)==6 and role(k) in ("base","driver","driver_cage")}
    head={k for k in front if module(k)==5 and (k in ordinary or role(k) in ("eye_carrierL","eye_carrierR","eye_cupL","eye_cupR",
             "prime_glass","prime_ir","prime_base","prime_border","prime_iris","card_EyeR","card_EyeL","card_Sensor","cowl_upper","cowl_lower","finL","finR","sd_cap"))}
    legs={k for k in ordinary if module(k) in (7,8) or module(k)==6 and k.startswith(("Hip_Crown","Hip_Flange","Hip_Main_Bearing"))}
    for unit,sel in [(4,trunk),(5,stack),(6,head),(7,legs)]:
        missing=set(t.TRIGGER[unit])-sel
        if missing:raise ValueError(("missing target",unit,missing))
    if not {t.COWL,t.BAT,t.LEG,t.TIP,t.m.TREAD,t.DIODE,t.STEREO}<=ordinary:raise ValueError("body contour")
    return dict(body=ordinary,leg=legs,trunk=trunk,stack=stack,head=head,sensor=sensor)

class Product(Stage):
    def feedback(self,row):
        bpy.context.view_layer.update()
        info=super().feedback(row)
        pixel_error={}
        for k,expected in info["pixels"].items():
            current=point(self.assets[k].matrix_world,self.fixed[k])
            pixel_error[k]=float(np.linalg.norm(np.subtract(expected,self.camera.project(current))))
        if max(pixel_error.values())>.04:raise ValueError(("entry registration",row,pixel_error))
        info["screen_error"]=max(pixel_error.values())
        info["visible"]=[k for k in info["pixels"] if k in self.visible]
        if info["layer"]=="body" and info["unit"]!=5 and not info["visible"]:raise ValueError("no correspondence")
        if info["layer"]!="body" and not info["visible"]:raise ValueError("no hero")
        return info

def record(a):
    unit,={int(key[1]) for key in a.shots}
    records=jobs(a,t.ACTIVE[unit],lambda i:t.profile(unit,i),f"e{unit}A",f"e{unit}B")
    stage=Product(a)
    stage.sc.render.image_settings.compression=20
    pools=sets(stage)
    dynamic=set.union(*(pools[row["mode"]] for row in records))|set(t.TRIGGER[unit])
    if unit==6:dynamic={k for k in dynamic if stage.parts[k]["top_module"].startswith("Mod_05_")}
    if unit in (6,7):stage.free(dynamic)
    else:dynamic=set()
    fade=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    def draw(frame,dt):
        i=frame["local"]
        state=t.profile(unit,i)
        layer=frame["mode"]
        camera=state["camera"]
        stage.set(pools[layer])
        for k in dynamic:stage.assets[k].matrix_world=matrix(t.matrix(k,state))
        values=t.m.ease(i,15,t.PREFIX[unit]) if unit!=7 else 1.
        level={4:-.67,5:-.605,6:-.86,7:-.91}[unit]
        stage.lighting(-.683*(1.-values)+level*values)
        stage.floor.hide_render=state["floor"]<.00001
        fade.inputs["To Min"].default_value=state["floor"]
        if unit==7:
            z=max(0.,min(t.timeline()[i]["bottom"]))*U*.63
            for lamp in stage.bars.values():lamp.location.z+=z
        q=t.timeline()[i]["q"] if unit==7 else t.m.rack()[4]
        snap=dict(unit=unit,layer=layer,solid=state["primary"],second=state["overlay"],mix=state["mix"],
            shift=state["shift"],q=q,clock=i,previous=state["previous"],yaw=state["yaw"],pixels=t.marks(state))
        stage.stamp(frame,camera,snap)
    files=[Path(__file__),Path(t.__file__),ROOT/"cad/opening_balance.py",ROOT/"cad/intro_motion.py",
        ROOT/"blender/body_camera.py",ROOT/"blender/card_camera.py"]
    if unit==6:files.extend(t.SHOTS/f"{i:04}.json" for i in range(t.SOURCE[unit]))
    if unit==7:files.extend([t.ROAD,t.ROAD.parent/"field_of_view.json"])
    stage.start(records,files+sources(),draw)

if __name__=="__main__":record(options())
