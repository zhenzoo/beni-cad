from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
import assembly_take as take
from assembly_film import Release,DIR

def design(name,f,n):
    p=f/(n-1.)
    clear=0.
    if name=="pack":
        q=.217*min(f/33.,1.)
        u=take.ease(q,.066,.214)
        v=curve(f,(0,(152.,10.,-36.,0.,113.,170.,86.,1192.,551.)),
            (10,(139.,11.,-49.,0.,107.,137.,91.,1186.,538.)),
            (23,(106.,14.,-36.,0.,110.,187.,93.,1027.,534.)),
            (36,(127.,18.,-55.,0.,106.,126.,96.,1229.,537.)),
            (57,(154.,12.,-55.,0.,106.,109.,101.,1209.,535.)))
        shift=128.*u
        v=V(v.az,v.elevation,v.target[0]-shift,*v.target[1:],v.height_mm,v.lens,v.u,v.v)
        clear=ease(f,31.,43.)
    elif name=="supply":
        q=.217+.2*min(f/25.,1.)
        v=curve(f,(0,(140.,11.,-39.,0.,111.,144.,108.,1234.,557.)),
            (13,(120.,12.,-29.,0.,109.,119.,114.,1107.,558.)),
            (22,(136.,9.,-21.,0.,107.,98.,115.,1171.,531.)),
            (37,(16.,9.,-19.,0.,109.,83.,102.,1207.,543.)),
            (52,(8.,3.,-18.62,0.,114.88,34.,113.,1197.,534.)))
    elif name=="socket":
        q=.264+.142*(.42*p+.58*ramp(f,2.,42.))
        v=curve(f,(0,(64.,12.,-19.,16.,110.,39.,113.,1166.,543.)),
            (14,(139.,13.,-22.,24.2,110.,34.,99.,1178.,536.)),
            (30,(158.,5.,-24.,26.7,109.5,28.,102.,1201.,542.)),
            (44,(164.,1.,-24.8,27.,109.5,27.,102.,1185.,553.)))
    else:raise ValueError(name)
    return dict(view=v.__dict__,phase=q,clear=clear)

def transparent(stage,pack):
    groups={}
    for k in pack:
        r=stage.parts[k]
        if r["motion"]=="pack" and not r["is_outer_shell"]:continue
        casing=k in ("Battery_Pack_Housing","Battery_Pack_Nose")
        o=stage.assets[k]
        for i,base in enumerate(o.data.materials):
            code=(base.name,casing)
            if code not in groups:
                m=base.copy()
                m.name="Power   /   "+base.name
                p=m.node_tree.nodes.get("Principled BSDF")
                if p is None:raise ValueError((k,base.name))
                m.surface_render_method="BLENDED"
                if hasattr(m,"use_transparency_overlap"):m.use_transparency_overlap=False
                groups[code]=m,p.inputs["Alpha"]
            o.data.materials[i]=groups[code][0]
    return [(.119 if code[1] else .009,a) for code,(m,a) in groups.items()]

def setup(stage):
    job=get(DIR/"layout.json")
    proof=get(DIR/"release_audit.json")
    if not (job["source"]==sha(DOC) and proof["take"]==sha(ROOT/"cad/assembly_take.py")):raise ValueError("release")
    controller=Release(stage.sc,stage.assets,stage.parts,stage.rig,stage.pose,job["spacing"])
    stage.visible=set(controller.tracks)
    stage.release=controller.local
    stage.data.extend([DIR/"layout.json",DIR/"release_audit.json",ROOT/"cad/assembly_take.py",ROOT/"blender/assembly_film.py"])
    return controller

def render_scene(a):
    shots=batch(a,design)
    stage=Stage(a)
    controller=setup(stage)
    installed=set(controller.tracks)
    body=stage.visible_body()
    def by(*groups):
        return {k for k in installed if stage.parts[k]["motion"] in groups}
    pack={k for k in installed if stage.parts[k]["top_module"].startswith("Mod_02")}
    board=by("board","tinned","laminate")
    support=by("bay","dock_screw","board_screw")
    base=stage.include("PDB_Cradle")
    harness=by(*["loom_"+k for k in take.PORTS],*["tail_"+k for k in take.PORTS])
    covers=transparent(stage,pack)
    if not len(covers):raise ValueError("casing")
    stage.floor.hide_render=True
    current=None
    def draw(row,dt):
        nonlocal current
        name=row["group"]
        f=row["local"]
        q=row["phase"]
        controller.pose(q)
        if current!=name:
            stage.lighting(-.813)
            stage.box("Fill",(-160.,80.,167.),(-22.,0.,115.),31.,69.,176.)
            if name=="pack":
                stage.box("Rim",(-102.,-134.,228.),(-184.,0.,108.),52.,94.,25.)
                stage.box("Key",(-306.,115.,245.),(-183.,0.,113.),69.,117.,143.)
            else:
                stage.box("Key",(-153.,127.,204.),(-21.,3.,108.),54.,89.,109.)
                stage.box("Rim",(63.,7.,189.),(-22.,0.,111.),25.,152.,38.)
                stage.box("Top",(14.,34.,61.),(-26.,15.,109.),6.,78.,20.)
                stage.bars["Rim"].data.specular_factor=.35
            current=name
        if name=="pack":
            stage.set((body|pack|board|support|harness|base) if f<32 else pack)
            for alpha,socket in covers:socket.default_value=1.-row["clear"]*(1.-alpha)
        elif name=="supply":
            stage.set((body-pack)|support|board|base|harness if f<17 else (board|harness if f<23 else board))
            if f>=23:stage.sc.view_settings.exposure=-.618
        elif name=="socket":
            stage.set(board|harness)
        view=View(**row["view"])
        data=dict(time=q,shell=row["clear"],stroke=take.pull(q),connector=take.UNPLUG*take.ease(q,.272,.398))
        if name=="pack":
            k="Cell_2_Wrap"
            p=point(stage.ref[k]@controller.local[k].matrix_basis,stage.fixed[k])
            diff=p-stage.xyz[k]-Vector(take.shift(controller.tracks[k],q))
            if diff.length>.0001:raise ValueError(("latch path",diff))
            data["cell"]=view.project(p)
        stage.stamp(row,view,data)
    stage.start(shots,[Path(__file__)],draw)

if __name__=="__main__":render_scene(options())
