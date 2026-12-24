from drive_comparison import Board,WORK,ROOT,INK,GRAY
from pathlib import Path
import json
import sys

def export(job):
    p=WORK/job
    board=Board(1760,2020)
    orig=json.loads((p/"assembly.json").read_text("utf8"))
    result=json.loads((p/"radial_load.json").read_text("utf8"))
    if orig["sha256"]!=json.loads((p/"finish.receipt.json").read_text("utf8"))["freecad_sha256"]:
        raise ValueError("Different model")
    props={r["id"]:r["detail"] for r in orig["parts"] if r["id"].startswith("Wheel_Hub_")}
    n=props["Wheel_Hub_Motor_Core_Left"]["coils"]
    poles=props["Wheel_Hub_Rotor_Magnets_Left"]["count"]
    gap=result["fit_mm"]["radial_gap"]
    span=abs(float(result["bearing_selection"]["center_y_mm"][1])-float(result["bearing_selection"]["center_y_mm"][0]))
    board.type(83,35,"Hub motor","r",95)
    board.type(526,45,"轮毂电机","cb",83)
    board.type(1674,96,"Beni    /    02 C","mono",30,GRAY,"r")
    board.panel(80,179,1600,900,p/"finish_spread.png")
    board.type(81,1114,"从左到右为小腿轴座、定子绕组、磁钢与导磁环、转杯、快拆盘。","cn",38)
    board.panel(80,1225,766,468,p/"cut_motor.png")
    board.panel(901,1225,778,468,p/"cut_bearing.png")
    for x,en,cn,spec in [(80,"Outer rotor","外转子",f"{n} 槽   /   {poles} 极   /   径向气隙 {gap:.2f} mm"),(901,"Dual bearings","双轴承支撑",f"688AVV   /   两支点间距 {span:.2f} mm")]:
        board.type(x,1714,en,"r",57)
        board.type(x,1780,cn,"cb",49)
        board.type(x,1854,spec,"cn",35,GRAY)
    board.rule(1922)
    board.type(80,1952,"工程推定    /    外壳与快拆盘依据实拍。电机内部按安装空间重建，原厂槽极与轴承型号待核。","cn",29,GRAY)
    out=ROOT/"deliveries/modules/02-hub.jpg"
    board.im.save(out,quality=96,subsampling=0)
    board.im.thumbnail((780,1010))
    board.im.save(p/"hub_board.jpg",quality=94)
    print(out)


if __name__=="__main__":
    export(sys.argv[1])
