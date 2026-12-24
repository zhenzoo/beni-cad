import json
from pathlib import Path
import os
import sys
import numpy as np
import FreeCAD as App
import Part

from archive_leg import SHELL,CARRIER,EXTRA,DATA,ROOT,sha


def restore(packet,id):
    shape=Part.Shape()
    shape.importBrepFromString(bytes(packet[id+"_solid"]).decode("ascii"))
    assert shape.isValid() and len(shape.Solids)>0
    assert np.allclose(list(shape.Placement.Base),packet[id+"_placement"],atol=1e-7)
    v=packet[id+"_v"]
    lo=np.min(v,0)
    hi=np.max(v,0)
    bounds=shape.optimalBoundingBox(False)
    b=np.array([bounds.XMin,bounds.YMin,bounds.ZMin,bounds.XMax,bounds.YMax,bounds.ZMax])
    assert np.max(abs(np.r_[lo,hi]-b))<.18,(id,b,lo,hi)
    return shape


def run(path):
    package=DATA/"series/leg-history.npz"
    source=np.load(package)
    index=json.loads(str(source["index"]))
    data={}
    volumes={}
    sections={}
    for i in range(1,6):
        shell=restore(source,f"{i}_{SHELL}")
        volume=[]
        for name in EXTRA if i<=2 else [CARRIER]:
            id=f"{i}_{name}"
            part=restore(source,id)
            if name==CARRIER:
                faces=[(f.Surface.Center,f.Surface.Radius) for f in part.Faces
                       if isinstance(f.Surface,Part.Cylinder) and abs(f.Surface.Axis.y)>.999]
                def one(match):
                    matches=[(center,r) for center,r in faces if match(center,r)]
                    assert len(matches)==1,matches
                    return matches[0]
                base=one(lambda c,r:abs(c.x+70)<.01 and c.y<6 and r>8)
                ear=one(lambda c,r:abs(c.x+70)<.01 and c.y>30. and r>6)
                root=one(lambda c,r:abs(c.x+47.3)<.01 and c.y>30 and abs(r-2.47)<.01)
                sections[str(i)]=[ear[1],root[0].z,base[1]]
            joint=part.common(shell)
            assert not joint.isNull() and joint.isValid()
            v=sum(abs(s.Volume) for s in joint.Solids)
            data[id+"_sites"]=np.array([[*s.CenterOfMass,abs(s.Volume)] for s in joint.Solids])
            assert np.isfinite(v) and v>=-1e-8
            assert (v>1.e-6)==(i in (1,4)),(id,v)
            if v>1.e-6:
                assert joint.isValid() and len(joint.Solids)>0
                vertices,tris=joint.tessellate(.011)
                data[id+"_v"]=np.asarray([list(x) for x in vertices],np.float32)
                data[id+"_i"]=np.asarray(tris,np.int32)
                assert len(tris)>0
                if i==4:
                    previous=index["4"]["confirmed"][0]
                    assert set(previous["id"])=={CARRIER,SHELL}
                    assert abs(v-previous["volume_mm3"])<1e-6
            volume.append(v)
            print(id,round(v,6),len(joint.Solids),flush=True)
        volumes[str(i)]=volume
    sys.path.insert(0,str(ROOT/"cad"))
    from rig_motion import motion_frames,STAND_HIP,STAND_KNEE
    from kinematics import SAG
    transforms=motion_frames(STAND_HIP,STAND_KNEE,SAG)
    assert np.allclose(transforms["crank"],transforms["thigh"])
    assert np.allclose(np.subtract(sections["4"],sections["5"]),[1.18,.75,0.])
    assert np.isclose(sections["5"][0],7.63)
    import leg_shell as leg
    from industrial import rounded_profile
    from math import tan,radians
    for j,y in enumerate((leg.START,leg.FRONT)):
        wire=rounded_profile(leg.HOOD,y,tan(radians(leg.DRAFT))*(leg.START-y))
        assert wire.isClosed() and wire.isValid() and len(wire.Edges)==18
        data["ring"+str(j)]=np.array([list(v) for v in wire.discretize(Number=380)])
    outside,_,lid,*_=leg.plastics()
    placed=outside.common(lid).Volume
    moved=lid.copy()
    moved.translate(App.Vector(3.,0.,0.))
    intersection=outside.common(moved)
    assert placed<1e-6 and intersection.isValid() and intersection.Volume>1.
    vertices,tris=intersection.tessellate(.032)
    data["hatch_v"]=np.asarray([list(v) for v in vertices],np.float32)
    data["hatch_i"]=np.asarray(tris,np.int32)
    data["summary"]=np.array(json.dumps(dict(volumes_mm3=volumes,freecad=App.Version()[:3],
        sections_mm=sections,offset_mm3=intersection.Volume,source=sha(package))))
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("xb") as fp:
        np.savez_compressed(fp,**data)


if __name__=="__main__":
    run(Path(sys.argv[1]))
