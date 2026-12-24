from pathlib import Path
import sys,bpy,math
from collections import defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_assembly_run import Studio,Release,matrix,U,point,r,options,jobs,sources
import assembly_service as service

def inputs():
    return [Path(__file__),Path(service.__file__),Path(r.__file__),ROOT/"blender/feature_assembly_run.py",ROOT/"blender/verify_service.py",service.CERT,ROOT/"cad/assembly_take.py",ROOT/"cad/opening_balance.py",ROOT/"blender/assembly_film.py",
        r.STAGE/"layout.json",r.STAGE/"release_audit.json",r.PROOF,ROOT/"cad/assembly_spread.py",ROOT/"cad/mfg_parts/chest_bend.json"]

def mount(stage,lift):
    if r.hardware()!=lift.tracks:raise ValueError("track identity")
    revised=service.tracks()
    anchors=[]
    wires=defaultdict(list)
    table=defaultdict(list)
    original={}
    for node,rule,ref in lift.anchors:
        seen={}
        for n,k in enumerate(lift.positions[rule]):
            assigned=revised[k]
            if assigned.peg!=rule.peg or assigned.shape!=rule.shape:raise ValueError(("rig",k))
            if assigned not in seen:
                new=node
                if seen:
                    new=bpy.data.objects.new("Service / "+k,None)
                    lift.group.objects.link(new)
                    new.parent=node.parent
                anchors.append((new,assigned,ref))
                seen[assigned]=new
            if rule.shape:wires[assigned].append(lift.wires[rule][n])
            table[assigned].append(k)
            obj=stage.assets[k]
            obj.parent=lift.local[k]=seen[assigned]
            if k.startswith((service.CLIP,service.BOLTS)):
                if obj.data.users>1:
                    mesh=obj.data.copy()
                    obj.data=stage.full[k]=mesh
                raw=np.empty(len(obj.data.vertices)*3,dtype="f4")
                obj.data.vertices.foreach_get("co",raw)
                original[k]=raw.reshape(-1,3).astype("f8")/U
    if len(original)!=4 or set(lift.local)!=set(revised):raise ValueError("release anchors")
    lift.anchors=anchors
    lift.tracks=revised
    lift.positions=table
    lift.wires=wires
    stage.release=lift.local
    stored={}
    def update(q):
        lift.pose(q)
        high=0.
        for k,raw in original.items():
            v=service.deformed(k,raw,q)*U
            key=v.ravel().astype("f4")
            mesh=stage.full[k]
            if k not in stored or not np.array_equal(stored[k],key):
                mesh.vertices.foreach_set("co",key)
                mesh.update()
                stored[k]=key
            got=np.empty_like(key)
            mesh.vertices.foreach_get("co",got)
            error=np.max(np.abs(got.reshape(-1,3)-v))/U
            if error>.0001:raise ValueError(("mesh",k,q,error))
            high=max(high,float(error))
        return high
    return update

class ServiceStudio(Studio):
    def feedback(self,row):
        state=super().feedback(row)
        errors=[]
        for side in ("Left","Right"):
            for key in ("Timing_Belt","Driven_Pulley","Bearing_Clamp","Flange","Dust_Cowl","Journal_Clip","Flange_Screws"):
                k="Hip_"+key+"_"+side
                obj=self.assets[k]
                if k not in self.visible or obj.hide_render:raise ValueError(("occluded",k))
                got=point(obj.matrix_world,self.fixed[k])
                expected=r.m.xyz(service.moved(k,state["q"]),self.fixed[k])
                errors.append(float(np.linalg.norm(np.subtract(got,expected))))
        if max(errors)>.0006:raise ValueError(("service",row,max(errors)))
        state["service"]["mount_mm"]=max(errors)
        return state

def publish(a):
    records=jobs(a,r.SAMPLES,r.profile,"bodyA","bodyB")
    ids=service.affected()
    cert=r.get(service.CERT)
    if set(cert["frames"])!=ids or set(cert["sides"])!={"Left","Right"}:raise ValueError("coverage")
    for p,d in cert["sources"].items():
        if r.sha(ROOT/p)!=d:raise ValueError(("input",p))
    signature=r.sha(service.CERT)
    if not all(rec["local"] in ids for rec in records):raise ValueError("out of range")
    stage=ServiceStudio(a)
    stage.sc.render.image_settings.compression=26
    parts=r.hardware()
    layout=r.get(r.STAGE/"layout.json")
    lift=Release(stage.sc,stage.assets,stage.parts,stage.rig,stage.pose,layout["spacing"])
    update=mount(stage,lift)
    stage.visible=frozenset(parts)
    stage.mode=None
    keep={"body":set(parts)}
    keep["ports"]={k for k,track in parts.items() if track.name!="02" and stage.parts[k]["motion"] not in ("dock_screw","bay")}
    if not set(r.PLUGS)<=keep["ports"] or not {r.LATCH,r.BAY}.isdisjoint(keep["ports"]):raise ValueError("connector access")
    floor=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    def draw(frame,dt):
        i=frame["local"]
        layer=frame["mode"]
        state=r.profile(i)
        v=state["camera"]
        q=state["q"]
        snap=service.measure(state)
        movement=update(q)
        stage.set(keep[layer])
        stage.lighting(-.649-.071*state["floor"])
        stage.floor.hide_render=state["floor"]<.00001
        floor.inputs["To Min"].default_value=state["floor"]
        if not .0<q<1. or i%12==0:
            diffs=[np.max(np.abs(np.array(matrix(r.events.local(rule,q,ref)))-np.array(node.matrix_basis))) for node,rule,ref in lift.anchors]
            if max(diffs)>.0001:raise ValueError(("placement",i,max(diffs)))
            snap["matrix_error"]=float(max(diffs))
        shape_errors=[]
        for rule,blocks in lift.wires.items():
            value=np.linalg.norm(r.events.target(rule,q))/np.linalg.norm(r.events.target(rule,r.events.key_time(rule)))
            shape_errors.extend(abs(float(key.value)-value) for key in blocks)
        if max(shape_errors)>.0001:raise ValueError("strain")
        snap.update(layer=layer,travel_mm=r.events.pull(q),flex_error=float(max(shape_errors)),
            service=dict(proof=signature,mesh_mm=movement,release_mm=service.progress(q)*service.TRAVEL))
        stage.stamp(frame,v,snap)
    stage.start(records,inputs()+sources(),draw)

if __name__=="__main__":publish(options())
