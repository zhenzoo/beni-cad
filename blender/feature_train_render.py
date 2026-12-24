from pathlib import Path
import sys,bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_traction import Stage,jobs,options,instruments,masks,gear_tone,blend_light,point_world,sources,matrix
from feature_wheel_leg import groups
from feature_supply import setup
import feature_service as rig
from mathutils import Matrix
import feature_train as t
from feature_train import m,w,ANCHORS
import numpy as np

class Train(Stage):
    def feedback(self,frame):
        bpy.context.view_layer.update()
        proof=super().feedback(frame)
        name=proof["scene"]
        pixels=proof["points"]
        diffs=[]
        for k in ANCHORS[name]:
            pt=point_world(self,k)
            xy=self.camera.project(pt)
            shown=k in self.visible and not self.assets[k].hide_render
            proof["anchors"][k]=dict(world=list(pt),pixel=list(xy),visible=shown)
            if shown:diffs.append(float(np.linalg.norm(np.subtract(xy,pixels[k]))))
        proof["screen_error"]=max(diffs,default=None)
        if diffs and max(diffs)>.05:raise ValueError(("focus",frame,diffs))
        if proof["layer"]=="machine":
            errors=[]
            for side in ("Left","Right"):
                for stem in ("Timing_Belt","Driven_Pulley","Bearing_Clamp","Flange","Dust_Cowl","Journal_Clip","Flange_Screws"):
                    k="Hip_"+stem+"_"+side
                    got=point_world(self,k)
                    expected=m.xyz(t.service.moved(k,proof["phase"]),self.fixed[k])
                    errors.append(float(np.linalg.norm(np.subtract(got,expected))))
            if max(errors)>.0006:raise ValueError(("drive service",frame,max(errors)))
            proof["installed_mm"]=max(errors)
        return proof

def cover(stage,assembly):
    outer=stage.visible_body()
    extra=stage.include("Fastener_Motor","Hip_Entry","Knee_","Chest_Seal","Chest_Housing","Axle_","Body_","Hip_","Rib_","Deck_","Track_","PDB_")
    core={k for k in assembly if stage.parts[k]["top_module"].startswith(("Mod_06","Mod_08","Mod_07"))}
    full=outer|extra|core
    screws=stage.include("Fastener_")
    power={k for k in assembly if stage.parts[k]["top_module"].startswith("Mod_02")}
    support=stage.include("Guide_Liner","Dock_","Battery_Bay")
    def mask(mechanism,phase):
        visible=outer.copy() if phase<.25 else full.copy()
        if phase>.066:visible-=power
        if phase>.31:visible-=support
        for k in screws:
            f=mechanism.tracks[k].fastener
            if f and phase>f[0]:visible.discard(k)
        return visible
    return mask

def render(a):
    shots=jobs(a,t.COUNT,t.profile,"trainA","trainB")
    stage=Train(a)
    mechanism=setup(stage)
    if t.book()[1]!=mechanism.tracks:raise ValueError("release revision")
    service=rig.mount(stage,mechanism)
    stage.data.extend(rig.inputs())
    assembly=set(mechanism.tracks)
    installed=cover(stage,assembly)
    interior=masks(stage)
    details=groups(stage)[0]
    def right(*keys):
        return {k for k in stage.include(*keys) if k.endswith("_Right")}
    motor=right("Hip_Drive","Hip_Stator","Hip_Input","Hip_Rotor_Magnets","Hip_Phase","Hip_ESC","Hip_Drop_Solder","Hip_Pinion","Hip_Belt_Tensioner")-right("Hip_Drive_Motor","Hip_Driven_")
    modes={k:interior[k] for k in ("drive","covered","gears","crank","coil")}
    modes.update({k:details[k] for k in ("loom","board","rotor","shell")})
    modes["shell"]={k for k in modes["shell"] if k in assembly and stage.parts[k]["top_module"].startswith("Mod_08")}
    modes["motor"]=motor
    dynamic=set.union(*modes.values())
    if dynamic-assembly:raise ValueError(dynamic-assembly)
    update,files=instruments(stage)
    stage.free(dynamic)
    gear_tone(stage,dynamic)
    stage.sc.render.image_settings.compression=18
    fade=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    def draw(frame,dt):
        i=frame["local"]
        s=t.profile(i)
        name=s["name"]
        phase=s["phase"]
        v=s["camera"]
        layer=frame["mode"]
        pose=t.solve(s)
        if max(pose[-1])>1.e-6:raise ValueError(("motion",i))
        q=s["q"]
        coil=m.closure(q[4])
        error=service(phase if layer=="machine" else 0.)
        if layer=="machine":
            visible=installed(mechanism,phase)
            stage.set(visible)
            for k in visible&dynamic:stage.assets[k].matrix_world=stage.ref[k]@mechanism.local[k].matrix_basis
            update(m.rack()[4][3],m.closure(m.rack()[4][4]).spring_length,False)
            stage.lighting()
        else:
            stage.set(modes[layer])
            update(q[3],coil.spring_length,layer=="coil")
            for k in stage.visible:stage.assets[k].matrix_world=matrix(w.mounted(k,s,pose))
            view=np.array(v.target)
            target=np.array([13.,-36.-s["shift"],100.])
            focus=target+(view-target)*np.array([.96,.94,.92])
            close=m.gate(i,(105.,132.),(148.,168.))+.91*m.gate(i,(20.,30.),(36.,48.))
            blend_light(stage,s["light"],focus,close)
            weight=m.gate(i,(9.,21.),(37.,59.))
            if weight>0.:
                bulb=stage.bars["Key"]
                data=bulb.data
                initial=bulb.matrix_world.copy()
                original=data.energy,data.size,data.size_y
                stage.box("Key",(41.,123.,161.),focus,29.,88.,65.)
                aim=Matrix.LocRotScale(bulb.location,bulb.rotation_euler,bulb.scale)
                bulb.matrix_world=initial.lerp(aim,weight)
                data.energy,data.size,data.size_y=[m.mix(x,y,weight) for x,y in zip(original,(data.energy,data.size,data.size_y))]
        opacity=m.ease(i,299.,318.)
        stage.floor.hide_render=opacity<.001
        fade.inputs["To Min"].default_value=opacity
        tags={k:v.project(t.locate(s,pose,k)) for k in ANCHORS[name]}
        proof=dict(scene=name,mesh_error=error,index=s["local"],layer=layer,primary=s["primary"],overlay=s["overlay"],alpha=s["alpha"],
            phase=phase,separation=s["shift"],q=q.tolist(),points=tags,source=s["trace"],time=s["clock"],alignment=list(pose[-1]),
            compression=coil.compression,span=coil.spring_length,force_N=coil.force,travel=m.DRIVE.travel(q[3]),spin=q[5]-q[2])
        if name=="belt":
            p=t.locate(s,pose,m.DRIVEN_KEY)
            proof["rim"]=v.project(p+np.array([-25.,-3.,-1.1]))
        if name=="spring":
            proof["spring_tip"]=m.sightline(s,pose)["pixels"][m.ELASTIC]
        if name=="hub":
            p=t.locate(s,pose,m.AXLE)
            proof["motor"]=v.project(p+np.array([-15.,-4.,7.]))
            proof["chip"]=v.project(t.locate(s,pose,m.VIEWER))
        stage.stamp(frame,v,proof)
    stage.start(shots,sources()+files+[Path(__file__),Path(t.__file__),Path(w.__file__),
        ROOT/"blender/feature_supply.py",ROOT/"blender/feature_wheel_leg.py"],draw)


if __name__=="__main__":render(options())
