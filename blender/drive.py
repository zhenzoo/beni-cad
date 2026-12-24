from pathlib import Path
import json, math
import xml.etree.ElementTree as ET
import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.integrate import cumulative_trapezoid
import z3

root=Path(__file__).resolve().parents[1]
work=root/'deliveries/video1_frames/presentation'
work.mkdir(exist_ok=True,parents=True)
asset=root/'reference/repos/Open-Beni/assets/beni_base'
urdf=ET.parse(asset/'urdf/beni.urdf')
mj=ET.parse(asset/'mjcf/beni.xml')
limits={j.get('name'):{k:float(v) for k,v in j.find('limit').attrib.items()} for j in urdf.findall('joint') if j.find('limit') is not None}
inertia={j.get('name'):float(j.get('armature','0')) for j in mj.iter('joint')}
g=9.80665
dt=.001
r=.04
def ease(x):
    q=np.clip(x,0,1)
    return q**3*(10-15*q+6*q*q)
def grad(x):
    return np.gradient(x,dt,edge_order=2)
def solve(h,x):
    b=np.arcsin((.07**2+.075**2-h*h-x*x)/(.14*.075))
    a=np.arctan2(-h,x)-np.arctan2(-.075*np.cos(b),-.07+.075*np.sin(b))
    assert np.allclose(x,-.07*np.cos(a)+.075*np.sin(a+b))
    assert np.allclose(h,.07*np.sin(a)+.075*np.cos(a+b))
    return a,b
def trial(mass,launch,duration,peak=.25):
    t=np.arange(0,4.001,dt)
    v=8*ease((t-.18)/duration)
    s=cumulative_trapezoid(v,t,initial=0)
    ax=grad(v)
    x=-.013-.084*ax/g
    h=.073-.018*ax/g
    distance=-s/r
    speed=grad(distance)
    sprint=calculate(mass,x,h,ax,t*0,distance,t*0)
    u=np.arange(-1,1.0001,dt)
    flight=math.sqrt(2*peak/g)
    vel=flight*g
    push=2*(launch-.047)/vel
    before=np.abs(u)-flight
    ext=launch+.014
    flex=CubicHermiteSpline([0,.022,.12,flight],[launch,ext,launch,launch],[vel,0,0,0])
    rise=peak-.5*g*u**2
    spread=np.clip(-before,0,flight)
    leg=np.where(before<0,flex(spread),.047+(launch-.047)*np.clip(1-before/push,0,1)**2+.026*ease((before-push)/.35))
    clearance=np.where(before<0,rise+launch-leg,0)
    az=np.where(before<0,-g,np.where(before<push,vel/push,grad(grad(.026*ease((before-push)/.35)))))
    jump=calculate(mass,leg*0-.013,leg,0*u,az,0*u,clearance)
    return dict(sprint=sprint[0],jump=jump[0],travel_m=round(s[-1],3),peak_height_m=round(float(max(clearance)),5),push_time_s=round(push,5),liftoff_mps=round(vel,4),mass_kg=mass,stroke_m=launch-.047,duration_s=duration),sprint[1],jump[1]

def calculate(mass,x,h,ax,az,spin,clearance):
    a,b=solve(h,x)
    fx=mass*ax/2
    fz=mass*(g+az)/2
    q=[a,b,spin-a-b]
    vel=[grad(o) for o in q]
    acc=[grad(o) for o in vel]
    tau=[x*fz+h*fx+acc[0]*inertia['L1'],.075*(np.sin(a+b)*fz+np.cos(a+b)*fx)+inertia['L2']*acc[1],r*fx+3.9531e-5*grad(grad(spin))]
    data={}
    for side in ['L','R']:
        for i,tag in enumerate(['1','2','W']):
            key=side+tag
            lim=limits[key]
            w=abs(vel[i]).max()
            torque=abs(tau[i]).max()
            data[key]=dict(range_rad=[round(min(q[i]),5),round(max(q[i]),5)],speed_rad_s=round(w,4),accel_rad_s2=round(abs(acc[i]).max(),3),torque_Nm=round(torque,5),power_W=round(max(abs(tau[i]*vel[i])),3),limits=lim,
                within=bool(w<=lim['velocity'] and torque<=lim['effort'] and min(q[i])>=lim.get('lower',-np.inf) and max(q[i])<=lim.get('upper',np.inf)))
    data['combined_positive_mechanical_W']=round(float(2*max(sum(abs(k*v) for k,v in zip(tau,vel)))),2)
    data['max_axle_reaction_N']=round(float(np.hypot(fx,fz).max()),2)
    data['hip_dowel_double_shear_MPa']=round(float(abs(tau[0]).max()/.018/(2*math.pi*1.5**2)),3)
    data['belt_tension_difference_N']=round(float(abs(tau[0]).max()/.0275),3)
    return data,np.column_stack((a,b,spin,clearance,h,x,-grad(spin)*r,ax,az))
def errors(d):
    return [k+':'+j for k in ('sprint','jump') for j,v in d[k].items() if isinstance(v,dict) and not v['within']]
def board_check(boards):
    issues=[]
    assert len(boards)==6
    for name,board in boards.items():
        w,h=board['size_uv_mm']
        cs=board['components']
        assert len(cs)>2 and len({c['ref'] for c in cs})==len(cs)
        x,y=z3.Reals('x y')
        def inside(c):
            return z3.And(absval(x-c['u'])<z3.RealVal(str(c['du']))/2,absval(y-c['v'])<z3.RealVal(str(c['dv']))/2)
        def absval(a):
            return z3.If(a<0,-a,a)
        for i,c in enumerate(cs):
            for j in cs[:i]:
                if c.get('side','top')!=j.get('side','top'):
                    continue
                s=z3.Solver()
                s.add(inside(c),inside(j))
                if s.check()!=z3.unsat:
                    issues.append([name,c['ref'],j['ref']])
            if min(c['u']-c['du']/2,c['v']-c['dv']/2,w-c['u']-c['du']/2,h-c['v']-c['dv']/2)<0:
                issues.append([name,c['ref'],'edge'])
            for u,v,d in board['mounting_holes']:
                if math.hypot(max(0,abs(c['u']-u)-c['du']/2),max(0,abs(c['v']-v)-c['dv']/2))<d/2:
                    issues.append([name,c['ref'],'drill'])
    return issues
if __name__=='__main__':
    m=json.loads((root/'web/assets/models/parts_manifest.json').read_text(encoding='utf8'))
    boards=json.loads((root/'web/assets/models/pcb_layers.json').read_text(encoding='utf8'))['boards']
    mass=m['cad_mass_std_wheels_g']/1000
    options=[]
    for launch in (.09,.105,.115,.118,.12):
        d,s,j=trial(mass,launch,3.2)
        options.append([launch,errors(d),d['jump']['L2']['torque_Nm'],d['jump']['L1']['torque_Nm']])
    print(options)
    def choose(target,mass):
        for height in (target,.22,.2,.18,.16,.14,.12,.1):
            for stroke in (.105,.11,.115,.118,.12):
                d,s,j=trial(mass,stroke,3.2,height)
                if not errors(d) and min(j[:,3])>=-1e-5 and max(j[:,3])<=height+1e-5:
                    return d,s,j
        raise ValueError('No valid jump')
    d,s,j=choose(.25,mass)
    official=choose(.25,1.8)[0]
    pcb=board_check(boards)
    esc=boards['Leg_FOC_ESC_Board_Left']['components']
    esc[2].update(v=10.2)
    esc[0].update(v=7)
    fault=board_check(boards)
    assert any('Q2' in v and 'U1' in v for v in fault)
    result=dict(model='symmetric sagittal point mass with reflected joint inertia, wheel inertia and equal contact forces; 1 ms samples; no actuator power curve or spring preload data',source='Mondo Beni V1.1 E.1, Open-Beni URDF and MJCF',trials=options,nominal_mass_case=official,cad_case=d,pcb_overlap=pcb,pcb_injected=fault,pcb_scope='six registered component footprints by side; excludes buried copper, unregistered parts and solder')
    print(d['peak_height_m'],d['jump']['L2'],d['sprint']['LW'],pcb)
    (root/'docs/drive_envelope.json').write_text(json.dumps(result,indent=2))
    np.savez(work/'motion.npz',sprint=s,jump=j)
