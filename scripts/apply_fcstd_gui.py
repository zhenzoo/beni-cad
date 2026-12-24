import json
import os
import shutil
import struct
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_FCSTD = os.path.join(ROOT, "cad", "beni_assembly.FCStd")
DEFAULT_MANIFEST = os.path.join(ROOT, "web", "assets", "models", "parts_manifest.json")
DEFAULT_UUID = b"7f9fd73b-50c9-41d8-b7b2-575a030c1eeb"


def pack_rgba_u32(r, g, b, a=255):
    """FreeCAD App::Color::getPackedValue(): (r<<24)|(g<<16)|(b<<8)|a."""
    return ((int(r) & 255) << 24) | ((int(g) & 255) << 16) | ((int(b) & 255) << 8) | (int(a) & 255)


def hex_to_rgb255(h):
    h = (h or "#cfd5dc").lstrip("#")
    if len(h) != 6:
        return (207, 213, 220)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def pack_shape_appearance_v3(r, g, b, shininess=0.65, transparency=0.0, emissive=(0, 0, 0)):
    """Pack a 1-entry FreeCAD 1.1 PropertyMaterialList (version 3, 76 bytes)."""
    amb = pack_rgba_u32(max(20, r // 3), max(20, g // 3), max(20, b // 3), 255)
    dif = pack_rgba_u32(r, g, b, 255)
    spc = pack_rgba_u32(140, 140, 140, 255)
    emi = pack_rgba_u32(emissive[0], emissive[1], emissive[2], 255)
    return struct.pack(
        "<IIIIIffIII",
        1,
        amb,
        dif,
        spc,
        emi,
        float(shininess),
        float(transparency),
        0,
        0,
        len(DEFAULT_UUID),
    ) + DEFAULT_UUID


def inject_gui_document(fcstd_path=DEFAULT_FCSTD, manifest_path=DEFAULT_MANIFEST):
    cmf_map = {}
    if manifest_path and os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("parts", []):
            cmf_map[item["id"]] = item

    with zipfile.ZipFile(fcstd_path, "r") as zin:
        doc_xml_bytes = zin.read("Document.xml")
        existing_entries = ["Document.xml"]+[name for name in zin.namelist() if name not in ("Document.xml","GuiDocument.xml") and not name.startswith("ShapeAppearance")]

    doc_root = ET.fromstring(doc_xml_bytes.decode("utf-8", errors="replace"))
    objects = [
        (o.attrib["name"], o.attrib["type"])
        for o in doc_root.findall(".//Objects/Object")
        if "name" in o.attrib and "type" in o.attrib
    ]

    vp_blocks = []
    appearance_blobs = {}
    app_idx = 0
    vis_true_real = 0
    vis_false_helper = 0

    for rank, (name, obj_type) in enumerate(objects, start=1):
        nm_esc = escape(name)
        if obj_type == "App::Part":
            vis_true_real += 1
            expanded = "1" if name == "Beni_Root" else "0"
            vp_blocks.append(f"""        <ViewProvider name="{nm_esc}" expanded="{expanded}" treeRank="{rank}" Extensions="True">
            <Extensions Count="1">
                <Extension type="Gui::ViewProviderOriginGroupExtension" name="ViewProviderOriginGroupExtension">
                </Extension>
            </Extensions>
            <Properties Count="5" TransientCount="0">
                <Property name="DisplayMode" type="App::PropertyEnumeration" status="1">
                    <Integer value="0"/>
                </Property>
                <Property name="OnTopWhenSelected" type="App::PropertyEnumeration" status="1">
                    <Integer value="0"/>
                </Property>
                <Property name="SelectionStyle" type="App::PropertyEnumeration" status="1">
                    <Integer value="0"/>
                </Property>
                <Property name="ShowInTree" type="App::PropertyBool" status="1">
                    <Bool value="true"/>
                </Property>
                <Property name="Visibility" type="App::PropertyBool" status="1">
                    <Bool value="true"/>
                </Property>
            </Properties>
        </ViewProvider>""")
        elif obj_type in ("App::Origin", "App::Line", "App::Plane", "App::Point"):
            vis_false_helper += 1
            ext_xml = ""
            ext_attr = ""
            if obj_type == "App::Origin":
                ext_attr = ' Extensions="True"'
                ext_xml = """
            <Extensions Count="1">
                <Extension type="Gui::ViewProviderGeoFeatureGroupExtension" name="ViewProviderGeoFeatureGroupExtension">
                </Extension>
            </Extensions>"""
            vp_blocks.append(f"""        <ViewProvider name="{nm_esc}" expanded="0" treeRank="{rank}"{ext_attr}>{ext_xml}
            <Properties Count="3" TransientCount="0">
                <Property name="DisplayMode" type="App::PropertyEnumeration" status="1">
                    <Integer value="0"/>
                </Property>
                <Property name="ShowInTree" type="App::PropertyBool" status="1">
                    <Bool value="true"/>
                </Property>
                <Property name="Visibility" type="App::PropertyBool" status="1">
                    <Bool value="false"/>
                </Property>
            </Properties>
        </ViewProvider>""")
        else:
            info = cmf_map.get(name, {})
            visible = info.get("display_default", not name.startswith("Wheel_OffRoad_"))
            vis_true_real += int(visible)
            eye = "true" if visible else "false"
            mode = 1 if obj_type=="Part::Feature" else 0
            cmf = info.get("cmf", {})
            r, g, b = hex_to_rgb255(cmf.get("hex"))
            mat_key = info.get("material_key", "")
            trans_pct = 45 if mat_key in ("OPTICAL_GLASS", "COVER_GLASS", "IR_CUT", "LED_CAP") else 0
            emi = hex_to_rgb255(cmf.get("emissive")) if cmf.get("emissive") else (0, 0, 0)
            shin = max(0.15, min(0.95, 1.0 - float(cmf.get("roughness", 0.45)) * 0.7))

            app_file = "ShapeAppearance" if app_idx == 0 else f"ShapeAppearance{app_idx}"
            app_idx += 1
            appearance_blobs[app_file] = pack_shape_appearance_v3(
                r, g, b, shininess=shin, transparency=trans_pct / 100.0, emissive=emi
            )
            line_col = pack_rgba_u32(35, 40, 48, 255)
            vp_blocks.append(f"""        <ViewProvider name="{nm_esc}" expanded="0" treeRank="{rank}">
            <Properties Count="11" TransientCount="0">
                <Property name="AngularDeflection" type="App::PropertyAngle" status="1">
                    <Float value="28.5"/>
                </Property>
                <Property name="BoundingBox" type="App::PropertyBool" status="1">
                    <Bool value="false"/>
                </Property>
                <Property name="Deviation" type="App::PropertyFloatConstraint" status="1">
                    <Float value="0.2"/>
                </Property>
                <Property name="DisplayMode" type="App::PropertyEnumeration" status="1">
                    <Integer value="{mode}"/>
                </Property>
                <Property name="Lighting" type="App::PropertyEnumeration" status="1">
                    <Integer value="1"/>
                </Property>
                <Property name="LineColor" type="App::PropertyColor" status="1">
                    <PropertyColor value="{line_col}"/>
                </Property>
                <Property name="LineWidth" type="App::PropertyFloatConstraint" status="1">
                    <Float value="1.0"/>
                </Property>
                <Property name="Selectable" type="App::PropertyBool" status="1">
                    <Bool value="true"/>
                </Property>
                <Property name="ShapeAppearance" type="App::PropertyMaterialList" status="1">
                    <MaterialList file="{app_file}" version="3"/>
                </Property>
                <Property name="ShowInTree" type="App::PropertyBool" status="1">
                    <Bool value="true"/>
                </Property>
                <Property name="Transparency" type="App::PropertyPercent" status="1">
                    <Integer value="{trans_pct}"/>
                </Property>
                <Property name="Visibility" type="App::PropertyBool" status="1">
                    <Bool value="{eye}"/>
                </Property>
            </Properties>
        </ViewProvider>""")

    view = data.get("cad_camera",{}) if cmf_map else {}
    pos = view.get("position","320 -360 280")
    rot = view.get("orientation","0.742906 0.307722 0.594473 1.21712")
    size = view.get("height",340)
    gui_xml = (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        "<Document SchemaVersion=\"1\" HasExpansion=\"1\">\n"
        "    <Expand />\n"
        f"    <ViewProviderData Count=\"{len(vp_blocks)}\">\n"
        + "\n".join(vp_blocks).replace('<Properties Count="11" TransientCount="0">', '<Properties Count="12" TransientCount="0">')
        + "\n    </ViewProviderData>\n"
        f"    <Camera settings=\"OrthographicCamera {{&#10;  viewportMapping ADJUST_CAMERA&#10;  position {pos}&#10;  orientation {rot}&#10;  nearDistance 10&#10;  farDistance 2000&#10;  aspectRatio 1&#10;  focalDistance 520&#10;  height {size}&#10;}}&#10;\"/>\n"
        "</Document>\n"
    )
    ET.fromstring(gui_xml)

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".FCStd", dir=os.path.dirname(fcstd_path))
    os.close(tmp_fd)
    try:
        with zipfile.ZipFile(fcstd_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as zout:
            for k in existing_entries:
                with zin.open(k) as fp,zout.open(k,"w") as dst:
                    shutil.copyfileobj(fp,dst,1048576)
            zout.writestr("GuiDocument.xml", gui_xml.encode("utf-8"))
            for k, v in appearance_blobs.items():
                zout.writestr(k, v)
        os.replace(tmp_path, fcstd_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return {
        "fcstd": fcstd_path,
        "total_viewproviders": len(vp_blocks),
        "visible_real_objects": vis_true_real,
        "hidden_helper_objects": vis_false_helper,
        "colored_parts": len(appearance_blobs),
    }


if __name__ == "__main__":
    res = inject_gui_document()
    print("INJECT_GUI_OK=" + json.dumps(res, ensure_ascii=False))
