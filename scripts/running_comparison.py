from pack_comparison import ROOT,WORK,extract,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed
from running_edit import finish_light,cv2,TAPE,SHOTS,SEQ,ART,AUDIT,DIMS,compare_limit
from running_sound import meta,digest
import json,sys
def make(test=False):
    frame=Image.new("RGB",(2304,3454),(17,23,29))
    pen=ImageDraw.Draw(frame)
    boxes=[]
    refs={}
    def take(box):
        x,y,u,v=box
        if min(x,y)<0 or u>frame.width or v>frame.height:raise ValueError(box)
        for a,b,c,d in boxes:
            if min(u,c)>max(a,x) and min(v,d)>max(b,y):raise ValueError((box,[a,b,c,d]))
        boxes.append(box)
        return box
    def put(x,y,letters,right=False):
        lab=letters.resize((letters.width//AA,letters.height//AA),Image.Resampling.LANCZOS)
        x=int(x-lab.width*right)
        frame.paste(lab,(x,y),lab)
        return take((x,y,x+lab.width,y+lab.height))
    def text(x,y,s,n=42,role="cb",color=CHALK,right=False):
        return put(x,y,line(s,role,n,color),right)
    def bar(y,name,caption):
        text(68,y,name,49)
        text(2236,y+8,caption,38,"cn",SILVER,True)
    def image(src,rect,center,span):
        x,y,w,h=rect
        u,v=center
        if not (0<=u-w/h*span/2 and u+w/h*span/2<=src.width and 0<=v-span/2 and v+span/2<=src.height):raise ValueError((rect,center,span))
        frame.paste(extract(src,center,span,(w,h)),(x,y))
        take((x,y,x+w,y+h))
    def photo(tag,f,rect,center,span):
        path=TAPE/"reference"/tag/f"{f:05}.jpg"
        im=Image.open(path).convert("RGB")
        image(im,rect,center,span)
        refs[str(path.relative_to(ROOT))]=digest(path)
    def render(f,rect,fill=.807):
        src=SHOTS/f"{f:04}.png"
        if test and not src.with_suffix(".json").is_file():
            for folder in ("test01","velo01"):
                q=sorted((TAPE/folder).glob("*.png"),key=lambda x:abs(int(x.stem)-f))
                if q:
                    src=q[0]
                    f=int(src.stem)
                    break
        row=json.loads(src.with_suffix(".json").read_text("utf8"))
        if not test and row!=SEQ[f]:raise ValueError("director")
        refs[str(src.relative_to(ROOT))]=digest(src)
        im=Image.fromarray(cv2.cvtColor(finish_light(cv2.imread(str(src))),cv2.COLOR_BGR2RGB))
        x,y,w,h=rect
        l,t,r,b=ART[f]["box"]["frame"]
        if src.parent.name!="shots02" and f in [390,391]:
            l,t,r,b=412.,191.,1241.,872.
        extent=max((r-l)*h/w,b-t)
        span=min(extent/fill,1079.,1919.*h/w)
        mx=span*w/h/2.
        u=min(max(.5*(l+r),mx),1920.-mx)
        v=min(max(.5*(b+t),span/2.),1080.-span/2.)
        image(im,rect,(u*im.width/1920.,v*im.height/1080.),span*im.height/1080.)
    def match(f,rect):
        records=meta("panel")
        src=TAPE/"correspondence"/f"{f:04}.png"
        doc=json.loads(src.with_suffix(".json").read_text("utf8"))
        panel=records["frames"][str(f)]
        if (doc!={**panel,"sha256":digest(src)} or records["director"]!=digest(TAPE/"timeline.json") or
            panel["motion"]!={**SEQ[f],"view":panel["motion"]["view"]}):raise ValueError("motion mismatch")
        refs[str(src.relative_to(ROOT))]=digest(src)
        im=Image.fromarray(cv2.cvtColor(finish_light(cv2.imread(str(src))),cv2.COLOR_BGR2RGB))
        image(im,rect,(im.width/2.,im.height/2.),im.height)
    def legend(xs,y,first,second):
        for x,u,v in zip(xs,first,second):
            text(x+4,y,u,45)
            text(x+4,y+64,v,37,"cn",SILVER)
    stamp=meta("timing")
    if digest(ROOT/stamp["reference"])!=stamp["sha256"] or AUDIT["timeline"]!=digest(TAPE/"timeline.json"):raise RuntimeError("motion data")
    high,soft=meta("take20_trace"),meta("eco05_trace")
    a=meta("sprint02")
    contact=meta("contact03u")
    runtime=meta("loads")
    benchmark=digest(TAPE/"pieces.json")
    if runtime["basis"]!=benchmark or any(s["source"]!=benchmark for s in [contact,high,soft,a]):raise ValueError("source")
    p=put(66,47,framed("In *motion*"))
    text(p[2]+44,60,"整机运动",68)
    text(2236,78,"BENI   /   07",43,"bold",STEEL,True)
    xx=[68,796,1524]
    render(56,(68,176,1076,655),.82)
    render(345,(1160,176,1076,655),.82)
    legend([68,1160],859,["展开站立","平地冲刺"],[f'高度  {contact["height_begin_end_mm"][1]:.0f} mm',f'{a["final_m_s"]:.1f} m/s    ·    {a["rpm"]:.0f} rpm'])
    bar(1023,"动作对照","上排   Mondo 教学片 EP4      /      下排   运动重建")
    for x,(tag,num,center,span) in zip(xx,[("pull",3251,(1078.,573.),701.),("bounce",4550,(1470.,367.),464.),("upright",8136,(960.,547.),809.)]):
        photo(tag,num,(x,1100,712,408),center,span)
    for x,f in zip(xx,[0,218,395]):match(f,(x,1520,712,408))
    legend(xx,1954,["起身准备","腾空收腿","仰倒支撑"],[f'轮胎离地  {SEQ[0]["bottom"][0]:.1f} mm',f'重心上升  {high["motion"]["com_gain_m"]*100:.1f} cm',"电池后壳与双侧橙角接地"])
    bar(2125,"回正过程","根据实拍还原姿态与接触点")
    for x,f in zip(xx,[402,405,426]):render(f,(x,2202,712,384),.793)
    for x,t in zip(xx,["轮腿前摆","双轮着地","机身回正"]):text(x+4,2611,t,43)
    bar(2732,"两次起跳",f'装配估算质量  {high["mass"]:.3f} kg    ·    标准轮')
    col=[72,553,1016,1432,1858]
    for x,t in zip(col,["轮底离地","重心上升","腾空时长","峰值电流","峰值支持力"]):text(x,2827,t,39,"cn",STEEL)
    for z,hi in enumerate([soft,high]):
        v=hi["motion"]
        k=["eco05_trace","take20_trace"][z]
        amps=runtime["runs"][k]["power"]["reading_A"]
        if abs(amps-hi["electrical"]["peak_A"])>1e-6:raise ValueError("current")
        vals=[f'{100.*v["height_m"]:.1f} cm',f'{100.*v["com_gain_m"]:.1f} cm',f'{1000.*hi["time_s"]["flight"]:.0f} ms',f'{amps:.1f} A',f'{v["peak_ground_N"]:.1f} N']
        for x,t in zip(col,vals):text(x,2915+z*106,t,49,"bold",CHALK)
    pen.line((68,3130,2236,3130),fill=(67,78,89),width=2)
    lim,ms=compare_limit("take20_trace")
    text(72,3185,f'仿真中，{high["motion"]["height_m"]*100:.0f} cm 跳跃电流高于 {lim:g} A 的时间合计 {ms:.0f} ms。电池脉冲与接插件承载待实测。',39,"cn",SILVER)
    text(72,3265,f'官方演示片腾空约 {1000.*stamp["jump"]["air_s"]:.0f} ± {1000.*stamp["jump"]["uncertainty_s"]:.0f} ms。下排按相近视角重拍，未做真机相机标定。',38,"cn",SILVER)
    text(72,3345,f'模型起身前高 {contact["height_begin_end_mm"][0]:.1f} mm。手册所列收纳高 {DIMS["stowed_mm"][2]} mm，两者的轮腿姿态尚未确认一致。',38,"cn",SILVER)
    path=TAPE/("motion_draft.jpg" if test else "motion_figure.jpg")
    frame.save(path,quality=96,subsampling=0)
    frame.resize((968,1451),Image.Resampling.LANCZOS).save(TAPE/"reduced.jpg",quality=92)
    caption=dict(files=refs,product_sha256=digest(path),guide=digest(TAPE/"timeline.json"),size=frame.size,boxes=len(boxes),sample_only=test)
    path.with_suffix(".json").write_text(json.dumps(caption,ensure_ascii=False,indent=1),"utf8")
    print(path,frame.size,len(boxes),flush=True)
if __name__=="__main__":make("draft" in sys.argv)
