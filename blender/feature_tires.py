from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from wheel_motion import seam,TIRES,PLATE,SWING
from functools import lru_cache
from mathutils.bvhtree import BVHTree

ROAD=DATA/"road.json"

@lru_cache(1)
def joint():
    data=get(ROAD)["shots"]
    a,b=data["flight"]["sequence"][-1],data["trail"]["sequence"][0]
    if abs(math.remainder(a["spin"][0]-b["spin"][0],math.tau))>1.e-7:raise ValueError("hub registration")
    return a,b

def design(name,f,n):
    a,b=joint()
    j=f+(SHOTS["pinch"].frames if name=="swap" else 0)
    out=SHOTS["pinch"].frames
    v=curve(j,(0,(-65.,14.,0.,-85.,45.,129.,92.,1183.,530.)),
      (8,(-83.,6.,0.,-96.,40.,98.,101.,1199.,535.)),
      (23,(-94.,1.,0.,-97.,40.,81.,117.,1188.,533.)),
      (32,(-95.,3.,0.,-97.,40.,86.,112.,1188.,533.)),
      (out,(-128.,12.,0.,-116.,40.,117.,102.,1188.,521.)),
      (out+11,(-127.,10.,0.,-134.,40.,146.,99.,1168.,530.)),
      (out+24,(-90.,5.,0.,-141.,43.,192.,111.,1131.,525.)),
      (out+37,(-64.,15.,0.,-143.,46.,154.,103.,1169.,523.)),
      (out+50,(-70.,6.,0.,-105.,50.,131.,104.,1183.,527.)),
      (out+58,(-80.,7.,0.,-99.,50.,128.,95.,1180.,524.)),
      (out+67,(-50.,14.,-1.,0.,117.,346.08191919908546,76.,1180.,534.)))
    if j<15:
        v=View(**a["view"]).blend(v,ease(j,-.4,15.))
    s=ease(j,out+11,out+37)
    shift=208.*s
    old=[ease(j,8.,28.)-ease(j,out+9,out+20),68.*ease(j,29.,out+11),-shift]
    new=[ease(j,out+21,out+36)-ease(j,out+53,out+63),68.*(1.-ease(j,out+37,out+53)),208.-shift]
    if any((abs(d)>1.e-4 and d<6. and p<.99999) or (abs(dx)>1.e-4 and d<67.999) for p,d,dx in (old,new)):raise ValueError((j,"seating"))
    z=mix(a["wheel"][2],b["wheel"][2],s)
    return dict(view=v.__dict__,old=old,new=new,axle=z,phase=j)

def render_scene(a):
    shots=batch(a,design)
    stage=Stage(a)
    bare=stage.visible_body()-stage.include(*TIRES)
    mounted=bare|stage.include("Wheel_Quick_Plate","Wheel_Drive_Screws","Wheel_Index_Dot","Wheel_Hub_","Wheel_Star")
    standard=stage.include(TIRES[0])
    offroad=stage.include(TIRES[1],tire="offroad")
    stage.free(mounted|standard|offroad)
    e,t=joint()
    stage.lighting()
    floor=TrackFloor(stage.floor,"standard")
    for key in ("q","spin"):
        x,y=e[key],t[key]
        if key=="q":x,y=x[2:5],y[2:5]
        if any(abs(math.remainder(i-j,math.tau))>1.e-7 for i,j in zip(x,y)):raise ValueError(("axle phase",key))
    fade=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    initial=transforms(t)[1][-1]["wheel"]
    targets=[*ANCHORS["pinch"],*ANCHORS["swap"]]
    for k,p in zip(targets,[(-19.,-26.,-7.),(-19.,-26.,8.),(-42.,-26.,-19.)]):
        mesh=stage.assets[k].data
        tree=BVHTree.FromPolygons([v.co/U for v in mesh.vertices],[list(f.vertices) for f in mesh.polygons])
        local=initial.to_3x3().inverted()@Vector(p)
        nearest,normal,index,distance=tree.find_nearest(local)
        if distance>3.5:raise ValueError((k,distance))
        stage.fixed[k]=tuple(nearest)
        print("landmark",k,tuple(nearest),distance,flush=True)
    def draw(row,dt):
        k=row["phase"]
        f=row["local"]
        series=[(TIRES[0],row["old"],standard),(TIRES[1],row["new"],offroad)]
        level=1.-ease(k,20.,30.)+ease(k,SHOTS["pinch"].frames+49.,SHOTS["pinch"].frames+59.)
        stage.floor.hide_render=level<.002
        fade.inputs["To Min"].default_value=level
        if level>.001:
            footprint=e if k<SHOTS["pinch"].frames else t
            floor.r=footprint["radius"]
            floor.half=96.6 if footprint is e else 99.
            if footprint is t and (footprint["xy"]!=[0.,0.] or "gap" in footprint):raise ValueError("unexpected off-road imprint")
            floor.trace(footprint)
        q=dict(t,wheel=[0.,0.,row["axle"]])
        base,pairs=transforms(q)
        keep=mounted.copy()
        for key in mounted:
            stage.assets[key].matrix_world=pairs[src.side(key)].get(stage.parts[key]["motion"],base)
        for code,(pinch,distance,dx),keys in series:
            if abs(dx)>=207.9999:continue
            keep.update(keys)
            for key in keys:
                n=src.side(key)
                if stage.parts[key]["motion"]!="wheel":raise ValueError(key)
                mat=pairs[n]["wheel"]@matrix(seam(code,key,pinch,distance,side=n))
                stage.assets[key].matrix_world=translate(dx,0.,0.)@mat
        stage.set(keep)
        stage.stamp(row,View(**row["view"]),dict(time=k/RATE,old=row["old"],new=row["new"],hub_phase=t["spin"][0],z=row["axle"]))
    stage.start(shots,[Path(__file__),ROAD,ROOT/"blender/feature_ground.py",AS_BUILT/"web_tool/imprint_Standard.png",ROOT/"cad/wheel_motion.py",ROOT/"cad/rig_motion.py",ROOT/"blender/product_studio.py"],draw)

if __name__=="__main__":render_scene(options())
