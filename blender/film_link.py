from pathlib import Path
import argparse
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import Stage,View,SHOTS,read,Walker,TrackFloor,DATA,prepare,publish
from feature_macro import bpy,Matrix,translate,head_yaw,pivot,point,lens,src,transforms,active,choose
from film_paths import street,shift,sources,select,OFFSET,original
import feature_sight as sight
import feature_performer as person
import feature_layout as table
import numpy as np

THIS = Path(__file__)
FLOOR = ROOT/"blender/feature_ground.py"
PRODUCT = ROOT/"blender/product_studio.py"


def proof(row):
    return dict(view=row["view"],type=row["mode"],yaw=row["head"],fraction=row["alpha"])


def runner(a,rows):
    sc,assets,parts,rig,pose = read()
    floor = prepare(sc,a)
    person.lights(sc,floor)
    bench = street()["dash"]["sequence"][0]
    pilot = Walker(sc,assets,parts,"standard")
    pilot.pose(bench)
    shadow = person.Shadows(floor)
    player = person.Performer(sc)
    def on(r):
        return r["group"].startswith(("widen","field","listen"))
    player.controls([r for r in rows if on(r)])
    def draw(row,dt):
        lens(sc,View(**row["view"]))
        pilot.pose(dict(bench,head=row["head"]))
        player.body.hide_render = not on(row)
        if on(row):
            state = player.apply(row)
            shadow.position(state["soles"])
        else:
            for k in ("soleL","soleR","stride"):
                shadow.set(k,0.,0.,.4,.4,0.)
    def check(row):
        r = player.counters.get((row["group"],row["local"]))
        if on(row)!=(r is not None):
            raise ValueError("actor visibility")
        return dict(**proof(row),**pilot.readback(bench),time=row["moment"],runner=r)
    work = [person.CURVE,person.CAPTURE,person.SURFACE,Path(person.__file__),Path(person.actor.__file__),
            ROOT/"blender/track_gait.py",PRODUCT]
    publish(sc,a,rows,sources()+work+[THIS],draw,check)


def asphalt(a,rows):
    before, = {r["group"] for r in rows}
    name = "stand" if before=="widenA" else "recover"
    data = street()[name]["sequence"][-1]
    offset = (data["wheel"][0],0.,0.) if name=="stand" else tuple(-x for x in OFFSET)
    sc,assets,parts,rig,pose = read()
    floor = prepare(sc,a)
    pilot = Walker(sc,assets,parts,data["tire"])
    track = TrackFloor(floor,data["tire"])
    def draw(row,dt):
        lens(sc,shift(View(**row["view"]),offset))
        pilot.pose(data)
        track.trace(data)
    def check(row):
        return dict(**proof(row),**pilot.readback(data),shift=offset)
    publish(sc,a,rows,sources()+[THIS,PRODUCT,FLOOR],draw,check)


def layout(a,rows):
    stage = Stage(a)
    reg = table.register()
    used,bolts = table.hardware(stage,reg)
    grid = {}
    for name,r in reg["groups"].items():
        at = translate(*reg["grid"][name])@translate(*(-np.array(r["center"])))@Matrix(r["basis"]).to_4x4()
        if abs(at.determinant()-1.)>.00001:
            raise ValueError(name)
        for k in r["keys"]:
            if k in used:
                raise ValueError(("duplicate",k))
            used.add(k)
            grid[k] = at@stage.ref[k]
    if used!={k for k in stage.assets if active(k,"standard")}:
        raise ValueError("part census")
    stage.free(grid)
    for k,m in grid.items():
        stage.assets[k].matrix_world = m
    row = street()["recover"]["sequence"][-1]
    base,pairs = transforms(row)
    display = bpy.data.collections.new("Recovered")
    stage.sc.collection.children.link(display)
    for k,part in stage.parts.items():
        if not active(k,"offroad") or not choose(k,part):
            continue
        o = stage.assets[k].copy()
        o.parent = None
        display.objects.link(o)
        motion = pairs[src.side(k)].get(part["motion"],base)
        turn = row["head"]*head_yaw(part["document"],part)
        o.matrix_world = translate(*OFFSET)@motion@Matrix.Rotation(turn,4,"Z")
        o.hide_render = False
    stage.floor.scale *= 2.47
    stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .536
    stage.lighting(-.724)
    stage.box("Key",(-409,-202,869),(0,0,0),1280,810,535)
    stage.box("Rim",(431,610,532),(0,0,0),1190,870,221)
    stage.box("Fill",(503,-502,246),(0,0,0),438,261,675)
    stage.box("Top",(-627,342,756),(0,0,0),563,536,223)
    stage.bars["Rim"].data.specular_factor = .48
    stage.bars["Top"].data.specular_factor = .39
    stage.set(grid)
    def draw(row,dt):
        stage.stamp(row,View(**row["view"]),dict(type=row["mode"],fraction=row["alpha"],pieces=bolts,
            objects=len(grid),exterior=len(display.objects),shift=OFFSET,reference=reg["grid"]["fixings"]))
    stage.start(rows,sources()+[THIS,PRODUCT,Path(table.__file__),table.REGISTER,table.GEOMETRY,table.SOURCE],draw)


def closeup(a,rows):
    stage = Stage(a)
    film = sight.Film(stage,[dict(group="silicon",local=39),dict(group="window",local=0)])
    body = stage.visible_body()
    mic = stage.include("Head_Mic1_","Head_Mic2_","Head_Mic3_")
    chip = stage.include("PCB_Sensor_")
    glass = stage.include("Head_Prime_")|chip
    stereo = {k for k in stage.include("Stereo_","PCB_EyeCam","PCB_Pair_") if "Bridge_Screw" not in k}
    isp = chip|stage.include("Head_Flex_Image","PCB_ISP_")
    group = isp|stage.include("Head_Flex_Bridge","Head_ISP","Head_Fan","PCB_Fan_","PCB_CPU_","PCB_Mic","Head_Flex_Mic")|mic
    sets = dict(studio=body,front=body,sensor=chip,optic=glass,chest=body,stereo=stereo,
                port=body|mic,shell=body|mic,outside=body|mic,circuit=group,isp=isp)
    stage.free(set().union(*sets.values()))
    origin = stage.anchor("Head_Yaw_Rim")
    eye = {k:head_yaw(stage.parts[k]["document"],stage.parts[k]) for k in body|mic}
    previous = None
    def lights(mode):
        stage.lighting()
        stage.floor.hide_render = mode!="studio"
        if mode in ("sensor","optic"):
            stage.box("Fill",(-6,-102,235),(60,0,176.65),29,98,38)
            stage.box("Rim",(163,102,229),(63,0,176.65),57,152,38)
            stage.sc.view_settings.exposure = -.542
        elif mode in ("stereo","chest"):
            stage.box("Fill",(98,-132,151),(60,0,87),34,126,54)
            if mode=="stereo":
                stage.box("Rim",(116,64,117),(63,0,88),18,64,11)
                stage.box("Key",(157,-39,73),(64,0,86),31,93,35)
                stage.box("Top",(40,5,12),(60,0,83),13,86,49)
                for o in stage.bars.values():
                    o.data.specular_factor = .213
                stage.sc.view_settings.exposure = -.433
        elif mode in ("port","shell","outside"):
            stage.lighting(-.816)
            stage.box("Fill",(40,-128,233),(24,0,180),27,135,75)
            if mode=="shell":
                turn = pivot(origin,-original("ears",53)["yaw"])
                for o in stage.bars.values():
                    o.matrix_world = turn@Matrix.LocRotScale(o.location,o.rotation_euler,o.scale)
        elif mode in ("isp","circuit"):
            stage.lighting(-.665)
            stage.box("Fill",(-72,-104,214),(6,0,182),21,98,43)
            stage.box("Rim",(73,103,215),(16,0,184),38,126,29)
            stage.box("Key",(-70,55,343),(8,0,191),61,173,122)
            stage.box("Top",(93,-68,240),(13,0,184),19,35,134)
            stage.bars["Key"].data.specular_factor = .362
    def draw(row,dt):
        nonlocal previous
        mode = row["mode"]
        view = View(**row["view"])
        changed = mode!=previous
        if changed:
            lights(mode)
            stage.set(sets[mode])
            for k in stage.visible:
                stage.assets[k].matrix_world = stage.ref[k]
        if row["head"]:
            turns = {}
            for k in stage.visible:
                degree = eye.get(k,0.)
                if degree:
                    if degree not in turns:
                        turns[degree] = pivot(origin,degree*row["head"])
                    stage.assets[k].matrix_world = turns[degree]@stage.ref[k]
        plate,t = {"sensor":("silicon",39),"front":("window",0)}.get(mode,("off",0))
        film.show(dict(group=plate,local=t,section=False,beam=0.))
        pins = {}
        for key in ("Head_Prime_Window","PCB_Sensor_U1_Pixel","Stereo_Cover_Glass_Left","Head_Mic1_Inlet","PCB_ISP_U1_Case"):
            if key in stage.visible:
                pt = point(stage.assets[key].matrix_world,stage.fixed[key])
                pins[key] = dict(xyz=list(pt),uv=list(view.project(pt)))
        stage.stamp(row,view,dict(type=mode,yaw=row["head"],fraction=row["alpha"],pins=pins,plate=plate))
        previous = mode
    playlist = sorted(rows,key=lambda r:(r["mode"],r["group"][:-1],r["local"]))
    stage.start(playlist,sources()+[THIS,Path(sight.__file__),PRODUCT,sight.EVIDENCE,sight.actor_lens()],draw)


def cli():
    p = argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("kind",choices=("runner","street","table","macro"))
    p.add_argument("--sample",nargs="*")
    p.add_argument("--samples",type=int,default=11)
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--mode",default="fast")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    test = {}
    for item in a.sample or []:
        name,indices = item.split(":")
        test[name] = [int(x) for x in indices.split(",")]
    rows = select(a.kind,test)
    if test and len(rows)!=sum(map(len,test.values())):
        raise ValueError(("coverage",len(rows),test))
    {"runner":runner,"street":asphalt,"table":layout,"macro":closeup}[a.kind](a,rows)


if __name__=="__main__":
    cli()
