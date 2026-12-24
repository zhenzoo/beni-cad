import sys,os,json,math,subprocess,time
from pathlib import Path
import numpy as np
from math import cos,sin,pi,radians
from PIL import Image,ImageDraw,ImageFont
import moderngl as gl
import cv2
from functools import lru_cache

root=Path(__file__).resolve().parents[1]
work=root/'deliveries/video1_frames/presentation'
preview=root/'deliveries/video1_preview'
assets=root/'web/assets/models'
manifest=json.loads((assets/'parts_manifest.json').read_text(encoding='utf8'))
catalog={p['id']:p for p in manifest['parts']}
info=json.loads((work/'surface.json').read_text())
mesh=np.load(work/'surface.npz')
movement=np.load(work/'motion.npz')
drive,jump=movement['sprint'],movement['jump']
env=json.loads((work/'audio.json').read_text())['envelope_60hz']
W=int(os.getenv('BENI_WIDTH','1600'))
H=W*9//16
ctx=gl.create_standalone_context()
color=ctx.texture((W,H),4)
depth=ctx.depth_texture((W,H))
depth.compare_func=''
scene=ctx.framebuffer([color],depth)
final=ctx.simple_framebuffer((W,H))
surf=ctx.program(vertex_shader="""#version 330
uniform mat4 M,P;
in vec3 p,n;
in vec2 uv;
out vec3 N,A;
out vec2 st;
void main(){vec4 v=M*vec4(p,1.); A=v.xyz;N=mat3(M)*n;st=uv;gl_Position=P*v;}
""",fragment_shader="""#version 330
in vec3 N,A;
in vec2 st;
uniform vec3 eye,paint;
uniform float gloss,metal;
uniform int kind;
uniform sampler2D tex,ntex;
out vec4 frag;
float band(float x,float s){return smoothstep(s+.08,s-.08,abs(x));}
void main(){
vec3 n=normalize(N),v=eye,c=paint;
float r=gloss,m=metal;
if(kind==1){
vec3 tc=texture(tex,st).rgb;
c=tc*1.04;
vec3 dx=dFdx(A),dy=dFdy(A);vec2 tx=dFdx(st),ty=dFdy(st);
vec3 a=cross(dy,n),b=cross(n,dx);
vec3 T=a*tx.x+b*ty.x,B=a*tx.y+b*ty.y;
vec3 nor=texture(ntex,st).xyz*2.-1.;
n=normalize(n+(T*nor.x+B*nor.y)*inversesqrt(max(1.e-15,max(dot(T,T),dot(B,B)))));
}
if(dot(n,v)<0.)n=-n;
float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5;
vec3 h=reflect(-v,n);
float f=pow(1.-max(dot(n,v),0.),4.);
float k=max(dot(n,normalize(vec3(.55,-.42,1.))),0.);
float l=max(dot(n,normalize(vec3(-.35,1.,.75))),0.);
float soft=band(h.x-.47,.15+.26*r)*smoothstep(-.28,.68,h.z);
float side=band(h.z-.18,.06+.1*r)*smoothstep(.3,.94,-h.x);
float sky=smoothstep(-.12,1.,h.z);
vec3 fill=mix(vec3(.50,.53,.59),vec3(.95,.98,1.),n.z*.5+.5);
vec3 light=fill*.64+vec3(.47,.426,.38)*k+vec3(.16,.18,.2)*l;
vec3 rad=c*light;
rad=mix(rad,c*(.38+.5*sky+.34*soft+.38*side),m*.85);
rad+=(soft*.25+side*.45+sky*.085)*(1.-.85*r)*mix(vec3(1.),c,m);
rad+=vec3(.27,.32,.34)*f*(1.-r*.51);
rad+=r*grain*.044;
if(kind==2){vec2 q=vec2(abs(A.y)-34.5,mod(A.z,100.)-34.)/21.;float rim=pow(1.-abs(dot(n,v)),3.);rad=mix(vec3(.26,.58,.98),vec3(.91,.65,1.),.45+.43*sin(A.z*.102+A.y*.03))+.12*soft+rim*.14;}
if(kind==3)rad=mix(vec3(.013,.029,.06),vec3(.1,.43,.52),soft*.84+f*.92)+side*.22;
if(kind==4)rad=mix(vec3(.91,.926,.936),rad,.065);
if(kind==5)rad=paint;
frag=vec4(rad,kind==4?.35:1.);
}""")
post=ctx.program(vertex_shader="""#version 330
out vec2 st;
void main(){vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2); st=a;gl_Position=vec4(2.*a-1.,0.,1.);}
""",fragment_shader="""#version 330
in vec2 st;
out vec4 frag;
uniform sampler2D pic,dep;
uniform mat4 inv;
uniform vec4 floorinfo;
uniform float pix;
void main(){
vec4 src=texture(pic,st);
float d=texture(dep,st).x;
float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5;
vec3 outc=src.rgb;
if(d>=1.){
vec3 bg=mix(vec3(.86,.873,.884),vec3(1.,.995,.975),1.-.85*distance(st,vec2(.32,.67)));
if(floorinfo.w>0.){
vec3 p=(inv*vec4(2.*st-1.,0.,1.)).xyz;
vec3 dir=inv[2].xyz;
vec2 pos=(p-dir*p.z/dir.z).xy;
vec2 q=pos-vec2(floorinfo.x,0.);
float a=floorinfo.y;
float shadow=exp(-dot(q/vec2(125.+a*.28,150.+a*.3),q/vec2(125.+a*.28,150.+a*.3)))*.25/(1.+a*.007);
q.y=abs(q.y)-93.;
float contact=exp(-dot(q/vec2(34.,17.),q/vec2(34.,17.)))*.59*exp(-a*.07);
bg*=1.-shadow-contact;
if(floorinfo.w>1.){
float x=q.x+floorinfo.z;
float track=smoothstep(14.,10.,abs(q.y))*smoothstep(-12.,-36.,q.x)*smoothstep(-60.,0.,x);
float mark=smoothstep(.4,.53,fract((x+abs(q.y)*.5)/7.));
bg*=1.-track*(.095+mark*.115);
float line=smoothstep(1.,0.,abs(mod(x,250.)-125.))*smoothstep(200.,95.,abs(q.y));
bg*=1.-line*.13;
}
}
outc=bg;
}else{
float occ=0.,edge=0.;
for(int i=0;i<16;i++){
float a=float(i)*2.39996;
vec2 off=vec2(cos(a),sin(a));
float s=1.+float(i)*.74;
vec2 du=off/textureSize(pic,0);
float z=(d-texture(dep,st+du*s).x)*2200.;
occ+=smoothstep(.27,2.4,z/(s*pix))*(1.-smoothstep(5.,30.,z));
if(i<6)edge+=smoothstep(3.,6.,abs(d-texture(dep,st+du*1.3).x)*2200.);
}
outc*=1.-occ*.027;
outc*=1.-min(1.,edge*.5)*(src.a<.5?.26:.042);
}
frag=vec4(outc+.012*grain,1.);
}""")
quad=ctx.vertex_array(post,[])
for unit,name in enumerate(['beni_white','tex_beni_normal']):
    im=Image.open(root/f'reference/repos/Open-Beni/assets/beni_base/textures/{name}.png').convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    tx=ctx.texture(im.size,3,im.tobytes())
    tx.build_mipmaps()
    tx.use(unit)
    surf[['tex','ntex'][unit]].value=unit
    globals()[name]=tx
color.use(2)
depth.use(3)
post['pic'].value=2
post['dep'].value=3
def T(x=0,y=0,z=0):
    a=np.eye(4)
    a[:3,3]=x,y,z
    return a
def Y(a):
    c,s=cos(a),sin(a)
    return np.array([[c,0,-s,0],[0,1,0,0],[s,0,c,0],[0,0,0,1]])
def Z(a):
    c,s=cos(a),sin(a)
    return np.array([[c,-s,0,0],[s,c,0,0],[0,0,1,0],[0,0,0,1]])
def S(x=1,y=1,z=1):
    return np.diag([x,y,z,1.])
def norm(v):
    return v/np.linalg.norm(v)
def ease(t,a=0,b=1):
    t=min(1,max(0,(t-a)/(b-a)))
    return t*t*(3-2*t)
def m4(prog,key,mat):
    prog[key].write(mat.T.astype('f').tobytes())
def view(az,el,target,span,cx=1150,cy=546):
    global P,eye,right,up,px,cam
    cam=(az,el,target,span,cx,cy)
    a,e=radians(az),radians(el)
    eye=np.array([cos(a)*cos(e),sin(a)*cos(e),sin(e)])
    right=norm(np.cross([0,0,1],eye))
    up=np.cross(eye,right)
    px=span/1080
    base=np.eye(4)
    base[:3,:3]=np.array([right,up,-eye])
    P=T(cx/960-1,1-cy/540,0)@S(2/span*9/16,2/span,1/1100)@base@T(*(-np.array(target)))
    m4(surf,'P',P)
    surf['eye'].value=tuple(eye)
    scene.use()
    scene.clear(0,0,0,0,depth=1)
    ctx.enable_only(gl.DEPTH_TEST)
    visible.clear()
visible={}
def xy(pos):
    p=P@np.r_[pos,1]
    return (round(960+960*p[0]),round(540-540*p[1]))
@lru_cache(None)
def vao(k):
    return ctx.vertex_array(surf,[(ctx.buffer(np.ascontiguousarray(mesh[k])),'3f 3f 2f','p','n','uv')])
def center(k):
    v=info[k]
    return (np.array(v['lo'])+v['hi'])*.5
def put(k,m,ghost=False,tint=None):
    if k not in info:return
    visible[k]=(m,ghost)
    a=catalog.get(k,{}).get('cmf',{})
    c,r,b=a.get('hex','#f1f1eb'),a.get('roughness',.51),a.get('metalness',.03)
    kind=1 if k.startswith('skin_') else 0
    if '_Tire_' in k:c,r,b='#35383d',.88,0
    if '_Hub_' in k and 'Wheel_Hub' not in k:c,r,b='#ddddda',.37,.18
    if 'Metal_Link' in k:c,r,b='#9a9fa5',.3,.83
    if 'LED_Eye' in k:kind=2
    if 'Optics' in k or 'Vision_Lenses' in k:kind=3
    if 'Stator_' in k or 'Copper' in k or 'Motor_Core' in k:c,r,b='#ec8946',.24,.76
    if 'Board' in k or 'Mainboard' in k or k.endswith('_PCB'):c,r,b='#144c48',.55,.12
    if 'Packages' in k:c,r,b='#252830',.4,.21
    if 'Cell_' in k and '18650' in k:c,r,b='#2f747a',.38,.25
    if 'Battery_Quick' in k:c='#e8e6df'
    if 'Harness' in k:c='#bf4722'
    if 'FPC' in k:c='#e78829'
    if 'Conn_' in k:c='#c2b89c'
    if tint:c=tint
    if ghost:kind=4
    surf['kind'].value=kind
    surf['paint'].value=tuple(int(c[i:i+2],16)/255 for i in (1,3,5))
    surf['gloss'].value=r
    surf['metal'].value=b
    m4(surf,'M',T(*(-eye*510))@m if ghost else m)
    vao(k).render()
def finish(ground=(0,0,0,0)):
    ctx.disable(gl.DEPTH_TEST)
    final.use()
    m4(post,'inv',np.linalg.inv(P))
    post['floorinfo'].value=ground
    post['pix'].value=px*1080/H
    quad.render(vertices=3)
    return Image.frombytes('RGB',(W,H),final.read(components=3,alignment=1),'raw','RGB',0,-1).resize((1920,1080),Image.Resampling.BILINEAR)
def pose(a,b,spin,z,yaw=0,pitch=0,offset=0):
    base=T(0,0,z)@Y(pitch)
    rig={'Base':base,'Head_Roll':base@T(0,0,36.9)@Z(yaw)@Y(-pitch*.75)}
    for d,h in [('L',1),('R',-1)]:
        rig[d+'1_Joint']=u=base@T(0,h*(48+offset),0)@Y(a)
        rig[d+'2_Joint']=v=u@T(-70,24*h,0)@Y(b)
        rig[d+'W_Joint']=v@T(0,h*8,-75)@Y(spin-a-b)
    return rig
def model(k):
    return rig[info[k]['parent']]
def shell(off=False,skin=False,ghost=False,skip='',wheels=True):
    for k,v in info.items():
        if skip and k.startswith(skip):continue
        if k.startswith('Wheel_OffRoad' if off else 'Wheel_Standard') and wheels:put(k,model(k),ghost)
        if skin:
            if k.startswith('skin_'):put(k,model(k)@(S(1,1,.79) if k=='skin_HEAD' else T()),ghost)
        elif k.startswith(('Front_Torso','Rear_Service','Mondo_Brand','Battery_Pack_Housing','Battery_Quick','Battery_SOC','Battery_Power','Head_Neck_Gimbal','Head_Upper','Head_Lower','Head_LED_Eye','Head_Ear_','Hip_Driven_Pulley','Knee_Coaxial','Knee_Spring_Suspension','Head_SD','Main_Camera_Front','Stereo_Vision_Lenses','Thigh_Fairing','Shin_Metal','Head_Top','Hip_Main_Bearing','Wheel_Hub_OilSeal')):
            put(k,model(k),ghost)
def test():
    global rig
    print(ctx.info['GL_RENDERER'],len(info),flush=True)
    rig=pose(*drive[0,:3],113)
    print({v['parent'] for v in info.values()})
    for i in range(4):
        view(-36 if i<2 else -148,19,(0,0,109),291,960)
        shell(False,i%2)
        finish((-13,0,0,1)).resize((960,540)).save(preview/f'v{i}.jpg',quality=93)
        print(i,flush=True)
if __name__=='__main__' and 'test' in sys.argv:test()

ink='#1a252c'
blue='#006e79'
gold='#b34718'
muted='#48535a'
@lru_cache(None)
def font(size,style='c'):
    path={'i':'georgiai.ttf','n':'arial.ttf','b':'arialbd.ttf','c':'msyh.ttc','h':'msyhbd.ttc'}[style]
    return ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/path),size)
def label(x,y,s,size=32,style='c',fill=ink,anchor='lt'):
    d.text((x,y),s,font=font(size,style),fill=fill,anchor=anchor)
def rule(seq,c=blue,w=3):
    d.line(seq,fill=c,width=w,joint='curve')
def dot(pt,r=6,c=blue):
    x,y=pt
    d.ellipse((x-r,y-r,x+r,y+r),fill=c,outline='white',width=2)
def title(num,en,cn):
    label(78,62,'BENI     /     '+num,24,'b',blue)
    rule([(78,107),(148,107)],blue,5)
    label(76,136,en,54,'i')
    label(75,210,cn,54,'h')
def note(y,en,zh,spec,pos=None,c=blue):
    label(78,y,en,34,'b',c)
    label(78,y+45,zh,34,'h')
    label(78,y+98,spec,29,'c',muted)
    if pos is not None:
        x,b=xy(pos)
        start=88+max(font(34,'b').getlength(en),font(34,'h').getlength(zh))
        if x>start+65:
            rule([(start+15,y+26),(max(start+32,x-119),y+26),(x,b)],c,2)
            dot((x,b),8,c)
def measure(x,y1,y2,s,anchor='lm'):
    a,b=sorted([y1,y2])
    rule([(x,a),(x,b)],blue,3)
    for y in (a,b):
        rule([(x-20,y),(x+20,y)],blue,3)
        rule([(x-6,y+7),(x+6,y-7)],blue,3)
    label(x+(32 if anchor=='lm' else -32),(a+b)//2,s,41,'b',blue,anchor)
def hit(k,o=None):
    m=visible[k][0]
    return (m@np.r_[center(k) if o is None else o,1])[:3]
def route(keys,t,c=gold):
    path=[xy(hit(k) if isinstance(k,str) else k) for k in keys]
    rule(path,c,3)
    for point in path:dot(point,5,c)
    for i,p in enumerate(path[:-1]):
        f=(t*1.2-i*.19)%1
        dot(tuple(np.array(p)*(1-f)+np.array(path[i+1])*f),9,c)
def shot(ground=(0,0,0,0)):
    global frame,d
    frame=finish(ground)
    d=ImageDraw.Draw(frame)
def selected(prefix,dx=0,dy=0,dz=0,ghost=False,tint=None):
    for k in info:
        if k.startswith(prefix):put(k,T(dx,dy,dz)@model(k),ghost,tint)
def panel(t,x,y,w):
    global clip
    if not clip:
        rd=cv2.VideoCapture(str(work/'field.mp4'))
        while True:
            ok,img=rd.read()
            if not ok:break
            clip.append(Image.fromarray(img[:,:,::-1]))
        rd.release()
    im=clip[min(len(clip)-1,int(t*24))].resize((w,w*9//16),Image.Resampling.LANCZOS)
    frame.paste(im,(x,y))
    label(x,y+im.height+14,'MONDO ROBOTICS    /    BENI LAUNCH FILM',19,'b',muted)
    return im.height
clip=[]
boards=json.loads((assets/'pcb_layers.json').read_text(encoding='utf8'))['boards']
def pcb_draw(key,x,y,w):
    b=boards[key]
    flip=b['size_uv_mm'][0]<b['size_uv_mm'][1]
    u,v=b['size_uv_mm']
    z=w/max(u,v)
    def pt(a,b):
        return (x+z*(b if flip else a),y+z*((u-a) if flip else v-b))
    h=round(min(u,v)*z)
    d.rounded_rectangle((x+3,y+8,x+w+3,y+h+8),radius=10,fill='#102323')
    d.rounded_rectangle((x,y,x+w,y+h),radius=10,fill='#104441',outline='#9d9981',width=2)
    for a in b['top_traces']:
        rule([pt(a['x1'],a['y1']),pt(a['x2'],a['y2'])],'#4a9080',max(1,round(a['w']*z*.7)))
    for a in b['vias']:
        i,j=pt(a['x'],a['y'])
        r=max(1,z*a['d']/2)
        d.ellipse((i-r,j-r,i+r,j+r),fill='#101d1d',outline='#b7a478',width=1)
    for a in b['pads']:
        if a.get('side')=='bottom':continue
        i,j=pt(a['x'],a['y'])
        p,q=a['w']*z/2,a['h']*z/2
        if flip:p,q=q,p
        if a['shape']=='ring':d.ellipse((i-p,j-q,i+p,j+q),fill='#182922',outline='#dfbf79',width=max(1,int(p*.43)))
        else:d.rectangle((i-p,j-q,i+p,j+q),fill='#e4bb77')
    for a in b['components']:
        if a.get('side')=='bottom':continue
        i,j=pt(a['u'],a['v'])
        p,q=z*a['du']/2,z*a['dv']/2
        if flip:p,q=q,p
        d.rectangle((i-p+3,j-q+4,i+p+3,j+q+4),fill='#092322')
        fill='#d8ceba' if a['ref'].startswith('J') else '#202327'
        d.rectangle((i-p,j-q,i+p,j+q),fill=fill,outline='#72767a',width=2)
        if p>14 and q>10:label(i,j,a['ref'],min(23,int(p*.77)),'b','#f5efdc' if fill=='#202327' else ink,'mm')
    return h
def stand(t):
    global rig
    off=True
    rig=pose(*drive[0,:3],123,yaw=.23-.21*ease(t,0,4))
    view(-52+24*ease(t,0,4.6),14,(0,0,120),315-7*ease(t,0,4),1140)
    shell(off)
    shot((-13,0,0,1))
    title('01    /    SCALE','Meet Beni','全地形跟拍机器人')
    measure(1705,xy([0,0,218])[1],xy([0,0,0])[1],'218 mm')
    label(73,364,'1.8',112,'b')
    label(238,404,'kg',52,'b')
    label(76,511,'约等于 3 只 600 g 篮球',31,'c',muted)
    for x in (135,257,379):
        d.ellipse((x-50,590,x+50,690),fill='#b9673a',outline='#553323',width=3)
        for u in (-1,1):d.arc((x+u*60-40,587,x+u*60+40,693),100 if u==1 else -80,260 if u==1 else 80,fill='#553323',width=3)
        rule([(x,591),(x,689)],'#553323')
        rule([(x-48,640),(x+48,640)],'#553323')
    label(75,870,f"{len(catalog)} parts   /   {len(boards)} PCB",39,'b',blue)
    label(76,933,'逆向装配模型  ·  双套轮胎',28,'c',muted)
def still(t):
    global rig
    rig=pose(*drive[0,:3],113)
    if t<11:
        u=ease(t,5.6,9.2)
        view(22+51*u,16+15*u,(7,0,181),162-29*u,1270,560)
        selected(('Head_Upper','Head_Lower','Head_Neck_Gimbal','Head_LED_Eye'),dz=12*u,ghost=t>6.6)
        selected(('Main_Camera_OV','OV50H','FPC_OV','Head_A350','Conn_A350_MIPI'))
        selected('Main_Camera_Front',dx=21*u)
        shot()
        title('02    /    VISION','Through the lens','头部云台模组拆解')
        h=panel((t-5)*.84,78,340,471)
        lens=xy(hit('Main_Camera_Front_Optics'))
        sensor=xy(hit('OV50H_CMOS_Sensor_Die'))
        for n in (355,340+h//2,340+h-15):
            start=(549,n)
            rule([start,lens,sensor],gold,2)
            p=(t*1.2)%1
            dot(tuple(np.array(start)*(1-p)+np.array(lens)*p),7,gold)
        route(['OV50H_CMOS_Sensor_Die','FPC_OV50H_To_A350_MIPI','Head_A350_ISP_Board'],t,blue)
        note(793,'Main camera','主摄与图像处理器','50 MP    /    1/1.3″    /    F2.8',hit('Head_A350_ISP_Board'))
        label(1818,991,'CMOS     →     MIPI     →     A350 ISP',29,'b',blue,'rt')
    elif t<17:
        u=ease(t,11,14.3)
        view(-46+7*u,50+24*u,(4,0,205),107-41*u,1220)
        selected(('Head_Lower','Head_Upper','Head_LED_Eye'),ghost=True)
        selected(('Head_PDM','FPC_Mic','FPC_PDM'),dz=8*u)
        selected(('Compute_Main','Main_PCB_SMD'),ghost=True)
        shot()
        title('03    /    AUDIO','Sound in motion','三麦阵列拾音')
        panel((t-11)*.84,78,326,460)
        x,y=xy(hit('Head_PDM_Packages'))
        for j in range(4):
            r=90+((t*290+j*119)%476)
            d.arc((x-605-r,y-r,x-605+r,y+r),-19,19,fill=blue,width=4)
        for j in (-9,0,9):dot(xy(hit('Head_PDM_Packages',[4,j,52.5])),8,gold)
        for i in range(135):
            n=round(t*60)-134+i
            h=1+min(55,env[n]*78)
            rule([(738+i*7,831-h),(738+i*7,831+h)],blue,4)
        note(776,'Footsteps','脚步声采集与降噪','48 kHz    /    16 bit    /    AAC')
        label(740,945,'三路拾音模拟     →     降噪     →     录入视频音轨',31,'h',ink)
    elif t<21:
        u=ease(t,17,19.8)
        view(-135-12*u,33+12*u,(-12,0,181),124,1225)
        selected(('Head_A350','Conn_A350','Conn_Head_A350'),dz=-14*u)
        selected(('Compute_Main','Main_PCB_Copper','Main_PCB_SMD','Conn_Main_GH','Conn_X5'),dz=11*u)
        selected(('Sunrise_X5','Head_Cooling'),dz=30*u,ghost=True)
        shot()
        title('04    /    INFERENCE','Follow the signal','影像决策与跟拍')
        note(375,'Sunrise X5','地平线旭日 X5','10 TOPS    /    目标跟踪',hit('Main_PCB_SMD_Packages',[-15,0,35]))
        note(730,'Image processor','图像信号处理器','A350 ISP    /    图像预处理',hit('Head_A350_ISP_Board'),gold)
        route(['Conn_A350_B2B_USB3','Conn_X5_B2B_USB3','Main_PCB_SMD_Packages'],t)
    elif t<25:
        u=ease(t,21.55,23.5)
        view(156-25*u,9+17*u,(-39,0,175),123+24*u,1260)
        selected(('Head_Upper','Head_Lower','Head_Neck_Gimbal','Head_Top','Head_microSD_Socket'))
        selected('Head_SD_Hatch',dx=-20*ease(t,21,22),dz=-20*ease(t,21.4,22.4))
        selected('Head_microSD_Card',dx=-35*u)
        shot()
        title('05    /    STORAGE','Behind the head','后脑存储接口')
        note(349,'Vent array','散热开孔','上排 4 孔    /    下排 2 孔',hit('Head_Lower_Shell',[-42,16,29]))
        note(813,'Memory card','存储卡与防尘盖','microSD    /    U3 · V30',hit('Head_microSD_Card'),gold)
    elif t<30:
        u=ease(t,25.45,28.5)
        view(-147+27*u,16+8*u,(-46-24*u,0,112),190,1195)
        selected(('Rear_Service','Thigh_Fairing','Front_Torso'),ghost=True)
        selected(('Battery_Bay','Battery_9Pin_Blade','PDB_Carrier','PDB_SMD'))
        selected(('Battery_Quick','Battery_Pack_Housing','Battery_SOC','Battery_Power'),dx=-106*u,ghost=u>.62)
        selected(('Battery_18650','Battery_Cell_','Battery_Nickel'),dx=-58*u)
        selected(('Battery_BMS','Conn_Battery_Balance'),dx=-58*u,dz=35*u)
        selected(('Battery_9Pin_Female','Conn_Battery_9Pin'),dx=-35*u)
        shot()
        title('06    /    POWER','Release the pack','快拆电源模组')
        note(354,'Battery management','电芯监测与保护','4S    /    14.4 V    /    31.83 Wh',hit('Battery_BMS_PCB'))
        note(794,'Quick release','侧扣解锁与供电','4 × 18650    /    九针接口',hit('Battery_QuickRelease_Latch'),gold)
        route(['Battery_18650_Cell_1','Battery_BMS_PCB','Battery_9Pin_Female_Contacts','Battery_9Pin_Blade_Contacts','PDB_Carrier_Board'],t)
    elif t<33.6:
        u=ease(t,30,32.8)
        view(5+8*u,59-7*u,(-15,0,185),84,1236,341)
        selected(('Compute_Main','Main_PCB_SMD','Main_PCB_Copper','Conn_Main_GH'))
        shot()
        title('07    /    PCB','Inside the stack','电路板元件堆叠')
        note(337,'Mainboard','算力与无线通信','X5    /    LPDDR    /    eMMC')
        label(78,540,'六板布局复原示意',27,'c',muted)
        for i,k in enumerate(['Compute_Mainboard_X5','Head_A350_ISP_Board','Battery_BMS_PCB','PDB_Carrier_Board','Leg_FOC_ESC_Board_Left','Leg_FOC_ESC_Board_Right']):
            x=72+i*300
            label(x,684,['X5 主控','A350 影像','电池管理','电源分配','左腿电调','右腿电调'][i],28,'h')
            pcb_draw(k,x,745,237)
    elif t<36.5:
        u=ease(t,33.6,36.2)
        view(-38-20*u,24,(0,0,120),246,1192)
        shell(ghost=True,wheels=False)
        selected(('Compute_Main','Main_PCB_SMD','PDB_','Harness_UART','Harness_Motor','FPC_PDB','Hip_Drive_Motor','Leg_FOC','Leg_ESC','Battery_BMS','Battery_18650','Wheel_Hub_Motor'))
        shot()
        title('08    /    CONTROL','From chip to wheel','控制与供电链路')
        note(350,'Motion command','运动指令','X5    →    MCU    →    FOC',hit('Compute_Mainboard_X5'))
        note(827,'Power bus','电池与配电板','BMS    →    PDB    →    电机',hit('PDB_Carrier_Board'),gold)
        for side in ('Right','Left'):
            route(['Compute_Mainboard_X5','PDB_Carrier_Board','Leg_FOC_ESC_Board_'+side,'Wheel_Hub_Motor_Core_'+side],t,blue)
            route(['Battery_BMS_PCB','PDB_Carrier_Board','Hip_Drive_Motor_'+side],t,gold)
    elif t<41:
        u=ease(t,36.5,37.9)
        rig=pose(.30,.50,-(t-36.5)*1.8,113,offset=45*u)
        view(-52-37*u,15-13*u,(-10,-97,86),211,1214)
        selected(('Front_Torso','Thigh_Fairing_Right','Battery_Pack_Housing','Head_Lower'),ghost=True)
        for k in info:
            if k.endswith('_Right') and k.startswith(('Hip_Drive','Hip_Timing','Knee_Motor','Knee_Spring','Shin_Metal','Wheel_Hub_Stator','Wheel_Hub_Motor','Leg_FOC','Leg_ESC','Knee_Drive','Hip_Driven','Wheel_Hub_Rotor')):
                m=model(k)
                if 'Rotor' in k:m=m@T(0,0,-75)@Y(-(t-36.5)*2)@T(0,0,75)
                put(k,m)
        shot()
        title('09    /    TORQUE','Drive the leg','轮腿传动拆解')
        note(348,'Hip drive','髋电机与同步带','带轮减速    /    同轴曲柄',hit('Hip_Drive_Motor_Right'))
        note(579,'Knee linkage','膝关节连杆','弹簧储能    /    连杆传力',hit('Knee_Spring_Suspension_Right'),gold)
        note(832,'Hub motor','轮毂无刷电机','FOC    /    直接驱动',hit('Wheel_Hub_Motor_Core_Right'))
        route(['Hip_Drive_Motor_Right','Hip_Driven_Pulley_Right','Knee_Drive_Crank_Right','Knee_Spring_Suspension_Right'],t)
        route(['Leg_FOC_ESC_Board_Right','Wheel_Hub_Motor_Core_Right'],t,blue)
    elif t<47:
        a=ease(t,41,42.2)
        b=ease(t,42.2,43.7)
        c=ease(t,44,45.55)
        e=ease(t,45.55,46.85)
        rig=pose(.30,.50,0,113,offset=44*(1-e))
        view(-79+45*a,14+7*a,(-10,-122+114*e,60+50*e),145+45*a+89*e,1170)
        shell(ghost=e<.4,skip='Wheel_',wheels=False)
        selected(('Shin_Metal_Link_Right','Thigh_Fairing_Right','Wheel_StarSpline_Clutch_Right','Wheel_Hub_Rotor_Magnets_Right'))
        off=t<43.9
        for k in info:
            if k.startswith('Wheel_OffRoad' if off else 'Wheel_Standard'):
                if k.endswith('Left') and e<.35:continue
                ex=1-e if off else 1-c
                mat=T(0,-95*(b if off else ex),156*(ease(t,43.1,43.9) if off else -1+ease(t,43.9,44.7)))@model(k)@Y((a if off else ex)*1.5)
                put(k,mat)
        shot((-13,0,0,1) if e>.4 else (0,0,0,0))
        title('10    /    QUICK SWAP','Twist to release','轮胎快拆与回装')
        note(375,'Off-road' if off else 'Standard','越野轮' if off else '标准轮','Ø 100 mm' if off else 'Ø 80 mm')
        note(812,'Grip slots' if off else 'Splined coupling','捏住凹槽旋松' if off else '对位旋紧','轮毂电机留在腿端',hit('Wheel_StarSpline_Clutch_Right'),gold)
    else:return

if __name__=='__main__' and 'proof' in sys.argv:
    for t in [2,6,9,14,19,22,24,27,29,32,35,39,42,43,45,46]:
        if t<5:stand(t)
        else:still(t)
        frame.resize((768,432)).save(preview/f'p{t}.jpg',quality=92)
        print(t,flush=True)

def chase(t):
    global rig
    if t<53:
        r=t-47
        seconds=r if r<=3.4 else 3.4+.125*(r-3.4)+.2*(1-math.exp(-(r-3.4)*4.375))
        row=drive[min(round(seconds*1000),4000)]
        a,b,spin,h,z,x,v,ax,_=row
        u=ease(t,47,51)
        wave=sin(15*(t-50.4))*math.exp(-((t-50.4)*4)**2)
        rig=pose(a,b,spin,40+1000*z,yaw=.06*ax)
        view(-46-29*u+wave*1.4,13-4*u,(0,0,91),282+11*u+8*wave,1100-122*u,561)
        shell()
        shot((1000*x,0,-spin*40,2))
        title('11    /    SPRINT','Full stride','平路冲刺')
        label(72,348,f'{v:.1f}',109,'b')
        label(264,389,'m/s',44,'b',blue)
        for j in range(41):
            dy=30 if j%5==0 else 14
            rule([(80+10*j,523),(80+10*j,523-dy)],gold if j<=5*v else '#abb3b6',5)
        label(80,550,f'{abs(spin*0+v/.04)*60/(2*pi):,.0f} rpm',37,'b',ink)
        label(80,618,'标准轮  ·  无滑移模型',28,'c',muted)
        if t>=50.5:label(79,959,'TIME STRETCH     /     0.125×',26,'b',gold)
    elif t<59:
        u=ease(t,54.5,57.5)
        elapsed=(t-54.5 if t<54.5 else t-57.5 if t>=57.5 else 0)
        real=elapsed*(.31+.69*ease(abs(elapsed),.72,1.3))
        row=jump[round(1000*(max(-1,min(1,real))+1))]
        a,b,spin,h,z,x,v,ax,az=row
        rig=pose(a,b,spin,40+1000*(z+h))
        view(-53+114*u,10,(0,0,218),568,1055,551)
        shell()
        shot((x*1000,h*1000,0,1))
        title('12    /    LIFT','At the apex','腾空与落地')
        if h>.02:
            p=xy([x*1000,-93,1000*h])
            q=xy([x*1000,-93,0])
            for xx,yy in [p,q]:rule([(xx,yy),(1448,yy)],blue,2)
            measure(1448,p[1],q[1],f'{h*100:.1f} cm')
            label(1480,(p[1]+q[1])//2+50,'轮底离地',30,'c',muted)
        label(78,876,'APEX HOLD' if 54.5<=t<=57.5 else 'SLOW MOTION',29,'b',blue)
        label(78,933,'跳跃轨迹模拟',30,'c',muted)
    elif t<62:
        u=ease(t,59,60.04)-ease(t,60.5,61.95)
        a,b,spin,h,z,x,v,ax,az=drive[0]
        pitch=-1.39*u
        rig=pose(a,b,spin,0,pitch=pitch)
        parts=('Front_Torso_Shell','Head_Upper_Shell','Main_Camera_Front_Optics','Head_LED_Eye_Right','Head_Lower_Shell')
        low=min((model(k)[2,:3]@mesh[k][::7,:3].T).min()+model(k)[2,3] for k in parts)
        low=min(low,rig['RW_Joint'][2,3]-40)
        rig=pose(a,b,spin,-low,pitch=pitch)
        view(-71,15,(0,0,103),285,1135)
        shell()
        shot((rig['RW_Joint'][0,3],rig['RW_Joint'][2,3]-40,0,1))
        title('13    /    BALANCE','Lose balance','前倾与回正')
        note(789,'Body pitch','姿态变化示意',f'{-math.degrees(pitch):.0f}°')
    else:
        view(-67,72,(0,0,0),282,1152)
        rig=pose(*drive[0,:3],113)
        for k,x,y,size in [('Front_Torso_Shell',-120,43,119),('Head_Upper_Shell',2,66,92),('Head_Lower_Shell',108,64,91),('Thigh_Fairing_Left',-6,-17,87),('Thigh_Fairing_Right',94,-17,87),('Wheel_OffRoad_Tire_Left',-101,-70,80),('Wheel_Standard_Tire_Left',-18,-94,61),('Battery_Pack_Housing',151,-23,49),('Main_PCB_SMD_Packages',40,-95,58),('Main_PCB_Copper_Pads',91,-99,52),('Fasteners_Torso_M25',-190,-22,66),('Head_Fasteners_M2_M16',-182,58,54),('Hip_Driven_Pulley_Left',160,68,49)]:
            if k not in info:continue
            scale=size/max(np.array(info[k]['hi'])-info[k]['lo'])
            a=np.eye(4)
            if k.startswith(('Wheel','Thigh','Hip_')):a[1:3,1:3]=[[0,1],[-1,0]]
            put(k,T(x,y,0)@S(scale,scale,scale)@a@T(*-center(k)))
        shot()
        title('14    /    ASSEMBLY','Beni','整机拆解')
        label(74,442,str(len(catalog)),106,'b',blue)
        label(78,572,'个建模零件与组件',34,'h')
        label(76,920,'内部布局与运动为逆向模拟',27,'c',muted)
def render(t):
    if t<5:stand(t)
    elif t<47:still(t)
    else:chase(t)
    return frame
def encode(path,start,end,fps,width):
    ff=subprocess.Popen(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','rawvideo','-s',f'{width}x{width*9//16}','-pixel_format','rgb24','-r',str(fps),'-i','-','-ss',str(start),'-t',str(end-start),'-i',str(work/'soundtrack.wav'),'-c:v','libx264','-threads','6','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','224k','-movflags','+faststart',str(path)],stdin=subprocess.PIPE)
    begin=time.time()
    timeline=[]
    try:
        for i in range(round((end-start)*fps)):
            t=i/fps+start
            out=render(t)
            if width!=1920:out=out.resize((width,width*9//16),Image.Resampling.BILINEAR)
            ff.stdin.write(out.tobytes())
            if i%fps==0:
                print(round(t,2),round(time.time()-begin,2),flush=True)
            if fps==24:
                timeline.append([i+1,cam,{k:[m.round(7).tolist(),g] for k,(m,g) in visible.items()}])
    finally:
        ff.stdin.close()
        if ff.wait():raise RuntimeError('Encoder failed')
    if timeline:(work/'timeline.json').write_text(json.dumps(timeline))
if __name__=='__main__':
    if 'motion' in sys.argv:
        for t in [0,4,6,10,15,22,24,29,31,39,42,47,49,51,54,55,56,57,60,63]:
            render(t).resize((768,432)).save(preview/f'p{t}.jpg',quality=94)
    if 'demo' in sys.argv:encode(root/'deliveries/beni_video1_preview.mp4',0,64,12,1280)
    if 'movie' in sys.argv:encode(work/'mix.mp4',0,64,24,1920)
