"""Tokyo-style taxi (with roof lamp) and a kei van, built in Blender from code.

    python3 tools/tokyo/build_cars.py  [out_dir]

Each car: a 'body' mesh plus four wheel meshes ('wheel_fl', 'wheel_fr', 'wheel_rl', 'wheel_rr') whose origins are the
wheel centres, so an engine can parent them to its wheel nodes. The car faces +z, origin on the ground at its centre.
Material 'paint' is the body colour (engines may recolour it), 'lights_front' / 'lights_rear' glow.
"""
import os, sys, math
import bpy, bmesh

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'public', 'models')

def mat(name, col, rough=.5, metal=0., emit=None, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 1.0
    return m

def G(p): return (p[0], -p[2], p[1])        # game (x, y up, z) -> blender

class Mesh:
    def __init__(self): self.bm = bmesh.new(); self.mats = []
    def mi(self, m):
        if m not in self.mats: self.mats.append(m)
        return self.mats.index(m)
    def face(self, pts, m):
        vs = [self.bm.verts.new(G(p)) for p in pts]
        f = self.bm.faces.new(vs); f.material_index = self.mi(m); f.smooth = False
    def extrude(self, prof, z0, z1, m, cap=None, x_is_length=True):
        """prof: list of (len, y) points around a side profile (counter-clockwise); extruded across x from z0..z1"""
        n = len(prof)
        # here: profile u runs along the car (z), extrusion along x
        for i in range(n):
            a, b = prof[i], prof[(i + 1) % n]
            self.face([(z0, a[1], a[0]), (z0, b[1], b[0]), (z1, b[1], b[0]), (z1, a[1], a[0])][::-1], m)
        self.face([(z1, p[1], p[0]) for p in prof], cap or m)
        self.face([(z0, p[1], p[0]) for p in prof][::-1], cap or m)
    def box(self, x0, x1, y0, y1, z0, z1, m):
        P = lambda x, y, z: (x, y, z)
        self.face([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], m)
        self.face([P(x1, y0, z0), P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0)], m)
        self.face([P(x1, y0, z1), P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1)], m)
        self.face([P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1), P(x0, y1, z0)], m)
        self.face([P(x0, y1, z1), P(x1, y1, z1), P(x1, y1, z0), P(x0, y1, z0)], m)
        self.face([P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)], m)
    def obj(self, name, loc=(0, 0, 0)):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(m)
        o = bpy.data.objects.new(name, me); o.location = G(loc); bpy.context.scene.collection.objects.link(o); return o

def wheel(name, loc, r, w, rim, tyre):
    m = Mesh(); n = 16
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        P = lambda a, rr, x: (x, math.cos(a) * rr, math.sin(a) * rr)
        m.face([P(a0, r, -w / 2), P(a1, r, -w / 2), P(a1, r, w / 2), P(a0, r, w / 2)], tyre)
        for sx in (-1, 1):
            f = [(sx * w / 2, 0, 0), P(a0, r * .62, sx * w / 2 * 1.02), P(a1, r * .62, sx * w / 2 * 1.02)]
            m.face(f if sx > 0 else f[::-1], rim)
            g = [P(a0, r * .62, sx * w / 2), P(a0, r, sx * w / 2), P(a1, r, sx * w / 2), P(a1, r * .62, sx * w / 2)]
            m.face(g if sx > 0 else g[::-1], tyre)
    return m.obj(name, loc)

def car(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint = mat('paint', (.95, .75, .05) if kind == 'taxi' else (.85, .87, .9), .35, .2)
    glass = mat('glass', (.05, .07, .09), .1, .2)
    trim = mat('trim', (.06, .06, .065), .6, .2)
    chrome = mat('chrome', (.8, .8, .82), .2, .9)
    lf = mat('lights_front', (1, 1, .95), .2, emit=(1, .97, .85))
    lr = mat('lights_rear', (.7, .05, .05), .3, emit=(1, .08, .05))
    tyre = mat('tyre', (.03, .03, .03), .9); rim = mat('rim', (.7, .7, .72), .3, .8)
    b = Mesh()
    if kind == 'taxi':     # a classic Tokyo sedan taxi: long bonnet, upright cabin, separate boot
        L, W = 4.7, 1.72
        prof = [(-2.35, .32), (2.35, .32), (2.38, .62), (2.25, .86), (1.15, .92), (.55, 1.42), (-.95, 1.44), (-1.55, .98), (-2.32, .92), (-2.38, .62)]
        b.extrude(prof, -W / 2, W / 2, paint)
        # glass: side windows and screens, slightly proud of the body
        for sx in (-1, 1):
            x = sx * (W / 2 + .005)
            win = [(1.0, .97), (.52, 1.36), (-.9, 1.38), (-1.42, .99)]
            pts = [(x, y, z) for z, y in win]
            b.face(pts if sx > 0 else pts[::-1], glass)
            b.face(([(x, .45, 2.0), (x, .45, -2.0), (x, .55, -2.0), (x, .55, 2.0)]) if sx > 0 else [(x, .55, 2.0), (x, .55, -2.0), (x, .45, -2.0), (x, .45, 2.0)], chrome)   # chrome strip
        b.face([(-W / 2 + .08, .95, 1.13), (W / 2 - .08, .95, 1.13), (W / 2 - .1, 1.39, .57), (-W / 2 + .1, 1.39, .57)], glass)      # windscreen
        b.face([(W / 2 - .1, 1.4, -.97), (-W / 2 + .1, 1.4, -.97), (-W / 2 + .08, 1.0, -1.53), (W / 2 - .08, 1.0, -1.53)], glass)    # rear screen
        # roof lamp (andon)
        b.box(-.28, .28, 1.44, 1.66, -.35, .05, mat('andon', (1, 1, 1), .3, emit=(1, .95, .8)))
        # lights and bumpers
        for sx in (-1, 1):
            b.box(sx * .58 - .2, sx * .58 + .2, .62, .78, 2.34, 2.39, lf)
            b.box(sx * .62 - .18, sx * .62 + .18, .64, .8, -2.39, -2.34, lr)
        b.box(-W / 2, W / 2, .3, .46, 2.33, 2.45, chrome); b.box(-W / 2, W / 2, .3, .46, -2.45, -2.33, chrome)
        b.box(-.4, .4, .52, .7, 2.37, 2.4, trim)   # grille
        wr, wy, wx, wz = .32, .32, .74, 1.42
    else:                  # kei van: boxy, short
        L, W = 3.4, 1.48
        prof = [(-1.7, .3), (1.7, .3), (1.72, .9), (1.45, 1.05), (1.25, 1.82), (-1.68, 1.86), (-1.72, .9)]
        b.extrude(prof, -W / 2, W / 2, paint)
        for sx in (-1, 1):
            x = sx * (W / 2 + .005)
            pts = [(x, 1.1, 1.3), (x, 1.75, 1.15), (x, 1.75, -1.55), (x, 1.1, -1.55)][::(1 if sx > 0 else -1)]
            b.face(pts if sx > 0 else pts, glass)
        b.face([(-W / 2 + .06, 1.07, 1.47), (W / 2 - .06, 1.07, 1.47), (W / 2 - .08, 1.76, 1.27), (-W / 2 + .08, 1.76, 1.27)], glass)
        for sx in (-1, 1):
            b.box(sx * .5 - .16, sx * .5 + .16, .72, .9, 1.71, 1.74, lf); b.box(sx * .6 - .1, sx * .6 + .1, .8, 1.2, -1.74, -1.71, lr)
        b.box(-W / 2, W / 2, .28, .42, 1.68, 1.78, trim); b.box(-W / 2, W / 2, .28, .42, -1.78, -1.68, trim)
        wr, wy, wx, wz = .28, .28, .64, 1.08
    b.box(-W / 2 - .01, W / 2 + .01, .16, .32, -L / 2 + .2, L / 2 - .2, trim)     # sills / underbody
    b.obj('body')
    for nm, sx, sz in (('wheel_fl', 1, 1), ('wheel_fr', -1, 1), ('wheel_rl', 1, -1), ('wheel_rr', -1, -1)):
        wheel(nm, (sx * wx, wy, sz * wz), wr, .22, rim, tyre)
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f'{kind}.glb')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_yup=True)
    print('wrote', out, os.path.getsize(out))

for k in ('taxi', 'kei_van'): car(k)
