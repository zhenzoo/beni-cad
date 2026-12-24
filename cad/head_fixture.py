from head_card import *
from shop import fastener

def xyz(p):
    return np.array(p,dtype=float)

def unit(p):
    d=np.linalg.norm(p)
    if d<1.e-9:raise ValueError(p)
    return p/d

def samples(controls,n=6,trim=.47):
    pts=list(map(xyz,controls))
    seq=[(pts[0],unit(pts[1]-pts[0]))]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        i,j=unit(b-a),unit(c-b)
        if np.linalg.norm(i-j)<.001:continue
        d=trim*min(np.linalg.norm(b-a),np.linalg.norm(c-b))
        if i.dot(j)<-.996:raise ValueError((i,j))
        for q in np.linspace(0,1,n+1):
            seq.append((b+d*(j*q*q-i*(1-q)*(1-q)),unit(i*(1-q)+j*q)))
    seq.append((pts[-1],unit(pts[-1]-pts[-2])))
    return seq

def rotate(v,n,a):
    return v*math.cos(a)+np.cross(n,v)*math.sin(a)+n*n.dot(v)*(1-math.cos(a))

def frames(ctrl,lateral,last=None):
    coords=samples(ctrl)
    s=[0.]
    for (a,_),(b,_) in zip(coords,coords[1:]):s.append(s[-1]+np.linalg.norm(a-b))
    prev=coords[0][1]
    lat=unit(xyz(lateral)-prev*prev.dot(lateral))
    axes=[]
    for p,t in coords:
        turn=np.cross(prev,t)
        if np.linalg.norm(turn)>1.e-9:lat=rotate(lat,unit(turn),math.atan2(np.linalg.norm(turn),t.dot(prev)))
        axes.append(lat)
        prev=t
    twist=0.
    if last is not None:
        dst=unit(xyz(last)-prev*prev.dot(last))
        twist=math.atan2(np.cross(lat,dst).dot(prev),lat.dot(dst))
        if abs(twist)>math.pi/2:twist-=math.copysign(math.pi,twist)
    out=[]
    for (p,t),lat,m in zip(coords,axes,s):
        ratio=min(1.,max(0.,(m-3.1)/max(.01,s[-1]-6.2)))
        lat=rotate(lat,t,twist*ratio**2*(3.-2.*ratio))
        out.append((p,t,lat,unit(np.cross(t,lat)),m))
    return out,twist

def laminate(path,columns,z0,z1,split):
    outer=[]
    idx=[]
    count=0
    edges=([columns[k:k+2] for k in range(1,len(columns)-1,2)] if split else [columns])
    for widths in edges:
        n=len(path)
        m=len(widths)
        for pos,d,u,z,r in path:
            outer.extend([pos+u*w+z*h for w in widths for h in (z0,z1)])
        def ax(i,j,k):
            return count+(i*m+j)*2+k
        def quad(a,b,c,d,reverse):
            if reverse:idx.extend([[a,c,b],[a,d,c]])
            else:idx.extend([[a,b,c],[a,c,d]])
        for i in range(n-1):
            for j in range(m-1):
                for h in range(2):
                    quad(ax(i,j,h),ax(i+1,j,h),ax(i+1,j+1,h),ax(i,j+1,h),h==0)
            for j in (0,m-1):
                quad(ax(i,j,0),ax(i+1,j,0),ax(i+1,j,1),ax(i,j,1),j>0)
        for j in range(m-1):
            for i in (0,n-1):
                quad(ax(i,j,0),ax(i,j+1,0),ax(i,j+1,1),ax(i,j,1),i==0)
        count+=n*m*2
    return np.array(outer,dtype=np.float32),np.array(idx,dtype=np.int32),len(edges)

class Fixture:
    def __init__(self,doc,reg,group):
        self.d=doc
        self.g=group
        self.r=reg
        self.motion="head_sink"
        self.links=[]
    def put(self,name,title,model,mat,processing,targets,**detail):
        key="Head_"+name
        if self.d.getObject(key) is not None:raise KeyError(key)
        if isinstance(model,list):model=combine(model)
        ob=self.r.add_part(self.g,key,model,title,"head_electronics",mat,processing,"compute_elec",explode=(0.,0.,14.),
             mating_targets=targets,load_bearing=False,joint_type=detail.pop("joint","fixed"),ref_ids=["REF-04","REF-06"])
        r=self.r.items[-1]
        if ob.Name!=key or not r["valid"]:raise ValueError((key,ob.Name,r["valid"]))
        r.update(motion=self.motion,evidence=SOURCE,confidence=DESIGN,detail=detail)
        ob.addProperty("App::PropertyString","KinematicGroup","Motion").KinematicGroup=self.motion
        ob.addProperty("App::PropertyString","EvidenceScope","Engineering").EvidenceScope=DESIGN
        ob.addProperty("App::PropertyStringList","MountingTargets","Engineering").MountingTargets=targets
        return ob
    def web(self,short,title,mat,data,process,targets,**detail):
        from build_module import CMF_PALETTE
        v,i,parts=data
        key="Head_"+short
        m=Mesh.Mesh(([V(*p) for p in v.tolist()],list(map(tuple,i.tolist()))))
        if m.CountFacets!=len(i) or not m.isSolid() or m.hasNonUniformOrientedFacets():raise ValueError((key,m.CountFacets,len(i),m.isSolid()))
        c=v.astype(np.float64)
        c-=c.mean(axis=0)
        vol=float(np.einsum("ij,ij->",c[i[:,0]],np.cross(c[i[:,1]],c[i[:,2]]))/6)
        if vol<=0:raise ValueError((key,vol))
        obj=self.d.addObject("Mesh::Feature",key)
        if obj.Name!=key:raise ValueError(key)
        self.g.addObject(obj)
        obj.Mesh=m
        obj.Label=key
        info=MATERIALS[mat]
        mass=round(vol*info["density_g_cm3"]*.001,7)
        for field,value in {"MaterialKey":mat,"MaterialName":info["std_name"],"MfgProcess":process,"KinematicGroup":self.motion,"EvidenceScope":DESIGN}.items():
            obj.addProperty("App::PropertyString",field,"Motion" if field=="KinematicGroup" else "Engineering")
            setattr(obj,field,value)
        obj.addProperty("App::PropertyFloat","Mass_g","Engineering").Mass_g=mass
        obj.addProperty("App::PropertyStringList","MountingTargets","Engineering").MountingTargets=targets
        if "path_mm" in detail:
            obj.addProperty("App::PropertyVectorList","ControlPolygon","Fit").ControlPolygon=[V(*x) for x in detail["path_mm"]]
            obj.addProperty("App::PropertyStringList","Contacts","Fit").Contacts=detail["endpoints"]
        obj.addProperty("App::PropertyLength","StackThickness","Fit").StackThickness=detail["thickness_mm"]
        r=dict(id=key,zh_name=title,subsystem="head_electronics",material_key=mat,material_std=info["std_name"],motion=self.motion,detail=detail,
              density_g_cm3=info["density_g_cm3"],E_MPa=info["E_MPa"],yield_MPa=info["yield_MPa"],mfg_process=info["process"],cmf=CMF_PALETTE[mat],
              mount=process,spec_anchor="compute_elec",explode=[0.,0.,9.],is_outer_shell=False,parent_group=self.g.Name,top_module=GROUP,
              dims_mm=[round(float(x),5) for x in (v.max(axis=0)-v.min(axis=0))],bounds_method="section stations",representation="laminate",
              volume_mm3=vol,mass_g=mass,solid_count=parts,face_count=len(i),valid=True,ref_ids=["REF-04","REF-06"],evidence=SOURCE,confidence=DESIGN,
              joint_type="laminated",mating_targets=targets,load_bearing=False)
        self.r.items.append(r)
        self.r.objs[key]=obj
    def flex(self,name,title,ab,ctrl,pins,axis=(0,1,0),end=None,pitch=.4):
        q,twist=frames(ctrl,axis,end)
        if name=="Bridge":q=[(p,t,xyz(axis),unit(np.cross(t,axis)),m) for p,t,u,n,m in q]
        w=pitch*pins+.18
        b="Flex_"+name
        self.motion="ribbon_"+name
        dim=q[-1][4]
        targets=["PCB_"+r.split(".")[0]+"_Core" for r in ab]
        margins=[]
        for (a,t,u,n,m),(b1,t1,u1,n1,m1) in zip(q,q[1:]):
            z=unit(b1-a)
            margins.append(float(1.-(.5*w*abs(np.dot(u1-u,z))+.066*abs(np.dot(n1-n,z)))/(m1-m)))
        if min(margins)<=0:raise ValueError((name,"folding",min(margins)))
        info=dict(endpoints=ab,circuit_count=pins,path_mm=ctrl,length_mm=round(dim,4),width_mm=round(w,4),twist_deg=round(math.degrees(twist),3),edge_progress=min(margins))
        self.links.append(dict(name=name,**info))
        columns=[-w*.5]+[pitch*(j-(pins-1)*.5+side*.2535) for j in range(pins) for side in [-1,1]]+[w*.5]
        self.web(b,title,"FPC_POLYIMIDE",laminate(q,columns,-.062,.044,False),"聚酰亚胺层压与热压合",targets,thickness_mm=.106,**info)
        self.web(b+"_Lanes",title+" · 铜线","CU_ED",laminate(q,columns,.044,.056,True),"蚀刻与层压",["Head_"+b],circuit_count=pins,thickness_mm=.012)
        self.web(b+"_Seal",title+" · 保护膜","PI_ROLL_FILM",laminate(q,columns,.056,.066,False),"压合",["Head_"+b+"_Lanes"],thickness_mm=.01)
    def signal(self):
        self.flex("Image","主摄排线",["ISP.JF","Sensor.JF"],[(15.,0,66.387),(22.,0,66.387),(28.,0,63.29),(39.053,0,63.29),(39.053,0,70.59)],27)
        self.flex("Bridge","计算与影像板间排线",["CPU.JI","ISP.JX"],[(-30.02,5.47,80.011),(-36.63,5.47,80.011),
              (-36.63,5.47,69.735),(-27.337,3.71,69.735),(-27.337,3.71,66.387),(-23.61,3.71,66.387)],28)
        self.flex("Ranging","测向板排线",["CPU.JU","UWB.JX"],[(15.57,0,81.987),(19.21,0,81.987),(20.208,0,83.001),(21.03,0,83.001)],8)
        for j,s in enumerate([1,-1]):
            tag="L" if s>0 else "R"
            self.flex("Light"+tag,"灯眼排线",["CPU.JE"+tag,"Eye"+tag+".JE"],
                [(16.5,21*s,81.987),(23.52,21*s,81.987),(29.65,24*s,80.945),(35.7,28.16*s,69.81),
                (39.51,33.6*s,62.126),(49.798,33.6*s,62.126),(49.798,33.6*s,63.1)],5,end=(0,1,0))
            self.flex("Mic"+str(j+1),"前拾音排线",["CPU.JM"+str(1-j),"Mic"+str(j+1)+".JP"],
                [(6,30.24*s,80.011),(6,34.924*s,80.011),(6,34.924*s,86.101),(15.6,34.608*s,88.633),
                (28.803,27.75*s,88.633),(28.803,27.75*s,92.088),(25.7,27.75*s,92.088)],5,(1,0,0),(0,1,0))
        self.flex("Mic3","后拾音排线",["CPU.JM2","Mic3.JP"],[(-9.9,-30.24,80.011),(-9.9,-34.91,80.011),(-9.9,-34.91,87.819),
             (-19.08,-19.4,89.88),(-23.611,-8.,90.7),(-23.611,0.,92.088),(-27.61,0.,92.088)],5,(1,0,0),(0,1,0))
    def fixture(self):
        targets=["PCB_CPU_Core","PCB_ISP_Core"]
        self.motion="card_posts"
        for j,(x,y) in enumerate([(-32.,-30.),(-32.,30.),(16.,-30.),(16.,30.)]):
            tag="Post"+str(j+1)
            a=rim(x,y,1.828,1.022,65.95,80.45)
            b=rim(x,y,1.775,1.022,62.13,64.95)
            self.put(tag,"板间隔离套",a,"PA6_NATURAL","注塑",targets)
            self.put(tag+"_Foot","固定铜柱",b,"BRASS","压铆",["PCB_ISP_Core"])
            screw=bop(fastener(0,0,0,1,2.,19.,1.695,1.18,1.43),X,90)
            self.put(tag+"_M2","M2 板间螺钉",moved(screw,(x,y,81.55)),"NI_STEEL","螺纹紧固",["Head_"+tag+"_Foot","Head_"+tag]+targets,joint="bolted")
    def thermal(self):
        self.motion="head_sink"
        self.put("X5Pad","X5 导热垫",plate(-8.,1.31,15.,15.,82.76,83.248,.58),"TIM_PAD","预压贴合",["PCB_CPU_U1_Case","Head_X5Plate"])
        self.put("X5Plate","X5 均热板",plate(-9.12,1.31,22.6,21.,83.248,84.206,.464,True),"CU_ED","轧制钎焊",["Head_X5Pad"])
        sink=plate(-9.12,1.31,22.6,21.,84.206,84.79,.813)
        fins=[]
        for i in range(19):
            rib=plate(-9.12,1.31+(i-9)*1.089,22.213,.345,84.79,88.942,.15,True)
            fins.append(rib)
        self.put("X5Fins","计算板铲齿散热片",[sink]+fins,"BLACK_ALU","铲齿与黑色阳极氧化",["Head_X5Plate"])
        cap=plate(-19.653,-24.47,7.286,8.08,82.984,83.192,.42)
        for x in (-23.201,-16.105):
            cap=cap.fuse(plate(x,-24.47,.19,7.343,81.612,83.117,.066))
        cap=cap.fuse(plate(-19.653,-28.415,6.872,.19,81.612,83.116,.072))
        for yy in [-22.45,-24.45,-26.45]:
            cap=cap.cut(plate(-19.653,yy,3.733,.506,82.967,83.274,.235))
        self.put("WifiCap","射频屏蔽罩",cap,"TIN_PLATE","冲压折弯",["PCB_CPU_Core"])
        self.motion="isp_sink"
        self.put("ISPpad","成像处理器导热垫",plate(-11.5,0.,9.4,8.4,67.09,67.719,.38),"TIM_PAD","压贴",["PCB_ISP_U1_Case"])
        pad=profile([(-29.,-24.5),(-19.8,-24.5),(-19.8,-6.1),(-5.82,-6.1),(-5.82,5.22),(-17.31,5.22),(-17.31,-3.59),(-29.,-8.73)],67.719,.829)
        self.put("ISPplate","成像板铜热桥",pad,"CU_ED","冲压与焊合",["Head_ISPpad"])
        fins=[plate(-25.52,-23.944+i*1.153,6.39,.315,68.548,76.54,.147,True) for i in range(13)]
        self.put("ISPfins","成像板散热鳍片",fins,"BLACK_ALU","铲齿与钎焊",["Head_ISPplate"])
    def fan(self):
        self.motion="head_blower"
        x,y=-10.97,-17.396
        base=plate(x,y,20.,20.,69.384,69.902,1.48)
        cap=plate(x,y,20.,20.,75.67,76.247,1.48).cut(disk(x,y,7.831,75.,77.))
        frame=plate(x,y,20.,20.,69.902,75.67,1.48).cut(disk(x,y,9.476,69.,77.))
        frame=frame.cut(plate(x-7.31,y+3.73,6.12,9.249,69.,77.))
        studs=[]
        for s in (-1,1):
            for t in (-1,1):
                if s<0 and t>0:continue
                u,v=x+s*8.463,y+t*8.564
                tool=disk(u,v,.697,69.,77.)
                frame=frame.cut(tool)
                base=base.cut(tool)
                cap=cap.cut(tool)
                studs.append(moved(bop(fastener(0,0,0,1,1.32,6.811,1.103,.754,.868),X,90),(u,v,76.247)))
        self.put("FanDuct","离心风机蜗壳",[base,frame,cap],"PC_ABS_CHARCOAL","注塑与螺钉压合",["Head_ISPplate"])
        self.put("FanScrews","蜗壳固定",studs,"NI_STEEL","螺纹紧固",["Head_FanDuct"])
        self.put("FanInlet","进风环",rim(x,y,8.245,7.924,76.247,76.524),"GROMMET","胶接",["Head_FanDuct"])
        self.put("FanPcb","风机换相板",rim(x,y,3.44,.82,69.902,70.54),"PCB_FR4","胶接",["Head_FanDuct"])
        self.put("FanIC","风机驱动",plate(x+2.,y,1.381,1.677,70.54,71.094,.093),"IC_PACKAGE","回流焊",["Head_FanPcb"])
        self.put("FanSleeve","风机轴套",rim(x,y,1.171,.634,70.54,74.339),"BRASS","含油烧结",["Head_FanPcb"])
        self.put("FanWinding","风机绕组",[rim(x,y,2.719,1.237,71.138+i*.411,71.493+i*.411) for i in range(8)],"COPPER_COIL","绕制与浸漆",["Head_FanSleeve"])
        self.motion="head_rotor"
        self.put("FanShaft","风机转轴",disk(x,y,.61,69.961,74.9),"STEEL_BEARING","压装",["Head_FanSleeve"])
        self.put("FanMagnet","风机磁环",rim(x,y,3.544,2.972,71.148,74.9),"MAGNET_N52","胶接",["Head_FanImpeller"])
        blades=[rim(0,0,9.03,3.627,70.222,70.64),rim(0,0,3.986,3.56,70.64,74.9),disk(0,0,3.986,74.9,75.365)]
        blade=profile([(3.906,.955),(5.72,1.236),(7.64,1.268),(8.736,1.15),(8.708,1.512),(7.61,1.625),(5.52,1.553),(3.909,1.28)],70.64,4.457)
        blades.extend([turned(blade,i*360./23.) for i in range(23)])
        self.put("FanImpeller","后倾叶轮",offset(combine(blades),x,y),"PA6_GF30","注塑",["Head_FanShaft"],rpm=None,axis=[x,y,0.])
    def aerial(self):
        self.motion="head_radio"
        for i,sign in enumerate([-1,1]):
            tag="RF"+str(i)
            y=-27.14 if not i else -22.
            layer=sign*36.575
            self.put(tag+"_Collar","微同轴接头",rim(-28.59,y,1.251,1.071,82.049,82.88),"TIN_PLATE","屏蔽环卡接",["PCB_CPU_JRF"+str(i)+"_Shield"])
            self.put(tag+"_Crimp","微同轴压盖",disk(-28.59,y,1.255,82.88,83.78),"ENIG","压接",["Head_"+tag+"_Collar"])
            self.put(tag+"_CoaxJack","射频内接触件",rim(-28.59,y,.462,.24,82.31,82.88),"BRASS","压接",["Head_"+tag+"_Crimp"])
            a=plate(-14.05,0.,30.1,10.1,0,.13,.59)
            a.rotate(O,X,90*sign)
            a.translate(V(0,layer,80.2))
            self.put(tag+"_Film","INPAQ · WA-F-LB-02-403",a,"JACKET_INK","FPC 层压",["Head_"+tag+"_Bond"],source="FCC INPAQ antenna drawing pp 1–2")
            self.put(tag+"_Bond","天线背胶",box(-28.68,min(layer,layer+sign*.051),75.45,.58,max(layer,layer+sign*.051),84.95),"BOND_FILM","3M 467 压贴",["Head_"+tag+"_Film"])
            if sign>0:
                def points(t):
                    return [(-28.59,-20.745,83.46),(-28.59,-18.66,83.46),(-28.59,-16.,84.41),(-26.1+t,-4.,86.716),(-26.1+t,13.,86.716),
                             (-26.1,27.513,86.716),(-26.1,32.24,82.614),(-26.1,35.83,82.614)]
            else:
                def points(t):
                    return [(-27.335,-27.14,83.46),(-25.29,-27.14,83.46),(-22.679,-27.14,85.165),(-14.,-26.,85.752),(-6.,-22.+t,85.752),
                            (-2.31,-26.29+t,86.22),(-3.16,-30.682,86.22),(-13.29,-32.318,86.22),(-21.46,-32.44,85.915),(-26.1,-32.735,82.614),(-26.1,-35.83,82.614)]
            lo,hi=(7.,15.) if sign>0 else (-1.,9.)
            direction=-sign
            for _ in range(22):
                t=(lo+hi)*.5
                if chain_length(points(t*direction))<65.:lo=t
                else:hi=t
            g=t*direction
            length=chain_length(points(g))
            if abs(length-65.)>1.e-4:raise ValueError(length)
            route=points(g)
            print(tag,round(g,3),round(length,3),flush=True)
            a=wire(route,.565)
            self.put(tag+"_Cable","1.13 mm 微同轴线",a,"JACKET_INK","压接与焊接",["Head_"+tag+"_Crimp","Head_"+tag+"_Feed"],
                     length_mm=length,nominal_mm=65.,path_mm=route)
            feed=plate(-26.1,0,3.278,2.128,0.,.615,.254,True)
            feed.rotate(O,X,90*sign)
            feed.translate(V(0,layer-sign*.13,82.614))
            self.put(tag+"_Feed","天线馈点",feed,"SAC305","手工焊",["Head_"+tag+"_Film"])
    def power(self):
        self.motion="head_blower"
        clamp=plate(-21.61,-25.515,1.28,2.83,70.69,71.57,.139)
        for n,(pin,mat) in enumerate(zip(["5 V","GND","转速","调速"],["JACKET_RED","JACKET_INK","JACKET_GRAY","JACKET_TEAL"])):
            y=22.455+1.23*n
            x=-38.631-.754*n
            yy=-24.6-.61*n
            clamp=clamp.cut(Part.makeCylinder(.273,1.646,V(-22.37,yy,71.123),X))
            route=[(-32.88,y,81.609),(-32.88,y,83.371),(x,y,83.371),(x,19.,80.16),(x,-17.,76.21),
              (-37.01-.604*n,yy+1.141,73.512),(-31.71,yy,72.14),(-25.409,yy,71.123),(-20.97,yy,71.123)]
            self.put("FanLead"+str(n),"风机接线 · "+pin,wire(route,.263,1.23),mat,"镀锡绞线与焊接",["PCB_CPU_Core","Head_FanPcb"],path_mm=route,pin=n+1)
        self.put("FanClamp","线束固定胶",clamp,"GROMMET","点胶",["Head_FanDuct"])
        self.put("FanSeat","蜗壳减振座",plate(-20.368,-17.54,1.118,13.316,68.548,69.384,.21,True),"SILICONE_SEAL","压贴",["Head_FanDuct","Head_ISPplate"])

def arc_list(ctrl,r):
    a=list(map(xyz,ctrl))
    out=[]
    node=a[0]
    for p,q,t in zip(a,a[1:],a[2:]):
        u,v=unit(p-q),unit(t-q)
        angle=math.acos(np.clip(u.dot(v),-1.,1.))
        if angle>math.pi-.0001:continue
        leg=min(r/math.tan(angle*.5),.464*min(np.linalg.norm(p-q),np.linalg.norm(t-q)))
        first=q+leg*u
        end=q+leg*v
        rad=leg*math.tan(angle*.5)
        mid=q+unit(u+v)*(leg/math.cos(angle*.5)-rad)
        out.append((node,first))
        out.append((first,mid,end,rad*(math.pi-angle)))
        node=end
    out.append((node,a[-1]))
    return out

def chain_length(ctrl,r=4.11):
    return sum(np.linalg.norm(t[1]-t[0]) if len(t)==2 else t[-1] for t in arc_list(ctrl,r))

def wire(ctrl,r,rb=4.11):
    seq=arc_list(ctrl,rb)
    edges=[Part.makeLine(V(*q[0]),V(*q[1])) if len(q)==2 else Part.Arc(V(*q[0]),V(*q[1]),V(*q[2])).toShape() for q in seq]
    line=Part.Wire(edges)
    start,run=seq[0]
    loop=Part.Wire([Part.makeCircle(r,V(*start),V(*(run-start)))])
    if abs(line.Length-chain_length(ctrl,rb))>.001:raise ArithmeticError(line.Length)
    return line.makePipeShell([loop],True,False)
