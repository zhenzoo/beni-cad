from pack_comparison import ROOT,WORK,extract,strip,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed,json
import sys


def create(job):
    src=ROOT/"reference/xhs_notes/06_luoboyi_real_teardown"
    info=json.loads((WORK/"link01"/"optical_path.json").read_text("utf8"))
    b=json.loads((WORK/job/"assembly.json").read_text("utf8"))["pcbs"]["boards"]["PDB_Carrier_Board"]
    w,h=716,672
    frame=Image.new("RGB",(2304,2863),(17,23,29))
    pen=ImageDraw.Draw(frame)
    def put(x,y,letters,right=False):
        label=letters.resize((letters.width//AA,letters.height//AA),Image.Resampling.LANCZOS)
        frame.paste(label,(int(x-label.width*right),y),label)
    put(69,55,framed("Body *core*"))
    put(470,70,line("机身模组","cb",68,CHALK))
    put(2234,83,line("BENI   /   BC-2","bold",43,STEEL,.6),True)
    def real(n,center,span):
        return extract(Image.open(src/f"{n:02}.jpg").convert("RGB"),center,span,(w,h))
    def still(n,hgt=1.,u=.50,v=.50):
        im=strip(job,"core",str(n))
        return extract(im,(u*im.width,v*im.height),hgt*im.height,(w,h))
    pictures=[
        (real(8,(548,704),628),"前躯实拍","左右感知窗 · 胸标"),
        (still(1000,.988),"正面合壳",f"双目基线   {info['baseline_mm']:.2f} mm"),
        (still(1002),"背部合壳","髋座 · 插拔电池 · 防尘盖"),
        (real(5,(543,580),894),"机身配电板实拍","左侧两座 · 右侧三座"),
        (still(1001),"打开电池后盖","九触点 · 三处螺钉固定"),
        (still(1005,.928,.456,.513),"电池侧局部","控制区 · 引脚 · 排线扣"),
        (real(4,(540,570),956),"底舱实拍","双目横板 · 两路软排线"),
        (still(1004,.944),"拆下底盖","宽排线接双目 · 窄排线接惯导"),
        (still(1003,.883,.507,.467),"配电板内侧推演","IP2369 · 功率电感")]
    for i,(im,title,desc) in enumerate(pictures):
        x=63+(i%3)*731
        y=187+i//3*849
        frame.paste(im,(x,y))
        put(x+5,y+697,line(title,"cb",44,CHALK))
        put(x+5,y+758,line(desc,"cn",37,SILVER))
    pen.line([(67,2733),(2234,2733)],fill=(61,70,78),width=2)
    put(67,2770,line("实拍来源   小红书拆机图  /  08、05、04","cn",33,STEEL))
    put(2234,2770,line("板内走线、内侧器件及隐藏固定为工程推演","cn",33,SILVER),True)
    frame.save(ROOT/"deliveries/modules/04-body.jpg",quality=97,subsampling=0)
    frame.resize((1152,1432),Image.Resampling.LANCZOS).save(ROOT/"deliveries/video1_preview/body_card.jpg",quality=95)


if __name__=="__main__":create(sys.argv[1])
