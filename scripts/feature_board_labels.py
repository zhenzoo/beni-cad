from feature_letters import *
from feature_titles import parts

@lru_cache(1)
def boards():return get(MASTER)["boards"]
def graph(name):
    if SHOTS[name].unit=="supply":return [AS_BUILT/"assembly_film/release_audit.json"]
    return [AS_BUILT/"installed_fv.json"]

def draw(h,r,name,j,a,tip,group):
    items=parts()
    label=items[ANCHORS[name][0]]["detail"]
    if name=="isp":
        lanes=items["Head_Flex_Image"]["detail"]["circuit_count"]
        group("Image processor","影像处理器",f'{label["pkg"]}  ·  {lanes} 路排线',662,17)
        u=envelope(j,0,17,4,5)
        if u>.01:h.path((468.,733.),r["flex"],u)
    elif name=="x5":
        lanes=items["Head_Flex_Bridge"]["detail"]["circuit_count"]
        group("Vision processor","视觉推理",f'{label["pkg"]}  /  10 TOPS',647,19)
        v=envelope(j,-1,20,5,5)
        if v>.01:
            h.path((380.,884.),r["bridge"],v)
            h.t(f"{lanes} 路板间排线",78,854,"cn",38,v,SILVER)
    elif name=="keep":
        group("microSD","存储扩展","最高 1 TB",686,17)
    elif name=="yaw":
        slots=sum(k.startswith("Head_Yaw_Winding_") for k in items)
        poles=items["Head_Yaw_Magnets"]["detail"]["pole_count"]
        group("Pan motor","偏航电机",f"{slots} 槽  /  {poles} 极",705,3,34,1.-ease(j,29.,34.))
    elif name=="pack":
        cells=[v["detail"]["size"] for k,v in items.items() if k.startswith("Cell_") and k.endswith("_Wrap")]
        if len(set(cells))!=1:raise ArithmeticError(cells)
        group("Battery pack","电池模组",f"{len(cells)} × {cells[0]}",712,34,48,1.-ease(j,45.,52.),extra=r.get("cell"))
    elif name=="supply":
        layer=boards()["PDB_Carrier_Board"]["layers"]
        group("Power board","配电与充电",f'{label["label"]}  ·  {layer} 层板',691,32,46,1.-ease(j,44.,50.))
    elif name=="socket":
        wires=[items[f"Hip_Drop_{n}_Left"]["detail"]["net"] for n in ("VM","GND","A","B")]
        group("Leg harness","髋膝线束","  ·  ".join(wires),687,9,28,1.-ease(j,26.,32.),duo=True)
    else:raise KeyError(name)
