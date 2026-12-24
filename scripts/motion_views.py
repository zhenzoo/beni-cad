from project_motion import *
def choose():
    docs=get(TAPE/"timeline.json")
    pts=outline()
    result={}
    p=get(TAPE/"park_projection.json")["projection"]
    targets=[(0,math.degrees(p[0]),math.degrees(p[1]),43.55,701./p[4],20.25*p[3]*p[4]/701.,.710),(218,17.,3.76,334.,229.,176.,.796),(395,115.,10.25,107.,223.,142.,.824)]
    for f,a,e,z,height,lens,fraction in targets:
        row=docs["rows"][f].copy()
        target=[row["wheel"][0],0.,z]
        v=View(a,e,target,height,960.,540.,lens)
        for i in range(7):
            row["view"]=v.__dict__
            d=extents(row,pts)
            x,y,w,h=d["box"]["frame"]
            zoom=max((w-x)*408./712.,h-y)/(1080.*fraction)
            v=View(a,e,target,v.height_mm*zoom,960.+(v.u-(x+w)/2.)/zoom,540.+(v.v-(y+h)/2.)/zoom,lens)
        if x<20. or w>1900. or y<20. or h>1060.:raise ValueError(f)
        print(f,row["view"],d["box"]["frame"],flush=True)
        result[str(f)]=dict(motion=row,extent=d)
    dump(TAPE/"panel.json",dict(frames=result,director=sha(TAPE/"timeline.json")))
if __name__=="__main__":choose()
