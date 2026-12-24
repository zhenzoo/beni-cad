import argparse
import copy
import itertools
import json
import math
import tempfile
from collections import Counter
from pathlib import Path

import ezdxf
import pymupdf
from shapely import LineString, Point, Polygon, box, STRtree

from pilot_print import BASE, MM, PAPER, NAMES, SHEETS, WEIGHT, Sheet, hash_of, read, pdf, glyphs, hole_file


class Fault(ValueError):
    pass


def check(ok, reason, *context):
    if not ok:
        raise Fault(reason,*context)


def close(a,b,tol=1.e-5):
    return math.isclose(a,b,rel_tol=0.,abs_tol=tol)


def coord(a,b,tol=1.e-4):
    return len(a)==len(b) and all(close(i,j,tol) for i,j in zip(a,b))


def normalized(c):
    kind,*a=c
    if kind=="L" and tuple(a[:2])>tuple(a[2:]):
        a=a[2:]+a[:2]
    return (kind,*[round(v,5) for v in a])


def geometry(g):
    check(g["release"] is False,"release")
    check(g["projection"]=="first-angle" and g["axes"]=={
        "F":[[0,-1,0],[0,0,1],[-1,0,0]],"T":[[0,-1,0],[1,0,0],[0,0,1]],
        "L":[[-1,0,0],[0,0,1],[0,1,0]],"R":[[0,1,0],[0,0,1],[1,0,0]]},"projection")
    check(set(g["sheets"])==set(SHEETS),"coverage")
    pairs=g["exchange"]["pairs_mm3"]
    members=g["sheets"]["AS"]["members"]
    target_pairs={frozenset(pair) for pair in itertools.combinations(members,2)}
    check(len(members)==7 and len(pairs)==21 and {frozenset(p.split("+")) for p in pairs}==target_pairs
          and max(abs(v) for v in pairs.values())<=.000001,"member pairs")
    by_code=g["sheets"]
    for k,d in by_code.items():
        w,h,t=d["size"]
        check(all(coord(views,d["views"][v]["size"]) for v,views in zip("FTL",([w,h],[w,t],[t,h]))),"parallel views",k)
        if k!="AS":
            check(0<=d["source"]["delta_mm3"]<.0001,"STEP delta",k)
            check(close(members[d["source"]["key"]]["volume_mm3"],d["volume_mm3"]),"assembly part",k)
    check(coord(by_code["BT"]["size"][:2],by_code["PC"]["size"][:2]),"plate registration")
    for code,diam,count in [("BT",1.6,4),("PC",3.7,4),("BX",2.28,2)]:
        row=by_code[code]
        ox,oy,oz=row["box"]
        centers=sorted([(round(oy-x,5),round(oz+y,5)) for x,y,r,n,*_ in row["features"]["rounds"] if n==360 and close(2*r,diam)])
        baseline=sorted((p,z) for p in (-12.45,6.45) for z in ((20.5,) if count==2 else (15.1,20.5)))
        check(len(centers)==count and centers==baseline,"world centers",code,centers)
    check(close(members["ServiceLiner"]["box"][3]-members["ServiceLiner"]["box"][0],.06),"insulator")
    for k in ("BT","BX"):
        row=by_code[k]
        cones=row["features"]["cones"]
        target=(118.,4.95,4.95+.8/math.tan(math.radians(59))) if k=="BT" else (90.,.247,1.107)
        check(len(cones)==(4 if k=="BT" else 2) and all(coord(c[2:],target) for c in cones),"seat depth",k)
        check(close(max(x[1] for x in cones),row["section"]["z"]),"section offset",k)
        polygons=[Polygon(points) for points in row["section"]["paths"]]
        check(all(p.is_valid and p.area>0 for p in polygons),"section loop")
        for u,v,angle,start,end in cones:
            if not close(v,row["section"]["z"]):
                continue
            for z in [0.,start,(start+end)/2,end-1.e-3]:
                check(not any(p.contains(Point(u,z)) for p in polygons),"section through hole")
            should_close=k=="BT"
            check(any(p.contains(Point(u,end+.05)) for p in polygons)==should_close,"blind versus through")


def feature_locations(page):
    key=page.key
    x,y,s=page.views["F"]
    check(y>page.views["T"][1]+s*page.d and page.views["T"][0]==x
          and page.views["L"][0]>x+s*page.w and page.views["L"][1]==y,"first-angle placement")
    dims={v["key"]:v["distance"] for v in page.dims}
    w,h,d=page.src["size"]
    target=dict(overallWidth=w,overallHeight=h,overallDepth=d)
    if key!="BX":
        target.update(bossPitch=18.9,bossRow=5.4)
    if key=="AS":
        target.update(refX=18.3,refY=5.45)
    elif key=="BX":
        target.update(tab=14.4,tabStep=4.26,windowWidth=13.,windowHeight=7.1)
    else:
        target.update(bossBase=8.85,bottomRow=2.75)
        if key=="BT":
            target.update(boreDepth=4.95,strap=.24)
    check(dims==target and len(page.dims)==len(dims),"dimension coverage",key,dims)
    if key=="AS":
        ids=sorted(w["text"] for w in page.words if w["role"]=="member")
        check(ids==list("1234567"),"component numbers")
        marks=page.src["members"]
        for n,name in enumerate(("OpenBezel","ServiceBoard","ServiceLiner","ClampPilot","ServiceShell","SeatSample","ServiceAnchors"),1):
            u,v=next(op[1:3] for pen,label,op in page.elements if label=="part"+str(n))
            view,tx,ty,hits=page.src["sight"][name]
            check(name in marks and hits[0]==name and coord((u,v),page.point(tx,ty,view)),"off-member leader",name)
        check(page.src["hidden_leaders"]==["SeatSample","ServiceBoard"],"occluded controls")
        return
    f=page.src["features"]
    rounds=Counter((x,y,r,n) for x,y,r,n,*_ in f["rounds"])
    xaxis=lambda x:round(x,6)
    expected=Counter()
    for name,x,y,w,h,z,extra in page.holes:
        if name=="countersink":
            expected.update([(x,y,1.14,360),(x,y,2.,360)])
            check(close(w,2.28) and close(h,2.28) and close(z,1.43),"counterbore")
        elif name=="pilot":
            expected.update([(x,y,1.7,360),(x,y,.8,360)])
            check(close(w,1.6) and close(z,4.95),"drill")
        elif name=="aperture":
            expected.update((xaxis(x+sign*(w/2-.76)),xaxis(y+t*(h/2-.76)),.76,90)
                            for sign in (-1,1) for t in (-1,1))
            check(close(z,.24),"window depth")
        elif extra=="slot":
            expected.update((xaxis(x+sign*(w-h)/2),y,h/2,180) for sign in (-1,1))
        else:
            check(extra in ("round","through") and w==h,"hole shape")
            expected.update([(x,y,w/2,360)])
    if key=="BX":
        expected.update((x,y,1.24,90) for x in (6.64,17.16) for y in (1.71,6.33))
        expected.update((x,y,.42,90) for x in (.42,23.38) for y in (4.68,8.69))
        expected.update((x,y,.42,90) for x,y in [(4.28,3.84),(19.52,3.84),(5.12,.42),(18.68,.42)])
    else:
        expected.update((x,y,1.1,90) for x in (1.1,29.5) for y in (1.1,9.8))
    check(expected==rounds,"feature mismatch",key,expected-rounds,rounds-expected)
    for mark in page.dims:
        check(close(float(mark["value"]),mark["distance"]),"wrong dimension",mark["key"])


def dxf_primitive(e):
    what=e.dxftype()
    if what=="LINE":
        return ("L",*tuple(e.dxf.start)[:2],*tuple(e.dxf.end)[:2])
    if what in ("CIRCLE","ARC"):
        extra=() if what=="CIRCLE" else (e.dxf.start_angle,e.dxf.end_angle)
        return ("C" if what=="CIRCLE" else "A",*tuple(e.dxf.center)[:2],e.dxf.radius,*extra)
    raise Fault("unsupported CAD entity",what)


def automatic(entity):
    check(entity.dxf.text=="<>","DXF label")


def cad(file,page):
    doc=ezdxf.readfile(file)
    audit=doc.audit()
    check(not audit.has_errors and not audit.fixes,"DXF container")
    check(doc.units==4 and doc.header["$MEASUREMENT"]==1,"drawing unit")
    entities=doc.modelspace()
    counts={}
    for k in page.src["views"]:
        for typ,idx in [("contour","01"),("hidden","04")]:
            layer=f"BN_{k}_{idx}"
            records=[e for e in entities if e.dxf.layer==layer]
            actual=Counter(normalized(dxf_primitive(v)) for v in records)
            wanted=Counter()
            for ink,id,op in page.elements:
                if ink!=typ or id!=k:
                    continue
                tag,*val=op
                xx=(val[0]-page.x)/page.s
                yy=(val[1]-page.y)/page.s
                if tag=="L":
                    wanted[normalized((tag,xx,yy,(val[2]-page.x)/page.s,(val[3]-page.y)/page.s))]+=1
                else:
                    wanted[normalized((tag,xx,yy,val[2]/page.s,*val[3:]))]+=1
            if actual!=wanted:
                if any(a[0]=="C" for a in wanted-actual) and sum(actual.values())<sum(wanted.values()):
                    raise Fault("missing bore",k)
                raise Fault("view geometry",k,idx,list((actual-wanted).keys())[:2])
            if actual:
                attrs=doc.layers.get(layer).dxf
                check(attrs.lineweight==(50 if idx=="01" else 25),"lineweight",k)
                check(attrs.linetype.lower()==("continuous" if idx=="01" else "bn_hidden"),"linetype",k)
            counts[layer]=len(records)
    dims=list(entities.query("DIMENSION"))
    check(len(dims)==len(page.dims),"missing dimension")
    for entity,expected in zip(dims,page.dims,strict=True):
        shown=[v.dxf.text for v in entity.virtual_entities() if v.dxftype()=="MTEXT"]
        automatic(entity)
        check(len(shown)==1 and shown[0]==expected["value"],"DXF label",shown,expected)
        check(close(entity.get_measurement(),expected["distance"]),"DXF measurement")
        check(close(entity.dxf.angle,90 if expected["vertical"] else 0),"dimension direction")
        for name,f in zip(("p","q"),("defpoint2","defpoint3")):
            pt=expected[name]
            measured=tuple(entity.dxf.get(f))[:2]
            check(coord(measured,((pt[0]-page.x)/page.s,(pt[1]-page.y)/page.s)),"DXF witness")
        tips=[v for v in entity.virtual_entities() if v.dxftype()=="INSERT"]
        check(len(tips)==2 and all(v.dxf.name in doc.blocks and len(doc.blocks[v.dxf.name])>0 for v in tips),"DXF arrow")
    return dict(counts=counts,native_dimensions=len(dims),native_repairs=len(audit.fixes))


def mm_point(p):
    return (p[0]/MM, PAPER[1]-p[1]/MM)


def line_space(piece):
    kind,*val=piece
    if kind=="L":
        return LineString([val[:2],val[2:]])
    if kind=="P":
        return Polygon(val[0])
    if kind=="D":
        return Point(*val[:2]).buffer(val[2])
    x,y,r=val[:3]
    a,n=(0.,360.) if kind=="C" else (val[3],(val[4]-val[3])%360.)
    steps=max(8,math.ceil(n/3))
    return LineString([(x+r*math.cos(math.radians(a+i*n/steps)),y+r*math.sin(math.radians(a+i*n/steps)))
                       for i in range(steps+1)])


def collision(page):
    shapes=[line_space(z) for pen,id,z in page.elements]
    tree=STRtree(shapes)
    issues=[]
    boxes=[]
    for t in page.words:
        bounds=[v[-1] for v in glyphs(t)]
        l,d,r,u=zip(*bounds)
        guide=box(min(l),min(d),max(r),max(u))
        if not box(25.9,5.9,414.1,291.1).contains(guide):
            issues.append(("text clipped",t["text"]))
        for i in tree.query(guide.buffer(1.5)):
            ink,role,_=page.elements[i]
            distance=guide.distance(shapes[i])-WEIGHT[ink]*.5
            if distance<.93 and (ink in ("frame","thin") or distance<.4):
                issues.append(("near stroke",t["text"],ink,role,round(distance,2)))
        for a,w in boxes:
            if a.distance(guide)<.85:
                issues.append(("text pair",w,t["text"]))
        boxes.append((guide,t["text"]))
    return issues


def page_content(doc,sheet):
    check(coord([doc.rect.width/MM,doc.rect.height/MM],PAPER,.001) and doc.rotation==0,"paper")
    parts=doc.get_drawings()
    fills=sum(p["type"]=="f" and p["items"][0][0]=="l" for p in parts)
    expected=sum(op[0]=="P" for ink,tag,op in sheet.elements)
    check(fills==expected and fills>=2*len(sheet.dims),"missing arrow")
    check(len(parts)==len(sheet.elements),"missing stroke")
    for item,(ink,label,op) in zip(parts,sheet.elements,strict=True):
        kind,*xyz=op
        segments=item["items"]
        if kind in ("P","D"):
            check(item["type"]=="f" and item["fill"]==(0.,0.,0.) and item["fill_opacity"]==1.,"filled mark")
        else:
            check(item["type"]=="s" and item["color"]==(0.,0.,0.) and close(item["width"]/MM,WEIGHT[ink],.0001)
                  and item["stroke_opacity"]==1.,"pen")
        if kind=="P":
            tri=xyz[0]
            check(len(segments)==3 and all(k=="l" and coord(mm_point(a),p,.001) and coord(mm_point(b),q,.001)
                  for (k,a,b),p,q in zip(segments,tri,list(tri[1:])+[tri[0]],strict=True)),"arrow tips",label)
            check(close(math.dist(tri[1],tri[2]),.5) and close(abs(Polygon(tri).area),.625),"tip size",label)
        elif kind=="L":
            check(len(segments)==1 and segments[0][0]=="l" and coord(mm_point(segments[0][1]),xyz[:2],.001)
                  and coord(mm_point(segments[0][2]),xyz[2:],.001),"line location",label)
        else:
            x,y,r=xyz[:3]
            start,sweep=(xyz[3],(xyz[4]-xyz[3])%360.) if kind=="A" else (0.,360.)
            n=len(segments)
            check(n==math.ceil(sweep/90) and all(s[0]=="c" for s in segments),"curve pieces",op)
            def position(i):
                a=math.radians(start+i*sweep/n)
                return (x+r*math.cos(a),y+r*math.sin(a))
            for i,(_,a,b,c,d) in enumerate(segments):
                points=list(map(mm_point,(a,b,c,d)))
                check(coord(points[0],position(i),.001) and coord(points[-1],position(i+1),.001),"arc location",op,i,points[0],position(i))
                mid=[sum(l*w for l,w in zip(q,(1.,3.,3.,1.)))/8 for q in zip(*points)]
                check(coord(mid,position(i+.5),.001),"arc midpoint",op,i)
    intended=[(word["rotation"],*g) for word in sheet.words for g in glyphs(word)]
    text=doc.get_texttrace()
    marks=[(span,code,origin,bounds) for span in text if span["type"]==0 for code,index,origin,bounds in span["chars"]]
    check(len(marks)>=len(intended),"glyph count",len(marks),len(intended))
    check("".join(chr(d[1]) for d in marks)=="".join(g[1] for g in intended),"PDF text")
    for (span,code,origin,bounds),(rot,c,font,x,y,w,h,z) in zip(marks,intended,strict=True):
        check(chr(code)==c,"PDF text",chr(code),c)
        face="FangSong" if font=="BeniCN" else "GENISO"
        check(face.lower() in span["font"].lower() and span["opacity"]==1.,"PDF font",font,span["font"])
        check(coord(mm_point(origin),(x,y),.001) and coord(span["dir"],(math.cos(math.radians(rot)),-math.sin(math.radians(rot))),.001),
              "glyph position",c)
        check(doc.rect.contains(pymupdf.Rect(bounds)),"clipping")
    check(not doc.get_images() and not list(doc.annots()),"unexpected overlay")
    return dict(arrows=fills,marks=len(parts),characters=len(marks))


def print_review(raw,pages):
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        check(len(doc)==len(pages) and not doc.is_repaired,"pages")
        return {s.key:page_content(p,s) for p,s in zip(doc,pages,strict=True)}


def expect(result,key,reason,run):
    try:
        run()
    except Fault as error:
        if not error.args or error.args[0]!=reason:
            raise
        result[key]=reason
    else:
        raise Fault("escaped control",key)


def sources(directory,folder,g):
    for place,data in [(directory,g["inputs"]),(folder,g["exchange"]["files"])]:
        check(len(data)>0,"no dependency")
        for relative,digest in data.items():
            filename=place/relative
            check(filename.is_file() and hash_of(filename)==digest,"dependency",relative)


def negative(folder,master,pages):
    controls={}
    sheet=pages[1]
    for code,reason in [("omit_arrow","missing arrow"),("omit_line","missing stroke"),
                         ("missing_number","glyph count"),("wrong_value","PDF text")]:
        sample=pdf([sheet],code)
        check(pdf([sheet])!=sample,"empty PDF control")
        expect(controls,code,reason,lambda:print_review(sample,[sheet]))
    with tempfile.TemporaryDirectory(prefix="beni-check-") as tmp:
        for case,reason in [("override","DXF label"),("reversed","view geometry"),("inch","drawing unit"),
                              ("missing","missing bore"),("weight","lineweight"),("witness","DXF measurement")]:
            sheet=pages[2] if case=="reversed" else pages[1]
            source=folder/(sheet.key+".dxf")
            doc=ezdxf.readfile(source)
            body=doc.modelspace()
            dim=next(iter(body.query("DIMENSION")))
            if case=="override":
                dim.dxf.text="11.82"
            if case=="reversed":
                for line in body.query("LINE"):
                    if line.dxf.layer in ("BN_L_01","BN_L_04"):
                        a,b=line.dxf.start,line.dxf.end
                        line.dxf.start=(2*(sheet.views["L"][0]-sheet.x)/sheet.s+sheet.d-a.x,a.y)
                        line.dxf.end=(2*(sheet.views["L"][0]-sheet.x)/sheet.s+sheet.d-b.x,b.y)
            if case=="inch":
                doc.units=1
            if case=="missing":
                body.delete_entity(next(x for x in body.query("CIRCLE") if x.dxf.layer=="BN_F_01"))
            if case=="weight":
                doc.layers.get("BN_F_01").dxf.lineweight=25
            if case=="witness":
                a=dim.dxf.defpoint2
                dim.dxf.defpoint2=(a.x+.18,a.y)
            altered=Path(tmp)/(case+".dxf")
            doc.saveas(altered)
            expect(controls,case,reason,lambda:cad(altered,sheet))
        model=ezdxf.new("R2010",setup=True,units=4)
        ref=model.modelspace().add_linear_dim(base=(0,3),p1=(0,0),p2=(12,0))
        ref.render()
        ref.dimension.dxf.text="11.82"
        sample=Path(tmp)/"caliper.dxf"
        model.saveas(sample)
        probe=ezdxf.readfile(sample)
        check(not probe.audit().has_errors,"standard sample")
        dim=next(iter(probe.modelspace().query("DIMENSION")))
        check(close(dim.get_measurement(),12.) and dim.dxf.text=="11.82","probe edit")
        expect(controls,"12_as_11.82","DXF label",lambda:automatic(dim))
    model=copy.deepcopy(master)
    model["sheets"]["BX"]["features"]["cones"][0][3]+=.18
    expect(controls,"wrong_depth","seat depth",lambda:geometry(model))
    model=copy.deepcopy(master)
    model["axes"]["T"][1]=[-1,0,0]
    expect(controls,"third_angle","projection",lambda:geometry(model))
    model=copy.deepcopy(master)
    model["sheets"]["AS"]["sight"]["ServiceShell"][3]=["SeatSample","ServiceShell"]
    expect(controls,"back_leader","off-member leader",lambda:feature_locations(Sheet("AS",model["sheets"]["AS"]).compose()))
    model=copy.deepcopy(master)
    model["exchange"]["files"]["AS.step"]=model["exchange"]["files"]["PC.step"]
    expect(controls,"wrong_file","dependency",lambda:sources(BASE,folder,model))
    model=copy.deepcopy(master)
    model["release"]=True
    expect(controls,"manufacturing","release",lambda:geometry(model))
    return controls


def assess(folder):
    g=read(folder/"geometry.json")
    geometry(g)
    sources(BASE,folder,g)
    check(set(g["exchange"]["files"])=={"AS.step","AS.FCStd","PC.step"} and g["exchange"]["solids"]==10,"exchange file list")
    pages=[Sheet(key,g["sheets"][key]).compose() for key in SHEETS]
    raw=(folder/"Beni-port-A3.pdf").read_bytes()
    rec=print_review(raw,pages)
    check(hole_file(pages)==(folder/"features.csv").read_bytes(),"feature table")
    for page in pages:
        k=page.key
        problems=collision(page)
        check(not page.blame and not problems,"overprint",page.blame,problems)
        feature_locations(page)
        entry=rec[k]
        entry.update(cad(folder/(k+".dxf"),page))
        entry.update(id=NAMES[k][2],name=NAMES[k][0],size_mm=page.src["size"],ratio=page.s,
                     holes=len(page.holes),directions=list(page.src["views"]),section="section" in page.src)
    expected={"Beni-port-A3.pdf","features.csv","geometry.json",*g["exchange"]["files"],*(k+".dxf" for k in SHEETS)}
    check(expected=={p.name for p in folder.iterdir() if p.is_file() and p.name!="report.json"},"extra files")
    return dict(sheets=rec, projection=g["projection"], controls=negative(folder,g,pages),
                inputs=g["inputs"], files={name:hash_of(folder/name) for name in sorted(expected)},
                release=False, inspected_hardware=False, full_standard_review=False)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path,nargs="?",default=BASE/"drawings")
    cli.add_argument("--write",action="store_true")
    opt=cli.parse_args()
    record=assess(opt.folder)
    dest=opt.folder/"report.json"
    if opt.write:
        dest.write_text(json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2)+"\n",encoding="utf8",newline="\n")
    check(read(dest)==record,"stale results")
    print({k:(s["marks"],s["native_dimensions"],s["holes"]) for k,s in record["sheets"].items()},record["controls"])


if __name__=="__main__":
    main()
