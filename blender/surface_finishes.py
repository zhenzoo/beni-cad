from dataclasses import dataclass


@dataclass(frozen=True)
class Finish:
    color:str
    rough:float
    metal:float
    size:float=0.
    depth:float=0.
    bump:float=0.
    coat:float=0.
    brush:float=0.

    def linear(self):
        srgb=[int(self.color[k:k+2],16)/255. for k in (0,2,4)]
        return tuple(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in srgb)


CMF={
    "AL_CURRENT":Finish("bdbcbc",0.267,0.882,0.045,0.003,0.231,0.053),
    "PET_SKIN":Finish("1d61bf",0.336,0.008,0.094,0.002,0.113,0.238),
    "NI_STEEL":Finish("b1b7bc",0.204,0.932,0.062,0.002,0.119,0.07),
    "CELL_PP":Finish("f0eacf",0.62,0.003,0.087,0.004,0.162,0.025),
    "MICA_PAPER":Finish("c0b7a3",0.715,0.009,0.184,0.012,0.255,0),
    "MICRO_PU":Finish("454a50",0.713,0.006,0.28,0.018,0.59,0.012),
    "PPA_FRAME":Finish("24272a",.41,.01,.211,.012,.243,.077),
    "PEEK_CONE":Finish("35373b",.272,.025,.034,.004,.123,.14),
    "EPTFE":Finish("ededed",0.77,0.01,0.1,0.009,0.24,0.012),
    "BOARD_INK":Finish("edeada",0.485,0.002,0.12,0.004,0.17,0.04),
    "SMD_EMITTER":Finish("cae54a",0.28,0.004,0.026,0.0007,0.09,0.315),
    "POTTING_GEL":Finish("3f4149",0.398,0.008,0.17,0.006,0.113,0.207),
    "LCP_SOCKET":Finish("26272f",0.348,0.023,0.059,0.005,0.26,0.07),
    "PA6_NATURAL":Finish("e6e5df",.352,.01,.118,.011,.32,.09),
    "PA6_GF30":Finish("dfded8",.395,.012,.145,.017,.31,.065),
    "PC_ABS_WHITE":Finish("e9e8e4",.346,.004,.214,.028,.46,.169),
    "PC_ABS_ORANGE":Finish("ff551f",.362,.008,.161,.018,.36,.153),
    "PC_ABS_CHARCOAL":Finish("2b2c30",.45,.015,.151,.011,.46,.07),
    "GROMMET":Finish("1d1e20",.62,.008,.15,.015,.35),
    "BLACK_ALU":Finish("343539",.29,.77,.071,.006,.22,.13,.10),
    "ALU_6061":Finish("b6babf",.307,.89,.086,.008,.26,.118,.21),
    "SILICON_STEEL":Finish("666c71",.265,.9,.035,.003,.17,.04,.41),
    "STEEL_BEARING":Finish("c2c6ca",.193,.96,.038,.003,.12,.06,.34),
    "COPPER_COIL":Finish("dd8241",.225,.9,.0,.0,.0,.23,.12),
    "BOND_FILM":Finish("a97a57",.389,.015,.091,.002,.101,.204),
    "WINDING":Finish("e18248",.225,.88,.0,.0,.0,.269,.14),
    "BRASS":Finish("d5a968",.236,.9,.038,.004,.2,.07,.18),
    "MAGNET_N52":Finish("aaaeb1",.22,.92,.035,.004,.15,.03,.16),
    "TIMING_BELT":Finish("242527",.595,.006,.09,.014,.44,.025),
    "SPRING_WIRE":Finish("717478",.216,.933,.028,.002,.20,.06,.23),
    "NICKEL_STRIP":Finish("b4b2ad",.305,.938,.060,.005,.2,.06,.37),
    "SILICONE_SEAL":Finish("25272b",.465,.009,.078,.01,.2),
    "JACKET_GRAY":Finish("646978",.404,.002,.062,.004,.101,.095),
    "JACKET_INK":Finish("151820",.404,.002,.062,.004,.101,.095),
    "JACKET_RED":Finish("b53528",.404,.002,.062,.004,.101,.095),
    "JACKET_TEAL":Finish("436d78",.404,.002,.062,.004,.101,.095),
    "JACKET_PEARL":Finish("dedacf",.404,.002,.062,.004,.101,.095),
    "CU_ED":Finish("be6839",0.314,0.88,.042,.0021,.127,.076),
    "PI_ROLL_FILM":Finish("693410",.376,.025,.072,.0005,.078,.192),
    "SAC305":Finish("a9afb2",0.294,0.864,.042,.0021,.127,.076),
    "SMD_MLCC":Finish("b5996c",0.314,0.024,.042,.0021,.127,.076),
    "METAL_FILM":Finish("242326",0.539,0.133,.042,.0021,.127,.076),
    "TIN_PLATE":Finish("b7b9b9",0.261,0.878,.042,.0021,.127,.076),
    "ENIG":Finish("dca451",0.291,0.905,.042,.0021,.127,.076),
    "SOLDER_GREEN":Finish("08543d",0.353,0.032,.042,.0021,.127,.31),
    "PCB_GLASS":Finish("a29e61",0.511,0.058,.042,.0021,.127,.076),
    "FERRITE_MN":Finish("514d48",0.481,0.15,.042,.0021,.127,.076),
    "TIM_PAD":Finish("627683",0.577,0.018,.042,.0021,.127,.076),
    "PCB_FR4":Finish("192e2c",.338,.064,.09,.005,.26,.22),
    "IC_PACKAGE":Finish("282a2b",.604,.046,.061,.006,.31,.04),
    "CONN_IVORY":Finish("eee7d6",.39,.008,.088,.007,.215),
    "BLACK_OXIDE":Finish("29292c",.302,.835,.051,.004,.26,.05,.33),
    "INDEX_INK":Finish("da3324",.364,.006,.036,.0019,.117,.076),
    "RUBBER_TIRE":Finish("393a3d",.526,.006,.168,.019,.47,.023),
    "OPTICAL_GLASS":Finish("131923",.058,.45,.0,.0,.0,.625)
}


def finish_for(item):
    name=item["id"]
    key=item["material_key"]
    if "surface_finish" in item:
        q=item["cmf"]
        return Finish(q["hex"].lstrip("#"),q["roughness"],q["metalness"],q["texture_mm"],q["height_mm"],q["strength"],q["coat"],q["brushed"])
    if key=="RUBBER_TIRE" and "_Tread_" in name:
        return Finish("343639",.585,.006,.247,.032,.441,.011)
    if key=="RUBBER_TIRE" and "_Sidewall_" in name:
        return Finish("383a3c",.486,.006,.141,.012,.28,.025)
    if name.startswith(("Knee_Spool_Outer","Knee_Spool_Inner")):
        return CMF["PI_ROLL_FILM"]
    if name.startswith("Thigh_Service_Screw"):
        return Finish("28292d",.305,.79,.058,.004,.212,.052,.32)
    if name.startswith("Hip_Drive_Shaft"):
        return Finish("979b9e",.272,.91,.052,.003,.13,.04,.48)
    if name.startswith("Hip_Pinion"):
        return Finish("dadddf",.23,.92,.061,.005,.195,.04,.66)
    if name.startswith("Knee_Rocker_"):
        return Finish("cbc9c5",.331,.74,.076,.005,.218,.055,.27)
    if "Hinge_Shaft" in name or "Flange_Screw" in name:
        return Finish("b1b3b5",.28,.935,.054,.004,.19,.07,.48)
    if "Rotor_Cup" in name or "Motor_Rotor" in name:
        return Finish("292a2d",.234,.7,.065,.005,.25,.146,.25)
    if "Thigh_Carrier" in name:
        return Finish("c6c5bc",.372,.65,.098,.01,.27,.086,.16)
    if key in CMF:
        return CMF[key]
    q=item["cmf"]
    return Finish(q["hex"].lstrip("#"),float(q["roughness"]),float(q["metalness"]))
