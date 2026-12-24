from pathlib import Path
import sys,math,bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_traction import Stage,jobs,options,sources
from feature_macro import point,U,matrix
from assembly_film import Release
import assembly_continuous as r
import numpy as np

class Studio(Stage):
    def feedback(self,row):
        bpy.context.view_layer.update()
        state=super().feedback(row)
        errors={}
        distances={}
        for k,target in state["locations"].items():
            obj=self.assets[k]
            if k not in self.visible or obj.hide_render:continue
            local=r.tips()[k] if k in state["pixels"] else self.fixed[k]
            node=self.release[k]
            if obj.parent!=node:raise ValueError(("parent",k))
            used=node.parent.matrix_world@node.matrix_parent_inverse@node.matrix_basis@obj.matrix_parent_inverse@obj.matrix_basis
            got=point(obj.matrix_world,local)
            chain=np.linalg.norm(np.subtract(point(used,local),got))
            if chain>.0006:raise ValueError(("placement chain",row,k,chain))
            err=np.linalg.norm(np.subtract(target,got))
            if err>.0006:raise ValueError(("owner",row,k,err,tuple(got),target))
            distances[k]=float(err)
            if k in state["pixels"]:
                xy=self.camera.project(got)
                errors[k]=float(np.linalg.norm(np.subtract(xy,state["pixels"][k])))
        if not distances and state["layer"]=="body":raise ValueError(("hidden",row))
        if not errors and state["pixels"] and state["layer"]==state["solid"]:raise ValueError(("anchor",row))
        if max(errors.values(),default=0.)>.04:raise ValueError(("screen error",errors))
        state.update(visible=sorted(distances),screen_error=max(errors.values(),default=0.),mount_error=max(distances.values(),default=None))
        return state

def publish(a):
    records=jobs(a,r.SAMPLES,r.profile,"bodyA","bodyB")
    stage=Studio(a)
    stage.sc.render.image_settings.compression=26
    names={rec["mode"] for rec in records}
    sections=names&r.SECTIONS
    keep={k:stage.clip(k) for k in sorted(sections)}
    parts=r.hardware()
    layout=r.get(r.STAGE/"layout.json")
    lift=Release(stage.sc,stage.assets,stage.parts,stage.rig,stage.pose,layout["spacing"])
    if parts!=lift.tracks:raise ValueError("track identity")
    stage.release=lift.local
    stage.visible=frozenset(parts)
    stage.mode=None
    keep["body"]=set(parts)
    keep["ports"]={k for k,track in parts.items() if track.name!="02" and stage.parts[k]["motion"] not in ("dock_screw","bay")}
    if not set(r.PLUGS)<=keep["ports"] or not {r.LATCH,r.BAY}.isdisjoint(keep["ports"]):raise ValueError("connector access")
    floor=stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links[0].from_node
    def draw(frame,dt):
        i=frame["local"]
        layer=frame["mode"]
        state=r.profile(i)
        v=state["camera"]
        q=state["q"]
        snap=r.measure(state)
        if layer in sections and q!=0.:raise ValueError("section during travel")
        lift.pose(q)
        stage.set(keep[layer],layer if layer in sections else None)
        stage.lighting(-.649-.071*state["floor"])
        stage.floor.hide_render=state["floor"]<.00001
        floor.inputs["To Min"].default_value=state["floor"]
        if layer in sections:
            evidence=stage.slicer.evidence[layer]
            pool=stage.slicer.slices[layer][1]
            if any(stage.assets[k].data!=mesh for k,mesh in pool.items()):raise ValueError("cap replacement")
            snap.update(plane=evidence["hash"],section_mm2=evidence["cap_area_mm2"],partial=len(pool))
        elif not .0<q<1. or i%12==0:
            diffs=[]
            for node,rule,ref in lift.anchors:
                expected=matrix(r.events.local(rule,q,ref))
                diffs.append(np.max(np.abs(np.array(expected)-np.array(node.matrix_basis))))
            if max(diffs)>.0001:raise ValueError(("placement",i,max(diffs)))
            snap["matrix_error"]=float(max(diffs))
        if q>0:
            shape_errors=[]
            for rule,blocks in lift.wires.items():
                value=np.linalg.norm(r.events.target(rule,q))/np.linalg.norm(r.events.target(rule,r.events.key_time(rule)))
                shape_errors.extend(abs(float(key.value)-value) for key in blocks)
            if max(shape_errors)>.0001:raise ValueError("strain")
            snap["flex_error"]=float(max(shape_errors))
        snap.update(layer=layer,travel_mm=r.events.pull(q))
        stage.stamp(frame,v,snap)
    extras=[Path(__file__),Path(r.__file__),ROOT/"cad/opening_balance.py",ROOT/"blender/assembly_film.py",
        r.STAGE/"layout.json",r.STAGE/"release_audit.json",r.PROOF,ROOT/"cad/assembly_spread.py",ROOT/"cad/mfg_parts/chest_bend.json"]
    stage.start(records,extras+sources(),draw)

if __name__=="__main__":publish(options())
