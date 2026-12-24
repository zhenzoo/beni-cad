from pathlib import Path
import sys
from math import radians
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
import field_studio as field
import voice_studio as voice
import prime_studio as prime
import head_studio as stage
from mathutils import Matrix
from head_relay import passes, verify, STORY, WORK
from relay_render import capture, options


def optics(sc):
    data = stage.load_heads(sc, ["lens05","nest02"], WORK/"lens05", prime.include)
    for o,r,tag,cut,alt in data:
        k = r["id"]
        if k.startswith("Head_Prime_Glass_") or k=="Head_Prime_IR":
            prime.coat(o,r,alt)
        if k.startswith("PCB_") and not alt and ("_Mask_" in k or k.endswith("_Case")):
            field.neck.grade_chip(o,r)
        if k=="PCB_Sensor_U1_Pixel" and not alt:
            stage.tint(o,(.031,.069,.082),.181,.342)
        if alt and k.startswith("PCB_Sensor_U1_"):
            shader = o.data.materials[-1].node_tree.nodes["Principled BSDF"]
            shader.inputs["Base Color"].default_value = (.312,.331,.365,1.)
    return data


def includes(layer, k, r, tag, cut, alt):
    if layer=="bore":
        return (alt or cut=="whole") and (voice.service(k) or k=="Head_Cowl_Dorsal")
    if layer=="cut":
        return (alt or cut=="whole") and (tag=="lens05" or k.startswith("PCB_Sensor"))
    if alt:
        return False
    if layer=="shell":
        return not k.startswith("Head_Bed") and (not k.startswith("PCB_") or k.startswith(("PCB_Micro","PCB_SD","PCB_Eye","PCB_Sensor"))) and not k.startswith(("Head_Flex_","Head_Fan"))
    if layer=="array":
        return tag in ("cap02","visor01","roof03","lens05","ears03")
    if layer=="mic":
        return voice.service(k)
    if layer=="voice":
        return tag=="voice04" and not k.startswith(tuple("Head_Speaker_"+v for v in ("Tube","Line","Plug","Solder","Braid","Pot")))
    if layer=="motor":
        return True
    if layer=="elements":
        return k.startswith("PCB_Sensor") or prime.lens_offset(k,r)>0.
    if layer=="lens":
        return tag=="lens05" or k.startswith("PCB_Sensor")
    if layer=="pixel":
        return k.startswith("PCB_Sensor")
    if layer=="image":
        return k.startswith(("PCB_ISP","PCB_Sensor","Head_Flex_Image"))
    if layer=="isp":
        return k.startswith("PCB_ISP")
    if layer=="bridge":
        return k.startswith(("PCB_ISP","PCB_CPU","Head_Flex_Bridge"))
    if layer=="cpu":
        return k.startswith("PCB_CPU")
    if layer=="whole":
        return True
    raise ValueError(layer)


def render(a):
    print(verify(),flush=True)
    sc = stage.setup_head(a.width,a.samples)
    faces = {"shell","mic","voice","bore","array"}
    source = voice.scene_set(sc, "ears03")
    for obj,r,tag,cut,alt in source:
        obj.name = "Housing / "+obj.name
    lens = optics(sc)
    motor = field.turntable(sc)
    all_objs = source+lens+motor
    for o,*_ in all_objs:
        o.hide_render = o.hide_viewport = True
    visible = {}
    for layer in set(k for s in passes() for k in s.faces):
        rows = source if layer in faces else motor if layer=="motor" else lens
        subset = [(o,r,tag) for o,r,tag,cut,alt in rows if includes(layer,r["id"],r,tag,cut,alt)]
        visible[layer] = subset
        print(layer,len(subset),flush=True)
    for layer,expected in {
        "shell":{"Head_Mic1_Inlet","Head_MicroSD_Cover","Head_Speaker_Grille"},
        "mic":{"PCB_Mic1_U1_Diaphragm","Head_Mic1_Web"},
        "bore":{"Head_Mic1_Inlet","PCB_Mic1_U1_Diaphragm","Head_Mic1_Sleeve","Head_Mic1_Web"},
        "voice":{"Head_Speaker_Grille","Head_Speaker_Cone"},
        "cut":{"PCB_Sensor_U1_Pixel",*["Head_Prime_Glass_"+str(n) for n in range(1,8)]},
        "image":{"Head_Flex_Image","PCB_ISP_U1_Case","PCB_Sensor_U1_Pixel"},
        "bridge":{"PCB_CPU_U1_Case","PCB_ISP_U1_Case","Head_Flex_Bridge"},
        "motor":{"Head_Yaw_Magnets","Head_Yaw_Stator"}
    }.items():
        missing = expected - {r["id"] for o,r,tag in visible[layer]}
        if missing:
            raise ValueError((layer,missing))
    lamp = next(ob for ob in sc.objects if ob.name.startswith("Fill"))
    previous = None
    def draw(s, layer):
        nonlocal previous
        if previous != layer:
            for o,r,tag in visible.get(previous,[]):
                o.hide_render = o.hide_viewport = True
            for o,r,tag in visible[layer]:
                o.hide_render = o.hide_viewport = False
            previous = layer
        view = s.view
        pos,u,v = view.camera()
        cam = sc.camera
        cam.data.lens, cam.data.shift_x, cam.data.shift_y = view.lens,u,v
        cam.matrix_world = Matrix.Translation(stage.U*stage.Vector(pos)) @ Matrix(view.basis()).transposed().to_4x4()
        ev,w,x,y,z,tx,ty,tz,dx,dy = s.light
        sc.view_settings.exposure = ev
        lamp.data.energy, lamp.data.size, lamp.data.size_y = w,dx,dy
        stage.position(lamp,(x,y,z),(tx,ty,tz))
        rot = Matrix.Rotation(radians(s.lift),4,"Z")
        cage = Matrix.Rotation(radians(s.lift*.5*(1.+.794/11.75)),4,"Z")
        zero = Matrix.Identity(4)
        pieces = []
        for o,r,tag in visible[layer]:
            role = r["motion"]
            o.matrix_world = rot if tag!="swivel02" or role=="yaw_rotor" else cage if role=="yaw_cage" else zero
            if r["id"] in ("Head_Prime_Glass_1","Head_Prime_Glass_7","PCB_Mic1_U1_Diaphragm","Head_Mic1_Inlet",
                           "Head_Mic1_Web","Head_Mic1_Sleeve","Head_Cowl_Dorsal","Head_Speaker_Cone","Head_Yaw_Stator",
                           "Head_Flex_Image","Head_Flex_Bridge","PCB_Sensor_U1_Pixel","PCB_CPU_U1_Case","PCB_ISP_U1_Case"):
                pieces.append(r["id"])
        return dict(count=len(visible[layer]),yaw=s.lift,pieces=pieces)
    files = [Path(__file__), ROOT/"cad/head_relay.py", STORY/"yawcap.npz", STORY.parent/"aperture.json"]
    files.extend(ROOT/"blender"/(k+".py") for k in ("head_studio","voice_studio","prime_studio","neck_studio","field_studio","card_studio","shot_design"))
    files.extend(WORK/tag/file for tag in (*voice.MODULES,"swind01","hall02")
                 for file in ("assembly.json","studio.npz" if tag=="swind01" else "assembly.npz"))
    files.extend(WORK/tag/file for tag in ("ears03","lens05") for file in ("section.json","section.npz"))
    capture(a,passes(),sc,draw,files)


if __name__=="__main__":
    render(options())
