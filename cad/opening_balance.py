from dataclasses import replace
from shot_design import View,ease
from intro_motion import battery as pack
import module_transmission as drive

PACK=(460,741.14674574,9,42)
DRIVE=(452,763.15087060,8,35)
LEG=(409,751.51664647,9,46)

def correction(i,mark):
    right,left,hold,end=mark
    if not 0.<right<left<1920. or hold<0 or hold+1>=end:raise ValueError(mark)
    return round((left-right)*.5)*(1.-ease(i,hold,end))

def adjust(view,i,mark):
    dx=correction(i,mark)
    if not dx:return view
    return replace(view,u=view.u-dx)

def battery(i,isolated):
    base=pack(i,isolated)
    return dict(base,view=vars(adjust(View(**base["view"]),i,PACK)))

def profile(i):
    state=drive.profile(i)
    return dict(state,camera=adjust(state["camera"],i,DRIVE))

def layer_clock(i):
    row=profile(i)
    return drive.sightline(row,drive.solution(row))
