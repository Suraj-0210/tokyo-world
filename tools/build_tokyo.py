"""Build the Tokyo street in Blender from code and export it for the browser.

    python3 tools/tokyo/textures.py        # draw the textures first
    python3 tools/tokyo/build_tokyo.py     # needs the Blender Python module:  pip install bpy

Writes  public/models/tokyo_street.glb   (the whole street, one mesh per material)
        public/data/tokyo_layout.json    (colliders, raised pavements, spawn, lamps, for public/tokyo.js)

Coordinates below are GAME coordinates: x east, y up, z south (north is -z), metres.
Blender is z-up, so every point is stored as (x, -z, y); the glTF exporter turns it back into y-up.
"""
import os, sys, math, json, random
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
TEX = os.path.join(HERE, 'tex')
OUT_GLB = os.environ.get('OUT_GLB') or os.path.join(ROOT, 'public', 'models', 'tokyo_street.glb')
OUT_JSON = os.path.join(ROOT, 'public', 'data', 'tokyo_layout.json')
R = random.Random(7)

# ---------------------------------------------------------------- street plan (metres)
ROAD = 8.0          # avenue carriageway: |x| < 8
WALK = 13.0         # pavement: 8 < |x| < 13, building fronts at |x| = 13
ZEND = 245.0        # the avenue runs from z = -245 to +245
CROSS = 6.0         # side street carriageway: |z| < 6
CWALK = 10.0        # side street pavements: 6 < |z| < 10
XEND = 72.0         # the side street ends at a building at |x| = 72
CURB = 0.15
GF = 4.5            # ground floor height
FL = 3.4            # upper floor height
FAC_W, FAC_H = 12.0, 13.6   # what one facade texture covers

layout = {'boxes': [], 'circles': [], 'raised': [], 'lamps': [], 'signals': [], 'spawn': {'x': 10.2, 'z': 50, 'yaw': 0},
          'bounds': {'x0': -XEND + 1, 'x1': XEND - 1, 'z0': -ZEND + 3, 'z1': ZEND - 3}}

# ---------------------------------------------------------------- geometry accumulators, one per material
class Geo:
    def __init__(self): self.v = []; self.f = []; self.uv = []
G = {}
CHUNK = float(os.environ.get('CHUNK', '0'))
def geo(m, p=None):
    key = m
    if CHUNK and p is not None and (m.startswith('facade') or m in ('shops', 'concrete', 'pavers', 'roof', 'vsigns', 'rail', 'bridge')):
        z = sum(q[2] for q in p) / len(p); x = sum(q[0] for q in p) / len(p)
        key = f'{m}|{int((z + 600) // CHUNK)}_{int((x + 600) // 150)}'
    if key not in G: G[key] = Geo()
    return G[key]

def quad(m, p, uv):
    """p: 4 game-space points, counter-clockwise seen from the front; uv: 4 pairs"""
    g = geo(m, p); i = len(g.v)
    for (x, y, z) in p: g.v.append((x, -z, y))
    g.f.append((i, i + 1, i + 2, i + 3)); g.uv.append(list(uv))

def tri(m, p, uv):
    g = geo(m, p); i = len(g.v)
    for (x, y, z) in p: g.v.append((x, -z, y))
    g.f.append((i, i + 1, i + 2)); g.uv.append(list(uv))

def box(m, x0, x1, y0, y1, z0, z1, s=1.0, faces='xXyYzZ', ou=0.0, ov=0.0):
    """axis-aligned box; UVs are planar in metres / s (so textures tile at real size)"""
    U = lambda a: a / s + ou; V = lambda b: b / s + ov
    if 'X' in faces: quad(m, [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], [(U(-z1), V(y0)), (U(-z0), V(y0)), (U(-z0), V(y1)), (U(-z1), V(y1))])   # +x
    if 'x' in faces: quad(m, [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], [(U(z0), V(y0)), (U(z1), V(y0)), (U(z1), V(y1)), (U(z0), V(y1))])       # -x
    if 'Z' in faces: quad(m, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], [(U(x0), V(y0)), (U(x1), V(y0)), (U(x1), V(y1)), (U(x0), V(y1))])       # +z (south)
    if 'z' in faces: quad(m, [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], [(U(-x1), V(y0)), (U(-x0), V(y0)), (U(-x0), V(y1)), (U(-x1), V(y1))])   # -z (north)
    if 'Y' in faces: quad(m, [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], [(U(x0), V(-z1)), (U(x1), V(-z1)), (U(x1), V(-z0)), (U(x0), V(-z0))])   # top
    if 'y' in faces: quad(m, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [(U(x0), V(z0)), (U(x1), V(z0)), (U(x1), V(z1)), (U(x0), V(z1))])       # bottom

def cyl(m, x, z, y0, y1, r0, r1=None, n=10, cap=True):
    r1 = r0 if r1 is None else r1
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda a, r, y: (x + math.cos(a) * r, y, z - math.sin(a) * r)
        quad(m, [p(a0, r0, y0), p(a1, r0, y0), p(a1, r1, y1), p(a0, r1, y1)], [(k / n, 0), ((k + 1) / n, 0), ((k + 1) / n, 1), (k / n, 1)])
        if cap: tri(m, [(x, y1, z), p(a0, r1, y1), p(a1, r1, y1)], [(.5, .5), (.5, .5), (.5, .5)])

def tube(m, a, b, r, n=6):
    """a cylinder from point a to point b (game space)"""
    ax, ay, az = a; bx, by, bz = b
    dx, dy, dz = bx - ax, by - ay, bz - az; L = math.sqrt(dx * dx + dy * dy + dz * dz) or 1e-6
    d = (dx / L, dy / L, dz / L)
    up = (0, 1, 0) if abs(d[1]) < .9 else (1, 0, 0)
    u = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]); ul = math.sqrt(sum(c * c for c in u)); u = tuple(c / ul for c in u)
    w = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    for k in range(n):
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        o0 = tuple(r * (math.cos(t0) * u[i] + math.sin(t0) * w[i]) for i in range(3)); o1 = tuple(r * (math.cos(t1) * u[i] + math.sin(t1) * w[i]) for i in range(3))
        quad(m, [tuple(a[i] + o0[i] for i in range(3)), tuple(a[i] + o1[i] for i in range(3)), tuple(b[i] + o1[i] for i in range(3)), tuple(b[i] + o0[i] for i in range(3))], [(0, 0), (1, 0), (1, 1), (0, 1)])

def solid(x0, x1, z0, z1, y0=-1.0, y1=1e4):
    layout['boxes'].append({'x0': round(x0, 2), 'x1': round(x1, 2), 'z0': round(z0, 2), 'z1': round(z1, 2), 'y0': round(y0, 2), 'y1': round(y1, 2)})

def pole_collider(x, z, r=0.2): layout['circles'].append({'x': round(x, 2), 'z': round(z, 2), 'r': r})

# ---------------------------------------------------------------- ground: roads, pavements, markings
def ground():
    # avenue carriageway (one long strip) and the side street
    box('asphalt', -ROAD, ROAD, -0.05, 0, -ZEND - 60, ZEND + 60, s=4, faces='Y')
    for sx in (-1, 1):
        x0, x1 = sorted((sx * WALK, sx * XEND))
        box('asphalt', x0, x1, -0.05, 0, -CROSS, CROSS, s=4, faces='Y')
        a, b = sorted((sx * ROAD, sx * WALK))
        box('asphalt', a, b, -0.05, 0, -CROSS, CROSS, s=4, faces='Y')     # the side street crosses the pavement line
    # avenue pavements (raised), cut where the side street meets the avenue
    for sx in (-1, 1):
        a, b = sorted((sx * ROAD, sx * WALK))
        for z0, z1 in ((-ZEND - 60, -CROSS), (CROSS, ZEND + 60)):
            box('pavers', a, b, 0, CURB, z0, z1, s=4, faces='Y')
            # kerb face toward the road and toward the side street
            cx = sx * ROAD
            if sx > 0: quad('concrete', [(cx, 0, z1), (cx, 0, z0), (cx, CURB, z0), (cx, CURB, z1)], [(0, 0), (z1 - z0, 0), (z1 - z0, .2), (0, .2)])
            else: quad('concrete', [(cx, 0, z0), (cx, 0, z1), (cx, CURB, z1), (cx, CURB, z0)], [(0, 0), (z1 - z0, 0), (z1 - z0, .2), (0, .2)])
            box('concrete', min(cx, cx + sx * .22), max(cx, cx + sx * .22), CURB - .001, CURB + .005, z0, z1, s=2, faces='Y')    # kerb stones on top
            zc = z0 if z0 > 0 else z1
            quad('concrete', [(a, 0, zc), (b, 0, zc), (b, CURB, zc), (a, CURB, zc)] if zc > 0 else [(b, 0, zc), (a, 0, zc), (a, CURB, zc), (b, CURB, zc)], [(0, 0), (5, 0), (5, .2), (0, .2)])
            layout['raised'].append({'x0': a, 'x1': b, 'z0': max(z0, -ZEND - 5), 'z1': min(z1, ZEND + 5), 'h': CURB})
        # side street pavements
        x0, x1 = sorted((sx * WALK, sx * XEND))
        for sz in (-1, 1):
            z0, z1 = sorted((sz * CROSS, sz * CWALK))
            box('pavers', x0, x1, 0, CURB, z0, z1, s=4, faces='Y')
            zc = sz * CROSS
            quad('concrete', [(x0, 0, zc), (x1, 0, zc), (x1, CURB, zc), (x0, CURB, zc)] if sz > 0 else [(x1, 0, zc), (x0, 0, zc), (x0, CURB, zc), (x1, CURB, zc)], [(0, 0), (x1 - x0, 0), (x1 - x0, .2), (0, .2)])
            layout['raised'].append({'x0': x0, 'x1': x1, 'z0': z0, 'z1': z1, 'h': CURB})
    # lane markings (paint sits 2 cm up so it never flickers)
    Y = 0.02
    def paint(m, x0, x1, z0, z1): box(m, x0, x1, 0, Y, z0, z1, faces='Y')
    for z0 in range(-int(ZEND) - 60, int(ZEND) + 60, 10):
        if -16 < z0 < 14: continue
        for lx in (-4.0, 4.0): paint('paint_white', lx - .08, lx + .08, z0, z0 + 5)
    for z0, z1 in ((-ZEND - 60, -15.5), (15.5, ZEND + 60)):
        paint('paint_yellow', -.25, -.1, z0, z1); paint('paint_yellow', .1, .25, z0, z1)        # centre line
        for ex in (-7.55, 7.4): paint('paint_white', ex, ex + .15, z0, z1)                     # edge lines
    # crosswalks over the avenue (stripes run along z), stop lines
    for zc in (-12.5, 12.5):
        for k in range(16):
            x = -7.6 + k * 0.95
            paint('paint_white', x, x + .5, zc - 2.0, zc + 2.0)
    paint('paint_white', 0.3, 7.6, 15.2, 15.6); paint('paint_white', -7.6, -0.3, -15.6, -15.2)
    # crosswalks over the side street
    for xc in (-10.5, 10.5):
        for k in range(12):
            z = -5.6 + k * 0.95
            paint('paint_white', xc - 2.0, xc + 2.0, z, z + .5)
    # bicycle lane marks (blue band + white chevrons) along the kerb, like Tokyo's "自転車ナビマーク"
    for zc in range(-230, 240, 24):
        if abs(zc) < 20: continue
        for sx in (-1, 1):
            x = sx * 6.6
            paint('paint_blue', x - .45, x + .45, zc - 1.4, zc + 1.4)
            for k in range(2):
                zz = zc - 0.8 + k * 0.9
                tri('paint_white', [(x - .35, .025, zz + .35 * -sx), (x + .35, .025, zz + .35 * -sx), (x, .025, zz - .25 * -sx)][::(1 if sx > 0 else -1)], [(0, 0), (1, 0), (.5, 1)])
    # manholes
    for zc in range(-220, 230, 37):
        for xx in (-2.2, 5.3):
            cyl('metal_dark', xx, zc + (xx * 3) % 7, -0.01, 0.022, 0.42, n=14)

# ---------------------------------------------------------------- buildings
SHOP_N = 16
def shopfront(x, z0, z1, side, panel):
    """ground floor on a facade at x facing -side*x direction (side=+1 east side faces west)"""
    u0 = (panel % 4) / 4.0; v1 = 1 - (panel // 4) / 4.0; v0 = v1 - 0.25
    fx = x - side * 0.02
    w = z1 - z0; n = max(1, round(w / 8.5)); step = w / n
    for k in range(n):
        a, b = z0 + k * step, z0 + (k + 1) * step
        if side > 0: quad('shops', [(fx, 0, b), (fx, 0, a), (fx, GF, a), (fx, GF, b)], [(u0 + .25, v0), (u0, v0), (u0, v1), (u0 + .25, v1)])
        else: quad('shops', [(fx, 0, a), (fx, 0, b), (fx, GF, b), (fx, GF, a)], [(u0 + .25, v0), (u0, v0), (u0, v1), (u0 + .25, v1)])   # west side: flip so the text reads
        panel = (panel + 5) % SHOP_N
        if panel == 14 and R.random() < .5: panel = 3

def facade_box(m, x0, x1, y0, y1, z0, z1, ou, faces='xXzZ'):
    """facade texture: u = metres / 12, v = (y - GF) / 13.6, shifted by ou so neighbours differ"""
    def U(a): return a / FAC_W + ou
    def V(b): return (b - GF) / FAC_H
    if 'X' in faces: quad(m, [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], [(U(-z1), V(y0)), (U(-z0), V(y0)), (U(-z0), V(y1)), (U(-z1), V(y1))])
    if 'x' in faces: quad(m, [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], [(U(z0), V(y0)), (U(z1), V(y0)), (U(z1), V(y1)), (U(z0), V(y1))])
    if 'Z' in faces: quad(m, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], [(U(x0), V(y0)), (U(x1), V(y0)), (U(x1), V(y1)), (U(x0), V(y1))])
    if 'z' in faces: quad(m, [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], [(U(-x1), V(y0)), (U(-x0), V(y0)), (U(-x0), V(y1)), (U(-x1), V(y1))])

def rooftop(x0, x1, z0, z1, h):
    box('roof', x0, x1, h - .01, h, z0, z1, s=3, faces='Y')
    # parapet
    t = .25
    for (a0, a1, b0, b1) in ((x0, x1, z0, z0 + t), (x0, x1, z1 - t, z1), (x0, x0 + t, z0, z1), (x1 - t, x1, z0, z1)):
        box('concrete', a0, a1, h, h + .9, b0, b1, s=2, faces='xXzZY')
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    r = R.random()
    if r < .45:   # water tank on legs
        for dx in (-.8, .8):
            for dz in (-.8, .8): box('metal_gray', cx + dx - .06, cx + dx + .06, h, h + 1.6, cz + dz - .06, cz + dz + .06, faces='xXzZ')
        cyl('tank', cx, cz, h + 1.6, h + 3.4, 1.2, n=14)
    if r > .3:    # AC condensers and a stair hut
        for k in range(R.randint(2, 5)):
            ax = R.uniform(x0 + 1, x1 - 1.8); az = R.uniform(z0 + 1, z1 - 1.4)
            box('ac_unit', ax, ax + .9, h, h + .75, az, az + .35, s=1, faces='xXzZY')
        hx = R.uniform(x0 + 1, max(x0 + 1.1, x1 - 4)); hz = R.uniform(z0 + 1, max(z0 + 1.1, z1 - 4))
        box('concrete', hx, hx + 3, h, h + 2.6, hz, hz + 3, s=2, faces='xXzZY')

BUILDINGS = []
def building(x_front, side, z0, z1, depth, floors, style, signs=True, cross=False):
    """side=+1: east of the avenue (front faces west, toward -x). cross=True: front faces the side street."""
    h = GF + floors * FL
    ou = R.random() * 4
    m = f'facade{style}'
    if not cross:
        xf, xb = x_front, x_front + side * depth
        x0, x1 = min(xf, xb), max(xf, xb)
        # upper floors, with a setback on tall buildings
        sb = floors > 9 and R.random() < .5
        h1 = GF + (floors - 3) * FL if sb else h
        facade_box(m, x0, x1, GF, h1, z0, z1, ou)
        box(m.replace('facade', 'band'), x0 - .01, x1 + .01, GF - .5, GF, z0 - .01, z1 + .01, s=3, faces='xXzZ')   # fascia between the shop and the floors above
        rooftop(x0, x1, z0, z1, h1) if not sb else None
        if sb:
            box('roof', x0, x1, h1 - .01, h1, z0, z1, s=3, faces='Y')
            ix0, ix1 = (x0 + 3, x1) if side > 0 else (x0, x1 - 3)
            facade_box(m, ix0, ix1, h1, h, z0 + 1, z1 - 1, ou)
            rooftop(ix0, ix1, z0 + 1, z1 - 1, h)
        # ground floor: shop on the front, plain wall on the sides
        shopfront(xf, z0, z1, side, R.randrange(SHOP_N))
        box('concrete', x0, x1, 0, GF, z0, z1, s=3, faces=('x' if side > 0 else 'X') + 'zZ')
        solid(x0, x1, z0, z1)
        BUILDINGS.append((x0, x1, z0, z1, h))
        # a vertical sign sticking out over the pavement, readable along the street
        if signs and floors >= 3 and R.random() < .7:
            sz = z0 + R.uniform(.8, max(1.0, z1 - z0 - .8)); sh = min(h - 1.5, GF + R.uniform(4.5, 7.5)); k = R.randrange(16)
            vsign(xf - side * 0.1, sz, side, GF + .6, sh, k)
        if R.random() < .3 and floors >= 4:   # awning over the shop
            col = R.choice(['fabric_red', 'fabric_green', 'fabric_blue', 'fabric_stripe'])
            xa, xo = xf - side * .02, xf - side * 1.4
            if side > 0: quad(col, [(xo, GF - 1.2, z1 - .3), (xo, GF - 1.2, z0 + .3), (xa, GF - .3, z0 + .3), (xa, GF - .3, z1 - .3)], [(0, 0), (4, 0), (4, 1), (0, 1)])
            else: quad(col, [(xo, GF - 1.2, z0 + .3), (xo, GF - 1.2, z1 - .3), (xa, GF - .3, z1 - .3), (xa, GF - .3, z0 + .3)], [(0, 0), (4, 0), (4, 1), (0, 1)])
            if side > 0: quad(col, [(xa, GF - .3, z1 - .3), (xa, GF - .3, z0 + .3), (xo, GF - 1.2, z0 + .3), (xo, GF - 1.2, z1 - .3)], [(0, 0), (4, 0), (4, 1), (0, 1)])
            else: quad(col, [(xa, GF - .3, z0 + .3), (xa, GF - .3, z1 - .3), (xo, GF - 1.2, z1 - .3), (xo, GF - 1.2, z0 + .3)], [(0, 0), (4, 0), (4, 1), (0, 1)])
        return h
    else:
        # front faces the side street (z = +-CWALK); here 'side' is the sign of z, x_front unused, z0/z1 are the x range
        zf, zb = side * CWALK, side * (CWALK + depth)
        a0, a1 = min(zf, zb), max(zf, zb)
        facade_box(m, z0, z1, GF, h, a0, a1, ou)
        box(m.replace('facade', 'band'), z0 - .01, z1 + .01, GF - .5, GF, a0 - .01, a1 + .01, s=3, faces='xXzZ')
        rooftop(z0, z1, a0, a1, h)
        # shop front on the face toward the street
        panel = R.randrange(SHOP_N); u0 = (panel % 4) / 4.0; v1 = 1 - (panel // 4) / 4.0; v0 = v1 - .25
        fz = zf - side * .02
        if side > 0: quad('shops', [(z0, 0, fz), (z1, 0, fz), (z1, GF, fz), (z0, GF, fz)], [(u0 + .25, v0), (u0, v0), (u0, v1), (u0 + .25, v1)])
        else: quad('shops', [(z1, 0, fz), (z0, 0, fz), (z0, GF, fz), (z1, GF, fz)], [(u0 + .25, v0), (u0, v0), (u0, v1), (u0 + .25, v1)])
        box('concrete', z0, z1, 0, GF, a0, a1, s=3, faces='xX' + ('Z' if side < 0 else 'z'))
        solid(z0, z1, a0, a1)
        BUILDINGS.append((z0, z1, a0, a1, h))
        return h

def vsign(x, z, side, y0, y1, k):
    """vertical sign perpendicular to the facade: 0.9 m out from the wall, both faces printed"""
    xa, xb = x, x - side * 1.0
    u0, u1 = k / 16.0, (k + 1) / 16.0
    t = .16
    a, b = min(xa, xb), max(xa, xb)
    # the two big faces (normals +z and -z): u runs along x so the text reads from the street
    quad('vsigns', [(a, y0, z + t), (b, y0, z + t), (b, y1, z + t), (a, y1, z + t)], [(u0, 0), (u1, 0), (u1, 1), (u0, 1)] if side > 0 else [(u1, 0), (u0, 0), (u0, 1), (u1, 1)])
    quad('vsigns', [(b, y0, z - t), (a, y0, z - t), (a, y1, z - t), (b, y1, z - t)], [(u0, 0), (u1, 0), (u1, 1), (u0, 1)] if side < 0 else [(u1, 0), (u0, 0), (u0, 1), (u1, 1)])
    box('metal_gray', a, b, y1, y1 + .12, z - t, z + t, faces='xXzZY'); box('metal_gray', a, b, y0 - .12, y0, z - t, z + t, faces='xXzZy')
    edge = xb
    quad('metal_gray', [(edge, y0, z - t), (edge, y0, z + t), (edge, y1, z + t), (edge, y1, z - t)] if side > 0 else [(edge, y0, z + t), (edge, y0, z - t), (edge, y1, z - t), (edge, y1, z + t)], [(0, 0), (1, 0), (1, 1), (0, 1)])

def billboard(x_front, side, z0, z1, h, k):
    """rooftop billboard facing the avenue"""
    w = min(12.0, z1 - z0 - 1); zc = (z0 + z1) / 2; y0 = h + 1.2; y1 = y0 + 3
    xf = x_front + side * 1.5
    v0, v1 = 1 - (k + 1) / 4.0, 1 - k / 4.0
    if side > 0: quad('billboards', [(xf, y0, zc + w / 2), (xf, y0, zc - w / 2), (xf, y1, zc - w / 2), (xf, y1, zc + w / 2)], [(0, v0), (1, v0), (1, v1), (0, v1)])
    else: quad('billboards', [(xf, y0, zc - w / 2), (xf, y0, zc + w / 2), (xf, y1, zc + w / 2), (xf, y1, zc - w / 2)], [(0, v0), (1, v0), (1, v1), (0, v1)])
    bx = xf + side * .15
    box('metal_dark', min(xf, bx), max(xf, bx), y0 - .1, y1 + .1, zc - w / 2 - .1, zc + w / 2 + .1, faces='xXzZYy' .replace('x' if side < 0 else 'X', ''))
    for dz in (-w / 3, 0, w / 3):
        tube('metal_dark', (bx, h, zc + dz), (bx, y0, zc + dz), .08); tube('metal_dark', (bx + side * 2, h, zc + dz), (bx, y1 - .5, zc + dz), .06)

def street_buildings():
    for side in (-1, 1):
        xf = side * WALK
        for (za, zb) in ((-ZEND, -CWALK), (CWALK, ZEND)):
            z = za
            while z < zb - 4:
                w = min(zb - z, R.choice([7, 8, 9, 10, 11, 12, 14, 16, 18]))
                if zb - z - w < 6: w = zb - z
                floors = R.choice([3, 4, 5, 6, 6, 7, 8, 9, 10, 12, 14, 18])
                corner = abs(z) < CWALK + 1 or abs(z + w) < CWALK + 1
                depth = R.uniform(14, 22) if not corner else 22
                style = R.choice([0, 0, 1, 1, 2, 3, 3, 4, 4])
                h = building(xf, side, z, z + w, depth, floors, style)
                if floors >= 6 and w >= 9 and R.random() < .22: billboard(xf, side, z, z + w, h, R.randrange(4))
                # gap fillers behind lower buildings: a taller block further back gives the skyline depth
                if R.random() < .5:
                    bx0 = side * (WALK + depth + 1); bx1 = side * (WALK + depth + R.uniform(14, 26))
                    hb = GF + R.choice([8, 10, 12, 16, 20, 24]) * FL
                    facade_box(f'facade{R.choice([0, 2, 4, 1])}', min(bx0, bx1), max(bx0, bx1), GF, hb, z, z + w, R.random() * 4)
                    box('concrete', min(bx0, bx1), max(bx0, bx1), 0, GF, z, z + w, s=3, faces='xXzZ')
                    box('roof', min(bx0, bx1), max(bx0, bx1), hb - .01, hb, z, z + w, s=3, faces='Y')
                z += w
        # the side street: buildings on both of its pavements, from behind the corner buildings to the end
        for sz in (-1, 1):
            x = 36.0
            while x < XEND - 4:
                w = min(XEND - x, R.choice([8, 9, 10, 12, 14]))
                if XEND - x - w < 6: w = XEND - x
                a, b = (x, x + w) if side > 0 else (-x - w, -x)
                building(None, sz, a, b, R.uniform(12, 18), R.choice([3, 4, 5, 6, 7, 8, 10]), R.choice([0, 1, 1, 3, 4]), cross=True)
                x += w
        # the building that closes the side street
        xe = side * XEND
        h = GF + 9 * FL
        x0, x1 = (xe, xe + 18) if side > 0 else (xe - 18, xe)
        facade_box('facade2', x0, x1, GF, h, -CWALK - 2, CWALK + 2, .3)
        box('concrete', x0, x1, 0, GF, -CWALK - 2, CWALK + 2, s=3, faces='xXzZ')
        rooftop(x0, x1, -CWALK - 2, CWALK + 2, h)
        solid(x0, x1, -CWALK - 2, CWALK + 2)
    # the far city at both ends of the avenue: towers beyond the walkable street
    for zsgn in (-1, 1):
        for k in range(14):
            xc = R.uniform(-140, 140); zc = zsgn * R.uniform(ZEND + 70, ZEND + 420)
            if abs(xc) < 16: xc += 30 * (1 if xc >= 0 else -1)
            w, d = R.uniform(18, 40), R.uniform(18, 40); h = R.uniform(40, 170)
            facade_box(f'facade{R.choice([2, 2, 0, 4])}', xc - w / 2, xc + w / 2, 0, h, zc - d / 2, zc + d / 2, R.random() * 4)
            box('roof', xc - w / 2, xc + w / 2, h - .01, h, zc - d / 2, zc + d / 2, s=3, faces='Y')
    # walls of the street the player cannot pass: avenue ends are open road, so put the limit in layout bounds

# ---------------------------------------------------------------- street furniture
def guardrails():
    for sx in (-1, 1):
        x = sx * 8.45
        for (za, zb) in ((-ZEND + 2, -16.5), (16.5, ZEND - 2)):
            z = za
            while z < zb:
                seg = min(26.0, zb - z)
                for k in range(int(seg / 2) + 1):
                    pz = z + k * 2.0
                    if pz > z + seg: break
                    box('rail', x - .04, x + .04, CURB, CURB + .85, pz - .04, pz + .04, faces='xXzZY')
                tube('rail', (x, CURB + .82, z), (x, CURB + .82, z + seg), .035, 6)
                tube('rail', (x, CURB + .45, z), (x, CURB + .45, z + seg), .03, 6)
                solid(x - .1, x + .1, z, z + seg, 0, 1.0)
                z += seg + 2.5          # gaps to cross to the parked cars and the crossings

def streetlamp(x, z, side):
    """tall street light, arm reaching over the road"""
    cyl('pole', x, z, CURB, 9.0, .13, .09, n=10)
    arm_end = x - side * 2.2
    tube('pole', (x, 8.8, z), (x - side * .8, 9.35, z), .07); tube('pole', (x - side * .8, 9.35, z), (arm_end, 9.4, z), .06)
    hx0, hx1 = sorted((arm_end - side * .1, arm_end - side * .9))
    box('pole', hx0, hx1, 9.25, 9.45, z - .22, z + .22, faces='xXzZY')
    box('lamp', hx0 + .03, hx1 - .03, 9.24, 9.25, z - .18, z + .18, faces='y')
    pole_collider(x, z, .2)
    layout['lamps'].append({'x': round((hx0 + hx1) / 2, 2), 'y': 9.2, 'z': z})

def utility_pole(x, z):
    cyl('concrete', x, z, CURB, 11.5, .19, .14, n=10)
    box('metal_gray', x - 1.1, x + 1.1, 10.2, 10.32, z - .06, z + .06, faces='xXzZYy')
    box('metal_gray', x - .8, x + .8, 9.2, 9.3, z - .06, z + .06, faces='xXzZYy')
    cyl('transformer', x + .45, z - .35, 7.4, 8.7, .32, n=10)
    pole_collider(x, z, .25)
    return [(x - 1.0, 10.32, z), (x - .35, 10.32, z), (x + .35, 10.32, z), (x + 1.0, 10.32, z), (x - .7, 9.3, z), (x + .7, 9.3, z)]

def wires(a, b, sag=.55):
    n = 8
    pts = []
    for k in range(n + 1):
        t = k / n
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t))
    for k in range(n): tube('wire', pts[k], pts[k + 1], .012, 4)

def signal(x, z, sx, sz):
    """Japanese traffic light: pole on the corner, horizontal 3-lamp head over the road"""
    cyl('pole', x, z, CURB, 6.4, .12, .1, n=10)
    ax = x - sx * 4.5
    tube('pole', (x, 6.0, z), (ax, 6.0, z), .06)
    hx0, hx1 = sorted((ax, ax + sx * 1.25))
    box('signal_body', hx0, hx1, 5.55, 5.95, z - .16, z + .16, faces='xXzZYy')
    # the lamps face oncoming traffic: along z (toward sz direction)
    fz = z + sz * .165
    for i, col in enumerate(('sig_green', 'sig_off', 'sig_off')):     # green, yellow, red (left to right from the driver)
        cx = hx0 + .2 + i * .42 if sx < 0 else hx1 - .2 - i * .42
        for k in range(10):
            a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
            p = lambda a: (cx + math.cos(a) * .15, 5.75 + math.sin(a) * .15, fz)
            tri(col, [(cx, 5.75, fz), p(a0), p(a1)] if sz > 0 else [(cx, 5.75, fz), p(a1), p(a0)], [(.5, .5)] * 3)
    # visor
    box('signal_body', hx0, hx1, 5.95, 5.98, fz - sz * .02, fz + sz * .28 if sz > 0 else fz + .02, faces='Yy') if sz > 0 else box('signal_body', hx0, hx1, 5.95, 5.98, fz - .28, fz + .02, faces='Yy')
    # pedestrian signal on the pole
    box('signal_body', x - .2, x + .2, 2.4, 3.2, z - .2, z + .2, faces='xXzZY')
    pz = z - sz * .205
    quad('sig_walk', [(x - .15, 2.85, pz), (x + .15, 2.85, pz), (x + .15, 3.1, pz), (x - .15, 3.1, pz)] if sz < 0 else [(x + .15, 2.85, pz), (x - .15, 2.85, pz), (x - .15, 3.1, pz), (x + .15, 3.1, pz)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    pole_collider(x, z, .2)
    layout['signals'].append({'x': x, 'z': z})

def sign_on_pole(x, z, kind, face_sz, y=2.6, size=.6):
    """round / diamond road signs from the streetsigns atlas (no transparency: the geometry has the sign's shape)"""
    cyl('pole', x, z, CURB, y + size / 2 + .1, .04, n=8)
    col = {0: (0, 3), 1: (1, 3), 2: (2, 3), 3: (3, 3)}[kind]           # atlas cell (column, row from the bottom)
    uc, vc = (col[0] + .5) / 4, (col[1] + .5) / 4
    fz = z + face_sz * .05; r = size / 2
    if kind == 1:   # diamond
        pts = [(x, y + r, fz), (x - r if face_sz > 0 else x + r, y, fz), (x, y - r, fz), (x + r if face_sz > 0 else x - r, y, fz)]
        uvs = [(uc, vc + .125), (uc - .125 if face_sz > 0 else uc + .125, vc), (uc, vc - .125), (uc + .125 if face_sz > 0 else uc - .125, vc)]
        quad('streetsigns', pts[::-1] if face_sz < 0 else pts, uvs[::-1] if face_sz < 0 else uvs)
        quad('metal_gray', pts if face_sz < 0 else pts[::-1], [(0, 0)] * 4)
        return
    n = 16
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        P = lambda a: (x + math.cos(a) * r * face_sz, y + math.sin(a) * r, fz)
        Q = lambda a: (uc + math.cos(a) * .118, vc + math.sin(a) * .118)
        tri('streetsigns', [(x, y, fz), P(a0), P(a1)], [(uc, vc), Q(a0), Q(a1)])
        tri('metal_gray', [(x, y, fz - face_sz * .01), P(a1)[:2] + (fz - face_sz * .01,), P(a0)[:2] + (fz - face_sz * .01,)], [(0, 0)] * 3)

def direction_board(x, z):
    """big blue direction board over the road on a cantilever"""
    cyl('pole', x, z, CURB, 7.4, .16, .13, n=10)
    tube('pole', (x, 7.0, z), (x - 6.0 * (1 if x > 0 else -1), 7.0, z), .09)
    x0, x1 = sorted((x - 2.0 * (1 if x > 0 else -1), x - 6.0 * (1 if x > 0 else -1)))
    quad('streetsigns', [(x0, 5.6, z + .06), (x1, 5.6, z + .06), (x1, 7.6, z + .06), (x0, 7.6, z + .06)], [(0, .5), (.5, .5), (.5, .75), (0, .75)])
    quad('streetsigns', [(x1, 5.6, z - .06), (x0, 5.6, z - .06), (x0, 7.6, z - .06), (x1, 7.6, z - .06)], [(0, .5), (.5, .5), (.5, .75), (0, .75)])
    box('metal_gray', x0, x1, 5.55, 5.6, z - .06, z + .06, faces='y'); box('metal_gray', x0, x1, 7.6, 7.65, z - .06, z + .06, faces='Y')
    pole_collider(x, z, .22)

def footbridge(zc):
    """pedestrian overpass across the avenue with stairs down to both pavements"""
    d0, d1 = zc - 1.6, zc + 1.6; y0, y1 = 5.4, 5.75
    box('bridge', -WALK + .4, WALK - .4, y0, y1, d0, d1, s=3, faces='xXzZYy')
    for z in (d0, d1):   # side panels with the name banner
        quad('bridge_panel', [(-WALK + .4, y1, z), (WALK - .4, y1, z), (WALK - .4, y1 + 1.1, z), (-WALK + .4, y1 + 1.1, z)] if z > zc else [(WALK - .4, y1, z), (-WALK + .4, y1, z), (-WALK + .4, y1 + 1.1, z), (WALK - .4, y1 + 1.1, z)], [(0, 0), (1, 0), (1, 1), (0, 1)])
        quad('bridge_panel', [(WALK - .4, y1, z), (-WALK + .4, y1, z), (-WALK + .4, y1 + 1.1, z), (WALK - .4, y1 + 1.1, z)] if z > zc else [(-WALK + .4, y1, z), (WALK - .4, y1, z), (WALK - .4, y1 + 1.1, z), (-WALK + .4, y1 + 1.1, z)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    # the banner on the face toward the spawn (south)
    quad('streetsigns', [(-5, y1 + .05, d1 + .02), (5, y1 + .05, d1 + .02), (5, y1 + 1.05, d1 + .02), (-5, y1 + 1.05, d1 + .02)], [(0, .27), (1, .27), (1, .32), (0, .32)])
    for x in (-11.8, -9.0, 9.0, 11.8):
        box('bridge', x - .25, x + .25, 0, y0, zc - .25, zc + .25, s=2, faces='xXzZ'); solid(x - .3, x + .3, zc - .3, zc + .3)
    # stairs down along the pavement on both sides, going north
    for sx in (-1, 1):
        sx0, sx1 = sorted((sx * 10.2, sx * 12.4))
        steps = 30; run = .3; rise = (y1 - CURB) / steps
        for k in range(steps):
            z0 = d0 - (k + 1) * run; yt = y1 - k * rise
            box('bridge', sx0, sx1, yt - rise, yt, z0, z0 + run, s=2, faces='YxXz')
        box('bridge', sx0, sx1, CURB, y1 - rise, d0 - steps * run, d0, s=2, faces='xX')
        solid(sx0, sx1, d0 - steps * run, d0, 0, y1)

def elevated_highway(zc):
    """an expressway crossing high over the avenue near the north end"""
    d0, d1 = zc - 9, zc + 9
    box('bridge', -120, 120, 11, 12.4, d0, d1, s=4, faces='zZYy')
    box('concrete', -120, 120, 12.4, 14.2, d0, d0 + .3, s=3, faces='zZY'); box('concrete', -120, 120, 12.4, 14.2, d1 - .3, d1, s=3, faces='zZY')
    for x in (-24, 24):
        box('bridge', x - 1.2, x + 1.2, 0, 11, zc - 3, zc + 3, s=3, faces='xXzZ'); solid(x - 1.2, x + 1.2, zc - 3, zc + 3)
    for x in (-9.6, 9.6):
        box('bridge', x - .9, x + .9, CURB, 11, zc - 1.2, zc + 1.2, s=3, faces='xXzZ'); solid(x - .9, x + .9, zc - 1.2, zc + 1.2)
    box('bridge', -10.5, 10.5, 9.8, 11, zc - 1.6, zc + 1.6, s=3, faces='xXzZy')

def vending(x, z, side):
    """drink vending machine against a wall, facing the street"""
    w = 1.0; d = .8
    x0, x1 = (x - d, x) if side > 0 else (x, x + d)
    box('vend_body', x0, x1, CURB, CURB + 1.85, z - w / 2, z + w / 2, faces='zZY' + ('x' if side > 0 else 'X'))
    fx = x0 - .005 if side > 0 else x1 + .005
    if side > 0: quad('vend_front', [(fx, CURB, z + w / 2), (fx, CURB, z - w / 2), (fx, CURB + 1.85, z - w / 2), (fx, CURB + 1.85, z + w / 2)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    else: quad('vend_front', [(fx, CURB, z - w / 2), (fx, CURB, z + w / 2), (fx, CURB + 1.85, z + w / 2), (fx, CURB + 1.85, z - w / 2)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    solid(x0, x1, z - w / 2, z + w / 2)

def planter(x, z):
    box('concrete', x - .5, x + .5, CURB, CURB + .55, z - 1.6, z + 1.6, s=1, faces='xXzZY')
    for k in range(6):
        cx, cz = x + R.uniform(-.3, .3), z + R.uniform(-1.3, 1.3)
        cyl('shrub', cx, cz, CURB + .5, CURB + .5 + R.uniform(.35, .6), R.uniform(.28, .4), .05, n=7)
    solid(x - .5, x + .5, z - 1.6, z + 1.6, 0, .7)

def bus_stop(x, z):
    cyl('pole', x, z, CURB, 2.6, .05, n=8)
    n = 16; y = 2.4; r = .3
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        tri('streetsigns', [(x, y, z), (x, y + math.sin(a0) * r, z + math.cos(a0) * r), (x, y + math.sin(a1) * r, z + math.cos(a1) * r)][::(1 if x < 0 else -1)], [(.125, .125), (.125 + math.cos(a0) * .1, .125 + math.sin(a0) * .1), (.125 + math.cos(a1) * .1, .125 + math.sin(a1) * .1)][::(1 if x < 0 else -1)])
    box('metal_gray', x - .25, x + .25, .6, 1.6, z - .02, z + .02, faces='xXzZ')
    # bench
    box('bench', x - .25 if x > 0 else x - .45, x + .45 if x > 0 else x + .25, CURB + .42, CURB + .48, z + 1.2, z + 3.4, faces='xXzZY')
    pole_collider(x, z, .15)

def furniture():
    for sx in (-1, 1):
        for z in range(-235, 240, 25):
            if abs(z) < 18: continue
            streetlamp(sx * 8.7, z + (0 if sx > 0 else 12), sx)
        for z in range(-225, 230, 46):
            if abs(z) < 30: continue
            vending(sx * (WALK - .02), z + 3, sx)
        for z in (-150, -95, 60, 130, 190):
            planter(sx * 11.9, z + sx * 7)
    # signals at the four corners of the crossing, signs along the street
    for sx in (-1, 1):
        for sz in (-1, 1):
            signal(sx * 9.2, sz * 11.0, sx, sz)
    sign_on_pole(9.3, 26, 1, 1); sign_on_pole(-9.3, -26, 1, -1); sign_on_pole(9.3, 70, 3, 1); sign_on_pole(-9.3, -110, 0, -1); sign_on_pole(-9.3, 52, 2, 1)
    sign_on_pole(9.3, -140, 0, 1); sign_on_pole(9.3, 158, 1, 1)
    direction_board(9.4, 38); direction_board(-9.4, -40)
    bus_stop(9.4, 95); bus_stop(-9.4, -170)
    footbridge(-72)
    elevated_highway(-205)
    # utility poles and overhead wires along the side street
    for sx in (-1, 1):
        prev = None
        for x in range(16, 70, 14):
            p = utility_pole(sx * x, 8.6)
            if prev:
                for a, b in zip(prev, p): wires(a, b)
            prev = p
        prev = None
        for x in range(23, 70, 14):
            p = utility_pole(sx * x, -8.6)
            if prev:
                for a, b in zip(prev, p): wires(a, b, .7)
            prev = p

# ---------------------------------------------------------------- materials
def img(name):
    p = os.path.join(TEX, name)
    im = bpy.data.images.load(p, check_existing=True)
    return im

def material(name, color=(0.5, 0.5, 0.5), rough=0.8, metal=0.0, tex=None, emit_tex=None, emit_color=None, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(tex); nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if emit_tex:
        e = nt.nodes.new('ShaderNodeTexImage'); e.image = img(emit_tex); nt.links.new(e.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = emit or 1.0
    elif emit_color:
        b.inputs['Emission Color'].default_value = (*emit_color, 1); b.inputs['Emission Strength'].default_value = emit or 1.0
    return m

def build_materials():
    M = {}
    M['asphalt'] = material('asphalt', tex='asphalt.jpg', rough=.92)
    M['pavers'] = material('pavers', tex='pavers.jpg', rough=.88)
    M['concrete'] = material('concrete', tex='concrete.jpg', rough=.9)
    M['roof'] = material('roof', color=(.42, .42, .42), tex='concrete.jpg', rough=.95)
    for s in range(5):
        M[f'facade{s}'] = material(f'facade{s}', tex=f'facade{s}.jpg', emit_tex=f'facade{s}_e.jpg', rough=.55 if s == 2 else .75, metal=.1 if s == 2 else 0)
        M[f'band{s}'] = material(f'band{s}', color=[(.55, .5, .44), (.8, .8, .78), (.2, .24, .27), (.38, .27, .22), (.48, .49, .5)][s], rough=.8)
    M['shops'] = material('shops', tex='shops.jpg', emit_tex='shops_e.jpg', rough=.4)
    M['vsigns'] = material('vsigns', tex='vsigns.jpg', emit_tex='vsigns_e.jpg', rough=.5)
    M['billboards'] = material('billboards', tex='billboards.jpg', emit_tex='billboards_e.jpg', rough=.5)
    M['streetsigns'] = material('streetsigns', tex='streetsigns.jpg', rough=.4)
    M['paint_white'] = material('paint_white', color=(.86, .86, .84), rough=.7)
    M['paint_yellow'] = material('paint_yellow', color=(.9, .65, .08), rough=.7)
    M['paint_blue'] = material('paint_blue', color=(.12, .32, .7), rough=.7)
    M['metal_dark'] = material('metal_dark', color=(.08, .08, .085), rough=.6, metal=.5)
    M['metal_gray'] = material('metal_gray', color=(.55, .56, .58), rough=.45, metal=.6)
    M['rail'] = material('rail', color=(.24, .2, .17), rough=.5, metal=.4)
    M['pole'] = material('pole', color=(.62, .63, .64), rough=.4, metal=.6)
    M['lamp'] = material('lamp', color=(1, .95, .85), emit_color=(1, .86, .6), emit=1.0)
    M['tank'] = material('tank', color=(.78, .8, .82), rough=.5, metal=.3)
    M['ac_unit'] = material('ac_unit', color=(.85, .85, .83), rough=.6)
    M['transformer'] = material('transformer', color=(.5, .54, .52), rough=.5, metal=.4)
    M['wire'] = material('wire', color=(.03, .03, .03), rough=.6)
    M['signal_body'] = material('signal_body', color=(.2, .21, .22), rough=.5, metal=.3)
    M['sig_green'] = material('sig_green', color=(.1, .7, .55), emit_color=(.1, 1, .7), emit=1.0)
    M['sig_off'] = material('sig_off', color=(.06, .06, .06), rough=.3)
    M['sig_walk'] = material('sig_walk', color=(.2, .5, .9), emit_color=(.4, .7, 1), emit=1.0)
    M['bridge'] = material('bridge', color=(.72, .72, .7), tex='concrete.jpg', rough=.85)
    M['bridge_panel'] = material('bridge_panel', color=(.18, .45, .62), rough=.5, metal=.3)
    M['fabric_red'] = material('fabric_red', color=(.6, .08, .06), rough=.9)
    M['fabric_green'] = material('fabric_green', color=(.05, .35, .15), rough=.9)
    M['fabric_blue'] = material('fabric_blue', color=(.08, .2, .5), rough=.9)
    M['fabric_stripe'] = material('fabric_stripe', color=(.8, .78, .72), rough=.9)
    M['vend_body'] = material('vend_body', color=(.85, .1, .1), rough=.4, metal=.2)
    M['vend_front'] = material('vend_front', tex='vending.jpg', emit_tex='vending.jpg', rough=.3)
    M['shrub'] = material('shrub', color=(.12, .26, .08), rough=.9)
    M['bench'] = material('bench', color=(.45, .3, .18), rough=.8)
    return M

def vending_texture():
    """vending machine front (drawn here so build_tokyo.py stays self-contained with textures.py)"""
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (256, 512), (230, 232, 236)); d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 246, 300], fill=(245, 245, 250))
    cols = [(200, 30, 30), (30, 90, 200), (250, 200, 40), (40, 160, 70), (240, 120, 30), (120, 60, 30), (230, 230, 230), (90, 40, 140)]
    for r in range(4):
        for c in range(6):
            x = 20 + c * 37; y = 22 + r * 70
            col = cols[(r * 6 + c * 5) % len(cols)]
            d.rounded_rectangle([x, y, x + 26, y + 48], 6, fill=col); d.rectangle([x + 4, y + 14, x + 22, y + 26], fill=(255, 255, 255))
            d.rectangle([x, y + 54, x + 26, y + 60], fill=(40, 160, 60))
    d.rectangle([20, 320, 236, 360], fill=(40, 40, 46)); d.rectangle([150, 380, 230, 470], fill=(30, 30, 34)); d.rectangle([20, 430, 130, 490], fill=(20, 20, 22))
    im.save(os.path.join(TEX, 'vending.jpg'), quality=88)
    from PIL import Image as I2
    I2.open(os.path.join(TEX, 'streetsigns.png')).convert('RGB').save(os.path.join(TEX, 'streetsigns.jpg'), quality=90)

# ---------------------------------------------------------------- write blender objects and export
def emit_objects(M):
    for name, g in G.items():
        if not g.f: continue
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(g.v, [], g.f)
        uvl = mesh.uv_layers.new(name='UVMap')
        k = 0
        for poly, uvs in zip(mesh.polygons, g.uv):
            for li, uv in zip(poly.loop_indices, uvs): uvl.data[li].uv = uv
        mname = name.split('|')[0]
        mesh.materials.append(M[mname if mname in M else 'concrete'])
        mesh.validate(); mesh.update()
        ob = bpy.data.objects.new(name, mesh); bpy.context.scene.collection.objects.link(ob)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vending_texture()
    ground(); street_buildings(); guardrails(); furniture()
    M = build_materials()
    emit_objects(M)
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True); os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=82,
                              export_apply=False, export_yup=True, export_materials='EXPORT', export_texcoords=True, export_normals=True)
    layout['note'] = 'Made by tools/tokyo/build_tokyo.py. Game coordinates: x east, y up, z south.'
    layout['buildings'] = len(BUILDINGS)
    with open(OUT_JSON, 'w') as f: json.dump(layout, f, separators=(',', ':'))
    tris = sum(sum(len(f) - 2 for f in g.f) for g in G.values())
    print(f'wrote {OUT_GLB} ({os.path.getsize(OUT_GLB) / 1e6:.1f} MB), {len(G)} materials, {tris} triangles, {len(BUILDINGS)} buildings, {len(layout["boxes"])} colliders')

if __name__ == '__main__':
    main()
