from drive_fit import WORK
from pose_catalog import *
from process_spec import specs,CATALOG
from collections import Counter
from copy import deepcopy
import math,re,sys,shutil
from kinematics import L1,L2

LEGACY_MAP={
    "Antenna_BLE_Trace":"",
    "Antenna_UWB_Brass_Pin":"PCB_UWB_AN0_Case PCB_UWB_AN1_Case PCB_UWB_AN2_Case PCB_UWB_AN3_Case",
    "Antenna_WiFi6_MIMO_1":"Head_RF0_Film",
    "Antenna_WiFi6_MIMO_2":"Head_RF1_Film",
    "Battery_18650_Cell_1":"Cell_1_Core Cell_1_Can Cell_1_Wrap",
    "Battery_18650_Cell_2":"Cell_2_Core Cell_2_Can Cell_2_Wrap",
    "Battery_18650_Cell_3":"Cell_3_Core Cell_3_Can Cell_3_Wrap",
    "Battery_18650_Cell_4":"Cell_4_Core Cell_4_Can Cell_4_Wrap",
    "Battery_BMS_Copper_Pads":"BMS_Interfaces",
    "Battery_BMS_PCB":"BMS_Substrate",
    "Battery_BMS_SMD_Packages":"BMS_U1 BMS_U2 BMS_Q1 BMS_F1",
    "Battery_Cell_Holder_Bottom":"Pack_Cradle_1",
    "Battery_Cell_Holder_Top":"Pack_Cradle_2",
    "Battery_Cell_Insulator_Rings":"Cell_1_Collar Cell_2_Collar Cell_3_Collar Cell_4_Collar",
    "Battery_Nickel_Busbars":"Pack_Bridge_B1 Pack_Bridge_B3",
    "Body_IMU_Adapter_Board":"Inertial_Mezzanine Inertial_Mezzanine_IMU",
    "Brass_Inserts_Torso_M2":"PDB_Insert_1 Dock_Insert_1",
    "Brass_Inserts_Torso_M25":"Main_Structural_Frame",
    "Compute_Mainboard_X5":"PCB_CPU_Core PCB_CPU_U1_Case",
    "Conn_A350_B2B_USB3":"PCB_ISP_JX_Case",
    "Conn_A350_MIPI_CSI":"PCB_ISP_JF_Case",
    "Conn_Battery_Balance_XH5P":"Pack_Tap_B0 Pack_Tap_B1",
    "Conn_BodyIMU_ZIF":"Inertial_ZIF",
    "Conn_Head_A350_ZIF":"PCB_ISP_JX_Case",
    "Conn_Main_GH125_UART":"",
    "Conn_PDB_GH125_UART":"PDB_Port_GIM",
    "Conn_PDB_XT30_Power":"PDB_Blade_Housing",
    "Conn_PDB_ZIF_BodyIMU":"PDB_JX",
    "Conn_PDB_ZIF_Head":"PDB_Port_GIM",
    "Conn_PDB_ZIF_Main":"PDB_JF1",
    "Conn_Stereo_ZIF":"Vision_ZIF",
    "Conn_X5_B2B_USB3":"PCB_CPU_JB_Case",
    "Dock_Charging_Contacts_Bottom":"Dock_Charging_Contact_Left Dock_Charging_Contact_Right",
    "FCC_ID_Label_Plate":"",
    "FPC_OV50H_To_A350_MIPI":"Head_Flex_Image Head_Flex_Image_Lanes",
    "FPC_PDB_To_Head_HollowShaft":"Head_Power_Root_Bus Head_Power_Swing_Bus",
    "FPC_PDB_To_Mainboard":"Head_Power_Link_Bus",
    "FPC_Stereo_MIPI":"Vision_Ribbon Vision_Lines",
    "Fasteners_Torso_M2":"Fastener_Base_1_Left Fastener_Front_Side_Left",
    "Fasteners_Torso_M25":"Fastener_Motor_Deck_1",
    "Grommet_Neck_Coax":"Neck_Wire_Grommet",
    "Grommet_Torso_Hip_Left":"Hip_Entry_Wiper_Left",
    "Grommet_Torso_Hip_Right":"Hip_Entry_Wiper_Right",
    "Harness_Battery_BMS_To_9Pin":"Battery_Link_01 Battery_Link_09",
    "Harness_Dock_To_PDB":"PDB_DOCK0_Strand PDB_DOCK1_Strand",
    "Harness_Head_LED_Speaker_Fan":"Head_Flex_LightL Head_Flex_LightR Head_Speaker_Line_A Head_FanLead1",
    "Harness_Motor_Power_Left":"Hip_Drop_VM_Left",
    "Harness_Motor_Power_Right":"Hip_Drop_VM_Right",
    "Harness_PDB_To_Knee_Motor_Left":"Knee_Drop_VM_Left",
    "Harness_PDB_To_Knee_Motor_Right":"Knee_Drop_VM_Right",
    "Harness_PDB_To_Neck_Motor":"Head_Yaw_Wire_In_VM",
    "Harness_Thigh_To_Wheel_Left":"Shin_Harness_VM_Left",
    "Harness_Thigh_To_Wheel_Right":"Shin_Harness_VM_Right",
    "Harness_UART_Signal_Bus":"Gimbal_In_A Gimbal_In_B",
    "Head_A350_Copper_Pads":"PCB_ISP_Lands_F PCB_ISP_Lands_B",
    "Head_A350_ISP_Board":"PCB_ISP_Core",
    "Head_A350_SMD_Packages":"PCB_ISP_U1_Case PCB_ISP_U2_Case",
    "Head_Brass_Inserts":"Head_Bed1_Tap Head_FinL_Insert Head_FinR_Insert",
    "Head_Cooling_Fan":"Head_FanImpeller Head_FanWinding Head_FanPcb",
    "Head_Ear_Left":"Head_FinL",
    "Head_Ear_Right":"Head_FinR",
    "Head_Fasteners_M2_M16":"Head_Post1_M2 Head_EyeL_Lower_M16",
    "Head_LED_Eye_Left":"Head_DiffuserL",
    "Head_LED_Eye_Right":"Head_DiffuserR",
    "Head_LED_PCB_Left":"PCB_EyeL_Core",
    "Head_LED_PCB_Right":"PCB_EyeR_Core",
    "Head_Lower_Shell":"Head_Cowl_Ventral",
    "Head_Neck_Bearing_Balls":"Head_Yaw_Bearing1_Balls Head_Yaw_Bearing2_Balls",
    "Head_Neck_Bearing_Races":"Head_Yaw_Bearing1_Outer Head_Yaw_Bearing2_Outer",
    "Head_Neck_Gimbal_Motor":"Head_Yaw_Stator Head_Yaw_Winding_01 Head_Yaw_Cup",
    "Head_Neck_Yaw_Stop_And_Shaft_Fix":"Head_Yaw_Limiter Head_Yaw_Shaft",
    "Head_PDM_Mic_Array_PCB":"PCB_Mic1_Core PCB_Mic2_Core PCB_Mic3_Core",
    "Head_PDM_Packages":"PCB_Mic1_U1_Case PCB_Mic2_U1_Case PCB_Mic3_U1_Case",
    "Head_Parting_ORing_Seal":"Head_SideLapL Head_SideLapR Head_RearLap",
    "Head_SD_Hatch":"Head_MicroSD_Cover",
    "Head_Speaker_MD20N":"Head_Speaker_Frame Head_Speaker_Cone Head_Speaker_Coil",
    "Head_Top_Contacts":"Head_Accessory_Pin1 Head_Accessory_Pin5",
    "Head_Upper_Shell":"Head_Cowl_Dorsal",
    "Head_microSD_Card":"Head_MicroSD_Card",
    "Head_microSD_Socket":"PCB_ISP_JS_Case",
    "Hip_Clamp_Shear_Dowels":"Hip_Pulley_Shear_Dowels_Left Hip_Pulley_Shear_Dowels_Right",
    "Leg_ESC_SMD_Packages_Left":"Hip_ESC_U1_Left Knee_ESC_U1_Left Wheel_ESC_U1_Left",
    "Leg_ESC_SMD_Packages_Right":"Hip_ESC_U1_Right Knee_ESC_U1_Right Wheel_ESC_U1_Right",
    "Leg_FOC_ESC_Board_Left":"Hip_ESC_Substrate_Left Knee_ESC_Substrate_Left Wheel_ESC_Substrate_Left",
    "Leg_FOC_ESC_Board_Right":"Hip_ESC_Substrate_Right Knee_ESC_Substrate_Right Wheel_ESC_Substrate_Right",
    "Leg_Fasteners_Left":"Hip_Flange_Screws_Left Thigh_Service_Screw_Left",
    "Leg_Fasteners_Right":"Hip_Flange_Screws_Right Thigh_Service_Screw_Right",
    "Main_Camera_Front_Optics":"Head_Prime_Glass_7 Head_Prime_Barrel",
    "Main_Camera_OV50H_Module":"PCB_Sensor_Core PCB_Sensor_U1_Pixel",
    "Main_PCB_Copper_Pads":"PCB_CPU_Lands_F PCB_CPU_Lands_B",
    "Main_PCB_RF_Shield_And_SD":"Head_WifiCap PCB_ISP_JS_Case",
    "Main_PCB_SMD_Packages":"PCB_CPU_U1_Case PCB_CPU_U2_Case",
    "OV50H_CMOS_Sensor_Die":"PCB_Sensor_U1_Pixel PCB_Sensor_U1_Case",
    "PDB_MLCC_Banks":"PDB_C1 PDB_C2",
    "PDB_SMD_Packages":"PDB_U1 PDB_U2 PDB_U3",
    "Stereo_Vision_Bar":"Stereo_Bridge Stereo_Sensor_PCB_Left Stereo_Sensor_PCB_Right",
    "Stereo_Vision_Lenses":"Stereo_L1_Left Stereo_L1_Right",
    "Sunrise_X5_SoC_Heatsink":"Head_X5Fins Head_X5Plate",
    "Thigh_Fairing_Left":"Thigh_Return_Shell_Left",
    "Thigh_Fairing_Right":"Thigh_Return_Shell_Right",
    "Thigh_Service_Cover_Left":"Thigh_Service_Hatch_Left",
    "Thigh_Service_Cover_Right":"Thigh_Service_Hatch_Right",
    "Torso_Parting_ORing_Seal":"Panel_Seam_Trim",
    "Wheel_Hub_Bearing_Balls_Left":"Wheel_Hub_Rear_Balls_Left Wheel_Hub_Front_Balls_Left",
    "Wheel_Hub_Bearing_Balls_Right":"Wheel_Hub_Rear_Balls_Right Wheel_Hub_Front_Balls_Right",
    "Wheel_Hub_Bearing_Races_Left":"Wheel_Hub_Rear_Outer_Race_Left Wheel_Hub_Front_Outer_Race_Left",
    "Wheel_Hub_Bearing_Races_Right":"Wheel_Hub_Rear_Outer_Race_Right Wheel_Hub_Front_Outer_Race_Right",
    "Wheel_Hub_Circlip_DIN471_Left":"Wheel_Hub_Shaft_Clip_Left",
    "Wheel_Hub_Circlip_DIN471_Right":"Wheel_Hub_Shaft_Clip_Right",
    "Wheel_Hub_OilSeal_TC_Left":"Wheel_Hub_OilSeal_Left",
    "Wheel_Hub_OilSeal_TC_Right":"Wheel_Hub_OilSeal_Right",
    "Wheel_StarSpline_Clutch_Left":"Wheel_Quick_Plate_Left",
    "Wheel_StarSpline_Clutch_Right":"Wheel_Quick_Plate_Right"
}

def board_id(k,r,board):
    if k in board:return k
    tag=r.get("card")
    if tag:
        for key,rec in board.items():
            if rec["card"]==tag:return key
    if k.startswith("BMS_"):return "BMS_Substrate"
    if k.startswith("PDB_") and not k.startswith(("PDB_Cradle","PDB_Insert","PDB_Retainer")):return "PDB_Carrier_Board"
    if k.startswith(("Wheel_ESC_","Hip_ESC_","Knee_ESC_")):return k.split("_")[0]+"_ESC_Substrate_"+k.split("_")[-1]
    if k.startswith("Wheel_Star_"):return "Wheel_Star_Laminate_"+k.split("_")[-1]
    if k.startswith("Stereo_Sensor_PCB_"):return "Stereo_Sensor_PCB_"+k.split("_")[3]
    if k.startswith(("Stereo_Die_","Stereo_Sensor_")):return "Stereo_Sensor_PCB_"+k.split("_")[-1]
    if k.startswith("Stereo_Bridge_") and k not in ("Stereo_Bridge_Screws","Stereo_Bridge_Seats"):return "Stereo_Bridge"
    if k.startswith("Inertial_Mezzanine_") and k!="Inertial_Mezzanine_Pad":return "Inertial_Mezzanine"
    if k.startswith(("Head_FanPcb_","Head_FanIC","Head_FanTaps","Head_FanConductor")):return "Head_FanPcb"
    if k.startswith(("USB_Pattern","USB_Mask","USB_Tails","USB_Insert","Conn_Main_USBC")):return "Charging_Edge_Card"
    return None

def transition(old,active):
    gone=set(old)-set(active)
    if gone!=LEGACY_MAP.keys():raise ValueError(("earlier parts",gone^LEGACY_MAP.keys()))
    mapped={}
    for tag in old:
        current=[tag] if tag in active else LEGACY_MAP[tag].split()
        if not set(current)<=set(active):raise ValueError(tag)
        mapped[tag]=dict(selection=current,relation="retained" if tag in active else "new arrangement" if current else "no physical replacement")
    return mapped

def test(rows,display,view,geom):
    expect=geom["parts"]
    if set(rows)!=set(display["parts"]) or set(rows)!=set(view) or set(rows)!=set(expect):raise ValueError("part keys")
    if set(v["material_key"] for v in rows.values())!=CATALOG.keys():raise ValueError("materials")
    for k,r in rows.items():
        mesh=expect[k]
        if mesh["source"]!=r["document"] or mesh["native_facets"]!=r["polygons"]:raise ValueError(("mesh source",k))
        if r["seat"]!=view[k][0] or r["material_key"]!=view[k][2] or r["motion"]!=view[k][3] or r["display_default"]!=view[k][4]:raise ValueError(("native attribute",k))
        if r["mating_targets"]==[] or not set(r["mating_targets"])<=set(rows) or k in r["mating_targets"]:raise ValueError(("mount",k))
        if not r["valid"] or min(r["volume_mm3"],r["mass_g"])<=0:raise ValueError(("quantity",k))
        for field in ("zh_name","mfg_process","material_std","material_basis","mount","protection","assembly_phase","assembly_order","confidence","evidence","surface_finish","joint_type"):
            if not r[field]:raise ValueError((field,k))
    for family,pose in display["shots"].items():
        standing=pose["poses"]["upright"]
        active_set={k for k in rows if active(k,family)}
        total=math.fsum(rows[k]["mass_g"] for k in active_set)
        if abs(total-1000.*standing["kg"])>1.e-4 or len(active_set)!=standing["members"]:raise ValueError(("mass",family))
        if family=="standard" and active_set!={k for k,v in rows.items() if v["display_default"]}:raise ValueError("alternate")
    return True

def regression(index,body,native,geom):
    attempts=[]
    for k,field,value,error in (("PCB_Mic2_U1_Sensor","material_key","SILICON_STEEL","native attribute"),("PCB_CPU_Core","mating_targets",["removed_standoff"],"mount"),("Wheel_OffRoad_Tire_Left","display_default",True,"native attribute"),("Head_FinL","mass_g",1.e5,"mass"),("Battery_Pack_Housing","assembly_order",None,"assembly_order"),("Head_Prime_Glass_7","document","lens99","mesh source")):
        trial={**index,k:{**index[k],field:value}}
        if trial[k][field]==index[k][field]:raise ValueError("unchanged injection")
        try:test(trial,body,native,geom)
        except ValueError as e:
            if e.args[0][0]!=error:raise
            attempts.append([k,field,error])
        else:raise ValueError(("undetected",k,field))
    return attempts

def electricity(sim,board):
    from process_spec import PROCESS_REFERENCES
    source=get(AS_BUILT/"loads.json")
    f1=board["BMS_F1"]["identification"]
    if f1["part"]!="ITV4030L1415":raise ValueError(("fuse selection",f1))
    activity={}
    for label,case in source["runs"].items():
        with np.load(AS_BUILT/(label+".npz")) as data:
            amps=np.maximum(data["I"],0.)
            seconds=data["t"]
        if np.any(np.diff(seconds)<=0.) or not np.all(np.isfinite(amps)):raise ValueError("sample clock")
        pair=np.diff(seconds)
        dose=np.sum((amps[:-1]**2+amps[:-1]*amps[1:]+amps[1:]**2)*pair/3.)
        alert=amps>15.
        if abs(float(amps.max())-case["power"]["reading_A"])>.001:raise ValueError("demand")
        if abs(sim[label]["peak_A"]-amps.max())>.001:raise ValueError("electrical load")
        activity[label]=dict(peak_A=float(amps.max()),over15_ms=sim[label]["above_ms"],pulses=sim[label]["pulses"],
            positive_i2t_A2s=round(float(dose),4),peak_of_15A=round(float(amps.max()/15.),4),seconds=float(seconds[-1]-seconds[0]),
            below_15A=bool(not np.any(alert)))
    if activity["take20_trace"]["below_15A"] or not activity["eco05_trace"]["below_15A"]:raise ValueError("envelope control")
    return dict(selection=f1,reference=PROCESS_REFERENCES["protection"],profile=activity,installed_by_oem=None,
        condition="ITV4030 15 A 系列资料给定 40 ℃ 热平衡测法。5 倍额定值试验通电 5 ms，断电 995 ms。跳跃是变流脉冲，不直接套用该条件。",
        interpretation="对比门槛 15 A。两种跳跃按相同模型求解。实机电芯、保护器、连接器及热边界未取证。",pulse_qualification=None)

def plane_connectivity(board,active):
    import laminate
    if board["active_layers"]!=active:raise ValueError("layer set")
    ix={v:i for i,v in enumerate(active)}
    folded=dict(board)
    folded["copper"]=[dict(q,layer=ix[q["layer"]]) for q in board["copper"] if q["layer"] in ix]
    folded["pads"]=[dict(q,layer=ix[q.get("layer",0)]) for q in board["pads"]]
    folded["vias"]=[dict(v,lo=ix[v.get("lo",0)],hi=ix[v.get("hi",5)]) for v in board["vias"]]
    folded["routes"]=[dict(q,layer=ix[q["layer"]]) for q in board["routes"]]
    metal=laminate.recover(folded["copper"])
    faults=laminate.make_graph(metal,folded,True)
    if faults:raise ValueError(("star",faults))
    missed=[]
    for i,v in enumerate(folded["vias"]):
        broken=deepcopy(folded)
        del broken["vias"][i]
        errors=laminate.make_graph(metal,broken)
        if not any(e[0]=="open" and e[1]==v["net"] for e in errors):raise ValueError(("via negative control",i,errors))
        missed.append(v["net"])
    if not missed:raise ValueError("missing vias")
    return dict(pads=len(folded["pads"]),drilled=len(folded["vias"]),opened=missed,active_regions=len(folded["copper"]))

def star_sections(board,geom,folder,docs):
    tables={k:v for d in docs.values() for k,v in d["pcbs"]["boards"].items()}
    outcome={}
    for side in ("Left","Right"):
        key="Wheel_Star_Laminate_"+side
        part="Wheel_Star_Layers_"+side
        r=board[key]
        path=folder/geom["parts"][part]["file"]
        with np.load(path) as arc:
            xyz=arc["v"]
            indices=arc["i"]
        x=np.abs(xyz[:,1].astype(float))
        p=np.unique(x.round(5))
        if len(p)!=2*r["layers"]:raise ValueError((key,"surface count",p))
        spans=np.diff(p)
        if not np.allclose(r["copper_thickness_mm"],spans[::2],rtol=0.,atol=1.e-5) or not np.allclose(r["dielectric_thickness_mm"],spans[1::2],rtol=0.,atol=1.e-5):raise ValueError((key,"planes"))
        layers=np.searchsorted(p[1::2]+.00001,x)
        if np.ptp(layers[indices],axis=1).any():raise ValueError("copper bridge")
        proof=plane_connectivity(tables[key],r["layout_planes"])
        if proof["active_regions"]!=r["copper_regions"]:raise ValueError(key)
        outcome[key]=dict(connectivity=proof,surfaces_mm=p.tolist(),copper_layers=len(spans[::2]),layout_indices=r["layout_planes"],file=sha(path))
    return outcome

def emit(job,studio):
    source=AS_BUILT/job
    folder=AS_BUILT/studio
    mat=get(source/"beni_assembly.json")
    native=get(source/"beni_assembly_open.json")
    display=get(AS_BUILT/"physical.json")
    geom=get(folder/"catalog.json")
    manifest=get(AS_BUILT/"board_register.json")
    stamp=get(AS_BUILT/"assembly_check.json")
    fv=get(AS_BUILT/"installed_fv.json")
    proof=get(AS_BUILT/"prior/accepted_input.json")
    original=get(AS_BUILT/"prior/parts_manifest.json")
    if sha(AS_BUILT/"prior/parts_manifest.json")!=proof["parts_manifest.json"][0]:raise ValueError("baseline")
    if native["file"]!=mat["sha256"] or native["file"]!=sha(source/"beni_assembly.FCStd") or native["metadata"]!=sha(source/"beni_assembly.json"):raise ValueError("native")
    if geom["sources"]!=stamp["assembled_geometry"] or geom["sources"]!=fv["revision"]:raise ValueError("scene")
    if fv["checksums"]["board_register"]!=sha(AS_BUILT/"board_register.json"):raise ValueError("installed circuits")
    for k,c in fv["checksums"].items():
        if sha(AS_BUILT/(k+".json"))!=c:raise ValueError("changed "+k)
    pieces=get(AS_BUILT/"pieces.json")
    if pieces["inputs"]!=display["sources"]:raise ValueError("inertial revision")
    physical=dict(display,parts=pieces["parts"])
    index={r["id"]:r for r in mat["parts"]}
    if len(index)!=len(mat["parts"]) or len(index)!=stamp["records"]:raise ValueError("duplicate key")
    if mat["materials"]!=CATALOG:raise ValueError("materials revision")
    rows,docs,_,_=model()
    proposed=specs(rows)
    for k,(j,r) in proposed.items():
        if any(index[k][key]!=value for key,value in r.items()):raise ValueError(("engineering change pending",k,[key for key,value in r.items() if index[k][key]!=value]))
    test(index,physical,native["parts"],geom)
    checks=regression(index,physical,native["parts"],geom)
    base={r["id"]:r for r in original["parts"]}
    remap=transition(base,index)
    board={k:dict(v,card=index[k].get("card"),members=[]) for k,v in manifest["boards"].items()}
    for k,r in index.items():
        tag=board_id(k,r,board)
        if tag is not None:
            board[tag]["members"].append(k)
            r["pcb"]=tag
        r["revision"]=geom["sources"][r["document"]]
        r["drawing"]=dict(file=geom["parts"][k]["file"],sha=geom["parts"][k]["geometry"],triangles=geom["parts"][k]["triangles"])
        if k.startswith("Wheel_Standard_"):r["variant"]="standard"
        elif k.startswith("Wheel_OffRoad_"):r["variant"]="offroad"
        else:r["variant"]="common"
    if set(board)-set(index) or set(board)!={r["pcb"] for r in index.values() if "pcb" in r}:raise ValueError("board labels")
    for k,b in board.items():
        if k not in b["members"] or len(b["members"])<2 or b["mates"]!=index[k]["mating_targets"]:raise ValueError((k,"board binding"))
        b["mount"]=index[k]["mount"]
        b["fixing"]=[dict(id=m,process=index[m]["mount"],material=index[m]["material_key"]) for m in b["mates"]]
        if not b["art"] or not b["layers"]:raise ValueError((k,"PCB data"))
    sections=star_sections(board,geom,folder,docs)
    count=Counter(r["material_key"] for r in index.values())
    if count!=native["materials"]:raise ValueError("native coverage")
    surface=Counter(r["subsystem"] for r in index.values())
    modules=sorted({a["top_module"] for a in index.values()})
    if modules!=sorted(original["top_modules"]):raise ValueError("changed module tree")
    dims={k:v["poses"]["upright"] for k,v in display["shots"].items()}
    std=dims["standard"]
    hip,knee=std["joints_rad"]
    poses=display["shots"]["standard"]["poses"]
    result=dict(model="Beni 4K · 工程复原",part_count=len(index),parts=list(index.values()),top_modules=modules,invalid_parts=[],
        freecad_version=".".join(native["version"]),cad_camera=mat["cad_camera"],materials={k:dict(v,entries=count[k]) for k,v in CATALOG.items()},
        material_count=len(count),process_references=mat["process_references"],subsystems=surface,
        live_entries={f:p["members"] for f,p in dims.items()},shapes=native["shapes"],assembly_groups=native["groups"],
        cad_mass_std_wheels_g=round(std["kg"]*1000,6),cad_mass_offroad_wheels_g=round(dims["offroad"]["kg"]*1000,6),
        official_mass_g=1800.,mass_difference_g=round(std["kg"]*1000-1800.,3),mfg_step_files=[],
        joint_defaults=dict(base_stand_z_mm=-std["lo"][2],hip_y_mm=48.,thigh_x_mm=-L1,thigh_y_mm=24.,shin_y_mm=8.,
            shin_z_mm=-L2,l1_stand_rad=hip,l2_stand_rad=knee,std_wheel_r_mm=std["axle_mm"][1],offroad_wheel_r_mm=dims["offroad"]["axle_mm"][1],
            storage_rad=poses["storage"]["joints_rad"],wake_rad=poses["wake_up"]["joints_rad"]),
        perf=dict(max_speed_mps=8.,max_follow_mps=6.,grass_mps=5.,max_jump_m=.25,step_height_range_m=[.1,.2],obstacle_height_m=.2,
            total_mass_kg=1.8,head_yaw_limit_rad=math.radians(270.),camera_fov_deg=155.,source="Beni 用户手册 V1.1 · E.1–E.2"),
        coverage=dict(comparisons=stamp["checks"],native_reviews=stamp["native_resolved"],circuit=fv["inputs"],seats=fv["installation"]["seats"],
            lens_samples=fv["pupil_and_sound"]["admitted_rays"],assembly_faces=geom["total"],missing=manifest["unconfirmed"]),
        poses=poses,variants=dims,board_count=len(board),copper_sections=sections,boards=board,
        model_bounds="工程复原，含替换件。一个对象可含多个实体。板位、铜图、选材和装配为工程拟定。",
        process_scope="装配序号为工序分组。有效密度用于模型惯性。公差、防水、防火、防摔和寿命未认证。",
        verification_scope="有限逻辑模型与数值工况分列。原厂层叠、芯片管脚和信号时序未取得。",
        old_manifest=dict(sha=proof["parts_manifest.json"][0],entries=len(base),lookup=remap),
        power=electricity(fv["actuators"],index),approval=False,
        sources=dict(cad=native["file"],registration=sha(AS_BUILT/"board_register.json"),report=sha(AS_BUILT/"installed_fv.json"),
           assembly=sha(source/"beni_assembly.json"),scene=sha(folder/"catalog.json"),objects=geom["sources"]))
    out=source/"parts_manifest.json"
    dump(out,result)
    checked=get(out)
    if len(checked["parts"])!=checked["part_count"] or checked["sources"]["cad"]!=native["file"]:raise ValueError("readback")
    if len(checked["boards"])!=checked["coverage"]["circuit"]["boards"]:raise ValueError("boards")
    dump(source/"manifest_check.json",dict(file=sha(out),native=sha(source/"beni_assembly_open.json"),controls=checks,labels=sum(bool(v["identification"]) for v in index.values()),
        material_counts=count,board_rows={k:len(r["members"]) for k,r in board.items()},original=len(base),retained=len(base.keys()&index.keys()),
        reshaped=len([k for k,r in remap.items() if r["relation"]=="new arrangement"]),missing=[k for k,r in remap.items() if not r["selection"]]))
    print(result["part_count"],result["live_entries"],len(count),len(board),result["shapes"],len(checks),out.stat().st_size,flush=True)
    print("binding",min(len(b["members"]) for b in board.values()),"star",sections,"identity",native["file"],flush=True)
if __name__=="__main__":emit(*sys.argv[1:])
