from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_traction import Stage,masks,instruments,gear_tone,blend_light,options,jobs,matrix,point_world,translate,sources,U,Vector
from shot_design import View
import module_wheel_leg as w
from module_wheel_leg import m
import numpy as np

def groups(stage):
    def right(*names):
        return {k for k in stage.include(*names,tire="both") if k.endswith("_Right")}
    raw=masks(stage)
    wheel=right(*w.TIRES)
    stem=right("Shin_","Knee_Terminal_","Knee_Recessed","Knee_Hinge")
    motor=right("Wheel_Hub_","Wheel_Power_","Wheel_ESC_","Wheel_Star_")
    dark=motor-right("Wheel_ESC_","Wheel_Star_","Wheel_Power_")
    back=right("Wheel_Hub_Cowl","Wheel_Hub_Back_Cap")
    package=raw["shell"]|right("Hip_Flange_Screws","Knee_Terminal_","Hip_Crown_Fasteners","Hip_Crown_Gland")
    leg=package-wheel
    opened=raw["opened"]-wheel
    hub=motor|stem
    direct=hub-right("Wheel_Hub_Cowl","Wheel_Hub_Back_Cap","Wheel_Hub_Rotor_Cup","Wheel_Hub_Return_Screws")
    inside=(stem|motor)-{w.CAP,w.LID}
    ankle=raw["coil"]|right("Knee_Hinge","Knee_Terminal_","Shin_Metal","Shin_Harness_","Shin_Tail_","Shin_Hub")
    bare=right("Wheel_ESC_")
    cuts=dict(shell=leg,opened=opened,drive=raw["drive"],knee=opened,coil=ankle,
              loom=leg-{w.LID},board=inside,hub=hub,rotor=direct,wide=leg,details=bare)
    if not ({w.PAD,w.SWITCH,m.VIEWER}<=bare and {m.WHEEL,m.AXLE}<=dark and w.LID in stem and w.CAP in back):
        raise ValueError("missing geometry")
    both=[stage.visible_body(k)-{n for n,p in stage.parts.items() if n.endswith("_Right") and p["top_module"].startswith(("Mod_08_","Mod_06_"))} for k in ("standard","offroad")]
    rolling={tag:right(tag) for tag in w.TIRES}
    return cuts,both,rolling

def publish(a):
    studio=a.shots==["esc"]
    spec=[dict(local=i,group="esc",mode="details") for i in range(3)] if studio else jobs(a,w.SAMPLES,w.profile,"legA","legB")
    stage=Stage(a)
    stage.sc.render.image_settings.compression=26
    cuts,context,tires=groups(stage)
    dynamic=set.union(*cuts.values(),*tires.values())
    attached=set.union(*context)-dynamic
    stage.free(dynamic|attached)
    tune,files=instruments(stage)
    gear_tone(stage,dynamic)
    fade=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    turns=set.union(*tires.values())
    always=turns|{w.CAP,w.LID,m.PANEL,m.FAST}|{k for k in dynamic if k.startswith(m.SHELLS)}
    refs=stage.ref
    grips=w.landmarks()[1]
    for key,anchor in grips.items():
        stage.fixed[key]=tuple(anchor)
    def draw(frame,dt):
        i=frame["local"]
        layer=frame["mode"]
        state=w.profile(418 if studio else i)
        if studio:
            az,el,h,u,v=[(116.,18.,34.5,1198.,535.),(92.,3.,35.3,1194.,536.),(65.,25.,32.8,1206.,545.)][i]
            target=tuple(np.array(m.xyz(m.rack()[1][w.PAD],m.rack()[2][w.PAD]))+[0.,-state["shift"],0.])
            state.update(camera=View(az,el,target,h,u,v,103.),primary=layer,overlay=None,alpha=0.)
        view=state["camera"]
        sol=w.solution(state)
        snap=w.sightline(state,sol)
        if studio:
            for name in ("U2","U3","Q1","Q2","Q6","L1"):
                k="Wheel_ESC_"+("Coil_L1" if name=="L1" else name)+"_Right"
                snap["pixels"][k]=view.project(m.xyz(w.mounted(k,state,sol),stage.fixed[k]))
        items=cuts[layer].copy()
        if layer in ("wide","shell","opened","knee","loom"):
            for tag,meta in zip(w.TIRES,("old","new")):
                if abs(state[meta][2])<w.STAGING-1.e-5:items.update(tires[tag])
        if layer=="wide":items.update(context[int(i>w.SAMPLES//2)])
        stage.set(items)
        bias=.86 if studio else 1.-.15*m.gate(i,(383.,419.),(458.,478.))
        center=np.array(view.target)
        light=np.array([-3.,-48.-state["shift"],103.+state["lift"]])
        focus=light+(center-light)*np.array([.96,.94,.915])
        level=state["light"]
        blend_light(stage,level,focus,1. if studio else m.gate(i,(380.,414.),(457.,488.))+.5*m.gate(i,(517.,548.),(570.,597.)))
        stage.bars["Rim"].data.energy*=bias
        stage.floor.hide_render=state["floor"]<.00001
        fade.inputs["To Min"].default_value=state["floor"]
        tune(state["q"][3],snap["span_mm"],layer=="coil")
        cache={k:matrix(t) for k,t in sol[0].items()}
        motion=dynamic&items
        for key in motion:
            code=stage.parts[key]["motion"]
            if code not in cache:raise ValueError(("untracked",key,code))
            mat=matrix(w.mounted(key,state,sol)) if key in always else cache[code]
            stage.assets[key].matrix_world=mat
        if layer=="wide":
            lift=translate(0.,0.,state["lift"])
            for key in items&attached:stage.assets[key].matrix_world=lift@refs[key]
        measured={}
        for k,xy in snap["pixels"].items():
            if k not in motion or k==m.ELASTIC:continue
            pt=point_world(stage,k)
            measured[k]=float(np.linalg.norm(np.subtract(xy,view.project(pt))))
        if not measured or max(measured.values())>.04:raise ValueError(("projection",i,measured))
        if layer in ("rotor","hub","board"):
            if layer=="board" and not cuts["details"]<=items:raise ValueError("board subset")
            fix=stage.assets[m.AXLE].matrix_world.to_3x3()
            rotor=stage.assets[m.WHEEL].matrix_world.to_3x3()
            diff=fix.inverted()@rotor
            phase=math.atan2(diff[2][0],diff[0][0])
            if abs(math.remainder(phase-state["rotor"]+state["q"][3]+state["q"][4]-m.STAND_HIP-m.STAND_KNEE,math.tau))>.00005:raise ValueError("registration")
        if layer=="wide" and (i==0 or i==w.SAMPLES-1):
            for suffix in ("Left","Right"):
                key=w.TIRES[int(i>0)]+"Tread_"+suffix
                ob=stage.assets[key]
                if key not in items:raise ValueError("tire layer")
                v=np.empty(len(ob.data.vertices)*3,dtype="f4")
                ob.data.vertices.foreach_get("co",v)
                mat=np.array(ob.matrix_world)
                z=float(np.min(v.reshape(-1,3)@mat[2,:3]+mat[2,3])/U)
                if abs(z)>.057:raise ValueError(("contact",key,z))
                snap["ground_"+suffix]=z
        snap.update(layer=layer,screen_error=max(measured.values()),visible=sorted(measured),
                    components=len(cuts["details"]&items),housing=w.CAP in items,shield=w.LID in items)
        stage.stamp(frame,view,snap)
    inputs=[Path(__file__),Path(w.__file__),ROOT/"cad/opening_balance.py"]+sources()+files+w.INPUTS
    stage.start(spec,inputs,draw)

if __name__=="__main__":publish(options())
