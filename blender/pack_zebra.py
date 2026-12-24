import sys
from pathlib import Path
import bpy
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from pack_studio import newscene,shot
from drive_cycles import pose


def bands():
    m=bpy.data.materials.new("Reflected stripe test")
    m.use_nodes=True
    tree=m.node_tree
    nodes=tree.nodes
    link=tree.links.new
    axis=nodes.new("ShaderNodeVectorMath")
    axis.operation="DOT_PRODUCT"
    axis.inputs[1].default_value=(.310,.721,.605)
    normal=nodes.new("ShaderNodeNewGeometry")
    link(normal.outputs["Normal"],axis.inputs[0])
    phase=nodes.new("ShaderNodeMath")
    phase.operation="MULTIPLY"
    phase.inputs[1].default_value=47.
    link(axis.outputs["Value"],phase.inputs[0])
    wave=nodes.new("ShaderNodeMath")
    wave.operation="SINE"
    link(phase.outputs[0],wave.inputs[0])
    band=nodes.new("ShaderNodeMapRange")
    band.inputs["From Min"].default_value=.05
    band.inputs["From Max"].default_value=.18
    band.inputs["To Min"].default_value=.007
    band.inputs["To Max"].default_value=1.62
    link(wave.outputs[0],band.inputs["Value"])
    out=nodes.new("ShaderNodeEmission")
    link(band.outputs[0],out.inputs["Color"])
    link(out.outputs[0],nodes["Material Output"].inputs[0])
    return m,axis


def run(job):
    scene,objects,styles,folder=newscene(job,1440,6,True,"profile",False)
    m,axis=bands()
    for label in ("sleek","socket","hand"):
        pose(scene,objects,shot(label))
        if label=="socket":axis.inputs[1].default_value=(.274,.701,-.677)
        for obj,tag,v,t in objects:
            if obj.name in ("Battery_Pack_Housing","Battery_Pack_Nose"):
                obj.data.materials[0]=m
        scene.render.filepath=str(folder/(label+".png"))
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":run(sys.argv[-1])
