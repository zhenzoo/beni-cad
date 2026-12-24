from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from card_studio import *
from mathutils import Euler

def eyes(m):
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    gen=n.new("ShaderNodeTexCoord")
    loc=n.new("ShaderNodeVectorMath")
    loc.operation="SUBTRACT"
    loc.inputs[1].default_value=(.5,.5,.518)
    link(gen.outputs["Generated"],loc.inputs[0])
    scale=n.new("ShaderNodeVectorMath")
    scale.operation="MULTIPLY"
    scale.inputs[1].default_value=(.001,1.94,1.97)
    link(loc.outputs[0],scale.inputs[0])
    norm=n.new("ShaderNodeVectorMath")
    norm.operation="LENGTH"
    link(scale.outputs[0],norm.inputs[0])
    fade=n.new("ShaderNodeValToRGB")
    ramp=fade.color_ramp
    ramp.interpolation="B_SPLINE"
    ramp.elements[0].color=(.952,.942,.90,1.)
    ramp.elements[1].color=(.11,.157,.21,1.)
    for f,rgb in [(.47,(.81,.873,.942)),(.728,(.672,.736,.806)),(.859,(.63,.69,.753)),(.97,(.39,.49,.58))]:
        ramp.elements.new(f).color=(*rgb,1.)
    link(norm.outputs[1],fade.inputs[0])
    p=n["Principled BSDF"]
    link(fade.outputs[0],p.inputs["Emission Color"])
    link(fade.outputs[0],p.inputs["Base Color"])
    p.inputs["Emission Strength"].default_value=1.65

def render(job):
    sc=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=1920,samples=14,studio=True))
    sc.render.engine="BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples=19
    sc.eevee.use_raytracing=False
    rig(sc,center=(-.069,0.,.743),radius=.954,az=132.,watts=1.07)
    sc.render.image_settings.compression=12
    sc.render.image_settings.color_mode="RGB"
    path=WORK/job
    a=json.loads((path/"outline.json").read_text("utf8"))
    CMF.update(LED_EYE_EMISSIVE=Finish("dce3e4",.394,.01,.057,.005,.12,.13))
    with np.load(path/"outline.npz") as b:
        for r in a:
            k=r["id"]
            o=body(b[k+"v"],b[k+"i"],r)
            sc.collection.objects.link(o)
            if k=="EyeL":eyes(o.active_material)
    for i,q in enumerate([at(0)]+[SimpleNamespace(f=0,view=View(az,el,(0.,0.,76.5),85. if el==0. else 127.,960.,536.,465.),sub="stack") for az,el in [(0.,0.),(-90.,0.),(180.,0.),(0.,90.)]]):
        expose(sc,[],q)
        sc.view_settings.exposure=-1.05
        sc.render.filepath=str(path/f"{i:04}.png")
        bpy.ops.render.render(write_still=True)
if __name__=="__main__":render(sys.argv[-1])
