from pack_comparison import *
from assembly_sources import get,AS_BUILT,sha,dump

def make():
    folder=AS_BUILT/"delivery02"
    checks=get(folder/"native_check.json")
    window=get(folder/"viewport.json")
    gui=get(folder/"workbench.json")
    parts=get(ROOT/"web/assets/models/parts_manifest.json")
    dest=ROOT/"deliveries/modules/08-sources.jpg"
    blender=ROOT/"blender/beni_video1_teardown.blend"
    cad=ROOT/"cad/beni_assembly.FCStd"
    assert sha(cad)==checks["cad"]==parts["sources"]["cad"] and sha(blender)==checks["file"]
    assert checks["parts"]==sha(ROOT/"web/assets/models/parts_manifest.json")
    assert window["mode"]=="RENDERED" and window["draw"]==["FINISHED"] and window["lens"]==58. and gui["ui"] and gui["file"]==cad.name
    assert sha(folder/"beni_product_F12.png")==checks["f12"] and checks["count"]==parts["part_count"]
    images=[Image.open(folder/p).convert("RGB") for p in ("FreeCAD.png","BlenderView2.png","beni_product_F12.png")]
    w=2048
    cw=w-116
    y=160
    items=[]
    for im in images:
        h=round(cw*im.height/im.width)
        items.append((y,y+83,y+h+83))
        y+=h+132
    frame=Image.new("RGB",(w,y+20),(17,23,29))
    def put(x,y,label,right=False):
        lab=label.resize((label.width//AA,label.height//AA),Image.Resampling.LANCZOS)
        x-=lab.width if right else 0
        if min(x,y)<0 or x+lab.width>w or y+lab.height>frame.height:raise ValueError((x,y))
        frame.paste(lab,(x,y),lab)
        return x,x+lab.width
    a=put(58,38,framed("Source *files*"))
    put(a[1]+49,55,line("整机源工程","cb",65,CHALK))
    put(w-58,75,line("BENI   /   08","bold",40,STEEL),True)
    cases=parts["shapes"]
    captions=[
        ("FreeCAD   /   beni_assembly.FCStd",f'{cases["Part::Feature"]:,} 个实体对象   ·   {cases["Mesh::Feature"]} 个网格对象'),
        ("Blender   /   beni_video1_teardown.blend","1 帧  合机    /    148 帧  爆炸    /    326 帧  复装"),
        ("F12   /   Product camera",f'{int(window["lens"])} mm   ·   {len(checks["brightness"])} 盏柔光   ·   {len(checks["assignments"])} 类工程材质')]
    for (head,caption),(y,start,end),im in zip(captions,items,images):
        left=put(58,y+8,line(head,"bold",41,CHALK))
        right=put(w-58,y+8,line(caption,"cn",37,SILVER),True)
        if left[1]>right[0]-28:raise ValueError(head)
        frame.paste(im.resize((cw,end-start),Image.Resampling.LANCZOS),(58,start))
    frame.save(dest,quality=97,subsampling=0)
    thumb=frame.copy()
    thumb.thumbnail((696,1320),Image.Resampling.LANCZOS)
    thumb.save(ROOT/"deliveries/video1_preview/plate14.jpg",quality=95)
    dump(folder/"ui_proof.json",dict(sources={p.name:sha(p) for p in [cad,blender,folder/"FreeCAD.png",folder/"BlenderView2.png",folder/"beni_product_F12.png"]},file=sha(dest),size=frame.size))
    print(dest.name,frame.size,dest.stat().st_size)

if __name__=="__main__":make()
