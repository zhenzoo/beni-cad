from clearance_fix import remake,newdoc,group,finish
from assembly_sources import *
from solid_contact import Library
import time,sys
def generate(output):
    t=time.monotonic()
    rows,docs,_=catalog()
    lib=Library(rows,docs)
    k="PDB_HV_Bond"
    ref=lib.extract(k)
    post=ref
    a=rows[k][1]
    before={}
    for key in [u for u in rows if u.startswith("PDB_HV") and u.endswith("_Sleeve")]:
        coat=lib.extract(key)
        val=ref.common(coat).Volume
        if val>1.e-6:
            post=post.cut(coat)
            before[key]=val
    after={key:abs(post.common(lib.extract(key)).Volume) for key in before}
    if abs(sum(before.values())+post.Volume-ref.Volume)>.00001:raise ValueError("displaced volume")
    if len(post.Solids)!=6 or not post.isValid() or max(after.values())>1.e-6:raise ValueError("potting")
    d,root,reg=newdoc()
    a=dict(a,mating_targets=a["mating_targets"]+sorted(before),joint_type="adhesive_bonded",mount="线束定位并焊接后，六处点胶包覆护套根部")
    remake(reg,group(d,a["parent_group"],root),a,post,dict(dispenses=6,subtractions_mm3=before))
    finish(d,reg.items,dict(boards={},board_count=0),output,{},set(),t)
    dump(WORK/output/"replacement.json",[k])
    dump(WORK/output/"fit.json",dict(before_mm3=before,after_mm3=after,retained_mm3=post.Volume,uses={n:docs[rows[n][0]]["sha256"] for n in [k,*before]}))
    print("potting",before,after)
if __name__=="__main__":generate(sys.argv[1])
