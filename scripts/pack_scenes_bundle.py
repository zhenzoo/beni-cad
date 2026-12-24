"""
Pack all 5 FreeCAD official scenes + 4 articulated FreeCAD actors + street colliders
into a single offline JS bundle (web/assets/models/scenes_bundle.js) so index.html works 100% via file://.
"""
import os
import json
import struct
import base64

MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "assets", "models")

SCENE_FILES = {
    "street": "scene_street.glb",
    "coastal": "scene_coastal_skate.glb",
    "park": "scene_park_run.glb",
    "court": "scene_court.glb",
    "dance": "scene_dance.glb",
}

ACTOR_FILES = {
    "skater": "actor_skater.glb",
    "runner": "actor_runner.glb",
    "player": "actor_player.glb",
    "dancer": "actor_dancer.glb",
}


def inspect_glb(filename):
    path = os.path.join(MODELS_DIR, filename)
    b = open(path, "rb").read()
    clen, _ = struct.unpack("<I4s", b[12:20])
    g = json.loads(b[20:20 + clen].decode("utf-8"))
    nodes = [n.get("name", "") for n in g.get("nodes", [])]
    meshes = len(g.get("meshes", []))
    print(f"  {filename:26s} | {len(b)/1024:7.1f} KB | meshes={meshes:2d} | nodes={len(nodes):2d} | sample={nodes[:5]}")
    assert meshes > 0, f"{filename} has 0 meshes!"
    return b


def main():
    print("=== Inspecting FreeCAD Scene & Actor GLBs ===")
    scene_b64 = {}
    for k, fn in SCENE_FILES.items():
        scene_b64[k] = base64.b64encode(inspect_glb(fn)).decode("ascii")

    actor_b64 = {}
    for k, fn in ACTOR_FILES.items():
        actor_b64[k] = base64.b64encode(inspect_glb(fn)).decode("ascii")

    colliders = json.load(open(os.path.join(MODELS_DIR, "scene_street_colliders.json"), encoding="utf-8"))

    out_path = os.path.join(MODELS_DIR, "scenes_bundle.js")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("window.SCENE_STREET_COLLIDERS = ")
        json.dump(colliders, f, ensure_ascii=False)
        f.write(";\nwindow.SCENES_GLB_B64 = ")
        json.dump(scene_b64, f, ensure_ascii=False)
        f.write(";\nwindow.ACTORS_GLB_B64 = ")
        json.dump(actor_b64, f, ensure_ascii=False)
        f.write(";\n")

    print(f"PACKED_SCENES_BUNDLE_OK: {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
