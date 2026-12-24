from pathlib import Path
import numpy as np
from scipy import special,optimize
import math,sys,hashlib,json

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
ZK="https://doi.org/10.1051/aacus/2020005"
GORE="https://www.gore.com/sites/default/files/resources/pdf/2025-08/gore-acoustic-design-guide-tech-en.pdf"
TDK="https://d17t6iyxenbwp1.cloudfront.net/s3fs-public/2026-01/DS-000383-T5838-Datasheet-v1.2.pdf"
SPEED=343.
RHO=1.204
KIN=1.81e-5/RHO
PR=.71
GAM=1.40
AIR_AREA=math.pi*(.612e-3)**2

def duct(f,d,r,loss=True):
    area=math.pi*(r*1.e-3)**2
    omega=2*math.pi*f
    if loss:
        h=r*1.e-3*np.sqrt(-1j*omega/KIN)
        def bessel(x):
            return 2.*special.jve(1,x)/(special.jve(0,x)*x)
        den=RHO/(1-bessel(h))
        inv=(1.+(GAM-1.)*bessel(h*math.sqrt(PR)))/(RHO*SPEED**2)
    else:
        den=RHO
        inv=1./(RHO*SPEED**2)
    wave=omega*np.sqrt(den*inv)*d*1.e-3
    Z=np.sqrt(den/inv)/area
    return np.cos(wave),1j*Z*np.sin(wave),1j*np.sin(wave)/Z

def retrieve(unit):
    rows=sorted((float(k),*v) for k,v in unit["radii_mm"].items())
    start=unit["diaphragm_mm"][2]
    stop=unit["outer_mm"][2]
    collars=np.array([(a+b)*.5 for a,b in zip([start,*[r[0] for r in rows]],[*[r[0] for r in rows],stop])])
    collars[0]=start;collars[-1]=stop
    parts=[]
    for j,(x,r,e,k) in enumerate(rows):
        if k=="Air" and unit.get("mesh") and unit["film_mm"]-.0841<=x<=unit["film_mm"]+.0001:
            r=unit["r_free"]
            k="acoustic_web"
        if not 0.<r<.94:raise AssertionError((x,r,k))
        dt=collars[j+1]-collars[j]
        if parts and abs(parts[-1][1]-r)<.006 and parts[-1][2]==k and not (x>unit["film_mm"]>=parts[-1][-1]):
            d,z,_,_=parts[-1]
            parts[-1]=[d+dt,(d*z+r*dt)/(d+dt),k,x]
        else:
            parts.append([dt,r,k,x])
    surface=unit["film_mm"]
    p=start
    columns=[]
    for d,r,n,x in parts:
        if p<=surface<p+d:
            columns.extend([(surface-p,r,n),(0.,unit.get("r_free",.612),"membrane"),(p+d-surface,r,n)])
        else:columns.append((d,r,n))
        p+=d
    assert abs(p-stop)<1.e-6 and sum(n=="membrane" for d,r,n in columns)==1
    return columns

def calc(cols,f,load_mm3=.075,flow=180.,inertia=.0013,crop=0.,loss=True):
    omega=2*math.pi*f
    pressure=1.+0.j*omega
    U=1j*omega*load_mm3*1.e-9/(RHO*SPEED**2)
    for d,r,tag in cols:
        if tag=="membrane":
            pressure=pressure+(flow+1j*omega*inertia)*U/(math.pi*(r*.001)**2)
            continue
        if tag.endswith(("_Inlet","_Sleeve")) and crop:
            delta=min(crop,d)
            d-=delta
            crop-=delta
        if not d:continue
        a,b,c=duct(f,d,r,loss)
        pressure,U=a*pressure+b*U,c*pressure+a*U
    return 1./pressure

def free_check():
    f=np.array([140.,900.,5000.,6200.,8500.,11500.])
    a=calc([(5.,.5,"top"),(3.,.5,"top")],f,0.,0.,0.,0.,False)
    b=1/np.cos(2*math.pi*f*.008/SPEED)
    if abs(a-b).max()>1.e-9:raise ArithmeticError("two cylinders")
    c=calc([(5.,.5,"top"),(2.8,.5,"top")],f,0.,0.,0.,0.,False)
    return dict(error=float(abs(a-b).max()),perturbed=float(abs(c-b).max()))

def level(v):
    return 20*np.log10(np.maximum(abs(v),1.e-14))
def overlay(path,crop=0.):
    columns=retrieve(path)
    f=np.unique(np.r_[np.arange(40.,20001.,10),63.,125.])
    checks=[]
    axis={}
    for load in [.075,.03,.22]:
        for flow in ([520.,397.,644.,260.,1800.] if path.get("mesh") else [180.,60.,350.,1800.]):
            curve=calc(columns,f,load,flow,.00186 if path.get("mesh") else .0013,crop=crop)
            a=level(curve)
            g=-np.gradient(np.unwrap(np.angle(curve)),f)/(2*math.pi)
            pk=int(np.argmax(a))
            band=a[(f>=100.)&(f<=6000.)]
            if not np.isfinite(a).all():raise ArithmeticError("pressure")
            checks.append(dict(membrane_specific_R=flow,compliance_eq_mm3=load,
                gain_1k_dB=float(a[f==1000.][0]),max_band_db=float(band.max()),min_band_db=float(band.min()),
                peak_Hz=float(f[pk]),peak_db=float(a[pk]),delay_1k_us=float(g[f==1000.][0]*1.e6)))
            if len(checks)==1:axis=dict(f=f,gain=a,complex=curve,group_us=g*1.e6)
    return dict(channels=columns,sweep=checks),axis

def survey(job):
    base=WORK/job
    report=json.loads((base/"aperture.json").read_text("utf8"))
    result=dict(free_duct=free_check(),ports=[],sha256=hashlib.sha256((base/"aperture.json").read_bytes()).hexdigest(),
        sources=[ZK,GORE,TDK],scope="Linear circular duct chain using minimum sampled radii. Pressure relative to the aperture, 20 C air. Fabric 260 Pa s/m plus a candidate ePTFE layer. Combined 520 Pa s/m, effective air mass and equivalent load are sensitivity trials, not vendor data. No shell diffraction, leakage, or powered microphone response.",
        membrane_R_unit="Pa s/m",face_mass_kg_m2=.00186 if report["units"][0].get("mesh") else .0013,air=dict(speed_m_s=SPEED,density_kg_m3=RHO,viscosity_m2_s=KIN,Pr=PR,gamma=GAM))
    axes={}
    for i,unit in enumerate(report["units"]):
        a,q=overlay(unit)
        b,_=overlay(unit,2.5)
        if abs(a["sweep"][0]["delay_1k_us"]-b["sweep"][0]["delay_1k_us"])<.10:raise ValueError("length")
        print(i,a["sweep"][0],b["sweep"][0],flush=True)
        print("spread",[(round(h["max_band_db"],1),round(h["min_band_db"],1),round(h["peak_db"],1)) for h in a["sweep"][:5]])
        result["ports"].append(dict(board=unit["board"],**a,cropped=b["sweep"][0]))
        for k,v in q.items():axes[str(i)+"_"+k]=v
    if not result["free_duct"]["perturbed"]>.03:raise AssertionError("geometry mutation")
    (base/"response.json").write_text(json.dumps(result,indent=1),"utf8")
    np.savez(base/"response.npz",**axes)
if __name__=="__main__":survey(sys.argv[1])
