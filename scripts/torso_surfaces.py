import sys,json,math,numpy as np
from pathlib import Path
from hashlib import sha256
from candidate_mesh import WORK,Part,App
from torso_frame import *
from torso_trim import *
from datum_board import PDB_PIN_YZ


def proof_of_tooling(folder):
    name=WORK/folder
    checks=json.loads((WORK/"body04"/"bolts.json").read_text("utf-8"))
    for k,h in checks["source_hash"].items():
        if h!=sha256((name/k).read_bytes()).hexdigest():raise ValueError("Changed mount "+k)
    if checks["fail"] or len(checks["result"])!=len(frame_mounts()+board_mounts()):raise ValueError("Hardware")
    return checks


def blend(a,b,step=.00012):
    seam=[]
    for f,g in zip(a,b):
        for v in (.01,.20,.40,.6,.80,.99):
            r=f.valueAt(1.,v)
            s=g.valueAt(0.,v)
            local=abs(f.normalAt(1.,v).dot(g.normalAt(0.,v)))
            distance=(r-s).Length
            def sample(face,u,step):
                p=face.valueAt(u,v)
                q=face.valueAt(u+step,v)
                t=face.valueAt(u+2.*step,v)
                return 2.*(q-p).cross(t-q).Length/((q-p).Length*(t-q).Length*(t-p).Length)
            def endpoint(face,u,h):
                return 2.*sample(face,u,h*.5)-sample(face,u,h)
            curv=abs(endpoint(f,1.,-step)-endpoint(g,0.,step))
            seam.append([distance,math.degrees(math.acos(min(1.,local))),curv])
    return np.max(seam,axis=0).tolist()


def bands(perturb=0.):
    raw=profiles(0.)
    if perturb:
        p=raw[1][1]
        raw[1][1]=(p[0],p[1]-perturb,*p[2:])
    return [[surface(net) for net in zip(*(xy(q) for q in group))] for group in raw]


def gauging(folder):
    target=WORK/folder
    at=proof_of_tooling(folder)
    a,b,c=bands()
    tests=np.array([blend(a,b),blend(b,c)])
    _,k,_=bands(.32)
    coarse=np.array([blend(a,b,.00024),blend(b,c,.00024)])
    neg=blend(k,c)
    if abs(coarse-tests).max()>.0001:raise ValueError(("curvature convergence",tests,coarse))
    controls=profiles(0.)
    h=list(controls[2][2])
    h[1]-=.25
    controls[2][2]=tuple(h)
    surface_fault=[surface(net) for net in zip(*(xy(q) for q in controls[2]))]
    bad=blend(b,surface_fault)
    if bad[2]<.003 or bad[0]>.00001 or bad[1]>.0001:raise ValueError(("curvature-only fault",bad))
    print("curve",tests.tolist(),neg,flush=True)
    if (tests>np.array([.00001,.0001,.00045])).any() or neg[0]<.31 or neg[1]<.07:raise ValueError("continuity")
    wall=Part.read(str(WORK/"body03"/"skin.brep"))
    probes=[]
    def probe(source,unit):
        hits=Part.makeLine(source,source+unit*140.).common(wall)
        if len(hits.Edges)!=1:raise ValueError("ambiguous gauge")
        e=hits.Edges[0]
        n=e.Length
        probes.append(dict(origin=list(source),dir=list(unit),mm=n))
    for y in (0.,12.,20.):
        for z in (-18.,-8.,4.,13.):
            probe(V(0.,y,z),X)
    for x in (-17.,0.,17.):
        for z in (-20.,-10.,7.,14.):probe(V(x,0.,z),Y)
        for y in (-16.,-3.,19.):
            probe(V(x,y,0.),Z)
            probe(V(x,y,0.),-Z)
    axial=[r["mm"] for r in probes]
    print(min(axial),max(axial),len(axial))
    if max(abs(x-WALL) for x in axial)>.11:raise ValueError("flat gauge")
    output={"scope":"Uncut shoulder skin and housing datum before board fit. Flat thickness at sampled lands only.",
      "whole_length_mm":TIP-REAR,"hip_cover_diameter_mm":2*COLLAR_RADIUS,
      "g2_seam_max_mm_deg_invmm":tests.tolist(),"perturbed_front_corner":neg,"perturbed_acceleration":bad,"double_step":coarse.tolist(),"wall":probes,
      "hardware":at,"condition":"geometric approach with preceding covers removed; nominal tap diameter, no flank fatigue conclusion"}
    (target/"surface_proof.json").write_text(json.dumps(output,indent=1),"utf8")


if __name__=="__main__":gauging(sys.argv[1])
