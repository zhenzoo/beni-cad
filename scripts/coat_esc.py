import cv2
import numpy as np
import json
import sys
from layout_esc import WORK


def coat(path,j,name,n=3072):
    r=j["radius_mm"]
    k=n/(2*r)
    pixels=np.zeros((n,n),dtype=np.uint8)
    def land(t):
        p=np.array(t,dtype=np.float64)
        return np.rint((p*[1.,-1.]+r)*k).astype("int32")
    for p in j['copper']:
        if p['layer']!=0:continue
        cv2.fillPoly(pixels,[land(p['boundary'])]+[land(h) for h in p['cutouts']],185,lineType=cv2.LINE_AA)
    for via in j['vias']:
        x,y=land([[via['x'],via['y']]])[0]
        cv2.circle(pixels,(x,y),round(k*.16),245,thickness=-1,lineType=cv2.LINE_AA)
        cv2.circle(pixels,(x,y),round(k*.088),88,thickness=-1,lineType=cv2.LINE_AA)
    cv2.imwrite(str(path/(name+".png")),cv2.GaussianBlur(pixels,(9,9),2.8))
    print("Mask coverage",np.mean(pixels>0))


if __name__=="__main__":
    path=WORK/sys.argv[1]
    j=json.loads((path/"assembly.json").read_text("utf8"))
    coat(path,j['pcbs']["boards"]["Wheel_ESC_Substrate_Left"],"satin_mask")
