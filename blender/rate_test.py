import bpy
import sys
import time
import argparse
import math
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from wheel_studio import composition,install
from esc_studio import decorate,pose_labels,mask_relief
from slate_studio import rig,signcheck
from drive_cycles import make_scene,matrix,load_geometry,pose,WORK,U


def shoot(job,engine,samples,res):
    path=WORK/job
    scene=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=res,samples=samples,studio=True))
    scene.render.engine=engine
    scene.eevee.taa_render_samples=samples
    scene.eevee.use_raytracing=False
    scene.render.image_settings.file_format="PNG"
    meta=signcheck(path)
    objects=load_geometry(scene,path)
    labels=decorate(scene,objects,meta)
    mask_relief(scene,objects,path)
    rig(scene,center=(-.52,.68,-.48),radius=1.26,az=65.,watts=.997)
    scene.view_settings.exposure=-.21
    scene.render.film_transparent=False
    t=time.time()
    for i,s in enumerate(("wheel","wheel","wheel","plate","plate","plate","rear","rear")):
        f,off=composition(s)[:2]
        from dataclasses import replace
        f.view=replace(f.view,az=f.view.az+i*3.)
        pose(scene,objects,f)
        install(objects,f,off)
        pose_labels(objects,labels)
        scene.render.filepath=str(path/("rate_"+engine+str(i)+".png"))
        now=time.time()
        bpy.ops.render.render(write_still=True)
        print("Completed",i,s,round(time.time()-now,2),round(time.time()-t,2),flush=True)


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    shoot(args[0],args[1],int(args[2]),int(args[3]))
