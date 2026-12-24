from pathlib import Path
from torso_unit import *
from body_port import edge_fit,port_relief,add_headers,fixed
from datum_board import rear_laminate,PDB_CONTOUR,PDB_MOUNTS
from torso_barrier import dress
from body_io import BC_PATH,BC_SOURCE,BC_SCOPE


def engineering_frame(job,source,layout):
    out=WORK/job
    if (out/"assembly.FCStd").exists():raise FileExistsError(out)
    out.mkdir(exist_ok=True)
    p=WORK/source
    start=time.monotonic()
    d=App.newDocument("BeniBC2")
    root=group(d,"Beni_Assembly")
    reg=PartRegistry(d)
    groups={k:group(d,k,root) for k in (SKIN_GROUP,PACK_GROUP,FRAME_GROUP,PDB_GROUP,DRIVE_GROUP)}
    b=Torso(reg,groups,PcbLayerCatalog())
    raw={f.stem:Part.read(str(f)) for f in p.glob("*.brep")}
    edge_fit(raw)
    raw["Rail"]=port_relief(raw["Rail"])
    for k,s in raw.items():s.exportBrep(str(out/(k+".brep")))
    shell_parts(b,raw)
    dress(b,raw)
    print("mechanism",len(reg.items),time.monotonic()-start,flush=True)
    add_headers(b)
    print("headers",len(reg.items),time.monotonic()-start,flush=True)
    if layout is None:
        fixed(b,PDB,rear_laminate(),"BC-2 基板安装样件","PCB_FR4","按三个基准孔固定，板边避让电池仓",
            [RECEIVER,"PDB_Blade_Carrier"],joint="fastener_bolted",outline=PDB_CONTOUR,holes=PDB_MOUNTS)
    else:
        from bc_panel import install
        install(b,Path(layout))
    extra=dict(source=source,layout=layout,projection=BC_SOURCE,scope=BC_SCOPE)
    record(d,out,reg.items,b.catalog,extra)
    print("measured",time.monotonic()-start,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("job")
    parser.add_argument("--source",default="body08")
    parser.add_argument("--board")
    opts=parser.parse_args()
    engineering_frame(opts.job,opts.source,opts.board)
