from pathlib import Path
import hashlib,sys,json
import numpy as np
from tempfile import TemporaryDirectory
from archive_senses import HISTORY,ROOT,read,sha,CHECK
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts")]
import FreeCAD as App
import Part
from optic_relief import relieved,cups,CAM


def run(out):
    bundle=np.load(HISTORY)
    info=json.loads(str(bundle["meta"]))
    data=bundle["native"].tobytes()
    assert hashlib.sha256(data).hexdigest()==info["prior"]
    old=Part.Shape()
    old.importBrepFromString(data.decode("ascii"))
    ref=read(CHECK/"pupil_clearance.json")
    params=info["cut"]
    assert CAM==68.75 and params["slope"]==4.535 and params["front_land_mm"]==56.
    shape,cutter=relieved(old,params["radius_mm"])
    assert len(shape.Solids)==1 and shape.isValid()
    dist=[x.distToShape(cutter)[0] for x in cups(1.42)]
    assert np.allclose(dist,ref["inner_mm"],atol=1.e-5,rtol=0.) and min(dist)>0
    with TemporaryDirectory(dir=out.parent,prefix="visor-") as tmp:
        f=Path(tmp)/"relief.FCStd"
        d=App.newDocument("PupilRelief")
        try:
            a=d.addObject("Part::Feature","Dorsal")
            b=d.addObject("Part::Cone","Opening")
            a.Shape=old
            b.Radius1=params["radius_mm"]
            b.Radius2=b.Radius1.Value+params["slope"]*2.
            b.Height=2.
            b.Placement=App.Placement(App.Vector(56.,0.,CAM),App.Rotation(App.Vector(0.,1.,0.),90.))
            cut=d.addObject("Part::Cut","DorsalFinished")
            cut.Base=a
            cut.Tool=b
            d.recompute()
            d.saveAs(str(f))
        finally:
            App.closeDocument(d.Name)
        d=App.openDocument(str(f))
        try:
            d.recompute()
            new=d.DorsalFinished.Shape
            assert new.isValid() and len(new.Solids)==1
            assert abs(new.Volume-shape.Volume)<.01,(new.Volume,shape.Volume)
            assert abs(ref["mass_loss_mm3"]-old.Volume+new.Volume)<.01
            delta=old.common(cutter)
            assert delta.isValid() and len(delta.Solids)==2
            residual=delta.Volume+new.Volume-old.Volume
            print("fast volume residual",residual,flush=True)
            assert len(delta.common(new).Solids)==0
            assert len(new.cut(old).Solids)==0
            print("readback",old.Volume,new.Volume,delta.Volume,len(new.Faces),dist,flush=True)
            stamp=dict(version=App.Version()[:3],source=sha(HISTORY),features=[q.TypeId for q in d.Objects],
                clearance=dist,volumes=[old.Volume,new.Volume,delta.Volume],radius=d.Opening.Radius1.Value,
                outside=new.optimalBoundingBox(False,False).XMax)
            stamp["direct_residual"]=residual
            store={"finished":np.frombuffer(new.exportBrepToString().encode("ascii"),np.uint8),
                   "removed":np.frombuffer(delta.exportBrepToString().encode("ascii"),np.uint8)}
            for key,part in [("chips",delta),("tool",cutter)]:
                v,i=part.tessellate(.005)
                store[key+"_v"]=np.array([tuple(q) for q in v])
                store[key+"_f"]=np.asarray(i,np.uint32)
            d.Opening.Radius1=params["radius_mm"]-.1
            d.recompute()
            alt=d.DorsalFinished.Shape
            assert alt.isValid() and alt.Volume-new.Volume>.1
            stamp["variant_mm3"]=alt.Volume
            d.Opening.Radius1=params["radius_mm"]
            d.recompute()
            check=d.DorsalFinished.Shape
            assert check.isValid() and abs(check.Volume-new.Volume)<1.e-5
            stamp["restored_mm3"]=check.Volume
            with out.open("xb") as fp:
                np.savez_compressed(fp,meta=np.array(json.dumps(stamp)),**store)
        finally:
            App.closeDocument(d.Name)
    print(out.name,stamp,flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
