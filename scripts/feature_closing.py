from feature_letters import *
from feature_titles import parts

@lru_cache(1)
def inventory():return get(MASTER)

def graph(name):
    return [AS_BUILT/"assembly_film/release_audit.json"]

def shade(h,width,opacity):
    if opacity<.01:return
    x=np.clip((np.arange(width)-305.)/(width-305.),0.,1.)
    y=np.minimum(abs(np.arange(H)-173.),abs(np.arange(H)-831.))
    y=np.clip((y-122.)/185.,0.,1.)
    f=lambda u:1.-u*u*(3.-2.*u)
    level=f(y)[:,None]*f(x)[None,:]
    mask=Image.fromarray(np.uint8(np.round(255.*opacity*level)))
    h.im.paste((11,18,24),(0,0,width,H),mask)

def draw(h,r,name,j,a,tip,group):
    if name=="screws":
        shade(h,638,.825*a)
        h.top("Fasteners","紧固件",a,78,96,84,65)
        h.block("Screws","装配螺钉",f'{r["pieces"]} 颗',77,754,envelope(j,6,73,6,8),scale=1.17)
    elif name=="inventory":
        d=inventory()
        n=len(d["top_modules"])
        total=len([k for k,v in parts().items() if v["variant"]!="offroad"])
        if r["count"]!=total:raise ValueError("layout count")
        u=envelope(j,41,81,8,7)
        shade(h,497,.765*u)
        h.top("Parts *laid out*","整机分解",u,76,97,76,63)
        q=envelope(j,48,81,8,7)
        h.t(f"{n} MODULES",78,730,"bold",41,q,CHALK)
        h.t(f"{total:,} 个装配对象",78,796,"cn",44,q,CHALK)
        h.t(f'{len(d["boards"])} 块电路板',78,856,"cn",44,q,CHALK)
    elif name=="whole":return
    elif name=="out":
        u=ease(j,1.,11.)
        h.write(heading("*Beni*",128),77,107,u,key="Beni")
        h.t("双轮相机机器人",79,245,"cb",64,u,CHALK)
        h.t("结构与动作基于工程重建",80,916,"cn",37,ease(j,7.,16.),SILVER)
    else:raise KeyError(name)
