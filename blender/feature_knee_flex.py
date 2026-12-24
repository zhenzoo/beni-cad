from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import numpy as np
from feature_traction import Stage,masks,instruments,gear_tone,blend_light,options,jobs,matrix,point_world,sources,rebuild,move_mesh,U
import module_knee_flex as r
from module_knee_flex import m
from assembly_sources import get,sha,WORK

def palette(stage):
    def select(*stems):return {k for k in stage.include(*stems) if k.endswith("_Right")}
    base=masks(stage)
    spool=select("Knee_Spool_","Knee_Terminal_","Knee_Pass_","Shin_Tail_","Shin_Harness_")
    link=select("Knee_Hinge","Knee_Recessed","Knee_Inner","Knee_Bearing","Knee_Circlip","Knee_Cage","Knee_Shields","Knee_Spacers","Shin_Metal")
    backbone=select("Knee_Rocker","Knee_Control","Knee_Link_Output","Knee_Drive_Link","Knee_Big","Knee_Small","Knee_Slider","Knee_Spring_Pin","Knee_Coil","Knee_Anchor")
    closed=base["shell"]|spool|link
    inspected=base["coil"]|link|spool
    inner=link|backbone|spool
    if not set(r.STRIPS)<=spool or not {m.HINGE,m.BUMPER,m.ELASTIC}<=inner:raise ValueError("coil mask")
    bare=inner-select("Knee_Spool_Outer_","Knee_Terminal_A_Mask_","Knee_Terminal_B_Mask_")
    return dict(wide=closed|base["wide"],shell=closed,cutaway=base["opened"]|spool|link,spring=inspected,bare=inner,inner=bare)

def wiring(stage):
    folder=WORK/"fixture03"
    src=folder/"assembly.npz"
    meta=get(folder/"assembly.json")
    if meta["sha256"]!=sha(folder/"assembly.FCStd"):raise ValueError("installed revision")
    kit=r.ribbons()
    models={}
    with np.load(src) as part:
        for key,item in kit.items():
            prefix=stage.parts[key]["prefix"]
            pos=part[prefix+"v"]
            if np.max(abs(pos-item.source))>.0001:raise ValueError(("ribbon source",key))
            obj=rebuild(stage,key,item.source,part[prefix+"i"].astype("i4"))
            models[key]=obj
            if key in r.STRIPS[2:]:
                for i,mat in enumerate(list(obj.materials)):
                    layer=mat.copy()
                    brdf=layer.node_tree.nodes["Principled BSDF"]
                    brdf.inputs["Roughness"].default_value=.31
                    brdf.inputs["Metallic"].default_value=.81
                    obj.materials[i]=layer
    cached={}
    def bend(k):
        if cached.get("angle")==k:return cached["value"]
        checked={}
        for key,track in kit.items():
            points=track.pose(k)
            mesh=models[key]
            move_mesh(mesh,points)
            v=np.empty((len(mesh.vertices),3),dtype="f4")
            mesh.vertices.foreach_get("co",v.ravel())
            error=float(np.abs(points-v/U).max())
            if error>.0001:raise ValueError(("ribbon readback",key,error))
            checked[key]=dict(residual_mm=error,points=len(points),bounds_mm=[v.min(0)/U,v.max(0)/U])
        cached.update(angle=k,value=checked)
        return checked
    return bend,[src,folder/"assembly.json",folder/"assembly.FCStd"]

def publish(a):
    spec=jobs(a,r.SAMPLES,r.profile,"bendA","bendB")
    stage=Stage(a)
    stage.sc.render.image_settings.compression=20
    groups=palette(stage)
    tune,files=instruments(stage)
    bend,ribbon=wiring(stage)
    dynamic=set.union(*(v for k,v in groups.items() if k!="wide"))
    stage.free(dynamic)
    gear_tone(stage,dynamic)
    fade=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    def draw(row,dt):
        i=row["local"]
        state=r.profile(i)
        view=state["camera"]
        sol=m.solution(state)
        snap=r.sight(state,sol)
        mode=row["mode"]
        items=groups[mode]
        stage.set(items)
        point=np.array(view.target)*[.966,.982,.96]+[-1.4,-1.15,3.8]
        blend_light(stage,state["light"],point,.94*m.ease(i,133.,177.))
        stage.floor.hide_render=state["floor"]<.00001
        fade.inputs["To Min"].default_value=state["floor"]
        tune(state["q"][3],snap["span_mm"],mode in ("spring","bare","inner"))
        cache=bend(float(state["q"][4]))
        if not set(r.STRIPS[2:])<=items or (r.STRIPS[1] in items)!=(mode!="inner"):raise ValueError("strip count")
        fixed=dynamic&items
        batch={code:matrix(transform) for code,transform in sol[0].items()}
        for k in fixed:
            code=stage.parts[k]["motion"]
            stage.assets[k].matrix_world=batch[code]
        residual={}
        for k,xy in snap["pixels"].items():
            if k not in fixed or k==m.ELASTIC:continue
            pos=point_world(stage,k)
            residual[k]=float(np.linalg.norm(np.subtract(view.project(pos),xy)))
        if not residual or max(residual.values())>.04:raise ValueError(("projection",i,residual))
        snap.update(layer=mode,visible=sorted(residual),screen_error=max(residual.values()),strip=cache,exposed=r.STRIPS[1] not in items)
        stage.stamp(row,view,snap)
    kit=[Path(__file__),Path(r.__file__)]+[ROOT/("cad/"+p+".py") for p in ("module_wheel_leg","roll_motion","roll_path","opening_balance")]
    stage.start(spec,kit+files+ribbon+sources(),draw)

if __name__=="__main__":publish(options())
