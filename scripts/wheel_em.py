import math
import cmath
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from layout_esc import ROOT,WORK

CONNECTION="AabBCcaABbcC"


def winding(sequence=CONNECTION):
    complex_axes={}
    pairs=7
    for i,letter in enumerate(sequence):
        v=cmath.rect(1.,math.tau*pairs*i/len(sequence))
        key=letter.upper()
        complex_axes[key]=complex_axes.get(key,0j)+(v if letter==key else -v)
    gain=[w/4 for w in complex_axes.values()]
    kw=min(abs(w) for w in gain)*math.sin(math.pi*7/12)
    if abs(sum(gain))>1.e-6 or kw<.90:raise ValueError("polarity imbalance")
    return kw,[round(math.degrees(cmath.phase(v)),4) for v in gain]


def estimate(bpeak,turns,wire_d,length,temperature_c,vm,imax,goal):
    kw,_=winding()
    pitch_pairs=7
    flux=2*.01926*.00873*bpeak/pitch_pairs
    fluxlink=4*turns*kw*flux
    kt=1.5*pitch_pairs*fluxlink
    rphase=.01724*4*length*(1+.00393*(temperature_c-20))/(math.pi*wire_d**2/4)
    current=goal/kt
    def torque(omega):
        iq=max(0.,min(imax,(vm/math.sqrt(3)-pitch_pairs*fluxlink*omega)/(rphase+.07)))
        return kt*iq
    return dict(airgap_T=bpeak,series_turns=turns*4,diameter_mm=wire_d,assumed_bus_V=vm,
                wire_temperature_degC=temperature_c,peak_current_limit_A=imax,
                flux_Wb=fluxlink,torque_per_peak_amp=kt,resistance_ohm=rphase,
                optimistic_torque_Nm=[torque(w) for w in [0,160,200]],goal_Nm=goal,
                demand_peak_A=current,heat_at_goal_W=1.5*current**2*rphase,
                stall_reachable=torque(0)>=goal)


def run():
    asset=ROOT/"reference/repos/Open-Beni/assets/beni_base/mjcf/beni.xml"
    bounds=ET.parse(asset).find(".//joint[@name='LW']").get("actuatorfrcrange")
    goal=float(bounds.split()[1])
    results=[]
    for spec in [(10,.41,.25894),(30,.34,.8750438)]:
        for vm in [12.,14.4,16.8]:
            for b in [.55,.7,.85,.95]:
                results.append(estimate(b,*spec,80.,vm,8.,goal))
    f,axes=winding()
    wrong="a"+CONNECTION[1:]
    try:winding(wrong)
    except ValueError as e:negative=str(e)
    else:raise ValueError("Reversed branch went undetected")
    return dict(polarity=CONNECTION,phase_axis_deg=axes,winding_factor=f,wrong_branch=negative,
                assumption="Surface PMSM, sinusoidal radial B fundamental, no field weakening, full modulation. IQ peak capped at driver headline rating. 70 mohm switch allowance. 160, 200 rad/s correspond to 8 m/s at unloaded 100/80 mm diameter.",
                unverified="Flux, winding resistance, inductance, switching ripple, saturation, thermal limit, acceleration duty and actual motor are unknown. Robot joint torque limit is from the public simulation.",
                source="https://www.mathworks.com/help/simscape-electrical/ref/pmsmdq0.html",
                speed_rad_s=[0,160,200],samples=results)


if __name__=="__main__":
    result=run()
    (WORK/sys.argv[1]/"winding_estimate.json").write_text(json.dumps(result,indent=1),encoding="utf8")
    print(result["winding_factor"],result["phase_axis_deg"],max(a["optimistic_torque_Nm"][0] for a in result["samples"]))
    print(result["samples"][17])
