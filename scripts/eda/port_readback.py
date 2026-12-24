from collections import Counter
import csv
from itertools import product

from shapely.geometry import box, Polygon, Point
from shapely.ops import unary_union

import copper
from coupon import require, sha
from port_solve import decode, inventory, limits

CONTACTS = {
    "A1": (-3.2,"GND"), "A4":(-2.4,"VBUS"), "A5":(-1.25,"CC1"), "A6":(-.25,None),
    "A7":(.25,None), "A8":(1.25,None), "A9":(2.4,"VBUS"), "A12":(3.2,"GND"),
    "B1":(3.2,"GND"), "B4":(2.4,"VBUS"), "B5":(1.75,"CC2"), "B6":(.75,None),
    "B7":(-.75,None), "B8":(-1.75,None), "B9":(-2.4,"VBUS"), "B12":(-3.2,"GND")
}
BUY = {
    "Map18":{"J1":"FH12-18S-0.5SH(55)"},
    "SenseC":{"J1":"USB4105-GF-A","D1":"TPD1E10B06DYAR","D2":"TPD1E10B06DYAR","D3":"TPD1E10B06DYAR",
              "R1":"RC0805FR-075K1L","R2":"RC0805FR-075K1L","R3":"RC1206FR-071KL","C1":"GRM21BR71E225KA73L"}
}


def hole_check(model):
    w,h=model["width"],model["height"]
    mounting = [p for p in model["pads"] if p["ref"].startswith("H")]
    board=box(0,0,w,h)
    centers = []
    for p in mounting:
        drill=copper.profile(p["hole"])
        require(board.contains(drill),"mounting hole breaks outline")
        require(p["kind"]=="np_thru_hole" and p["hole"][-1]==2.4, "mounting bore")
        centers.append((p["x"],p["y"]))
    require(Counter(centers)==Counter(product([3.5,w-3.5],[3.5,h-3.5])), "fixture holes")
    guards = [Polygon(poly) for sides,poly in model["guards"] if len(sides)==2]
    require(len(guards)==4 and all(sum(poly.covers(Point(x,y).buffer(2.8)) for poly in guards)==1
                                  for x,y in centers), "fixing exclusion")


def map_check(model, pins):
    require((model["width"],model["height"])==(56,38), "mapping edge")
    require(len(pins)==36 and len(set(pins.values()))==18 and not model["zones"], "isolated scan")
    require(len(model["pads"])==42, "mapping sites")
    for i in range(1,19):
        key=str(i)
        require(pins["J1."+key]==pins["TP1."+key]==f"M{i:02}", "mapping polarity "+key)
        a, = [p for p in model["pads"] if p["ref"]=="J1" and p["pin"]==key]
        b, = [p for p in model["pads"] if p["ref"]=="TP1" and p["pin"]==key]
        require((a["x"],a["y"],a["w"],a["h"])==(23.75+(i-1)*.5,7.85,.30,1.30), "socket land "+key)
        require((b["x"],b["y"],b["hole"][4])==(round(6.41+(i-1)*2.54,4),28.5,1.),"probe position "+key)
        require(b["shape"]==("rect" if i==1 else "circle"),"key position "+key)
    locks = [(p["x"],p["y"],p["w"],p["h"]) for p in model["pads"] if p["ref"]=="J1" and not p["pin"]]
    require(sorted(locks)==[(21.85,4.6,1.8,2.2),(34.15,4.6,1.8,2.2)],"FH12 tabs")


def check_usb(model, pins):
    require((model["width"],model["height"])==(42,36), "sense edge")
    require(model["zones"]==[("B.Cu","GND")] and len(model["pads"])==51, "return or sites")
    j=[p for p in model["pads"] if p["ref"]=="J1"]
    for pin,(dx,net) in CONTACTS.items():
        a,=[p for p in j if p["pin"]==pin]
        actual=pins["J1."+pin]
        require(actual==net if net else actual.startswith("unconnected-"),"GCT pin "+pin)
        w=.60 if abs(dx) in (2.4,3.2) else .30
        require((a["x"],a["y"],a["w"],a["h"])==(21+dx,7.395,w,1.15), "GCT land "+pin)
    shells=[p for p in j if p["pin"]=="SH"]
    require(all(p["net"]=="GND" for p in shells) and
            sorted((p["x"],p["y"],p["hole"][4],round(abs(p["hole"][3]-p["hole"][1])+.60,3))
                   for p in shells)==sorted((x,y,.6,d) for x in (16.68,25.32)
                                            for y,d in ((2.60,1.40),(6.78,1.70))), "GCT shell")
    require(sorted((p["x"],p["y"],p["hole"][4]) for p in j if not p["pin"])==
            [(18.11,6.28,.65),(23.89,6.28,.65)],"GCT pegs")
    for q in j:
        if q["pin"] in CONTACTS and CONTACTS[q["pin"]][1] is None:
            require(not any(net==q["net"] for _,net,_ in model["tracks"]),"routed reserved contact")
    require(len([p for p in model["pads"] if p["ref"]=="VIA" and p["net"]=="GND"])==7,"return vias")


def hardware(folder, name, xml=None):
    source=xml or folder/"wiring.xml"
    parts,pins=inventory(source)
    model=copper.native(folder/(name+".kicad_pcb"),parts,pins)
    require({k:v["order"] for k,v in parts.items() if not k.startswith("TP")}==BUY[name],"purchasing identity")
    hole_check(model)
    if name=="Map18":
        map_check(model,pins)
    elif name=="SenseC":
        check_usb(model,pins)
        limits(decode(folder/"output/net.spice",source))
    else:
        raise ValueError("unknown prototype")
    return model


def physical(assembly, model, data, lands):
    name=assembly["name"]
    require(abs(assembly["substrate"][-1]-data["area_mm2"]*1.51)<.0015, "drill volume")
    require(assembly["overlap_mm3"]<1e-6 and assembly["gap_mm"]>0,"connector clearance")
    if name=="Map18":
        require(not assembly["contacts"] and assembly["solids"]==4, "simplified FH12 body")
        require(all(top==dict(top=1,bottom=1,plated=1) for k,top in data["connections"].items()
                    if not k.startswith("J1:")),"map copper branches")
        return dict(body_only=True,sites=18,checked_contacts=None)
    require(assembly["shifted_overlap_mm3"]>.001,"missed setback")
    require(data["connections"]["GND"]["bottom"]==1 and data["connections"]["GND"]["plated"]==12,
            "broken return")
    require(data["via_count"]==7 and data["slots"]==4 and data["locating_hole_mm"][0]>.26,
            "return or shield margin")
    pack=Counter()
    fractions=[]
    end_rows=[]
    for contact in assembly["contacts"]:
        x0,x1,y0,y1=contact["extent"]
        face=box(x0,y0,x1,y1)
        require(abs(face.area-contact["area"])<1e-6,"unsupported contact footprint")
        ref=contact.get("ref","J1")
        chosen=[(k,g) for k,g in lands.items() if k[0]=="F" and g.intersects(face)]
        require(chosen and {k[1] for k,g in chosen}=={ref}, "crossed component")
        amount=unary_union([g for k,g in chosen]).intersection(face).area/face.area
        require(amount>.99999, ("land overlap",ref,amount))
        fractions.append(amount)
        pack[ref]+=1
        if ref=="J1":
            xs={k[3] for k,g in chosen}
            require(len(xs)==1,"contact on multiple copper positions")
            x=xs.pop()
            expected={n for n,(dx,v) in CONTACTS.items() if 21+dx==x}
            require(expected and expected=={k[2] for k,g in chosen}, "tail location")
            end_rows.append(x)
    require(pack==Counter({ref:16 if ref=="J1" else 2 for ref in BUY[name]}) and
            Counter(end_rows)==Counter(21+dx for dx,net in CONTACTS.values()),"package count")
    return dict(sites=len(set(end_rows)),checked_contacts=dict(pack),nominal_overlap_min=min(fractions))


def inspect(folder, mechanical):
    name=folder.name
    hardware(folder,name)
    results,layout,flashes=copper.measure(folder,name)
    case,=[a for a in mechanical["assemblies"] if a["name"]==name]
    for key,end in (("board_sha256",".step"),("assembled_sha256","-installed.step")):
        require(case[key]==sha(folder/"output"/(name+end)), "stale STEP")
    results.update(mechanics=case,landing=physical(case,layout,results,flashes))
    return results,layout


def write_parts(folder):
    parts,pins=inventory(folder/"wiring.xml")
    with (folder/"output/order.csv").open("x",encoding="utf-8",newline="") as stream:
        rows=csv.writer(stream)
        rows.writerow(["Manufacturer_Part_Number","Value","Quantity","References","Footprints","Status"])
        for order in sorted(set(BUY[folder.name].values())):
            refs=sorted(k for k,c in parts.items() if c["order"]==order)
            values={parts[k]["value"] for k in refs}
            require(len(values)==1 and refs,"missing BOM value")
            rows.writerow([order,values.pop(),len(refs)," ".join(refs),
                           " ".join(parts[k]["footprint"] for k in refs),"REVIEW"])
    with (folder/"output/endpoints.csv").open("x",encoding="utf-8",newline="") as stream:
        rows=csv.writer(stream)
        rows.writerow(["Fixture","Reference","Pin","Net","Peer_pins"])
        for label,n in sorted(pins.items()):
            rows.writerow([folder.name,*label.split("."),n," ".join(sorted(l for l,v in pins.items() if n==v and l!=label))])
