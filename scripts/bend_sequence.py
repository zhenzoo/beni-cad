from drive_sequence import *
import module_knee_flex as r
from opening_balance import correction

def titles(h,s):
    i=h.frame
    k=s["q"][4]
    heads=[(-8,53,"Knee *flex*","跨膝柔板"),(53,107,"Spring *travel*","弹簧行程"),
        (107,177,"Inside the *joint*","膝轴内侧"),(177,r.SAMPLES+8,"Knee *flex*","跨膝柔板")]
    paths=[(-8,27,"RIGHT LEG","右侧轮腿","弹簧  /  柔板",None,637),
           (28,56,"PIVOT","膝轴","连杆转动中心",m.HINGE,691),
           (60,103,"COIL SPRING","弹簧压缩量",f'{s["stroke_mm"]:.1f} mm',m.ELASTIC,686),
           (108,140,"FLEX CIRCUIT","柔性电路","VM   /   B   /   A   /   GND",None,716),
           (142,176,"TERMINATION","小腿侧固定端","焊盘  /  补强片","Knee_Terminal_B_Pad_Right",669),
           (178,r.SAMPLES+7,"KNEE ANGLE","膝关节转角",f"{math.degrees(k):+.1f}°",None,417),
           (178,r.SAMPLES+7,"COILED LENGTH","卷绕段长度",f"{r.LENGTH:.1f} mm","fold",726)]
    if h.im.width>1 and i>119:
        bright=envelope(i,119,179,13.,10.)
        settled=ease(i,166,189)
        x=np.clip((685.-np.arange(685,dtype="f4"))/315.,0.,1.)
        y=np.clip((602.-np.arange(1080,dtype="f4"))/275.,0.,1.)
        lower=max(.31*bright,.48*settled)
        upper=max(.73*bright,.61*settled)
        shade=lower+(upper-lower)*y*y*(3.-2.*y)
        mask=Image.fromarray(np.round(255.*np.outer(shade,x*x*(3.-2.*x))).astype("u1"))
        h.im.paste((15,21,27),(0,0,685,1080),mask)
    return annotate(h,s,"02 F",heads,paths,"布线推演")

def score_flex(rows):
    return effects(rows,28.25,[(48,.23,730.,.023),(74,.24,187.,.017),(93,-.17,235.,.026),
        (136,-.08,467.,.015),(174,.09,945.,.024),(222,.23,250.,.018),(270,-.27,233.,.026),(330,.27,318.,.018)])

def grade(rows,job=None):
    class Test(Text):
        def __init__(self,i):
            self.frame=i
            self.im=Image.new("RGB",(1,1))
            self.points=[]
            self.boxes=[]
        def result(self):return self.boxes,self.points
    for i,row in enumerate(rows):
        boxes,points=titles(Test(i),row)
        if not boxes or i>=186 and not points:raise ValueError(("text",i))
    wave=score_flex(rows)
    if job is None:print("wave",wave.shape)
    return wave

def produce(job,tags):
    rows,doc=r.check()
    racks=r.ribbons()
    a,b=open_layers(tags,"bendA","bendB",r.SAMPLES)
    residual=0.
    for i,item in enumerate(rows):
        view=r.profile(i)["camera"]
        delta=correction(i,r.MARK)
        if abs((m.glide(i,r.KEYS).u-view.u)-delta)>.00001:raise ValueError("title margin")
        for shots in (a,b):
            if i not in shots:continue
            _,actual=shots[i]
            frame_check(i,actual,item,view)
            if actual["terminals_mm"]>1.e-5 or actual["strip"].keys()!=racks.keys():raise ValueError("wire")
            if actual["exposed"]!=(actual["layer"]=="inner"):raise ValueError("cover")
            for k,t in racks.items():
                stats=actual["strip"][k]
                residual=max(residual,stats["residual_mm"])
                if stats["points"]!=len(t.source) or stats["residual_mm"]>.0001:raise ValueError(("strip",i,k))
                if i in (0,89,172,212,221,254,267,309,r.SAMPLES-1):
                    X=t.pose(item["q"][4])
                    if not np.allclose(stats["bounds_mm"],np.array([X.min(0),X.max(0)]),rtol=0.,atol=.0001):raise ValueError(("bend",k,i))
    folder=safe_job(job)
    folder.mkdir(exist_ok=True)
    path=folder/"winding.json"
    doc.update(verified_mesh_mm=residual,shift_px=correction(0,r.MARK),new_space_px=r.MARK[1]-r.MARK[0]-correction(0,r.MARK))
    dump(path,doc)
    def film():
        for i in range(r.SAMPLES):
            raw,record=expose(a,b,i)
            yield expose_text(raw,record,i,titles)
    wave=grade(rows,job)
    inputs=[path,Path(__file__),ROOT/"scripts/drive_sequence.py",ROOT/"scripts/field_sound.py",ROOT/"scripts/drive_sound.py",
            ROOT/"scripts/assembly_edit.py",ROOT/"scripts/slate_finish.py",ROOT/"assets_audio/mixkit/spec.wav",ROOT/"blender/shot_type.py"]
    for tag in tags:
        src=TAKES/tag/"shots.json"
        inputs.extend([src,*[ROOT/k for k in get(src)["sources"]]])
    author(job,"02-flex",film(),wave,r.SAMPLES,list(dict.fromkeys(inputs)),bt=True)

if __name__=="__main__":
    cv2.setNumThreads(3)
    mode,job,*tags=sys.argv[1:]
    if mode=="check":
        rows,quality=r.check()
        print(quality)
        grade(rows)
    elif mode=="test":proof(tags,safe_job(job),r.SAMPLES,"bendA","bendB",titles)
    elif mode=="render":produce(job,tags)
    else:raise ValueError(mode)
