from feature_letters import *
from feature_titles import parts
from importlib import import_module

def category(name):
    return {"logic":"feature_board_labels","supply":"feature_board_labels","drive":"feature_drive_labels","tires":"feature_drive_labels","layout":"feature_closing","return":"feature_closing"}[SHOTS[name].unit]

def references(name):
    p=import_module(category(name))
    return [Path(p.__file__)]+p.graph(name)

def notes(h,r,name,j,a):
    def tip(n=0):
        key=ANCHORS[name][n]
        y=r["anchors"][key]
        if not y["visible"]:raise ArithmeticError((h.frame,key,"invisible"))
        return y["pixel"]
    def group(en,cn,metric,y=690,delay=1,until=None,opacity=1.,duo=False,extra=None,x=78,scale=1.16,second=None):
        k=envelope(j,-1,SHOTS[name].frames,5,4)*opacity
        u=envelope(j,delay,until if until is not None else SHOTS[name].frames,5,4)
        if k>.01 and u>.01:
            extent=max(line(en,"bold",round(35*scale),CHALK,.33).width,line(cn,"cn",round(42*scale),CHALK,.1).width,
                line(metric,"cn" if any(ord(v)>350 for v in metric) else "mono",round(33*scale),SILVER,.08).width)/AA
            pos=x+extent+25.,y+scale*61.
            target=tip() if extra is None else extra
            h.path(pos,target,u*k,tip(1) if duo else second)
        h.block(en,cn,metric,x,y,k,scale=scale)
    import_module(category(name)).draw(h,r,name,j,a,tip,group)
