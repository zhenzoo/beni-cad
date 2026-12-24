from __future__ import annotations
from copy import deepcopy

from episode import *
from rig import Limb
from kinematics import DRIVE, closure
from axis_ratio import register
import installed_fv as iv

NAMES=("机身外壳","快拆电池","主架与电池仓","机身供配电","头部与云台","中央髋部驱动","左轮腿","右轮腿")
DETAILS=("前壳、后盖和胸前护板","电芯、保护板和九针接口","支承骨架留出抽换路径","电源分配板连接驱动与传感器",
         "主摄、计算双板、偏航机构","左右电机共用中央支架","同步带、膝连杆和轮毂","两侧都包含两套互换轮型")
CAMS=(27.,149.,125.,100.,28.,47.,79.,-48.)
GROUPS=(("轮腿系统",6,EMBER),("机身与机电",10,CYAN),("整机与动态",7,MINT))
BRANCHES=(("髋部带传动",1),("膝部四路行星传动",4),("连杆至轮轴",1),("弹簧与滑杆",1),("轮毂与两套轮型",2))
LINE=1
A="Knee_Drive_Link_Left"
B="Knee_Link_Output_Bush_Left"
SEAM=A+" > "+B
STORY=85.
INTERVAL=5.


def evidence(g):
    board=read(ASSETS/"checks/board_register.json")["boards"]
    entries={r["id"]:(r["document"],r) for r in g.rows}
    def unpair(entries,x,y):
        trial=entries.copy()
        doc,r=trial[x]
        others=list(r["mating_targets"])
        others.remove(y)
        trial[x]=(doc,{**r,"mating_targets":others})
        return trial
    original,paths=iv.mechanical(entries,board)
    oneway=unpair(entries,A,B)
    one,_=iv.mechanical(oneway,board)
    split=unpair(oneway,B,A)
    faults,routes=iv.mechanical(split,board)
    repaired=split.copy()
    repaired[A]=entries[A]
    repaired[B]=entries[B]
    restored,final=iv.mechanical(repaired,board)
    bad=[n for n,path in enumerate(routes) if any(x+" > "+y in faults for x,y in zip(path,path[1:]))]
    ensure(original==one==restored==[] and paths==routes==final,"graph identity")
    ensure(faults==[SEAM] and bad==[LINE] and repaired==entries,"new fault did not reach checker")
    return dict(declared=len(routes),edges=sum(len(p)-1 for p in paths),invalid=bad,
                baseline=original,one_way=one,both_removed=faults,restored=restored,
                checks=dict(a_to_b=B in entries[A][1]["mating_targets"],b_to_a=A in entries[B][1]["mating_targets"]),
                left=[p for p in paths if p[0].endswith("_Left")])


def tally(p,x,y,n,c,a=1.,size=20):
    for i in range(n):
        u=x+i*size
        p.dot(u,y,5.65,c,a)
        p.dot(u,y,8.,c,a*.17,1.)


def labelled(p,x,y,s,qty,c,w=540):
    p.text(s,x,y,30,SOFT,width=195)
    tally(p,x+232,y+15,qty,c,size=21.)
    p.text(str(qty),x+w,y-1,31,c,"bold",align=1.)


class Film(Episode):
    key="A01"
    name="engineering-loops"
    opener=("Engineering *loops","工程重建与验证")
    closing=("The *feedback loop","让错误改写模型")
    conclusion=(("实拍与公开尺寸","给模型一把尺"),("反例与复验","让下一环推翻上一环",GOLD),("样件之前","保留未测的边界"))
    runtime=223.
    stops=(1.8,5.4,8.9,12.4,15.9,19.4,22.9,26.4,30,34,38.,41.,45.,49.,53.,57.,60.,65.,69.,74.,80.,84.,
           *(STORY+INTERVAL*i+2.5 for i in range(23)),203.,209.,214.,218.,222.)
    phases=("modules","drive","graph","loops","method")
    cues=(("focus",0.),*(("row",6.63+3.45*k) for k in range(8)),("servo",36.),("servo",49.),
          ("servo",58.),("fail",76.1),("seat",82.35),("ok",84.1),
          *(("row",91.95+5*i) for i in range(23)),("ok",227.))

    def prepare(self):
        g=self.g
        inventory=self.ref["inventory"]["measured"]
        rows=[(g.modules==idx) for idx in range(1,9)]
        self.counts=[int(r.sum()) for r in rows]
        self.masks=[mask&g.std for mask in rows]
        self.paths=inventory["paths"]
        self.receipt=evidence(g)
        ensure(self.receipt["declared"]==18 and self.receipt["left"]==self.paths[:9],"inventory")
        ensure(self.counts==[inventory["groups"][k] for k in g.manifest["top_modules"]],"modules")
        self.arm=Limb(g)
        self.chains=[g.named(*path) for path in self.paths[:9]]
        self.belt=g.named("Hip_Rotor_Cup_Left","Hip_Drive_Motor_Left","Hip_Drive_Shaft_Left","Hip_Pinion_Left",
                         "Hip_Timing_Belt_Teeth_Left","Hip_Timing_Belt_Left","Hip_Driven_Pulley_Left","Hip_Journal_Left")
        self.gears=g.select(lambda k,r:r["motion"] in ("planet1","planet2","planet3","planet4","knee_motor","crank")
                            and k.endswith("_Left"))
        self.hub=self.chains[7]|g.named("Wheel_Hub_Shaft_Left","Wheel_Standard_Grip_A_Left","Wheel_Standard_Grip_B_Left")
        self.reveal=self.chains[1]|self.chains[2]|self.belt|self.gears|self.hub
        self.hero=self.reveal
        self.link=g.named(A,B)
        self.race=self.arm.mask&g.starts("Hip_","Knee_","Wheel_Hub_","Thigh_","Shin_")&g.body
        self.turbine=self.gears|np.logical_or.reduce(self.chains[3:7])
        self.build_visits()

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=50.-4.*ramp(t,0.,4.),el=13.,span=514.,cx=.63),k)
        s.spotlight(self.hero,k,.45,.23)
        s.mark(self.chains[1],.87*k,WARM)
        s.mark(self.belt,.68*k,ICE)
        s.mark(self.hub,.18*k,WARM)

    def hero_graph(self,p,a):
        p.save(a,label="scope")
        p.text("多地形跟拍轮式机器人",81,360,29,SOFT)
        p.mini(80,463,"可拆装模组",str(len(self.masks)),w=161)
        p.mini(270,463,"机械路径",str(len(self.paths)),w=161)
        p.mini(464,463,"纠偏回路",str(sum(z[1] for z in GROUPS))+"+",w=176,color=GOLD)
        p.line(80,596,640,596,STROKE,.49)
        for i,(title,count,c) in enumerate(GROUPS):
            labelled(p,80,642+69*i,title,count,c,556)
        p.note("一个问题改过几轮，都只算一个回路。")
        p.restore()

    def modules(self,s,t):
        s.key="modules"
        starts=[.6+i*3.45 for i in range(8)]
        keys=[(0.,HOME)]
        opacity=[]
        for i,start in enumerate(starts):
            mid=start+1.78
            aim=((9,0,111),(-25,0,108),(-4,0,109),(-8,0,108),(10,0,119),(13,0,109),
                 (-7,18,97),(-7,-15,97))[i]
            view=Cam(aim,(508.,542.,550.,586.,532.,512.,532.,524.)[i],CAMS[i],(13,18,24,30,16,8,11,14)[i],.662,.497,67.)
            keys.extend(((mid,view),(mid+.44,replace(view,az=view.az+1.1))))
            opacity.append(gate(t,start-.19,start+3.8,.93))
        keys.extend(((29.7,HOME),(30.,HOME)))
        s.cam=along(t,*keys)
        v=gate(t,.32,29.34,1.56)
        s.body(mix(1.,.235,v),.82*v)
        for j,k in enumerate(opacity):
            if k<1e-5:
                continue
            active=self.masks[j]
            if j in (0,1,4,6,7):
                active=active&self.g.body
            s.focus(active,k,accent=.14 if j!=5 else .22,layer=(j%2))
        u=gate(t,.05,29.54,1.)
        s.title("Eight *modules","八个可拆装模组",u)
        s.overlay(self.table,t,opacity,u)
        s.metrics.update(highlight=[round(c,4) for c in opacity])

    def table(self,p,t,opacity,a):
        p.save(a,label="table")
        p.text("装配组",80,370,24,SOFT)
        p.text("模型对象",607,370,24,SOFT,align=1.)
        p.line(80,408,607,408,STROKE,.61)
        for j,(name,v) in enumerate(zip(NAMES,opacity)):
            y=433+j*58
            c=tint(FAINT,PAPER,v)
            p.text(f"{j+1:02d}",80,y+3,25,tint(FAINT,GOLD,v),"mono")
            p.text(name,159,y,33,c,"cb")
            p.text(str(self.counts[j]),607,y,30,c,"bold",align=1.)
            p.line(80,y+44,607,y+44,STROKE,.22,1.)
            p.line(130,y+4,130,y+27,GOLD,v,3.5)
            p.text(DETAILS[j],80,920,29,GOLD,a=gate(t,.6+j*3.45,4.05+j*3.45,.6),width=635)
        p.text(f"含互换件共 {sum(self.counts):,} 个对象，标准轮装车 {int(self.std.sum()):,} 个。",80,983,25,SOFT)
        p.restore()

    def transmission(self,s,t):
        s.key="drive"
        g=self.g
        h0,k0=self.arm.h0,self.arm.k0
        s.cam=along(t,(29.8,HOME),(33.1,Cam((25,33,111),272,55,22,.668,.49,71)),
                    (36.1,Cam((24,27,110),189,82,9,.678,.504,82)),
                    (39.7,Cam((25,29,108),189,101,4,.668,.502,82)),
                    (42.5,Cam((13,50,109),113,69,22,.672,.498,72)),
                    (45.9,Cam((13,50,109),121,87,11,.672,.497,72)),
                    (48.7,Cam((-21,67,89),241,93,5,.677,.494,75)),
                    (51.7,Cam((-22,67,89),241,103,9,.677,.494,75)),
                    (54.7,Cam((-23,67,103),191,95,16,.673,.503,75)),
                    (56.6,Cam((-23,67,103),193,81,15,.673,.503,75)),
                    (59.4,Cam((0,85,40),216,51,14,.673,.512,74)),
                    (62.35,Cam((0,85,40),214,72,9,.673,.51,74)),
                    (65.7,Cam((-27,65,103),234,82,12,.675,.5,67)))
        enter=ramp(t,30.,33.36)
        s.body(mix(1.,.058,enter),.68*enter)
        s.ground=1.-ramp(t,30.7,34.1)
        masks=(self.belt,self.turbine,self.chains[1],self.chains[2],self.hub)
        span=((31.,40.79),(39.52,47.21),(45.94,53.05),(51.67,57.97),(56.7,63.58))
        intensities=[gate(t,x,y,1.35) for x,y in span]
        s.focus(self.reveal,enter*.18,layer=1)
        for j,(mask,k) in enumerate(zip(masks,intensities)):
            if k>.001:
                s.focus(mask,k,accent=.09 if j!=2 else .21,layer=0)
        s.focus(self.chains[1],ramp(t,62.25,65.),accent=.19)
        s.mark(self.chains[0]&self.belt,.65*intensities[0],WARM)
        s.mark(g.named("Hip_Timing_Belt_Teeth_Left","Hip_Timing_Belt_Left"),.73*intensities[0],ICE)
        for i in range(4):
            s.mark(g.named(f"Knee_Planet{i+1}_Left"),.71*intensities[1],ICE if i%2 else WARM)
        s.mark(g.named("Knee_Drive_Link_Left"),.82*intensities[2])
        s.mark(g.named("Knee_Coil_Left","Knee_Slider_Left"),.77*intensities[3],ICE)
        sheath=g.named("Knee_Spring_Suspension_Left","Thigh_Carrier_Left")
        cutaway=gate(t,53.,57.03,1.08)
        if cutaway>.00001:
            s.opacity[sheath]*=1.-cutaway*.82
            s.layer[sheath]=1
        s.mark(g.named("Wheel_Hub_Rotor_Cup_Left","Wheel_Standard_Hub_Left"),.54*intensities[4])
        h=solve(t,(33.7,h0),(37.6,h0+.95),(41.7,h0))
        k=solve(t,(41.7,k0),(44.7,k0-.68),(46.8,k0),(49.74,k0-.43),(52.,k0),(54.52,k0-.76),(56.93,k0))
        spin=-2.*math.pi*ramp(t,58.1,63.)
        if t>33.7 and t<64.:
            self.arm.pose(s,h,k,spin=spin)
        s.title("Power *paths","动力传到哪里",gate(t,29.8,64.,1.))
        s.veil=enter*.61
        s.overlay(self.chain_panel,t,intensities,h,k,spin,gate(t,30.,64.,1.))

    def chain_panel(self,p,t,opacity,h,k,spin,a):
        p.save(a,label="power")
        p.text("单侧 9 条",80,380,28,SOFT)
        p.text("左右共 18 条",616,380,28,PAPER,align=1.)
        for j,(caption,n) in enumerate(BRANCHES):
            y=456+j*58
            v=opacity[j]
            col=tint(FAINT,GOLD,v)
            p.dot(88,y+15,5.3,col)
            p.text(caption,118,y,32,tint(FAINT,PAPER,v))
            p.text(str(n),616,y,29,col,"bold",align=1.)
        p.line(80,751,616,751,STROKE,.44)
        lines=(("16 齿带动 88 齿","电机转 5.5 圈，大带轮转 1 圈。"),
               ("从太阳轮到空心轴","四颗行星齿轮各有一条传递路径。"),
               ("曲柄拉动连杆","摇臂带着小腿绕膝轴摆动。"),
               ("连杆改变力臂","滑杆压缩弹簧，力再传回摇臂。"),
               ("轮毂带动快拆盘","标准轮和越野轮各算一条，片中装标准轮。"))
        labels=(f"电机转角  {math.degrees((h-self.arm.h0)*DRIVE.ratio):.1f}°    带轮转角  {math.degrees(h-self.arm.h0):.1f}°",
                f"膝部电机相对转角  {abs(math.degrees(register(k-.5)['knee_motor']-register(self.arm.k0-.5)['knee_motor'])):.1f}°",
                f"膝关节角度  {math.degrees(k):.1f}°",f"弹簧当前长度  {closure(k).spring_length:.2f} mm",
                f"轮毂转角  {abs(math.degrees(spin)):.1f}°")
        for j,(title,detail) in enumerate(lines):
            v=gate(t,(31.,40.16,46.58,52.35,57.34)[j],(40.16,46.58,52.35,57.34,63.85)[j],.58)
            p.text(title,80,799,40,PAPER,"cb",a=v)
            p.text(detail,80,870,29,SOFT,a=v,width=620)
            p.text(labels[j],80,962,29,CYAN,a=v,width=607)
        p.restore()

    def check(self,s,t):
        s.key="graph"
        s.cam=along(t,(65.7,Cam((-27,65,103),234,82,12,.675,.5,67)),
                 (68.4,Cam((-36,65,111),186,100,13,.666,.492,72)),
                 (71.,Cam((-62,65,105),67,121,17,.677,.5,76)),
                 (76.,Cam((-63,65,105),65,82,7,.677,.5,76)),
                 (80.,Cam((-43,65,109),155,72,10,.687,.5,74)),
                 (81.,Cam((-37,65,108),188,72,10,.687,.5,74)),(STORY,HOME))
        v=ramp(t,STORY,80.98)
        attention=gate(t,66.1,81.,1.8)
        error=gate(t,70.75,77.1,.63)
        restore=gate(t,77.12,82.1,.81)
        s.ground=1.-v
        s.body(mix(1.,.058,v),.68*v)
        s.focus(self.reveal,.18*v*(1.-attention),layer=1)
        s.focus(self.chains[1],v,accent=.19)
        s.opacity[self.chains[1]&~self.link]*=1.-.86*attention
        s.layer[self.chains[1]&~self.link]=1
        s.focus(self.link,v,accent=.19)
        s.mark(self.g.named(A),(.19+.38*attention)*v)
        s.mark(self.g.named(B),(.19+.76*attention)*v,tint_rgb(ICE,HOT,error,JADE,restore))
        s.title("One *broken link","零件齐了，配合呢？",gate(t,65.58,83.63,1.))
        s.veil=.94*v
        s.keyline(B,x=575,y=497,c=tint(CYAN,RED,error),a=attention*.95)
        s.overlay(self.bench,t,error,restore)
        s.metrics.update(cut=round(error,4),restored=round(restore,4))

    def bench(self,p,t,error,restore):
        a=gate(t,65.8,83.9,1.)
        p.save(a,label="fault")
        p.text("左膝连杆",80,477,34,PAPER,"cb")
        p.text("输出衬套",384,477,34,tint(CYAN,RED,error),"cb")
        p.line(254,495,351,495,STROKE,1.,1.8)
        p.dot(254,495,4,GOLD)
        p.dot(351,495,4,CYAN)
        p.dot(302,495,16,INK,error)
        p.line(295,488,309,502,RED,error,3.)
        p.line(309,488,295,502,RED,error,3.)
        p.text("配合声明保留一个方向，仍能查到连接。",80,377,29,SOFT,a=1.-ramp(t,69.85,70.5),width=599)
        p.text("反例试验，把两端的配合记录都撤掉。",80,377,29,RED,a=gate(t,70.4,76.97,.55),width=599)
        p.text("恢复两条记录，再查相同的配合。",80,377,29,MINT,a=restore,width=599)
        p.code(80,582,"installed_fv.py",["faults, routes = mechanical(","    entries, board",")"],0.)
        bad=len(self.receipt["invalid"])
        total=self.receipt["declared"]
        p.verdict(80,802,True,"单向记录仍然有效",gate(t,67.,70.67,.6))
        p.verdict(80,802,False,"连杆与衬套之间失去连接",error)
        p.verdict(80,802,True,"原错误消失，配合恢复",restore)
        p.text(f"声明 {total} 条，仅 {total-bad} 条连续",80,878,32,PAPER,a=error)
        p.text(f"重查 {total} 条，全部连续",80,878,32,PAPER,a=restore)
        p.note("检查装配记录。销孔是否同轴，还要单独测量。")
        p.restore()

    def build_visits(self):
        g=self.g
        b=self.ref["profile"]["measured"]["bench"]
        drive=self.ref["drive"]
        spring=drive["measured"]["spring"]["max_error_Nm"]
        old=drive["negative"]["old_spring"]["max_error_Nm"]
        acoustic=max(self.ref["senses"]["measured"]["max_abs_db"])
        pin=self.ref["pin"]
        loose=pin["negative"]["loose"]["axial_projection_mm"]
        snug=pin["measured"]["piloted"]["axial_projection_mm"]
        jump=self.ref["jump"]["measured"]
        self.visits=[]
        def add(subject,issue,change,result,mask,aim,span,az,el,context=None):
            eye=Cam(aim,span,az,el,.685,.503,74.)
            if context is None:
                context=mask
            mask=mask&self.std
            ensure(mask.any(),subject)
            self.visits.append((subject,issue,change,result,mask,eye,context&g.std))
        sh=g.starts("Thigh_")&self.left
        cell=g.starts("Pack_Bridge","Pack_Tap","Cell_")
        cards=g.starts("PCB_CPU_","PCB_ISP_","PCB_Sensor_","Head_Post")
        yaw=g.starts("Head_Yaw_","PCB_Yaw_","PCB_Encoder_")
        spool=g.starts("Knee_Spool_")&self.left
        add("外壳轮廓","大腿下缘包过了实拍标点","拉长壳体，抬高下缘",
            f"投影误差  {b['prior']['mean_abs_projection_mm']:.2f} → {b['new']['mean_abs_projection_mm']:.2f} mm",
            sh,(-18,69,107),250,63,10)
        add("壳内干涉","加上拔模斜度后，叉耳顶住外壳","缩小叉耳，移低加强筋","每侧重叠  1.67 → 0 mm³",
            g.named("Thigh_Carrier_Left"),(-22,66,106),215,110,27,sh)
        add("同步带","旧中心距让带长多出约 11 mm","保留 16 齿与 88 齿，移开主动轮",
            f"中心距  40.804 → {drive['measured']['center_mm']:.3f} mm",self.belt,(25,29,108),199,78,12)
        add("膝部弹簧","旧曲线偏离公开模型","改线径、预压和力臂",
            f"最大偏差  {old:.3f} → {spring:.3f} N·m",g.named("Knee_Coil_Left","Knee_Slider_Left"),(-13,66,91),148,92,7,self.chains[2])
        add("快拆轮","旧卡钩转向与实拍相反","按官方换轮动作修正转向","两种轮型各复查 87 个位置",
            self.left&g.starts("Wheel_Standard_Grip","Wheel_Standard_Pivot","Wheel_Quick"),(0,94,40),196,64,18,self.hub)
        add("跨膝柔板","屈膝时，直连线短了 17.99 mm","把余量卷进膝轴旁的柔板","112 个姿态，最小半径 9.32 mm",
            spool,(-54,56,92),130,124,18,self.chains[1]|spool)
        add("电池外形","按实拍校尺后，旧电池过宽","收窄主体，重新布置侧扣","含侧扣宽度  72.4 → 63 mm",
            self.pack&g.body,(-68,0,106),200,153,16)
        add("保护板","第一版引脚走不出来","错开焊盘出口，分层布线","6 层板，58 个网络",
            g.starts("BMS_"),(-75,0,106),157,187,9)
        add("泄压窗口","两处镍片遮住了电芯泄压口","重新绕开窗口布置采样支路","16 个窗口保留通道",
            g.starts("Pack_Bridge","Pack_Tap")|self.match(r"Cell_\d+_(Cap|Burst)$"),(-54,0,106),165,147,45,cell)
        add("维修开口","维修时，插头会穿进旧壳","给 USB 插头让出空间","重叠体积  96.66 → 0 mm³",
            self.roles("edge"),(-33,0,145),137,141,36,g.named("Rear_Service_Cover","USB_Port_Cover"))
        add("机身线束","线束入壳后出现挤压","沿主架重排 16 路走线","挤压位置  10 → 0 处",
            self.match(r"(Hip|Knee)_Drop_|Gimbal_Drop_"),(1,0,113),179,86,33,self.torso)
        add("电调铜层","电感 L1 覆盖了同名铜层","分开命名，重开 CAD 读回铜区","3 块样板各读回 437 个铜区",
            g.named("Hip_ESC_L1_Left"),(33,3,100),91,77,9,g.starts("Hip_ESC_")&self.match(r"_Left$"))
        add("头部堆叠","三点安装改变了板卡空间","重排偏航板、天线和排线","消除 10 处碰撞，复查 1,524 对",
            cards,(18,0,186),198,34,21,g.starts("Head_Flex_")|yaw)
        add("偏航驱动","高阻力工况超过候选限流值","调整霍尔安装角，降低峰速","峰值角速度  5 → 2.8 rad/s",
            yaw,(14,0,162),156,69,22)
        add("主摄通光","裸镜组通过，装壳却全被挡住","修正眼罩与内侧斜面","视场角落透过  0 → 89 条光线",
            g.starts("Head_Prime_"),(60,0,177),99,28,10)
        add("三麦声腔","缩短声孔只把共振移向高频","前移阻尼网，调整声阻",
            f"100 Hz 至 6 kHz 内最大偏差 {acoustic:.2f} dB",
            g.starts("Head_Mic1_","PCB_Mic1_"),(35,28,203),54,68,27,self.roles("mic_stack"))
        add("收腿顺序","头部偏航 30° 时收腿会相碰","先把云台转回正中，再折叠","回中后再收腿，避开头壳",
            (self.head|self.left)&g.body,(8,0,109),512,62,13)
        add("膝板接线","单板通过，装入关节却挤住引线","改为沿法向入板，锡柱随动","8 对干涉消除，余隙仅 0.054 mm",
            g.starts("Knee_ESC_","Knee_Drop_")&self.match("_Right$"),(11,-9,107),140,72,15,self.turbine)
        add("销轴支座","载荷相同，支座贴合程度不同","同网格下改变支承，重新加载",
            f"200 N 下位移  {loose:.5f} → {snug:.5f} mm",
            g.named("Knee_Crank_Pin_Left"),(4,62,121),84,29,29,self.chains[1])
        add("起跳功率","25 cm 轨迹超过 15 A 比较线","以同一电气条件复算 20 cm 跳跃",
            f"峰值  {jump['take20']['peak_A']:.2f} → {jump['eco05']['peak_A']:.2f} A",
            self.pack&g.body,(4,0,109),520,125,15)
        add("护板抽离","沿斜线抽离时，护板穿过前壳","分段抽出，允许局部弯曲","343 个位置复查未再重叠",
            g.named("Chest_Protection_Plate"),(49,0,106),286,34,10,self.front)
        add("髋部拆装","整条腿拔出时，皮带穿过压盖","拆腿时把带和髋轴留在机身","修正归属，重渲 337 帧",
            self.belt,(26,30,109),236,69,16,self.race)
        add("镜头连续","同一姿态，轮轴在画面里跳了","统一相机瞄准点和地面纹理","接缝偏移  21.24 → 0.139 px",
            self.exterior,(10,0,109),507,33,12)
        ensure(len(self.visits)==sum(c for _,c,_ in GROUPS),"unmapped review")
        self.receipt["loops"]=[list(v[:4]) for v in self.visits]

    def tour(self,s,t):
        s.key="loops"
        end=INTERVAL*len(self.visits)
        mid=INTERVAL*.5
        keys=[(0.,HOME)]
        for i,(_,_,_,_,_,cam,_) in enumerate(self.visits):
            center=i*INTERVAL+mid
            keys.extend(((center-1.05,replace(cam,az=cam.az-1.6)),(center+1.05,replace(cam,az=cam.az+1.6))))
        keys.append((end+.55,HOME))
        s.cam=along(t,*keys)
        u=gate(t,0.,end+.55,1.65)
        idx=min(len(self.visits)-1,max(0,int(t//INTERVAL)))
        local=t-INTERVAL*idx
        at=min(range(len(self.visits)+1),key=lambda i:abs(i*INTERVAL-t))
        transition=gate(t,at*INTERVAL-1.48,at*INTERVAL+1.48,1.48) if 0<at<len(self.visits) else 0.
        if transition>0.:
            v0,v1=self.visits[at-1][5],self.visits[at][5]
            travel=np.linalg.norm(np.subtract(v0.aim,v1.aim))
            boost=(.08+min(.25,travel/max(v0.span,v1.span)*.65)+abs(v0.az-v1.az)/700.)*min(1.,300./s.cam.span)
            s.cam.span*=1.+boost*transition
        minor=clip((s.cam.span-110.)/330.)
        dim=.065+.28*minor+.105*transition
        s.body(mix(1.,dim,u),.49*u)
        s.veil=.65*u
        s.ground=mix(1.,minor,u)
        strengths=[]
        for j in range(max(0,idx-1),min(len(self.visits),idx+2)):
            label,before,fix,after,mask,cam,context=self.visits[j]
            st=j*INTERVAL
            amp=gate(t,st-.69,st+INTERVAL+.69,1.7)*u
            strengths.append((amp,j))
        for amp,j in sorted(strengths):
            if amp<.0001:
                continue
            context=self.visits[j][6]
            s.focus(context&~self.visits[j][4],amp*.25,layer=2)
        for amp,j in sorted(strengths):
            if amp<.0001:
                continue
            mask=self.visits[j][4]
            group=0 if j<6 else 1 if j<16 else 2
            s.focus(mask,amp,accent=.08 if j in (0,4,6,16,19,22) else .3,rgb=(WARM,ICE,JADE)[group],layer=j%2)
            if j==11:
                s.exposure=1.+.53*amp
                s.mark(mask,.68*amp,WARM)
            if j==3:
                s.opacity[self.g.lookup["Knee_Spring_Suspension_Left"]]*=1.-.74*amp
            if j==15:
                s.exposure=1.+.2*amp
        s.metrics.update(visit=idx,emphasis=round(max(strengths)[0],4))
        s.overlay(self.discover,t,idx,u)

    def discover(self,p,t,idx,u):
        chapter=0 if idx<6 else 1 if idx<16 else 2
        base=[0,6,16][chapter]
        name,count,c=GROUPS[chapter]
        g=gate(t,base*INTERVAL,(base+count)*INTERVAL,.74)
        local=t-idx*INTERVAL
        selected=gate(local,0.,INTERVAL,.63)
        p.title(("Wheel & *leg","Body & *senses","System *tests")[chapter],name,g)
        p.save(g,label="menu")
        for j,(title,n,col) in enumerate(GROUPS):
            x=80+j*192
            active=int(j==chapter)
            p.text(title+"  "+str(n),x,381,24,col if active else FAINT,"cb" if active else "cn",width=181)
            p.line(x,426,x+167,426,col,1. if active else .32,3 if active else 1)
        for j in range(count):
            line,col=divmod(j,2)
            x=80+col*294
            y=464+line*50
            on=idx==base+j
            p.dot(x+5,y+14,4.3,c if on else STROKE,1. if on else .68)
            p.text(self.visits[base+j][0],x+24,y,29,c if on else SOFT,"cb" if on else "cn",a=1. if on else .76,width=255)
        p.restore()
        subject,issue,fix,result,_,_,_=self.visits[idx]
        p.save(selected,0,7*(1.-selected),label="loop")
        p.line(80,739,631,739,STROKE,.48)
        p.text(issue,80,780,33,PAPER,"cb",width=595)
        p.text(fix,80,848,30,SOFT,width=600)
        p.text(result,80,931,35,c,"cb",width=627)
        p.restore()

    def workflow(self,s,t):
        s.key="method"
        scene=(("实拍与说明书","记录能看见的接口和尺寸",self.exterior),
               ("FreeCAD 实体","按接口建模，保留可修改的截面",self.left&self.g.body),
               ("运动与载荷","让角度、力矩和电流互相约束",self.reveal),
               ("约束与反例","切断已知连接，检查器必须报错",self.chains[1]),
               ("三维呈现","按装配关系让部件真正动起来",self.hero),
               ("成片复核","跟踪轮轴，确认交接帧没有跳动",self.exterior))
        v=gate(t,.05,22.5,1.17)
        k=gate(t,3.5,18.97,1.89)
        s.cam=along(t,(0.,HOME),(9.85,Cam((12.,0.,102.),506.,63.,11.,.642,.5,65.)),
                    (16.74,Cam((-5.,0.,109.),519.,47.,14.,.647,.495,67.)),(22.45,HOME))
        s.body(mix(1.,.25,k),.51*k)
        for j,(title,sub,mask) in enumerate(scene):
            a=gate(t,j*3.7,j*3.7+3.75,.73)
            if j in (1,2,3,4):
                s.focus(mask,k*a,accent=.38,rgb=WARM if j!=3 else ICE)
        s.title("How it *works","一次工程迭代",v)
        s.overlay(self.workflow_labels,scene,t,v)

    def workflow_labels(self,p,scene,t,v):
        p.save(v,label="workflow")
        for j,(label,caption,mask) in enumerate(scene):
            a=gate(t,j*3.7,j*3.7+3.75,.73)
            y=393+j*98
            if j<5:
                p.line(87,y+24,87,y+106,STROKE,.6,1.45)
            p.dot(87,y+17,5.7,tint(STROKE,GOLD,a))
            p.text(label,120,y,34,tint(FAINT,PAPER,a),"cb",width=518)
            p.text(caption,120,y+48,26,GOLD,a=a,width=548)
        p.restore()

    def content(self,s,t):
        if t<29.8:
            self.modules(s,t)
        elif t<65.7:
            self.transmission(s,t)
        elif t<STORY:
            self.check(s,t)
        elif t<STORY+INTERVAL*len(self.visits)+.55:
            self.tour(s,t-STORY)
        else:
            self.workflow(s,t-STORY-INTERVAL*len(self.visits)-.55)


def tint_rgb(a,b,u,c,v):
    return tuple(mix(mix(x,y,u),z,v) for x,y,z in zip(a,b,c))
