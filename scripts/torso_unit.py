from build_module import WORK,group,PartRegistry,PcbLayerCatalog,check_loaded,App,Part
from torso_stage import *
from candidate_mesh import save_mesh
import argparse
import hashlib
import json
import time


def record(doc,folder,rows,catalog,extra=None):
    doc.recompute()
    model=folder/"assembly.FCStd"
    if model.is_file():raise FileExistsError(model)
    assert len(set(r["id"] for r in rows))==len(rows)
    doc.saveAs(str(model))
    App.closeDocument(doc.Name)
    d=App.openDocument(str(model))
    check_loaded(d,rows)
    save_mesh(d,rows,folder/"assembly.npz")
    meta=dict(parts=rows,sha256=hashlib.sha256(model.read_bytes()).hexdigest(),pcbs=catalog.to_dict(),
        freecad=".".join(App.Version()[:3]),stage=extra or {})
    (folder/"assembly.json").write_text(json.dumps(meta,ensure_ascii=False,indent=1),encoding="utf-8")
    App.closeDocument(d.Name)
    print("Readback",len(rows),sum(r["solid_count"] for r in rows),round(sum(r["mass_g"] for r in rows if not r.get("optional")),2),meta["sha256"],flush=True)


def trial(args):
    path=WORK/args.job
    path.mkdir(exist_ok=True,parents=True)
    if (path/"assembly.FCStd").exists():raise FileExistsError(args.job)
    start=time.monotonic()
    doc=App.newDocument("BeniTorso")
    root=group(doc,"Beni_Assembly")
    reg=PartRegistry(doc)
    groups={k:group(doc,k,root) for k in (SKIN_GROUP,PACK_GROUP,FRAME_GROUP,PDB_GROUP,DRIVE_GROUP)}
    b=Torso(reg,groups,PcbLayerCatalog())
    if args.cache:
        if args.job==args.cache:raise ValueError("cache and destination are equal")
        shapes={f.stem:Part.read(str(f)) for f in (WORK/args.cache).glob("*.brep")}
    else:
        shapes=generate()
    if args.seal:
        from torso_barrier import prepare
        prepare(shapes)
    for name,obj in shapes.items():
        if not obj.isValid():raise ValueError(name)
        obj.exportBrep(str(path/(name+".brep")))
    print("Constructed shells",round(time.monotonic()-start,2),flush=True)
    shell_parts(b,shapes)
    if args.seal:
        from torso_barrier import dress
        dress(b,shapes,path)
    record(doc,path,reg.items,b.catalog,dict(derivation=args.cache,cover=args.seal))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--cache")
    p.add_argument("--seal",action="store_true")
    trial(p.parse_args())
