"""Builds the shareable car: one mesh per part, ordinary named materials, no badge.
   blender -b --factory-startup --python source/build.py -- 0.0038 models/altroz.blend
   blender -b --factory-startup --python source/build.py -- 0.006  models/altroz.glb
Add the word light for a much smaller file. The first number is the size of the body's mesh cells in metres."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car2
from car2 import *
a = sys.argv[sys.argv.index('--') + 1:]; h = float(a[0]); outs = [os.path.abspath(x) for x in a[1:] if x != 'light']

bpy.ops.wm.read_factory_settings(use_empty=True)
car2.badge = lambda *k, **q: None      # the maker's logo is a trademark, so it is left out
car2.curtains = lambda: None           # these belong to one owner's car


def glass(n, c, alpha):
    m = mat(n, c, .02, 0, 0); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Alpha'].default_value = alpha
    m.surface_render_method = 'BLENDED'; return m


# painted in this order: a later one covers an earlier one
PAINT = [('Paint', (GREY, .34, .55, 1.)), ('Black satin', ((.010, .010, .011), .42)), ('Black gloss', ((.0035, .0035, .004), .13)),
         ('Trim grey', ((.018, .019, .021), .42)), ('Silver trim', ((.50, .51, .53), .28, 1.)), ('Gaps', ((.0015, .0015, .002), .9)),
         ('Grille', ((.010, .010, .011), .25, 0, .3)), ('Lamp housing', ((.016, .017, .019), .22, .6)), ('Chrome', ((.72, .73, .75), .07, 1.)),
         ('Tail lamp red', ((.25, .0025, .005), .13, .1, .6)), ('Reflector red', ((.36, .004, .007), .14, .1, .6)), ('Tail lamp clear', ((.62, .63, .66), .14, .6))]


def paint(p, q):
    """Which material each face of the body gets, from the same masks the renders use."""
    c = p[q].mean(1); x, y, z = c.T; A = np.abs(y); k = np.zeros(len(c), np.int32); name = [n for n, _ in PAINT] + ['Glass', 'Dark glass']; ix = name.index
    soft = max(1, round(h * 400))
    def m(n, thin=False):   # thin lines are widened to about one mesh cell, or they would break up into dashes
        w = x < 1.02 if n[0] == 'f' else x > 3.35 if n[0] == 'r' else A > .42; u = A + x if n[0] == 'f' else A + 3.99 - x if n[0] == 'r' else x
        o = np.zeros(len(c), bool); o[w] = at(n, u[w], z[w], soft if thin else 0) > (.20 if thin else .5); return o
    def put(to, *w):
        for v in w: k[v] = ix(to)
    put('Black satin', z < .205); put('Black gloss', m('fblack'), m('sblack'), m('rblack')); put('Black satin', m('fmouth')); put('Trim grey', m('fcorner')); put('Black satin', m('rdiff'))
    put('Trim grey', m('rguard')); put('Silver trim', m('rsilver')); put('Trim grey', m('fwing')); put('Gaps', m('sgap', True), m('rgap', True), m('fgap', True)); gr = m('fgrille'); put('Gaps', gr); put('Grille', gr & m('fhex'))
    put('Lamp housing', m('flamp'), m('ffog')); put('Chrome', m('fchrome')); put('Silver trim', m('schrome')); put('Black gloss', m('rlamp')); put('Tail lamp red', m('rred')); put('Reflector red', m('rrefl')); put('Tail lamp clear', m('rwhite'))
    C = body.C; s = (C['wx1'] - C['wx0']) / (C['wz1'] - C['wz0']); f = (x < 1.80) & (x > .80) & ((z > 1.046) | (np.abs(x - (s * z + C['wx0'] - s * C['wz0'])) < .040)); r = x > 3.40
    bx = lambda z0, z1, g, d, w: w & (z > z0) & (z < z1) & (A < g * z + d)
    put('Black gloss', bx(.985, 1.424, -.44, 1.185, f)); put('Black satin', bx(.985, 1.043, -.44, 1.185, f)); put('Glass', bx(1.066, 1.402, -.44, 1.158, f)); put('Black gloss', bx(1.10, 1.40, -.42, 1.142, r)); put('Dark glass', bx(1.128, 1.366, -.46, 1.120, r), m('sglass'))
    return k


def straighten(p, q, k, times=6):
    """Smooths the steps where two materials meet, along the line between them."""
    e = np.sort(np.stack([q, np.roll(q, -1, 1)], -1).reshape(-1, 2), 1); f = np.repeat(np.arange(len(q)), 4); o = np.lexsort((e[:, 1], e[:, 0])); e, f = e[o], f[o]
    same = (e[1:] == e[:-1]).all(1); i = np.nonzero(same & (k[f[1:]] != k[f[:-1]]))[0]; b = e[i]; n = np.bincount(b.ravel(), minlength=len(p)); two = n == 2
    for _ in range(times):
        t = np.zeros_like(p); np.add.at(t, b[:, 0], p[b[:, 1]]); np.add.at(t, b[:, 1], p[b[:, 0]]); p = p.copy(); p[two] = .5 * p[two] + .25 * t[two]
    return p


p, q, N = fine(h, full); k = paint(p, q); p = straighten(p, q, k)
o = surf('Body', p, q, N)
for u in list(o.data.uv_layers)[1:]: o.data.uv_layers.remove(u)
for n, v in PAINT: o.data.materials.append(mat(n, *v))
o.data.materials.append(glass('Glass', (.55, .60, .59), .22)); o.data.materials.append(glass('Dark glass', (.02, .022, .024), .55)); o.data.polygons.foreach_set('material_index', k); o.data.update()
# clear covers over the lamps, following the uncut body
p, q, N = fine(.011, body.field); c = p[q].mean(1); s_ = np.abs(c[:, 1]) + c[:, 0]
keep = ((c[:, 0] < 1.02) & (np.maximum(at('flamp', s_, c[:, 2]), at('ffog', s_, c[:, 2])) > .5)) | ((c[:, 0] > 3.36) & (at('rlamp', np.abs(c[:, 1]) + 3.99 - c[:, 0], c[:, 2]) > .5))
ids, inv = np.unique(q[keep], return_inverse=True); L = surf('Lamp covers', p[ids], inv.reshape(-1, 4), N[ids]); L.data.materials.append(glass('Lamp cover', (.95, .96, .97), .10))
parts2(False)

# modifiers applied, text turned into meshes, and equal materials merged
bpy.ops.object.select_all(action='DESELECT'); keepers = {'Body', 'Lamp covers'}
for x in list(bpy.data.objects):
    if x.type in ('MESH', 'FONT', 'CURVE') and x.name not in keepers: x.select_set(True); bpy.context.view_layer.objects.active = x
bpy.ops.object.convert(target='MESH')
seen = {}
for x in bpy.data.objects:
    if x.type != 'MESH': continue
    for sl in x.material_slots:
        m = sl.material; b = m.node_tree.nodes.get('Principled BSDF') if m and m.node_tree else None; base = m.name.split('.')[0]
        if b is None: # special render materials become plain ones
            seen.setdefault(base, glass('Projector lens', (.8, .85, .9), .3) if base == 'ball' else mat('Lamp honeycomb', (.8, .81, .84), .15, 1.)); sl.material = seen[base]
        else: sl.material = seen.setdefault(base, m)
nice = dict(tyre='Tyre', dark='Underside', steelrim='Wheel silver', cap='Wheel cap', nut='Wheel nuts', leather='Seats', plastic='Dashboard', cream='Door panels', belt='Belts', satin='Satin trim', screen='Screen', mirror='Mirror housing', mglass='Mirror glass', handle='Door handles', platetext='Plate letters', plate='Number plate', frame='Plate frame', wing='Spoiler sides', flap='Mud flaps', stop='Third brake light', beam='Headlight bulb', led='Running light', amber='Turn signal', bezel='Lamp chrome', ribbed='Lamp reflector', lampdark='Lamp black', chrome='Lettering', rep='Side repeater', sat='Wipers and aerial', sens='Parking sensors', honey='Lamp honeycomb', steel='Brake disc')
for m in bpy.data.materials:
    if m.name.split('.')[0] in nice and m.users: m.name = nice[m.name.split('.')[0]]
# fewer, tidier objects: four wheels, the cabin, the lamps and the rest
cabin_ = {'Seats', 'Dashboard', 'Door panels', 'Belts', 'Satin trim', 'Screen'}; lamp_ = {'Lamp chrome', 'Lamp reflector', 'Lamp black', 'Headlight bulb', 'Running light', 'Turn signal', 'Projector lens', 'Lamp honeycomb'}; G = {}
for x in list(bpy.data.objects):
    if x.type != 'MESH' or x.name in keepers: continue
    m = x.material_slots[0].material.name if x.material_slots else ''; w = x.parent.location if x.parent else None
    G.setdefault(('Wheel ' + ('front ' if w[0] < 2 else 'rear ') + ('left' if w[1] > 0 else 'right')) if w else 'Cabin' if m in cabin_ else 'Lamps' if m in lamp_ else 'Number plates' if m.startswith(('Plate', 'Number')) else 'Details', []).append(x)
for n, l in G.items():
    bpy.ops.object.select_all(action='DESELECT')
    for x in l: x.data = x.data.copy(); mw = x.matrix_world.copy(); x.parent = None; x.matrix_world = mw; x.select_set(True)
    bpy.context.view_layer.objects.active = l[0]; bpy.ops.object.join(); j = bpy.context.object; j.name = j.data.name = n; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if n.startswith('Wheel'): bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')   # so the wheels can turn
for x in list(bpy.data.objects):
    if x.type == 'EMPTY': bpy.data.objects.remove(x)
if 'light' in a:   # far fewer faces, for games and web pages
    for n, r in (('Body', .30), ('Lamps', .3), ('Details', .35), ('Lamp covers', .5)) + tuple((x.name, .3) for x in bpy.data.objects if x.name.startswith('Wheel')):
        x = bpy.data.objects[n]; d = x.modifiers.new('d', 'DECIMATE'); d.ratio = r; bpy.context.view_layer.objects.active = x; bpy.ops.object.modifier_apply(modifier='d')
        if n == 'Body':   # smooth shading again, taken from the exact shape and not from the coarse faces
            d = x.data; v = np.empty(len(d.vertices) * 3, np.float32); d.vertices.foreach_get('co', v); v = v.reshape(-1, 3).astype(float); g = np.empty_like(v)
            for i in range(3): e = np.zeros(3); e[i] = .004; g[:, i] = full(*(v + e).T) - full(*(v - e).T)
            d.normals_split_custom_set_from_vertices((g / np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]).astype(np.float32))
root = bpy.data.objects.new('Altroz', None); bpy.context.collection.objects.link(root)
for x in bpy.data.objects:
    if x is not root: x.parent = root
root.location.x = -(body.AX[0] + body.AX[1]) / 2   # centred between the axles, standing on the ground
bpy.context.scene.unit_settings.system = 'METRIC'
for _ in range(3): bpy.data.orphans_purge(do_recursive=True)
print('FACES', {x.name: len(x.data.polygons) for x in bpy.data.objects if x.type == 'MESH'}); print('MATERIALS', sorted(m.name for m in bpy.data.materials))
for f in outs:
    if f.endswith('.blend'): bpy.ops.wm.save_as_mainfile(filepath=f, compress=True, relative_remap=False)
    elif f.endswith('.glb'): bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_apply=True, export_copyright='Tata Altroz 3D model by anjalafghan, CC BY 4.0')
    print('SAVED', os.path.basename(f), round(os.path.getsize(f) / 1e6, 1), 'MB')
