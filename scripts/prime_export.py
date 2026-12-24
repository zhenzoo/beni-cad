from prime_fit import *
import itertools
from scipy.optimize import brentq

def export(path,mm):
    from prime_shift import shift
    shift(mm)
    x=np.load(SAVE/(path+".npy"))
    ss=faces(x)
    lens=stack(ss)
    t=np.linspace(0,1,81)
    s=shoot(lens,emitter(x,t,0*t,0*t))
    radii=np.max(np.abs(s[:,:,1]),axis=0)
    idx=np.arcsin(-s[:,-1,4])
    if not (np.all(np.diff(idx)>0.) and s[:,:,7].min()>.002):
        raise ValueError("cannot image diagonal")
    v=np.array([[SENSOR,0,0,1,1.e-6,0],[SENSOR,.000001,0,1,0.,0]])
    base=shoot(lens,v)
    efl=-1.e-6/base[1,-1,4]
    pupil=efl/(2.*FNO)
    slope=1./math.sqrt(4.*FNO**2-1.)
    def off(y):
        return shoot(lens,np.array([[SENSOR,0.,0.,1.,y,0.]]))[0,-1,1]-pupil
    k=brentq(off,.122,.244)
    z=shoot(lens,np.array([[SENSOR,0.,0.,1.,k,0.]]))
    stop=z[0,12,1]
    ratio=efl/(2.*z[0,-1,1])
    archive=dict(extension_mm=mm,elements=[[EDGES[2*i],EDGES[2*i+1],SCALE[i],x[i*2:56:14].tolist(),x[i*2+1:56:14].tolist()] for i in range(7)],
        refractive_index=IREF.tolist(),surface_definition="x = edge + (1-u)(a+b u+c u^2+d u^3), u = (r/clear_radius)^2. Ordered from image to object. Unit mm.",ir=[41.114,41.57,1.5168],sensor=[SENSOR,0.,68.75],
        aperture=stop,stop_x=STOP+mm,filter_cut=[10.816,8.493],active=[WIDTH,HEIGHT],target_angle_deg=155.,effective_focal_mm=efl,
        entrance_radius_mm=pupil,first_order_f_number=ratio,calibration="Assumed equidistant diagonal view over an OV50H-equivalent active area. Paraxial focal length and reference on-axis marginal intercept at front glass. Wavelength 588 nm, indices assumed, no OEM prescription, spectral or tolerance validation.",
        parameters=x.tolist(),generator=[hashlib.sha256(f.read_bytes()).hexdigest() for f in (SOURCE,ROOT/"scripts/prime_fit.py")],trial=path)
    radius=4.092
    u=(radius/SCALE[-1])**2
    poly=x[13:56:14]
    edge=EDGES[-1]+(1.-u)*np.polyval(poly[::-1],u)
    coef=np.cumsum(np.r_[EDGES[-1]+poly[0]-edge,np.diff(poly)*u**np.arange(1,4)])
    if not abs(coef[-1]-poly[-1]*u**4)<1.e-12:raise AssertionError("edge")
    archive["front_land"]=dict(edge_mm=edge,clear_mm=radius,coefficients=coef.tolist())
    print("F",efl,ratio,"NA",1./math.sqrt(1.+1./(k*k)),"set",stop,"half",math.degrees(idx[-1]),flush=True)
    path_file=ROOT/"cad/mfg_parts/optics/Prime.json"
    path_file.parent.mkdir(exist_ok=True)
    path_file.write_text(json.dumps(archive,indent=1),"utf8")
    print("chief",np.round(radii,4))
if __name__=="__main__":export(sys.argv[1],float(sys.argv[2]))
