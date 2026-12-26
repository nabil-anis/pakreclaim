"""Path-traced scroll sequence: worn tyre -> granules -> folded reclaim sheet.
usage: python tools/render.py OUT SCALE SPP FRAME [FRAME ...]      (frames 0..143)"""
import bpy, math, sys, os, time
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

OUT, SCALE, SPP = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
FRAMES = [int(f) for f in sys.argv[4:]]
FONT = os.environ.get('TYRE_FONT', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
A, B, C, D = 36, 92, 104, 143          # tyre until A, granulating until B, heap until C, sheet by D
rng = np.random.default_rng(4)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = 'CYCLES'
S.cycles.device = 'CPU'; S.cycles.samples = SPP; S.cycles.use_denoising = True
S.cycles.max_bounces = 4; S.cycles.transparent_max_bounces = 96
S.cycles.use_adaptive_sampling = True; S.cycles.adaptive_threshold = .03
S.render.film_transparent = True; S.render.use_persistent_data = True
S.render.resolution_x, S.render.resolution_y = int(1280 * SCALE), int(1080 * SCALE)
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.view_settings.exposure = 0
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True
W.node_tree.nodes['Background'].inputs[0].default_value = (.86, .93, 1, 1)
W.node_tree.nodes['Background'].inputs[1].default_value = .42


def mesh(name, v, f, mat=None, sm=True):
    me = bpy.data.meshes.new(name)
    v, f = np.asarray(v, np.float32), np.asarray(f, np.int32)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel())
    me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel())
    me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(len(f), dtype=np.int32) * f.shape[1])
    me.polygons.foreach_set('use_smooth', np.full(len(f), sm))
    me.update(calc_edges=True); me.validate()
    ob = bpy.data.objects.new(name, me); S.collection.objects.link(ob)
    if mat: me.materials.append(mat)
    return ob


def grid_faces(nu, nv, wrap_u=False, wrap_v=False):
    i, j = np.meshgrid(np.arange(nu if wrap_u else nu - 1), np.arange(nv if wrap_v else nv - 1), indexing='ij')
    i, j = i.ravel(), j.ravel(); i2, j2 = (i + 1) % nu, (j + 1) % nv
    return np.stack([i * nv + j, i2 * nv + j, i2 * nv + j2, i * nv + j2], 1)


# ---------------------------------------------------------------- materials
def rubber(name, base, rough, dust=0., mask=False, grain=260., bump=.25):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links
    p = N['Principled BSDF']; tc = N.new('ShaderNodeTexCoord')
    def noise(scale, detail=6, rgh=.6):
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rgh; L.new(tc.outputs['Object'], n.inputs['Vector']); return n
    big, fine = noise(3.2, 9, .68), noise(grain, 3)
    r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .42; r.color_ramp.elements[1].position = .72
    r.color_ramp.elements[0].color = (*base, 1)
    r.color_ramp.elements[1].color = tuple(b * (1 - dust) + d * dust for b, d in zip(base, (.10, .088, .072))) + (1,)
    L.new(big.outputs[0], r.inputs[0]); col = r.outputs[0]
    if dust:                                         # road dust settles in the recesses
        at = N.new('ShaderNodeAttribute'); at.attribute_name = 'cav'
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['B'].default_value = (.075, .064, .05, 1)
        L.new(at.outputs['Fac'], mx.inputs['Factor']); L.new(col, mx.inputs['A']); col = mx.outputs['Result']
    L.new(col, p.inputs['Base Color'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = rough - .1; mr.inputs['To Max'].default_value = rough + .14
    L.new(big.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], p.inputs['Roughness'])
    b = N.new('ShaderNodeBump'); b.inputs['Strength'].default_value = bump; b.inputs['Distance'].default_value = .004
    L.new(fine.outputs[0], b.inputs['Height']); L.new(b.outputs[0], p.inputs['Normal'])
    val = None
    if mask:                                         # crumbling edge: visible where (z + noise) < Value
        geo = N.new('ShaderNodeNewGeometry'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], sep.inputs[0])
        n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 9; n2.inputs['Detail'].default_value = 8
        n2.inputs['Roughness'].default_value = .75; L.new(geo.outputs['Position'], n2.inputs['Vector'])
        def math_(op, a, c):
            q = N.new('ShaderNodeMath'); q.operation = op
            for k, s in enumerate((a, c)):
                if isinstance(s, (int, float)): q.inputs[k].default_value = s
                else: L.new(s, q.inputs[k])
            return q.outputs[0]
        val = N.new('ShaderNodeValue')
        h = math_('ADD', sep.outputs['Z'], math_('MULTIPLY', math_('SUBTRACT', n2.outputs[0], .5), .75))
        L.new(math_('LESS_THAN', h, val.outputs[0]), p.inputs['Alpha'])
    return m, val


tyre_mat, tyre_cut = rubber('tyre', (.010, .010, .011), .50, .16, True)
sheet_mat, sheet_cut = rubber('sheet', (.008, .008, .009), .50, .02, True, 70., .5)
chip_mat, _ = rubber('chip', (.012, .012, .013), .5, .05, False, 60., .5)


# ---------------------------------------------------------------- truck tyre (outer radius 1, axle on y)
def sidewall_art(nu, nv):
    """height map over (angle, radius): raised lettering as moulded into a real tyre"""
    wide = int(4.9 / .23 * nv); im = Image.new('L', (wide, nv), 0); d = ImageDraw.Draw(im)
    def put(text, centre, size, y, gap):
        f = ImageFont.truetype(FONT, size); x = centre * wide - sum(f.getlength(c) + gap for c in text) / 2
        for c in text: d.text((x, y), c, 255, font=f); x += f.getlength(c) + gap
    k = nv / 100
    for c in (.25, .75): put('PAK RECLAIM', c, int(46 * k), int(20 * k), 10 * k)
    for c in (.035, .5): put('295/80 R22.5', c, int(20 * k), int(20 * k), 3 * k)
    for c in (.035, .5): put('NOORIABAD  PAKISTAN', c, int(13 * k), int(54 * k), 3 * k)
    return np.asarray(im.resize((nu, nv), Image.LANCZOS), np.float32)[::-1].T / 255


def make_tyre():
    cp = np.array([[.575, .205], [.60, .232], [.66, .262], [.75, .292], [.83, .292], [.90, .272], [.945, .252], [.975, .232],
                   [.990, .19], [.998, .10], [1.0, 0]])
    cp = np.vstack([cp, (cp[:-1] * [1, -1])[::-1]])
    q = np.vstack([2 * cp[0] - cp[1], cp, 2 * cp[-1] - cp[-2]]); pts = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, 60, endpoint=False)[:, None]; a, b, c, e = q[i - 1:i + 3]
        pts.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t**2 + (3 * b - a - 3 * c + e) * t**3))
    pts = np.vstack(pts + [cp[-1:]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    NV, NU = 620, 3600
    sv = np.linspace(0, s[-1], NV); P = np.stack([np.interp(sv, s, pts[:, k]) for k in (0, 1)], 1)
    T = np.gradient(P, axis=0); n = np.stack([-T[:, 1], T[:, 0]], 1); n /= np.linalg.norm(n, axis=1)[:, None]
    if n[NV // 2, 0] < 0: n = -n
    u = np.arange(NU) / NU; U, r, z = u[:, None], P[None, :, 0], P[None, :, 1]
    # tread: four zigzag ribs, shoulder slots, hairline sipes
    tread = smooth(.955, .975, r); PITCH = 54; ph = U * PITCH
    tri = lambda x: 2 * np.abs(2 * (x - np.floor(x + .5))) - 1
    groove = np.zeros((NU, NV)); w = lambda d, half, soft: 1 - smooth(half - soft, half + soft, np.abs(d))
    for c, amp in ((-.142, .010), (-.050, .013), (.050, .013), (.142, .010)):
        groove = np.maximum(groove, w(z - c - amp * tri(ph + (.5 if c > 0 else 0)), .0125, .0035))
    frac = lambda x: np.abs(x - np.round(x)) / PITCH * 2 * np.pi
    slot = w(frac(ph + z * 3.2 * np.sign(z)), .012, .004) * smooth(.158, .172, np.abs(z)) * .75
    rib = w(frac(ph + .5 + z * 6), .009, .003) * (np.abs(z) < .142) * smooth(.03, .012, np.abs(np.abs(z) - .10)) * .6
    sipe = w(frac(ph * 3 + .25 * np.sin(z * 160)) / 1, .0060, .0022) * (np.abs(z) < .2) * .3
    cut = np.maximum.reduce([groove, slot, rib, sipe]) * tread
    H = -cut * .034
    # wear: gently uneven tread
    H += -.004 * tread * (np.sin(U * 2 * np.pi * 3) + np.sin(U * 2 * np.pi * 7 + z * 9)) * .5
    # sidewall: lettering, rings, serrated band
    side = (r < .945) & (r > .6); art = sidewall_art(NU, 400); lo, hi = .665, .895
    ri = np.clip((P[:, 0] - lo) / (hi - lo), 0, 1) * 399
    a = art[:, ri.astype(int)]; a2 = art[::-1][:, ri.astype(int)]
    inside = ((P[:, 0] > lo) & (P[:, 0] < hi))[None]
    H += np.where(z > 0, a, a2) * inside * .0065
    for c in (.632, .905, .925): H += w(r - c, .0035, .002) * side * .006
    H += (np.sin(U * 2 * np.pi * 300) > 0) * w(r - .647, .008, .002) * .0028
    H += w(frac(ph), .02, .004) * w(r - .94, .013, .004) * -.010
    X = P[None] + n[None] * H[..., None]
    th = U[..., 0:1] * 2 * np.pi if U.ndim == 3 else U * 2 * np.pi
    V = np.stack([X[..., 0] * np.cos(th), X[..., 1], X[..., 0] * np.sin(th)], -1).reshape(-1, 3)
    ob = mesh('tyre', V, grid_faces(NU, NV, wrap_u=True)[:, ::-1], tyre_mat)
    at = ob.data.attributes.new('cav', 'FLOAT', 'POINT'); at.data.foreach_set('value', (np.clip(cut * 1.1, 0, 1) * .8).ravel().astype(np.float32))
    # inner liner and beads
    inn = np.array([[.575, .205], [.562, .19], [.565, .165], [.60, .175], [.68, .225], [.78, .25], [.87, .235], [.93, .17], [.945, 0]])
    inn = np.vstack([inn, (inn[:-1] * [1, -1])[::-1]]); t = np.linspace(0, len(inn) - 1, 160)
    I = np.stack([np.interp(t, np.arange(len(inn)), inn[:, k]) for k in (0, 1)], 1)
    for _ in range(4): I[1:-1] = (I[:-2] + 2 * I[1:-1] + I[2:]) / 4
    th = np.arange(500) / 500 * 2 * np.pi
    V = np.stack([I[None, :, 0] * np.cos(th)[:, None], np.broadcast_to(I[None, :, 1], (500, 160)), I[None, :, 0] * np.sin(th)[:, None]], -1).reshape(-1, 3)
    i2 = mesh('liner', V, grid_faces(500, 160, wrap_u=True), tyre_mat); i2.parent = ob
    ob.location.z = 1.0
    return ob


tyre = make_tyre()


# ---------------------------------------------------------------- folded reclaim sheet
def make_sheet():
    n, th, half, R = 8, .060, .80, .0335
    path = []
    for k in range(n):
        x = np.linspace(-half, half, 90) * (1 if k % 2 == 0 else -1); zc = .034 + k * .067
        path += [np.stack([x, np.full_like(x, zc)], 1)]
        if k < n - 1:
            a = np.linspace(-np.pi / 2, np.pi / 2, 16)[1:-1]; sgn = 1 if k % 2 == 0 else -1
            path += [np.stack([sgn * (half + R * np.cos(a)), zc + .0335 + .0335 * np.sin(a)], 1)]
    path = np.vstack(path); sl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    e = np.linspace(0, sl[-1], 2600); path = np.stack([np.interp(e, sl, path[:, k]) for k in (0, 1)], 1)
    for _ in range(12): path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
    T = np.gradient(path, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    nn = np.stack([-T[:, 1], T[:, 0]], 1); prof = np.vstack([path + nn * th / 2, (path - nn * th / 2)[::-1]])
    M, K = len(prof), 90; y = np.linspace(-.56, .56, K)
    edge = np.interp(prof[:, 1], np.linspace(0, .55, 9), rng.normal(0, .012, 9))
    V = np.zeros((M, K, 3)); V[..., 0] = prof[:, :1]; V[..., 1] = y[None] + edge[:, None] * (y / .56)[None]; V[..., 2] = prof[:, 1:]
    q = V[..., 2] / .55
    V[..., 2] += q * (.012 * np.sin(V[..., 0] * 5 + 1) * np.cos(V[..., 1] * 4) + .009 * np.sin(V[..., 0] * 11 + V[..., 1] * 7))
    V[..., 2] -= q * .05 * (np.abs(V[..., 0]) / .85) ** 3
    V[..., 0] += .012 * np.sin(V[..., 1] * 6 + V[..., 2] * 30)
    f = grid_faces(M, K, wrap_u=True)
    ob = mesh('sheet', V.reshape(-1, 3), f, sheet_mat)
    h = len(path); i = np.arange(h - 1)                     # end caps
    for e in (0, K - 1):
        mesh(f'cap{e}', V[:, e], np.stack([i, i + 1, M - 2 - i, M - 1 - i], 1), sheet_mat, False).parent = ob
    ob.rotation_euler.z = math.radians(-24)
    return ob


sheet = make_sheet(); SH, SC = math.sin(math.radians(-24)), math.cos(math.radians(-24))

# ---------------------------------------------------------------- granules
chips = bpy.data.collections.new('chips')
from scipy.spatial import ConvexHull  # noqa: E402
for k in range(10):
    p = rng.normal(size=(14, 3)); p /= np.linalg.norm(p, axis=1)[:, None]; p *= rng.uniform(.65, 1, (14, 1)) * [1, .72, .5]
    f = ConvexHull(p); s = f.simplices.copy()
    flip = np.einsum('ij,ij->i', np.cross(p[s[:, 1]] - p[s[:, 0]], p[s[:, 2]] - p[s[:, 0]]), f.equations[:, :3]) < 0
    s[flip] = s[flip][:, ::-1]
    c = mesh(f'chip{k}', p, s, chip_mat, False); S.collection.objects.unlink(c); chips.objects.link(c)
    c.modifiers.new('b', 'BEVEL').width = .07

NP = 110000; HR, HH = 1.12, .66
ang = rng.uniform(0, 2 * np.pi, NP); rad = np.sqrt(rng.uniform(.57**2, 1, NP)); yy = rng.uniform(-.27, .27, NP)
src = np.stack([rad * np.cos(ang), yy, 1 + rad * np.sin(ang)], 1)
level = np.clip((2.02 - src[:, 2] + rng.normal(0, .07, NP)) / 2.02, 0, 1); rel = A + 2 + level * (B - A - 20)
order = np.argsort(rel); grow = np.empty(NP); grow[order] = (np.arange(NP) + 1) / NP
grow = grow ** (1 / 3)                                        # cone grows by volume as grains land
hu = rng.uniform(0, 1, NP); ha = rng.uniform(0, 2 * np.pi, NP); hr = np.sqrt(hu)
lump = 1 + .05 * np.sin(ha * 3 + 1) + .03 * np.sin(ha * 7)
heap = np.stack([hr * np.cos(ha) * HR * lump, hr * np.sin(ha) * HR * lump, HH * (np.sqrt((1 - hr) ** 2 + .004))], 1) * grow[:, None]
skirt = rng.random(NP) < .05
heap[skirt, :2] *= (rng.uniform(1.0, 1.10, (skirt.sum(), 1)) / np.maximum(hr[skirt], .5)[:, None]); heap[skirt, 2] = rng.uniform(0, .03, skirt.sum())
stray = rng.random(NP) < .012
heap[stray, :2] *= rng.uniform(1.0, 1.35, (stray.sum(), 1)) / np.maximum(hr[stray], .35)[:, None]; heap[stray, 2] = 0
heap[:, 2] += .008
size = np.exp(rng.normal(math.log(.0155), .33, NP)); rot0 = rng.uniform(0, 6.283, (NP, 3)); spin = rng.normal(0, 3.5, (NP, 3))
drift = rng.normal(0, .16, (NP, 2)); fall = rng.uniform(11, 17, NP)
bx = rng.uniform(-.82, .82, NP); by = rng.uniform(-.56, .56, NP); bz = rng.uniform(.01, .54, NP)
box = np.stack([bx * SC - by * SH, bx * SH + by * SC, bz], 1); join = C + 2 + bz / .54 * 16 + rng.uniform(0, 5, NP)

cloud = mesh('cloud', np.zeros((NP, 3)), np.zeros((0, 3), int)); cm = cloud.data
cm.attributes.new('rot', 'FLOAT_VECTOR', 'POINT'); cm.attributes.new('size', 'FLOAT', 'POINT')
g = bpy.data.node_groups.new('scatter', 'GeometryNodeTree')
g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
N, L = g.nodes, g.links; gi, go, io = N.new('NodeGroupInput'), N.new('NodeGroupOutput'), N.new('GeometryNodeInstanceOnPoints')
ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = chips
ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
at = [N.new('GeometryNodeInputNamedAttribute') for _ in 'ab']; at[0].data_type = 'FLOAT_VECTOR'; at[0].inputs['Name'].default_value = 'rot'
at[1].data_type = 'FLOAT'; at[1].inputs['Name'].default_value = 'size'; e2r = N.new('FunctionNodeEulerToRotation')
L.new(gi.outputs[0], io.inputs['Points']); L.new(ci.outputs[0], io.inputs['Instance']); io.inputs['Pick Instance'].default_value = True
L.new(at[0].outputs[0], e2r.inputs[0]); L.new(e2r.outputs[0], io.inputs['Rotation']); L.new(at[1].outputs[0], io.inputs['Scale'])
L.new(io.outputs[0], go.inputs[0]); cloud.modifiers.new('s', 'NODES').node_group = g

ca, cr = np.meshgrid(np.arange(160) / 160 * 2 * np.pi, np.linspace(0, 1, 40), indexing='ij')   # solid core under the grains
cl = 1 + .05 * np.sin(ca * 3 + 1) + .03 * np.sin(ca * 7)
core = mesh('core', np.stack([cr * np.cos(ca) * HR * cl, cr * np.sin(ca) * HR * cl, HH * np.sqrt((1 - cr) ** 2 + .004)], -1).reshape(-1, 3), grid_faces(160, 40, wrap_u=True), chip_mat)

# ---------------------------------------------------------------- stage
floor = mesh('floor', [(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [(0, 1, 2, 3)]); floor.is_shadow_catcher = True


def area(loc, tgt, size, watts, col=(1, 1, 1)):
    d = bpy.data.lights.new('a', 'AREA'); d.shape = 'RECTANGLE'; d.size, d.size_y = size; d.energy = watts; d.color = col
    o = bpy.data.objects.new('a', d); S.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


area((-1.5, -2.6, 5.2), (0, 0, .6), (4.2, 2.2), 330, (1, .97, .92))
area((-4.6, -.6, 2.2), (0, 0, .9), (1.1, 3.6), 190, (.86, .94, 1))
area((4.2, 1.8, 2.8), (0, 0, .9), (1.0, 3.8), 420, (.93, 1, .95))
area((1.2, -5.6, 1.4), (0, 0, .8), (3.4, 1.2), 40)
cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); S.collection.objects.link(cam); S.camera = cam
cd.lens = 70; cd.dof.use_dof = True; cd.dof.aperture_fstop = 5.6
#        frame  azimuth  dist  height  target z
SHOT = [(0, -58, 6.1, 1.35, .98), (18, -38, 5.4, 1.15, .99), (36, -22, 5.9, 1.5, .98), (66, -8, 6.4, 1.75, .88),
        (92, 6, 5.6, 1.7, .52), (104, 14, 4.3, 1.45, .36), (124, 24, 4.7, 1.75, .34), (143, 38, 4.7, 1.5, .30)]
SH_ = np.array(SHOT, float)


def curve(f, k):                     # smooth monotone camera track
    i = int(np.clip(np.searchsorted(SH_[:, 0], f, 'right') - 1, 0, len(SH_) - 2)); a, b = SH_[i], SH_[i + 1]
    m = lambda j: (SH_[min(j + 1, len(SH_) - 1), k] - SH_[max(j - 1, 0), k]) / (SH_[min(j + 1, len(SH_) - 1), 0] - SH_[max(j - 1, 0), 0])
    d = b[0] - a[0]; t = np.clip((f - a[0]) / d, 0, 1)
    return (2*t**3 - 3*t*t + 1) * a[k] + (t**3 - 2*t*t + t) * d * m(i) + (3*t*t - 2*t**3) * b[k] + (t**3 - t*t) * d * m(i + 1)


def pose(f):
    az, dist, h, tz = (curve(f, k) for k in range(1, 5)); az = math.radians(az)
    cam.location = (dist * math.sin(az), -dist * math.cos(az), h); tgt = Vector((0, 0, tz))
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler(); cd.dof.focus_distance = max((tgt - cam.location).length - .5, 1)
    spin_t = smooth(0, A + 4, f); tyre.rotation_euler.y = math.radians(-118 * (1 - spin_t)); tyre.location.x = -.0
    tyre_cut.outputs[0].default_value = 9 if f <= A else 2.36 - (f - A) / (B - 14 - A) * 2.75
    for o in (tyre, tyre.children[0]): o.hide_render = f > B - 8
    t = np.clip((f - rel) / fall, 0, 1)[:, None]
    P = src * (1 - t) + heap * t; P[:, 2] = src[:, 2] + (heap[:, 2] - src[:, 2]) * t[:, 0] ** 2
    P[:, :2] += drift * np.sin(np.pi * t) * 1.2
    j = smooth(0, 1, (f - join) / 12)[:, None]; P = P * (1 - j) + box * j; P[:, 2] += (np.sin(np.pi * j) * .16)[:, 0]
    gone = smooth(.86, 1, j[:, 0]); sz = size * np.clip((f - rel) * .8, 0, 1) * (1 - gone)
    keep = sz > 1e-4; P[~keep] = (0, 0, -5)
    cm.vertices.foreach_set('co', P.astype(np.float32).ravel())
    cm.attributes['rot'].data.foreach_set('vector', (rot0 + spin * t + spin * j).astype(np.float32).ravel())
    cm.attributes['size'].data.foreach_set('value', sz.astype(np.float32)); cm.update(); cloud.update_tag()
    done = (t[:, 0] >= 1).mean() ** (1 / 3); left = 1 - smooth(C, C + 13, f)
    core.hide_render = bool(done < .05 or left < .02); core.scale = (done * .93 * left ** .5, done * .93 * left ** .5, max(done * .95 * left, .001))
    sheet_cut.outputs[0].default_value = -1 + 0 if f < C + 4 else -.35 + (f - C - 4) / 26 * 1.5
    for o in (sheet, *sheet.children): o.hide_render = f < C + 4
    floor.hide_render = False


for f in FRAMES:
    t0 = time.time(); pose(f); S.render.filepath = f'{OUT}/{f:03d}.png'
    bpy.ops.render.render(write_still=True); print('FRAME', f, round(time.time() - t0, 1), flush=True)
