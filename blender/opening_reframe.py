from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import bpy
import feature_intro
import feature_traction
import opening_balance as trim
from feature_stage import options,DATA
from assembly_sources import get,sha,dump
from shot_design import View
from types import SimpleNamespace

def render(a):
    group=a.shots[0].split(":")[0]
    is_pack=group in ("battery","batteryfull")
    if not is_pack and group!="driveA":raise KeyError(group)
    camera={}
    @bpy.app.handlers.persistent
    def witness(scene,ctx=None):
        cam=scene.camera
        if cam is None:return
        camera[scene.frame_current]=[float(t) for t in (cam.data.shift_x,cam.data.shift_y,cam.data.lens)]
    bpy.app.handlers.render_write.append(witness)
    if is_pack:
        feature_intro.track=SimpleNamespace(**dict(vars(feature_intro.track),battery=trim.battery))
        feature_intro.footage(a)
    else:
        feature_traction.m=SimpleNamespace(**dict(vars(feature_traction.m),profile=trim.profile))
        feature_traction.run(a)
    base=DATA/a.job
    src=base/"shots.json"
    rows=get(src)["frames"]
    measurements={}
    for tag,row in rows.items():
        g,k=tag.rsplit("_",1)
        i=int(k)
        v=View(**row["readback"]["view"])
        ref=View(**trim.battery(i,g=="battery")["view"]) if is_pack else trim.profile(i)["camera"]
        n=int(Path(row["file"]).stem[1:])
        ox,oy,f=camera[n]
        _,x,y=ref.camera()
        if max(abs(ox-x)*1920,abs(oy-y)*1920,abs(f-ref.lens),abs(v.u-ref.u),abs(v.v-ref.v))>.001:raise ValueError((tag,camera[n],ref))
        measurements[tag]=dict(shift_x=ox,shift_y=oy,focal_length=f,correction_px=trim.correction(i,trim.PACK if is_pack else trim.DRIVE))
    files=[src,Path(__file__),Path(trim.__file__)]
    dump(base/"framing.json",dict(inputs={p.relative_to(ROOT).as_posix():sha(p) for p in files},measurements=measurements))
    print("camera readback",group,len(measurements),flush=True)

if __name__=="__main__":render(options())
