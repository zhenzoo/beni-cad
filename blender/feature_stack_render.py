from pathlib import Path
import sys,bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import Stage,options,ANCHORS,point,head_yaw,translate,pivot
from feature_traction import jobs
from field_studio import card_move
import assembly_take as take
import feature_stack as t
from feature_stack import DATA,SHOTS

class Stack(Stage):
    def feedback(self,row):
        bpy.context.view_layer.update()
        ret=super().feedback(row)
        for k in ANCHORS[ret["scene"]]:
            pt=point(self.assets[k].matrix_world,self.fixed[k])
            shown=k in self.visible and not self.assets[k].hide_render
            ret["anchors"][k]=dict(world=list(pt),pixel=list(self.camera.project(pt)),visible=shown)
        return ret

def render(a):
    shots=jobs(a,t.COUNT,t.profile,"stackA","stackB")
    frames=set(t.rerender())
    if any(row["local"] not in frames for row in shots):raise ValueError("unchanged frame")
    stage=Stack(a)
    sensor=stage.include("PCB_Sensor_","Head_Flex_Image")
    isp=stage.include("PCB_ISP_")
    cpu=stage.include("PCB_CPU_")
    sink=stage.include("Head_X5")
    pair=stage.include("Head_Flex_Bridge","Head_ISP","Head_Fan","PCB_Fan_")|cpu|isp|sensor
    microphones=stage.include("PCB_Mic","Head_Flex_Mic","Head_Mic1_","Head_Mic2_","Head_Mic3_")
    card=stage.include("Head_MicroSD_")
    yaw=stage.include("PCB_Yaw_","PCB_Encoder_","Head_Yaw_Winding","Head_Yaw_Stator","Head_Yaw_Insulation","Head_Yaw_Magnet","Head_Yaw_Wire","Head_Yaw_Sleeve","Head_Yaw_PCB_Bolts","Head_Yaw_Standoff","Head_Yaw_Bearing1_","Head_Yaw_Sensing","Head_Hall")
    body=stage.visible_body()
    def by(*labels):
        return {k for k,p in stage.parts.items() if p["motion"] in labels}
    harness=by(*[p+k for p in ("loom_","tail_") for k in take.PORTS])
    mount=by("board","tinned","laminate","bay","dock_screw","board_screw")|harness|stage.include("PDB_Cradle")
    pack={k for k,p in stage.parts.items() if p["top_module"].startswith("Mod_02")}
    masks=dict(isp=sensor|isp,x5=pair|microphones,keep=body|card|isp,yaw=yaw,pack=body|pack|mount)
    physical={k for k in pair if stage.parts[k]["motion"]=="head_rotor"}
    sd={k for k in card if stage.parts[k]["motion"] in ("sd_cap","sd_card")}
    if len(sd)!=4 or not physical:raise ValueError("card or fan")
    selected=set.union(*masks.values())|sink
    stage.free(selected)
    stage.floor.hide_render=True
    axis=stage.anchor("Head_Yaw_Rim")
    cooler=stage.anchor("Head_FanShaft")
    home=stage.ref
    current=None
    def draw(row,dt):
        nonlocal current
        i=row["local"]
        land=row["mode"]
        s=t.profile(i)
        view=s["camera"]
        if current!=land:
            stage.lighting(-.665)
            if land in ("isp","x5"):
                stage.box("Fill",(-72.,-104.,214.),(6.,0.,182.),21.,98.,43.)
                stage.box("Rim",(73.,103.,215.),(16.,0.,184.),38.,126.,29.)
                stage.box("Key",(-70.,55.,343.),(8.,0.,191.),61.,173.,122.)
                stage.box("Top",(93.,-68.,240.),(13.,0.,184.),19.,35.,134.)
                stage.bars["Key"].data.specular_factor=.362
            elif land=="keep":
                stage.lighting(-.875)
                stage.box("Fill",(-177.,-109.,217.),(-21.,0.,181.),39.,65.,148.)
                stage.box("Rim",(-70.,56.,94.),(-39.,1.,174.),14.,51.,35.)
            elif land=="yaw":
                stage.box("Rim",(12.,96.,212.),(13.66,0.,157.),27.,86.,19.)
                stage.box("Key",(98.,-52.,206.),(13.66,0.,157.),38.,91.,59.)
            elif land=="pack":
                stage.lighting(-.813)
                stage.box("Fill",(-160.,80.,167.),(-22.,0.,115.),31.,69.,176.)
                stage.box("Rim",(-102.,-134.,228.),(-184.,0.,108.),52.,94.,25.)
                stage.box("Key",(-306.,115.,245.),(-183.,0.,113.),69.,117.,143.)
            else:raise KeyError(land)
            current=land
        stage.set(masks[land]|(sink if land=="x5" and i<77 else set()))
        top=translate(0.,0.,s["lift"])
        for k in sink:stage.assets[k].matrix_world=top@home[k]
        roll=pivot(cooler,s["fan"])
        for k in physical:stage.assets[k].matrix_world=roll@home[k]
        for k in sd:stage.assets[k].matrix_world=home[k]@card_move(stage.parts[k],s["slip"])
        for k in yaw:
            q=head_yaw(stage.parts[k]["document"],stage.parts[k])
            stage.assets[k].matrix_world=pivot(axis,q*s["azimuth"])@home[k]
        data={k:v for k,v in s.items() if k!="camera"}
        data.update(layer=land,flex=view.project(stage.anchor("Head_Flex_Image")),bridge=view.project(stage.anchor("Head_Flex_Bridge")))
        stage.stamp(row,view,data)
    stage.start(shots,[Path(__file__),ROOT/"cad/feature_stack.py",ROOT/"cad/module_transmission.py",ROOT/"blender/feature_traction.py",ROOT/"blender/field_studio.py",ROOT/"blender/product_studio.py",ROOT/"cad/assembly_take.py",DATA/"logic02/shots.json",DATA/"supply03/shots.json"],draw)

if __name__=="__main__":render(options())
