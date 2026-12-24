import argparse
from functools import lru_cache
from importlib.metadata import version
import math
from pathlib import Path

import numpy as np
from skrf.frequency import Frequency
from skrf.media import MLine

from coupon import dump, require, sha
from head_geometry import RING, TOL, choose
from head_review import REVIEW, manifest, read
from head_routing import ROUTING
from spice import Pair
from x5_line import cross_section


STANDARD = "https://www.st.com/content/st_com/en/technical-documents/AN5489.html"
GOAL = 100.
MASK_ER = 3.8
RISE = 20.
RESISTANCE = 50.


def extract(report):
    front,foil,die,plane=report["selected"]["stack"][:4]
    require([x["name"] for x in [front,foil,die,plane]]==["F.Mask","F.Cu","dielectric 1","In1.Cu"],
            "not a surface pair")
    require(report["baseline"]["Sensor"]["stack"]==report["selected"]["stack"],"changed substrate")
    require(not report["release"] and not report["fabricator_approved"],"study scope")
    mat=dict(outer_mm=die["thickness_mm"],foil_mm=foil["thickness_mm"],outer_er=die["er"],
             mask_field_mm=front["thickness_mm"],mask_trace_mm=front["thickness_mm"],mask_er=MASK_ER)
    def window(case):
        segments=[q for q in case["parallel"] if not q["uncovered_area_mm2"]]
        require(segments,"parallel section without plane")
        return max(segments,key=lambda q:q["length_mm"])
    base=window(report["baseline"]["Sensor"])
    cases={"original":base}
    for key in ("thin","wide"):
        width=report["tests"][key]["width_mm"]
        cases[key]=dict(**{k:v for k,v in base.items() if k not in ("width_mm","gap_mm")},
                        width_mm=width,gap_mm=round(base["pitch_mm"]-width,7))
    for key in ("protected","refine","selected","other"):
        entry=report["candidates"][key]
        require(not entry["via_track_events"] and not entry["drc"]["errors"],"rule veto "+key)
        cases[key]=window(entry)
    require(cases["selected"]==window(report["selected"]),"clock geometry after HDI split")
    y0=max(q["y_mm"][0] for q in cases.values())
    y1=min(q["y_mm"][1] for q in cases.values())
    require(y1>y0,"no common span")
    return mat,cases,[y0,y1]


def reference(width,material):
    z=MLine(frequency=Frequency(.5,.5,1,"GHz"),w=width*1e-3,h=material["outer_mm"]*1e-3,
            t=material["foil_mm"]*1e-3,ep_r=material["outer_er"],diel="frequencyinvariant",
            disp="none",tand=0,rho=1.72e-8,model="hammerstadjensen")
    direct=float(z.z0[0].real)
    remote=cross_section(width,1.96,step=.0025,extent=2.4,laminate={**material,"mask_er":1.})
    half=remote["z_pair_ohm"]/2
    delta=abs(half/direct-1)*100
    require(delta<3 and 10<direct<150,"uncoated single line control")
    return dict(width_mm=width,isolated_gap_mm=1.96,skrf_ohm=round(direct,6),field_ohm=round(half,6),
                delta_pct=round(delta,5))


def step_response(engines,key,z,delay,source=RESISTANCE,load=GOAL,rise=RISE):
    require(z>0 and 2*delay>rise>0 and load>0 and source>0,"reflection boundary")
    deck=f"""Sensor clock local odd mode {key}
.options reltol=1e-7 abstol=1p vntol=5n method=gear
Vstep src 0 PULSE(0 1 20p {rise}p {rise}p 2n 6n)
Rs src ni {source}
Tpair ni 0 out 0 Z0={z} TD={delay}p
Rl out 0 {load}
.save v(src) v(ni) v(out)
.tran 0.125p 300p 0 0.125p
.end"""
    rec=engines.run(key,deck,["time","v(src)","v(ni)","v(out)"])
    t=np.array(rec["time"])*1e12
    out=np.array(rec["v(out)"])
    gr=(load-z)/(load+z)
    gs=(source-z)/(source+z)
    scale=z/(z+source)*(1+gr)
    expected=sum(scale*(gr*gs)**n*np.clip((t-20-(2*n+1)*delay)/rise,0.,1.)
                 for n in range(math.ceil(t[-1]/(2*delay))+1))
    residual=float(np.max(abs(expected-out)))
    settled=load/(load+source)
    mid=20+2*delay+rise/2
    plateau=float(np.interp(mid,t,out))
    require(residual<1e-4 and abs(out[-1]-settled)<1e-4 and abs(plateau-scale)<1e-4,"reflection mismatch "+key)
    clock=np.arange(0.,161.,.5)
    return dict(signed_reflection_pct=round(gr*100,5),delay_ps=round(delay,6),
                analytic_max_error_uv=round(residual*1.e6,4),settled_v=round(settled,7),
                first_v=round(plateau,7),first_error_mv=round(1000*(plateau-settled),6),
                plot_step_ps=.5,load_v=np.interp(clock,t,out).round(7).tolist())

def heat(width,pitch,material):
    solution=cross_section(width,round(pitch-width,7),step=.0035,extent=2.,laminate=material,save=True)
    samples=np.array(solution["volts"])
    x,y=np.array(solution["x_mm"]),np.array(solution["y_mm"])
    u=np.linspace(-.38,.38,225)
    v=np.linspace(0,.20,69)
    rows=np.array([np.interp(abs(u),x,row)*np.sign(u) for row in samples])
    grid=np.array([np.interp(v,y,col) for col in rows.T]).T
    require(np.max(abs(grid[0]))<1e-5 and grid.max()>.98 and grid.min()<-.98,"field normalisation")
    return dict(width_mm=.76,height_mm=.2,columns=len(u),rows=len(v),
                signed_potential=np.rint(grid*100).astype(int).tolist())


def constraints(report):
    state=report["checks"]["drc"]
    features=report["selected"]
    joins=report["checks"]["second_run"]
    require(not state["errors"] and not state["open_items"] and not state["parity"],"connectivity veto")
    require(joins["stacked_sites"]>0 and state["warnings"].get("warning.holes_co_located"),"stack warnings lost")
    require(not features["via_track_events"] and not features["thin_segments"] and not features["undersize_rings"],
            "fabrication screen veto")
    return "layer-by-layer prototype only"


def analyse(report,out):
    constraints(report)
    mat,cases,ends=extract(report)
    length=round(ends[1]-ends[0],7)
    controls=[reference(w,mat) for w in sorted({cases[n]["width_mm"] for n in ("original","selected","wide")})]
    engines=Pair(out/"spice")
    results={}
    @lru_cache(None)
    def solve(w,pitch,step=.001,extent=1.8,er=mat["outer_er"],ratio=1.,coating=MASK_ER):
        require(w>0 and pitch>w,"invalid line geometry")
        layer={**mat,"outer_er":er,"outer_mm":mat["outer_mm"]*ratio,"mask_er":coating}
        return cross_section(w,round(pitch-w,7),step=step,extent=extent,laminate=layer)
    for key,window in cases.items():
        w,p=window["width_mm"],window["pitch_mm"]
        fine=solve(w,p)
        coarse=solve(w,p,step=.002)
        error=abs(fine["z_pair_ohm"]-coarse["z_pair_ohm"])
        require(error<.35 and 1<fine["effective_er"]<mat["outer_er"],"mesh convergence "+key)
        z=fine["z_pair_ohm"]
        delay=length*fine["delay_ps_mm"]
        transient=step_response(engines,key,z,delay)
        results[key]=dict(geometry=window,field=fine,coarse_ohm=coarse["z_pair_ohm"],
                          mesh_change_ohm=round(error,5),delta_ohm=round(abs(z-GOAL),6),
                          in_reference=90<=z<=110,response=transient)
        print(key,z,transient["first_error_mv"],flush=True)
    engines.finish()
    options=report["candidates"]
    eligible=tuple(k for k in options if k!="return_ignored")
    ranked,scores=choose(options,report["selected"]["stack"],MASK_ER,GOAL)
    require(ranked=="selected","comparison with pre-fabrication selection")
    challenge=dict(options)
    challenge[ranked]={**challenge[ranked],"via_track_events":options["return_ignored"]["via_track_events"]}
    alternative,rejected=choose(challenge,report["selected"]["stack"],MASK_ER,GOAL)
    require(alternative!=ranked and rejected[ranked].get("veto")=="fabrication screen","lost manufacturing veto")
    for label in eligible:
        require(scores[label]["pair_ohm"]==results[label]["field"]["z_pair_ohm"],"field readback")
    winner=min(eligible,key=lambda key:results[key]["delta_ohm"])
    require(winner=="selected" and results[winner]["delta_ohm"]<results["original"]["delta_ohm"],"revisit routing choice")
    require(not results["wide"]["in_reference"] and not report["tests"]["wide"]["errors"],
            "missing rule-clean impedance failure")
    require(report["tests"]["thin"]["diagnostics"].get("error.track_width"),"missing lower-bound check")
    window=cases[winner]
    w,p=window["width_mm"],window["pitch_mm"]
    z=results[winner]["field"]["z_pair_ohm"]
    distant=solve(w,p,extent=3.)
    vac=solve(w,p,step=.003,er=1.,coating=1.)
    require(abs(vac["effective_er"]-1.)<1e-6 and abs(z-distant["z_pair_ohm"])<.06,"domain or air check failed")
    probes=[]
    for key in ("selected","original"):
        a=cases[key]
        for dw,dh,dk,cm in ((-.005,1.,4.5,MASK_ER),(.005,1.,4.5,MASK_ER),(0.,.9,4.5,MASK_ER),
                            (0.,1.1,4.5,MASK_ER),(0.,1.,4.1,MASK_ER),(0.,1.,4.9,MASK_ER),
                            (0.,1.,4.5,3.4),(0.,1.,4.5,4.2)):
            q=solve(round(a["width_mm"]+dw,6),a["pitch_mm"],ratio=dh,er=dk,coating=cm)
            probes.append(dict(layout=key,delta_width_mm=dw,dielectric_factor=dh,er=dk,mask_er=cm,
                               z_pair_ohm=q["z_pair_ohm"],width_rule=q["width_mm"]>=RING-TOL))
    require(min(q["z_pair_ohm"] for q in probes)<z<max(q["z_pair_ohm"] for q in probes),"sensitivity missing")
    require(round(results["wide"]["response"]["first_error_mv"],2)!=0,"lost reflected signal")
    return dict(scope="Model-only comparison of a common continuous surface section. Not the whole channel or hardware.",
                assumptions=dict(reference=STANDARD,table=25,target_ohm=GOAL,similar_device_limits_ohm=[90,110],
                                 launch_v=1,source_ohm=RESISTANCE,load_ohm=GOAL,rise_ps=RISE,launch_ps=20.,
                                 geometry=mat,y_mm=ends,length_mm=length,dispersion=False,loss=False,
                                 includes_pads=False,includes_flex=False,includes_vias=False,modelled_centreline_only=True),
                selection=winner,scores=scores,veto_trial=dict(rejected=ranked,next=alternative,reason=rejected[ranked]["veto"]),
                cases=results,sensitivity=probes,microstrip=controls,
                skrf=version("scikit-rf"),air_er=vac["effective_er"],wide_domain_ohm=distant["z_pair_ohm"],
                ngspice=engines.setup,runs=engines.attempts)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--routing",type=Path,default=ROUTING)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--check",action="store_true")
    opts=parser.parse_args()
    folder=opts.routing.resolve()
    report=read(folder/"routing.json")
    require(report["files"]==manifest(folder/"Sensor"),"candidate changed")
    require(read(REVIEW/"audit.json")["files"]==manifest(REVIEW),"originals changed")
    out=opts.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    record=analyse(report,out)
    record["input"]=sha(folder/"routing.json")
    dump(out/"signal.json",record)
    if opts.check:
        require(read(out/"signal.json")==read(folder/"signal.json"),"signal check changed")
    print("selected",record["selection"],"model only")


if __name__=="__main__":
    main()
