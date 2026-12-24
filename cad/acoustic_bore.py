import json
from head_skin import *

def seal(b):
    b.scope="Head_Acoustic_Interlayer"
    b.trace="Mic1-Mic3 Gerber precursor data. T5838 DS-000383 1.2 figs 36-38."
    b.assumption="Cured resin closing the unplated bore wall at etched copper layers. Nominal model only."
    for i,(x,y) in enumerate(MIC):
        mid="Mic"+str(i+1)
        data=json.loads((ROOT/"cad"/"mfg_parts"/"head"/(mid+".json")).read_text("utf8"))
        center=data["loc"][2]
        u,v,idr=data["acoustic"][0]
        if abs(data["loc"][0]-v-x)>.00001 or abs(data["loc"][1]+u-y)>.00001:raise ValueError(mid)
        bore=idr
        plugs=[]
        for z,d in zip(data["foil_z"],data["layers"]):
            zc=z+center
            plugs.append(rim(x,y,.491,bore,zc-d*.5,zc+d*.5))
        b.put("Head_"+mid+"_Prepreg",compound(plugs),"拾音孔壁树脂 "+str(i+1),"PCB_GLASS","层压树脂填充退铜区，固化后钻通声孔",
              ["PCB_"+mid+"_Core","PCB_"+mid+"_Mask_F"],"mic_stack","laminated",dimension=dict(PortDiameter=2*bore,ResinDiameter=.982))
