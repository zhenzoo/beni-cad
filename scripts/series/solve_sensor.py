from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json
import numpy as np
from archive_stack import HISTORY,BOARDS,ROOT,sha,read
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts")]
import FreeCAD as App
import Part
import Mesh
from build_module import PartRegistry,group,CMF_PALETTE
import head_card as hc
from head_profile import LIFT


def run(dest):
    packet=np.load(HISTORY)
    info=json.loads(str(packet["meta"]))
    board=BOARDS/"Sensor.json"
    assert sha(board)==info["cards"]["Sensor"]["digest"]
    c=read(board)
    with TemporaryDirectory(prefix="head_",dir=dest.parent) as folder:
        hc.PANELS=Path(folder)
        (hc.PANELS/"Sensor.json").write_text(json.dumps(info["layer"]),"utf8")
        np.savez(hc.PANELS/"Sensor.npz",**{k:packet[k] for k in packet.files if k!="meta"})
        d=App.newDocument("Sensor_Rebuild")
        try:
            reg=PartRegistry(d)
            parents=group(d,hc.GROUP)
            deck=hc.Deck(d,reg,group(d,"Head_Electronics_Sensor",parents),c,CMF_PALETTE)
            hc.populate(deck)
            d.recompute()
            names={r["id"] for r in reg.items}
            assert len(names)==len(reg.items)
            fn=hc.PANELS/"Rebuilt.FCStd"
            d.saveAs(str(fn))
        finally:
            App.closeDocument(d.Name)
        d=App.openDocument(str(fn))
        try:
            records={}
            for name in sorted(names):
                o=d.getObject(name)
                if o.TypeId=="Mesh::Feature":
                    m=o.Mesh
                    assert m.isSolid() and not m.hasNonUniformOrientedFacets() and m.CountFacets>0
                    records[name]=dict(type="Mesh",faces=m.CountFacets,volume=abs(m.Volume))
                else:
                    q=o.Shape
                    assert not q.isNull() and q.isValid() and q.Volume>0.,name
                    records[name]=dict(type="BRep",solids=len(q.Solids),volume=q.Volume)
                if name.startswith("PCB_Sensor_Copper"):
                    assert o.GeometryHash==sha(board)
                    key=name.removeprefix("PCB_Sensor_")
                    known=info["layer"]["items"][key]["native_volume_mm3"]
                    vertices,faces=m.Topology
                    xyz=np.array([tuple(p) for p in vertices],dtype=np.float64)
                    idx=np.asarray(faces,dtype=np.int32)
                    def measure(x,f):
                        tri=(x-x.mean(0))[f]
                        return abs(float(np.einsum("ij,ij->",tri[:,0],np.cross(tri[:,1],tri[:,2]))/6.))
                    actual=measure(xyz,idx)
                    source=measure(packet[key+"v"].astype(np.float64),packet[key+"i"].reshape(-1,3))
                    assert len(idx)==len(packet[key+"i"].reshape(-1,3))
                    assert abs(source-actual)<1.e-6 and abs(actual-known)<.003,(name,known,source,actual)
                    recentered=Mesh.Mesh(([App.Vector(*p) for p in (xyz-xyz.mean(0)).tolist()],list(map(tuple,idx.tolist()))))
                    assert recentered.isSolid() and recentered.CountFacets==len(idx)
                    local=abs(recentered.Volume)
                    records[name].update(integral_mm3=actual,source_mm3=source,artwork_mm3=known,local_mm3=local)
            assert len([k for k in records if k.startswith("PCB_Sensor_Copper_")])==len(c["layers"])
        finally:
            App.closeDocument(d.Name)
    board_x,y,z=c["loc"]
    zmin,zmax=c["foil_z"][-1],c["foil_z"][0]
    spikes={}
    i=info["controls"]["missing_via"]["removed"]
    q=c["vias"][i]
    assert q["lo"]==0 and q["hi"]==7 and q["net"]=="AV_2V8"
    start=App.Vector(board_x+zmin,y+q["x"],z+q["y"])
    mark=Part.makeCylinder(q["drill"]*.5,zmax-zmin,start,App.Vector(1.,0.,0.))
    for name,shape in [("filled",mark)]:
        points,faces=shape.tessellate(.001)
        spikes[name+"_v"]=np.asarray([tuple(p) for p in points])
        spikes[name+"_i"]=np.asarray(faces)
    summary=dict(history=sha(HISTORY),board=sha(board),lift=LIFT,records=records,via=i,drill=q["drill"],via_span=zmax-zmin,
        freecad=App.Version()[:3],terminals=info["cards"]["Sensor"]["solder"])
    with dest.open("xb") as fp:
        np.savez_compressed(fp,summary=np.array(json.dumps(summary)),**spikes)
    print(dest.name,len(records),q,flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
