from pathlib import Path
import sys
import json
import bpy
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'blender'))
import beni_rig as riglib

work = root / 'deliveries/video1_frames/presentation'
work.mkdir(exist_ok=True, parents=True)
riglib.REPO_ROOT = str(root)
riglib.FREECAD_GLB = str(root / 'web/assets/models/beni_full.glb')
riglib.OPEN_BENI_MESH_DIR = str(root / 'reference/repos/Open-Beni/assets/beni_base/meshes')
riglib.OPEN_BENI_TEX_DIR = str(Path(riglib.OPEN_BENI_MESH_DIR).parent / 'textures')
riglib.clear_scene()
rig = riglib.build_kinematic_rig()
parts = riglib.import_freecad_internals(rig)
shells = riglib.attach_open_beni_meshes(rig, emission_strength=0.0)
for tag, obj in shells.items():
    if tag in ('LW','RW'):
        bpy.data.objects.remove(obj, do_unlink=True)
    else:
        parts['skin_'+tag] = obj
bpy.context.view_layer.update()
index = {}
buffers = {}
lookup = {o.name:k for k,o in rig.items()}
catalog = json.loads((root/'web/assets/models/parts_manifest.json').read_text(encoding='utf8'))
assert set(p['id'] for p in catalog['parts']) == set(parts)-set(k for k in parts if k.startswith('skin_'))
for tag,obj in parts.items():
    me = obj.data
    if not tag.startswith('skin_'):
        me.set_sharp_from_angle(angle=0.67)
    me.calc_loop_triangles()
    def get(block,key,typecode,n):
        a = np.empty(len(block)*n, dtype=typecode)
        block.foreach_get(key,a)
        return a.reshape(-1,n)
    v = get(me.vertices,'co','f',3)*1000
    tri = get(me.loop_triangles,'loops','i',3).reshape(-1)
    ids = get(me.loops,'vertex_index','i',1).ravel()
    norms = get(me.corner_normals,'vector','f',3)
    uv = get(me.uv_layers.active.data,'uv','f',2) if me.uv_layers.active else np.zeros((len(ids),2),'f')
    buffers[tag] = np.hstack((v[ids],norms,uv))[tri]
    index[tag] = dict(parent=lookup[obj.parent.name],lo=v.min(0).tolist(),hi=v.max(0).tolist(),tri=len(tri)//3)
    obj.name = tag
np.savez(work/'surface.npz',**buffers)
(work/'surface.json').write_text(json.dumps(index, indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(work/'source.blend'), compress=True)
print('SURFACES',len(index),sum(x['tri'] for x in index.values()))
