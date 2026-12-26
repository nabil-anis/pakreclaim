"""Rooftop solar at sunrise. usage: python tools/solar.py OUT.png WIDTH SPP"""
import bpy, math, sys
import numpy as np
from mathutils import Vector
out, w, spp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); rng = np.random.default_rng(3)
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene
S.render.engine = 'CYCLES'; S.cycles.samples = spp; S.cycles.use_denoising = True; S.cycles.max_bounces = 5
S.render.resolution_x, S.render.resolution_y = w, int(w * .5625)
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.view_settings.exposure = float(sys.argv[4]) if len(sys.argv) > 4 else -3.2
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; nt = W.node_tree
sky = nt.nodes.new('ShaderNodeTexSky'); sky.sun_elevation = math.radians(4.5); sky.sun_rotation = math.radians(-16); sky.sun_size = math.radians(1.1)
for k, v in (('aerosol_density', 2.2), ('dust_density', 2.2), ('altitude', 60)):
    if hasattr(sky, k): setattr(sky, k, v)
nt.links.new(sky.outputs[0], nt.nodes['Background'].inputs[0])


def mat(name, col, rough, metal=0, coat=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal; p.inputs['Coat Weight'].default_value = coat; p.inputs['Coat Roughness'].default_value = .03
    return m, p


def obj(name, v, f, m, uv=None):
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(m)
    if uv:
        l = me.uv_layers.new()
        for i, c in enumerate(uv): l.data[i].uv = c
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o); return o


# monocrystalline half-cut panel, drawn as a texture
H, V = 1320, 720; px = np.zeros((V, H, 4), np.float32); px[...] = (.008, .012, .024, 1)
cw, ch = H // 12, V // 6
yy, xx = np.mgrid[0:V, 0:H]; cx, cy = xx % cw, yy % ch
gap = (cx < 3) | (cy < 3); px[gap, :3] = .16
corner = (np.minimum(cx, cw - cx) + np.minimum(cy, ch - cy)) < 13; px[corner, :3] = .16
tint = rng.uniform(.8, 1.25, (6, 12)).repeat(ch, 0).repeat(cw, 1)[:V, :H]; px[~(gap | corner), :3] *= tint[~(gap | corner)][:, None]
bus = np.min([np.abs(cy - ch * (i + .5) / 9) for i in range(9)], 0) < .9; px[bus & ~gap, :3] = .11
im = bpy.data.images.new('cells', H, V, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(px.ravel()); im.pack()
glass, p = mat('glass', (0, 0, 0), .12, 0, 1); t = glass.node_tree.nodes.new('ShaderNodeTexImage'); t.image = im
glass.node_tree.links.new(t.outputs[0], p.inputs['Base Color'])
frame, _ = mat('frame', (.62, .64, .66), .32, 1)
A, B, G = 2.1, 1.14, .025
qv = [(0, 0, 0), (A, 0, 0), (A, B, 0), (0, B, 0)]
cell = obj('cell', [(x + (G if x == 0 else -G), y + (G if y == 0 else -G), .036) for x, y, _ in qv], [(0, 1, 2, 3)], glass, [(0, 0), (1, 0), (1, 1), (0, 1)])
bpy.ops.mesh.primitive_cube_add(size=1, location=(A / 2, B / 2, .015)); fr = bpy.context.active_object; fr.scale = (A, B, .04); fr.data.materials.append(frame)
b = fr.modifiers.new('b', 'BEVEL'); b.width = .004
tilt = math.radians(11)
for r in range(26):
    for tier in range(2):
        for c in range(-15, 16):
            if c in (-6, 5): continue                     # service walkways
            o0 = Vector((c * 2.13, r * 3.35 + tier * 1.16 * math.cos(tilt), .22 + tier * 1.16 * math.sin(tilt)))
            wob = tilt + rng.normal(0, .002)
            for src in (cell, fr):
                o = bpy.data.objects.new('p', src.data); S.collection.objects.link(o)
                o.rotation_euler.x = wob
                if src is fr:
                    o.scale = fr.scale; m = o.modifiers.new('b', 'BEVEL'); m.width = .004
                    o.location = o0 + Vector((A / 2, B / 2 * math.cos(tilt) - .015 * math.sin(tilt), B / 2 * math.sin(tilt) + .008 * math.cos(tilt)))
                else: o.location = o0
for o in (cell, fr): o.hide_render = True
rail, _ = mat('rail', (.7, .7, .7), .35, 1)
# trapezoidal metal roof
xs = []; zs = []
for k in range(-170, 171):
    for dx, z in ((0, 0), (.13, 0), (.155, .035), (.195, .035), (.22, 0)): xs.append(k * .22 + dx * .999); zs.append(z)
n = len(xs); v = [(x, y, z) for y in (-14, 92) for x, z in zip(xs, zs)]
roof, rp = mat('roof', (.52, .55, .54), .42, .55); obj('roof', v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], roof)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 92.2, .1)); q = bpy.context.active_object; q.scale = (76, .3, .8); q.data.materials.append(roof)
# dry plain and low hills beyond
g, _ = mat('ground', (.20, .145, .09), .95); obj('ground', [(-4000, -200, -11), (4000, -200, -11), (4000, 6000, -11), (-4000, 6000, -11)], [(0, 1, 2, 3)], g)
for d, h, sd in ((2600, 120, 1), (3600, 210, 2)):
    x = np.linspace(-4000, 4000, 400); y = sum(np.sin(x / 400 * f + sd * f * 1.7) / f for f in (1, 2.3, 4.1, 8.7, 17)); y = (y - y.min()) / np.ptp(y) * h
    v = [(a, d, -12) for a in x] + [(a, d + 400, b - 10) for a, b in zip(x, y)]
    obj('hill', v, [(i, i + 1, 400 + i + 1, 400 + i) for i in range(399)], g)
vol, vp = mat('sheds', (.5, .5, .48), .7)
for _ in range(0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(rng.uniform(-600, 600), rng.uniform(500, 1600), -8)); q = bpy.context.active_object
    q.scale = (rng.uniform(20, 60), rng.uniform(20, 50), rng.uniform(5, 11)); q.data.materials.append(vol)
cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); S.collection.objects.link(cam); S.camera = cam
cd.lens = 27; cd.clip_end = 9000; cam.location = (4.6, -5.2, 3.3); cam.rotation_euler = (Vector((-3.5, 22, .9)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
S.render.filepath = out; bpy.ops.render.render(write_still=True)
