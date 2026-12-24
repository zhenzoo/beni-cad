from pathlib import Path
import sys,bpy,math
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import Stage,options,ANCHORS,point,matrix,Vector
from feature_traction import jobs
from feature_supply import transparent,setup
from feature_train_render import cover
import feature_feed as t
from feature_feed import events,DATA

class Feed(Stage):
    def feedback(self,row):
        bpy.context.view_layer.update()
        ret=super().feedback(row)
        for k in ANCHORS[ret["scene"]]:
            pt=point(self.assets[k].matrix_world,self.fixed[k])
            shown=k in self.visible and not self.assets[k].hide_render
            ret["anchors"][k]=dict(world=list(pt),pixel=list(self.camera.project(pt)),visible=shown)
        drift=[]
        for k in events.PORTS:
            label="PDB_Port_"+k+"_Crimp"
            got=point(self.assets[label].matrix_world,self.fixed[label])
            drift.append((got-self.xyz[label]+Vector((ret["connector"],0.,0.))).length)
        if max(drift)>.0002:raise ValueError(("loom",row,max(drift)))
        ret["wire_error"]=max(drift)
        return ret

def render(a):
    shots=jobs(a,t.COUNT,t.profile,"feedA","feedB")
    if any(row["local"]<t.START for row in shots):raise ValueError("unchanged frame")
    stage=Feed(a)
    controller=setup(stage)
    installed=set(controller.tracks)
    body=stage.visible_body()
    def by(*groups):
        return {k for k in installed if stage.parts[k]["motion"] in groups}
    pack={k for k in installed if stage.parts[k]["top_module"].startswith("Mod_02")}
    board=by("board","tinned","laminate")
    support=by("bay","dock_screw","board_screw")
    base=stage.include("PDB_Cradle")
    harness=by(*["loom_"+k for k in events.PORTS],*["tail_"+k for k in events.PORTS])
    masks=dict(ready=body|pack|board|support|harness|base,pack=pack,loaded=(body-pack)|support|board|base|harness,loom=board|harness,board=board)
    machine=cover(stage,installed)
    covers=transparent(stage,pack)
    stage.floor.hide_render=True
    def draw(row,dt):
        i=row["local"]
        s=t.profile(i)
        layer=row["mode"]
        q=s["time"]
        view=s["camera"]
        controller.pose(q)
        u=s["cable"]
        for obj,rule,ref in controller.anchors:
            ks=controller.positions[rule]
            if any(k in harness for k in ks):
                if not set(ks)<=harness:raise ValueError(("paired release",ks[:3]))
                obj.matrix_basis=matrix(events.local(rule,u,ref))
                if rule.shape:
                    if rule.shape!="lead":raise ValueError(rule)
                    for key in controller.wires[rule]:key.value=s["connector"]/events.UNPLUG
        stage.set(machine(controller,q) if layer=="machine" else masks[layer])
        for alpha,socket in covers:socket.default_value=1.-s["shell"]*(1.-alpha)
        if layer=="machine":stage.lighting()
        else:
            blend=t.ease(i,45.,65.)
            def lerp(x,y):
                return (1.-blend)*np.array(x)+blend*np.array(y)
            board_light=t.ease(i,80.,91.)-t.ease(i,102.,115.)
            stage.lighting(-.813+.195*board_light)
            stage.box("Fill",(-160.,80.,167.),(-22.,0.,115.),31.,69.,176.)
            stage.box("Key",lerp((-306.,115.,245.),(-153.,127.,204.)),lerp((-183.,0.,113.),(-21.,3.,108.)),*lerp((69.,117.,143.),(54.,89.,109.)))
            stage.box("Rim",lerp((-102.,-134.,228.),(63.,7.,189.)),lerp((-184.,0.,108.),(-22.,0.,111.)),*lerp((52.,94.,25.),(25.,152.,38.)))
            stage.bars["Rim"].data.specular_factor=(1.-blend)*stage.initial["Rim"][4]+blend*.35
            if blend>0.:
                top=stage.bars["Top"]
                a0=top.matrix_world.copy()
                start=top.data.energy,top.data.size,top.data.size_y
                stage.box("Top",(14.,34.,61.),(-26.,15.,109.),6.,78.,20.)
                from mathutils import Matrix
                m=Matrix.LocRotScale(top.location,top.rotation_euler,top.scale)
                top.matrix_world=a0.lerp(m,blend)
                top.data.energy,top.data.size,top.data.size_y=lerp(start,(top.data.energy,top.data.size,top.data.size_y))
        data={k:v for k,v in s.items() if k!="camera"}
        data.update(layer=layer)
        if s["scene"]=="pack":
            k="Cell_2_Wrap"
            pt=point(stage.ref[k]@controller.local[k].matrix_basis,stage.fixed[k])
            if (pt-stage.xyz[k]-Vector(events.shift(controller.tracks[k],q))).length>.0001:raise ValueError(("latch path",i))
            data["cell"]=view.project(pt)
        stage.stamp(row,view,data)
    stage.start(shots,[Path(__file__),Path(t.__file__),Path(t.drive.__file__),ROOT/"cad/assembly_service.py",ROOT/"cad/module_transmission.py",ROOT/"blender/feature_train_render.py",ROOT/"blender/feature_traction.py",ROOT/"blender/feature_supply.py",DATA/"supply03/shots.json"],draw)

if __name__=="__main__":render(options())
