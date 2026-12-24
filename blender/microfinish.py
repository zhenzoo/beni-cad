import bpy
from drive_cycles import U


def granular(m,depth=.041,wear=.097):
    tree=m.node_tree
    nodes=tree.nodes
    p=nodes.get("Principled BSDF")
    original=p.inputs["Base Color"].links[0].from_socket
    grain=next(node for node in nodes if node.type=="TEX_NOISE")
    grain.name="Emboss • 235 µm"
    grain.inputs["Scale"].default_value=1./(U*.235)
    grain.inputs["Detail"].default_value=1.95
    bump=next(node for node in nodes if node.type=="BUMP")
    bump.inputs["Distance"].default_value=U*depth
    bump.inputs["Strength"].default_value=.70
    blend=nodes.new("ShaderNodeMixRGB")
    blend.name="Pearl • resin flecks"
    blend.location=(-46,-115)
    blend.blend_type="MULTIPLY"
    blend.inputs[0].default_value=wear
    tree.links.new(original,blend.inputs[1])
    tree.links.new(grain.outputs["Fac"],blend.inputs[2])
    tree.links.new(blend.outputs[0],p.inputs["Base Color"])
    p.inputs["Coat Weight"].default_value=.16
    p.inputs["Coat Roughness"].default_value=.224
    if "Coat Normal" in p.inputs:tree.links.new(bump.outputs[0],p.inputs["Coat Normal"])
    p.inputs["IOR"].default_value=1.52


def bar_light(m,p):
    tree=m.node_tree
    nodes=tree.nodes
    connect=tree.links.new
    axis=nodes.new("ShaderNodeSeparateXYZ")
    axis.location=(-1255,810)
    tex=nodes.new("ShaderNodeTexCoord")
    tex.location=(-1470,810)
    connect(tex.outputs["Generated"],axis.inputs[0])
    def op(code,a,b,col,level):
        node=nodes.new("ShaderNodeMath")
        node.operation=code
        node.location=(col,level)
        connect(a,node.inputs[0])
        if b is not None:
            if isinstance(b,float):node.inputs[1].default_value=b
            else:connect(b,node.inputs[1])
        return node.outputs[0]
    u=op("SUBTRACT",axis.outputs["Y"],.5,-1095,1150)
    u=op("MULTIPLY",u,3.294,-920,1150)
    u=op("FRACT",u,None,-755,1150)
    u=op("SUBTRACT",u,.5,-589,1150)
    u=op("MULTIPLY",u,8.6,-418,1150)
    a=op("MULTIPLY",u,u,-230,1150)
    v=op("SUBTRACT",axis.outputs["Z"],.54,-754,882)
    v=op("MULTIPLY",v,2.22,-578,882)
    b=op("MULTIPLY",v,v,-409,882)
    r=op("ADD",a,b,-23,1000)
    tint=nodes.new("ShaderNodeValToRGB")
    tint.name="SOC • diffusion"
    tint.location=(158,991)
    ramp=tint.color_ramp
    ramp.interpolation="B_SPLINE"
    ramp.elements[0].color=(.97,1.,.474,1.)
    ramp.elements.new(.18).color=(.76,1.,.134,1.)
    ramp.elements.new(.69).color=(.206,.72,.03,1.)
    ramp.elements[1].color=(.035,.142,.004,1.)
    connect(r,tint.inputs["Fac"])
    connect(tint.outputs["Color"],p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value=2.34
    p.location=(527,320)
    nodes["Material Output"].location=(923,240)


def pack_lights(scene):
    for obj in scene.objects:
        if obj.type!="LIGHT":continue
        key=obj.name.split()[0]
        obj.data.energy*={"Key":1.225,"Rim":1.65,"Fill":.718,"Top":1.25}[key]
        obj.data["power_W"]=obj.data.energy
        if key=="Key":
            obj.data.size*=.86
        if key=="Rim":obj.data.size_y*=.81
    scene.view_settings.exposure=-.446
    for obj in scene.objects:
        if obj.name.startswith("Studio • floor"):
            p=obj.active_material.node_tree.nodes.get("Principled BSDF")
            p.inputs["Base Color"].default_value=(.017,.022,.031,1.)
            p.inputs["Coat Weight"].default_value=.045
            p.inputs["Roughness"].default_value=.462
            p.inputs["Specular IOR Level"].default_value=.235
