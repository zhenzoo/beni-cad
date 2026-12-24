import sys,json
from candidate_mesh import WORK,read_module,App


def run(job):
    doc,m=read_module(job)
    assembly=doc.getObject("Beni_Assembly")
    battery=doc.getObject("Mod_02_Battery_Pack")
    dock=doc.getObject("Mod_03_Chassis_Frame_And_Bay")
    groups={obj.Name for obj in assembly.Group}
    assert {battery.Name,dock.Name}<=groups
    pack_ids={o.Name for o in battery.Group}
    bay_ids={o.Name for o in dock.Group}
    members=set(p['id'] for p in m["parts"])
    assert bay_ids.isdisjoint(pack_ids) and members==bay_ids|pack_ids
    assert {"Battery_Bay_Housing","Battery_9Pin_Blade_Contacts","PDB_Blade_Housing"}==bay_ids
    hide={p["id"] for p in m["parts"] if p["motion"]!="bay" and (p["is_outer_shell"] or p["motion"].startswith(("tab","return")))}
    assert {"Battery_Pack_Housing","Battery_Pack_Nose"}<=hide
    opened=pack_ids-hide
    needed={"BMS_U1","BMS_U2","BMS_Joints","BMS_IC_Pins","BMS_Substrate","Conn_Battery_9Pin_Receptacle",*[f"Cell_{k}_Wrap" for k in range(1,5)]}
    assert needed<=opened
    errors=[]
    for k in ["fit_outer","fit_inside","fit_contact","protection","shell_curvature","lock","BMS_solder","dc_timing","schematic","pack_assembly.receipt"]:
        item=json.loads((WORK/job/(k+".json")).read_text("utf8"))
        if item.get("hits") or item.get("failures"):errors.append(k)
        if m["sha256"] not in (item.get("assembly_sha256"),item.get("source"),item.get("freecad_sha256")):errors.append([k,"different source"])
    if errors:raise RuntimeError(errors)
    data=dict(source=m["sha256"],dock_only=sorted(bay_ids),hidden_housing=sorted(hide),inside=sorted(opened))
    (WORK/job/"pack_visibility.json").write_text(json.dumps(data,indent=1),encoding="utf8")
    print(len(pack_ids),len(bay_ids),len(hide),len(opened),sorted(hide))
    App.closeDocument(doc.Name)


if __name__=="__main__":
    run(sys.argv[1])
