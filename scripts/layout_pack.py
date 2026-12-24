from board_router import *
from time import perf_counter

FILE=OUTPUT/"gauge_4s.json"
NETS="PLUS PLUS SCL SDA PRES ALERT ID MINUS MINUS".split()
PINS="PBI VC4 VC3 VC2 VC1 SRN B0 SRP B0 TS1 TS2 TS3 TS4 B0 INT PR DISP MD MC LA LB LC PTC BAT FUSE DD PACK DSG B0 NC30 CHG BAT B0".split()


def board():
    b=blank(37.8,59.2,2.3,1.0)
    c=Components(b)
    p=c.land
    pair=c.pair
    c.quad("U1","BQ40Z50-R2","RSM0032A",-2.6,-4.1,4.,4.,.96,8,8,1.9,1.9,.6,.2,.4,PINS,(1.4,1.4))
    c.quad("U2","BQ296100","DSG0008A",-9.3,7.3,2.,2.,.77,4,0,.95,0,.50,.25,.50,
           "AUX OV4 OV3 OV2 OV1 B0 REG OVP B0".split(),(.9,1.6))
    for sign,x,y,ref,source,gate in [(1,10.2,-12.5,"Q1","FUSED","CG"),(-1,10.2,-7.2,"Q2","PLUS","DG")]:
        c.body(ref,"CSD17575Q3","SON 3.3",x,y,3.3,3.3,1.07,0 if sign>0 else 180)
        for j in range(4):
            u=x+sign*(j-1.5)*.65
            p(ref,j+1,source if j<3 else gate,u,y-sign*1.435,.5,.63)
            p(ref,8-j,"DD",u,y+sign*1.546,.5,.408)
        p(ref,9,"DD",x,y+sign*.277,2.45,1.88,"thermal")
    x,y=10.2,-20.5
    c.body("F1","ITV4030L1415","ITV4030",x,y,3.,4.,.9,90)
    p("F1",1,"B4",x,y-1.65,1.48,1.2)
    p("F1",2,"FUSED",x,y+1.65,1.48,1.2)
    p("F1",3,"HEATER",x-1.23,y,.92,1.33)
    c.body("Q3","NMOS fuse driver","SOT23",5.1,-20.5,1.49,2.95,1.09)
    for pin,u,v,s in [(1,-1.01,.95,"FET"),(2,-1.01,-.95,"B0"),(3,1.01,0.,"HEATER")]:
        p("Q3",pin,s,5.1+u,-20.5+v,1.08,.67)
    pair("R1","1 mΩ 1% 1 W",-10.3,-16.8,"B0","MINUS","2512",True)
    pair("R2","10 MΩ",14.45,-14.0,"CG","FUSED")
    pair("R3","10 MΩ",14.45,-5.63,"DG","PLUS")
    pair("R4","5.1 kΩ",14.45,-12.4,"CG","CHG")
    pair("R5","5.1 kΩ",14.45,-7.25,"DG","DSG")
    pair("R6","10 kΩ",3.4,-2.6,"PACK","PLUS")
    pair("R7","51 kΩ",4.87,-23.5,"FET","B0")
    pair("R8","5.1 kΩ",5.15,-16.54,"FUSE","FET")
    pair("R9","5.1 kΩ",5.15,-15.1,"OVP","FET")
    pair("C1","100 nF 50 V",5.1,-25.,"B0","FET")
    pair("C2","100 nF 50 V",12.7,-22.65,"B4","DD","0603",True)
    pair("C3","100 nF 50 V",14.45,-9.82,"DD","PLUS")
    pair("C4","2.2 µF 25 V",-6.82,-1.47,"PBI","B0","0805")
    pair("C5","100 nF 50 V",-.76,-.24,"BAT","B0")
    pair("D1","BAT54H",3.47,-.46,"KT","BAT","SOD323")
    pair("C6","100 nF 50 V",-6.09,-6.23,"SRN","SRP","0402",True)
    pair("R10","100 Ω",-8.35,-5.78,"KM","SRN","0402")
    pair("R11","100 Ω",-8.35,-6.81,"KG","SRP","0402")
    pair("R12","100 Ω",-11.38,10.17,"KT","AUX")
    pair("C7","100 nF 50 V",-8.18,10.17,"AUX","B0")
    pair("C8","470 nF 10 V",-6.49,7.55,"REG","B0","0603",True)
    pair("C9","100 nF 50 V",-5.16,7.55,"B0","AUX","0603",True)
    for u in range(4):
        i=4-u
        vp="VC"+str(i)
        vm="VC"+str(i-1) if i>1 else "B0"
        cell="B"+str(i) if i<4 else "KT"
        pair("R"+str(20+u),"100 Ω",-8.88,-2.66-u*.794,cell,vp,"0402")
        pair("C"+str(10+u),"100 nF 25 V",-6.73,-2.66-u*.794,vp,vm,"0402")
        vp="OV"+str(i)
        vm="OV"+str(i-1) if i>1 else "B0"
        pair("R"+str(30+u),"1 kΩ",-15.6,8.55-u*1.345,cell,vp)
        pair("C"+str(14+u),"100 nF 25 V",-12.67,8.55-u*1.345,vp,vm)
    pair("R13","0 Ω",-7.21,-19.64,"B0","KG","0402")
    pair("R14","0 Ω",-7.21,-13.96,"MINUS","KM","0402")
    for i,(x,y) in enumerate([(-9.66,1.12),(11.,4.1),(-11.13,-22.36),(10.28,9.76)]):
        pair(f"T{i+1}","10 kΩ NTC",x,y,f"TS{i+1}","B0")
    pair("T5","PTC 10 kΩ",6.17,-9.84,"BAT","PTC","0805",True)
    for i,(x,anode,cathode) in enumerate([(-15.,"LA","LB"),(-5.,"LB","LA"),(5.,"LB","LC"),(15.,"LC","LB")]):
        pair(f"L{i+1}","565 nm",x,19.85,anode,cathode,"LED",True)
    c.body("S1","Display","Tactile 4.2",-0.,-18.05,4.2,3.45,1.17)
    for i,s in enumerate([-1,1]):
        p("S1",i+1,("DISP","B0")[i],s*2.3,-18.05,.91,1.27)
    for i,(driver,node) in enumerate(zip(["MC","MD","PR","INT"],NETS[2:6])):
        x=-2.53+i*2.8
        join=node+"Z"
        pair(f"R{40+i}","200 Ω",x,5.22,driver,join,"0603",True)
        pair(f"R{44+i}","1 kΩ" if i==2 else "100 Ω",x,12.19,join,node,"0603",True)
        pair(f"D{2+i}","5.6 V",x,8.74,"MINUS",join,"SOD323",True)
    pair("R48","10 kΩ",-9.7,22.73,"ID","MINUS")
    for i,net in enumerate(NETS):
        p("J1",i+1,net,(4-i)*2.05,27.15,1.49 if i in (0,1,7,8) else .87,3.24,"terminal")
    for i,(net,x,y) in enumerate([("B0",-9.65,-27.27),("B1",-13.72,27.27),("B2",0.,-27.27),
                           ("B3",13.72,27.27),("B4",9.65,-27.27),("KT",14.29,-27.27)]):
        p("W",i+1,net,x,y,3.72 if net in ("B4","B0") else 1.7,3.18,"terminal")
    for i,(x,y,net) in enumerate([(-14.25,-9.4,"B0"),(-14.25,-11.8,"MINUS"),(-14.25,-14.2,"SCL"),(-14.25,-16.6,"SDA"),
          (-14.25,-19.,"ALERT"),(15.34,-1.15,"PLUS"),(15.34,1.29,"FUSED"),(15.34,3.73,"DD"),(15.34,6.17,"B4"),(15.34,8.61,"PRES")]):
        p("P",i+1,net,x,y,1.29,1.29,"test")
    b.update(escape={"U1":[-2.6,-4.1,[2.5,1.4,2.5,1.4,2.5,1.4,2.5,2.9]]},sources=["Mondo Beni manual V1.1 section E.5","TI SLUSCS4C sections 6,9–11 and RSM0032A",
        "TI SLUUAV7C p.16","TI SLPS489A sections 7.1–2","TI SLUSBU5V sections 4–5 and DSG0008A",
        "Littelfuse ITV4030 L1415 p.1,4,5","Open-INEB hardware telemetry 0x0A00"],pin_order=NETS,
        status="Candidate board. Controller, pinout, cell type, protection settings and PCB layers not verified on Beni hardware.")
    return b


def main():
    b=board()
    check(b)
    start=perf_counter()
    main_fills={"B4":2.74,"FUSED":2.64,"DD":2.56,"PLUS":2.9,"MINUS":2.9,"B0":2.62}
    widths={k:(.52,.18) for k in main_fills}
    widths.update(KG=.16,KM=.16,HEATER=.36)
    m=connect(b,widths,first=("SRP","SRN","KG","KM","TS4","LC","PTC","MD","MC","PR","FUSE","INT","TS3","LB","LA"),extension=lambda b,m:reinforce(b,m,main_fills))
    print([(r["net"],r["layer"],r["w"],r["pts"][0],r["pts"][-1]) for r in b["routes"] if r["net"] in main_fills and math.dist(r["pts"][0],r["pts"][-1])>3])
    from pack_planes import plane
    plane(b,m)
    persist(b,FILE)
    print("Time",round(perf_counter()-start,2))


if __name__=="__main__":
    main()
