import os
from pathlib import Path
import numpy as np


def art(obj,x,y,path,alpha=0.,intensity=.0):
    import bpy
    uv=obj.data.uv_layers.new(name="Assembly UV")
    vi=np.empty(len(obj.data.loops),"i4")
    obj.data.loops.foreach_get("vertex_index",vi)
    xy=np.column_stack((x,y))
    uv.data.foreach_set("uv",xy[vi,:].ravel().astype("f4"))
    m=obj.active_material.copy()
    obj.data.materials[0]=m
    nodes=m.node_tree.nodes
    links=m.node_tree.links
    ink=nodes.new("ShaderNodeTexImage")
    ink.location=(-1165,460)
    ink.image=bpy.data.images.load(str(path),check_existing=True)
    ink.image.pack()
    ink.extension="EXTEND"
    p=nodes.get("Principled BSDF")
    albedo=p.inputs["Base Color"]
    if albedo.links:
        mix=albedo.links[0].from_node
        if mix.type=="MIX_RGB":
            links.new(ink.outputs["Color"],mix.inputs[1])
        else:
            links.new(ink.outputs["Color"],albedo)
    else:links.new(ink.outputs["Color"],albedo)
    if intensity:
        bump=nodes.new("ShaderNodeBump")
        bump.location=(7,-204)
        bump.inputs["Strength"].default_value=intensity
        bump.inputs["Distance"].default_value=.000023
        links.new(ink.outputs["Color"],bump.inputs["Height"])
        if p.inputs["Normal"].links:links.new(p.inputs["Normal"].links[0].from_socket,bump.inputs["Normal"])
        links.new(bump.outputs[0],p.inputs["Normal"])
    return m


def gauge(obj,v,root):
    image=root/"cad/mfg_parts/gauge_4s.png"
    if obj.name=="BMS_Mask":
        m=art(obj,.5-v[:,1]/37.8,.5+(v[:,2]-2.)/59.2,image,intensity=.33)
        m.name="Beni • 4S / legend over laminated copper"
        p=m.node_tree.nodes["Principled BSDF"]
        p.inputs["Coat Weight"].default_value=.375
    elif obj.name in {"BMS_U1","BMS_U2","BMS_F1","BMS_Q1","BMS_Q2","BMS_R1"}:
        label="Q1" if obj.name=="BMS_Q2" else obj.name[4:]
        src=image.with_name(f"gauge_{label}.png")
        h,v0=-v[:,1],v[:,2]
        def scale(a):return (a-a.min())/(a.max()-a.min())
        x,y=scale(h),scale(v0)
        if obj.name=="BMS_Q2":x,y=1.-x,1.-y
        m=art(obj,x,y,src)
        m.name="4S / "+label
    if obj.name.startswith("Cell_") and obj.name.endswith("_Wrap"):
        import math
        x0=.5*(float(v[:,0].min())+float(v[:,0].max()))
        y0=.5*(float(v[:,1].min())+float(v[:,1].max()))
        x=np.mod(np.arctan2(v[:,1]-y0,v[:,0]-x0)/(2*math.pi)+.47,1.)
        if y0<0:x=np.mod(x+.5,1.)
        y=(v[:,2]-2.+32.50)/64.73
        m=art(obj,x,y,image.with_name("pack_sleeve.png"))
        m.name="4S / blue PET sleeve"
        uv=obj.data.uv_layers.active.data
        ids=np.empty(len(uv),dtype=np.int32)
        obj.data.loops.foreach_get("vertex_index",ids)
        u=x[ids].reshape((-1,3))
        wrap=(u.max(axis=1)-u.min(axis=1)>.49)[:,None]
        u=u+np.where((u<.5)&wrap,1.,0.)
        uv.foreach_set("uv",np.column_stack((u.ravel(),y[ids])).ravel().astype("f4"))
        next(n for n in m.node_tree.nodes if n.type=="TEX_IMAGE").extension="REPEAT"
