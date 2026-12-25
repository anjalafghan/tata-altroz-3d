"""Pictures of a finished model file, in a plain studio.
   blender -b --factory-startup --python source/preview.py -- models/altroz.glb images 1600"""
import bpy, sys, math, os
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]; src, out, w = os.path.abspath(a[0]), os.path.abspath(a[1]), int(a[2]); only = a[3:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src); S = bpy.context.scene
S.render.engine = 'CYCLES'; import addon_utils; addon_utils.enable('cycles'); p = bpy.context.preferences.addons['cycles'].preferences
for t in ('METAL', 'OPTIX', 'CUDA', 'HIP'):
    try: p.compute_device_type = t; p.get_devices(); S.cycles.device = 'GPU'; [setattr(d, 'use', True) for d in p.devices]; break
    except TypeError: pass
S.cycles.samples = 64; S.cycles.use_denoising = True; S.render.resolution_x, S.render.resolution_y = w, int(w * .5625); S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs[0].default_value = (.55, .60, .66, 1); W.node_tree.nodes['Background'].inputs[1].default_value = .55
bpy.ops.mesh.primitive_plane_add(size=4000); m = bpy.data.materials.new('floor'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.30, .31, .33, 1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .55; bpy.context.object.data.materials.append(m)
def lamp(at, size, power):
    l = bpy.data.lights.new('a', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = power; o = bpy.data.objects.new('a', l); o.location = at; o.rotation_euler = (Vector((0, 0, .6)) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); S.collection.objects.link(o)
lamp((0, 0, 6), (7, 3), 520); lamp((-6, 5, 3), (5, 2.5), 380); lamp((-5, -6, 2.5), (5, 2), 260); lamp((7, 2, 3.5), (4, 2.5), 320)
c = bpy.data.cameras.new('c'); c.lens = 60; C = bpy.data.objects.new('c', c); S.collection.objects.link(C); S.camera = C
for n, deg, far, up in (('front', 35, 8.6, 1.25), ('side', 90, 9.4, 1.0), ('back', 145, 8.6, 1.45), ('nose', 0, 7.6, 1.0)):
    if only and n not in only: continue
    t = math.radians(180 - deg); C.location = (far * math.cos(t), far * math.sin(t), up); C.rotation_euler = (Vector((0, 0, .68)) - C.location).to_track_quat('-Z', 'Y').to_euler(); S.render.filepath = f'{out}/{n}.png'; bpy.ops.render.render(write_still=True); print('PICTURE', n)
