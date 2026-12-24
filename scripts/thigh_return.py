from rig_pair import *
from build_module import group
from leg_shell import plastics
def form(job):
    t=time.monotonic()
    origin,meta=read_module("trunk02")
    d=App.newDocument("Beni_Thigh_Return")
    base=group(d,"Beni_Assembly")
    srcs={}
    rows=[]
    shape=plastics()[1]
    if len(shape.Solids)!=1 or not shape.isValid():raise ValueError("skin")
    for r in meta["parts"]:
        k=r["id"]
        if not k.startswith("Thigh_Return_Shell_"):continue
        src=origin.getObject(k)
        root=group(d,r["parent_group"],base)
        new=shape.copy() if k.endswith("Left") else shape.mirror(O,Y)
        q=clone(d,src,k,root,new,opposite=False)
        ext=q.Shape.BoundBox
        dV=src.Shape.Volume-new.Volume
        if not 0<dV<src.Shape.Volume*.35:raise ArithmeticError((dV,new.Volume))
        print(k,round(dV,3),new.isValid(),len(new.Faces),flush=True)
        r.update(dims_mm=[round(x,4) for x in (ext.XLength,ext.YLength,ext.ZLength)],volume_mm3=round(new.Volume,4),
            mass_g=round(new.Volume*r["density_g_cm3"]*.001,6),face_count=len(new.Faces),solid_count=len(new.Solids))
        r["detail"].update(relief_radius_start_mm=31.,relief_radius_full_mm=54.,reference_thickness_mm=1.62,inner_panel_thickness_mm=1.00)
        r["evidence"]+=". Official tutorial Ep4-CN 3251-3335, cantilever sweep past optical housing."
        rows.append(r)
    App.closeDocument(origin.Name)
    if len(rows)!=2:raise KeyError(job)
    finish(d,rows,dict(board_count=0,boards={}),job,srcs,set(),t)
if __name__=="__main__":form(sys.argv[1])
