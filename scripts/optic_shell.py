from optic_relief import *
from rig_pair import finish,clone
from pathlib import Path
import sys,math,time
def update(job):
    now=time.monotonic()
    root=WORK/job
    pupil=get(root/"rays.json")
    cut=get(root/"cut.json")
    if sha(root/"relief.brep")!=cut["shape"] or pupil["hashes"][job]!=cut["shape"]:raise ValueError("candidate")
    if any(not q["clear_chief"] or min(q["frequencies"])<89 for q in pupil["coverage"]):raise ValueError("pupil")
    origin=WORK/"cap03"
    j=get(origin/"assembly.json")
    if sha(origin/"assembly.FCStd")!=cut["source"]:raise ValueError("cowl source")
    item=next(k for k in j["parts"] if k["id"]==KEY)
    shell=Part.Shape()
    shell.read(str(root/"relief.brep"))
    if abs(shell.Volume-cut["after_mm3"])>.001 or not shell.isValid() or len(shell.Solids)!=1:raise ValueError("replacement")
    old=App.openDocument(str(origin/"assembly.FCStd"))
    src=old.getObject(KEY)
    doc=App.newDocument("BeniAperture")
    holder=group(doc,item["parent_group"])
    new=clone(doc,src,KEY,holder,shell,opposite=False)
    App.closeDocument(old.Name)
    density=item["density_g_cm3"]
    vol=shell.Volume
    mass=vol*density*.001
    item.update(mass_g=mass,volume_mm3=vol,face_count=len(shell.Faces),solid_count=1)
    item["detail"]["pupil_relief"]=cut
    item["mount"]="镜头前窗沿视锥让位，双目灯罩由前方压装，侧抽后框与下盖合拢"
    item["confidence"]="The bevel is derived from the candidate lens ray envelope. No manufacturer lens prescription or mold drawings."
    for name,value in [("Mass_g",mass),("Volume_mm3",vol),("MountMethod",item["mount"]),("MountingMethod",item["mount"])]:
        if name in new.PropertiesList:setattr(new,name,value)
    for name,value in [("ApertureOriginX",cut["front_land_mm"]),("RadiusAtOrigin",cut["radius_mm"]),("Slope",cut["slope"])]:
        new.addProperty("App::PropertyFloat",name,"Fit")
        setattr(new,name,value)
    finish(doc,[item],dict(boards={},board_count=0),job,{},set(),now)
    dump(root/"replacement.json",[KEY])
if __name__=="__main__":update(sys.argv[1])
