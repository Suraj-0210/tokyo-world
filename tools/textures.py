"""Draw every texture of the Tokyo street in code (no photos, no downloaded textures).

    python3 tools/tokyo/textures.py            -> tools/tokyo/tex/*.png|jpg

Shop names, signs and billboards are invented; none is a real brand.
"""
import os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex')
os.makedirs(OUT, exist_ok=True)
R = random.Random(11)
NP = np.random.default_rng(11)

F_BLACK = '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
F_BOLD = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
F_MED = '/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc'
F_SERIF = '/usr/share/fonts/opentype/noto/NotoSerifCJK-Black.ttc'
def font(path, size): return ImageFont.truetype(path, size, index=0)   # index 0 = Japanese

def save(img, name, q=88):
    p = os.path.join(OUT, name)
    if name.endswith('.jpg'): img.convert('RGB').save(p, quality=q, optimize=True)
    else: img.save(p, optimize=True)
    return p

def noise(h, w, scale, octaves=4, seed=0):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        s = max(2, int(scale * 2 ** o))
        n = rng.random((s, s)).astype(np.float32)
        n = np.array(Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
        acc += n * amp; tot += amp; amp *= 0.5
    return acc / tot

def tileable(a):
    """blend an image with its half-shifted copy so it repeats without seams"""
    h, w = a.shape[:2]
    b = np.roll(np.roll(a, h // 2, 0), w // 2, 1)
    y = np.abs(np.linspace(-1, 1, h))[:, None]; x = np.abs(np.linspace(-1, 1, w))[None, :]
    m = np.clip(np.maximum(x, y) * 1.6 - 0.6, 0, 1)
    if a.ndim == 3: m = m[..., None]
    return a * (1 - m) + b * m

# ---------------------------------------------------------------- ground
def asphalt():
    N = 1024
    base = 0.30 + 0.10 * tileable(noise(N, N, 8, 5, 1)) - 0.5 * 0.10
    speck = NP.random((N, N)).astype(np.float32)
    v = base + (speck > 0.985) * 0.20 - (speck < 0.02) * 0.08 + (NP.random((N, N)) - .5).astype(np.float32) * 0.05
    patch = tileable(noise(N, N, 3, 2, 7)); v = np.where(patch > 0.7, v * 0.93, v)      # repaired patches
    img = np.dstack([v * 0.97, v * 0.98, v * 1.02])
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for _ in range(14):                                   # hairline cracks
        x, y = R.uniform(0, N), R.uniform(0, N); a = R.uniform(0, 6.28)
        pts = [(x, y)]
        for k in range(R.randint(6, 14)):
            a += R.uniform(-.6, .6); x += math.cos(a) * 14; y += math.sin(a) * 14; pts.append((x, y))
        d.line(pts, fill=(38, 38, 40), width=2)
    return save(im, 'asphalt.jpg')

def pavers():
    """gray interlocking pavers, 0.40 x 0.20 m, running bond; texture = 4 x 4 m"""
    N = 1024; px = N / 4.0
    im = Image.new('RGB', (N, N), (70, 70, 70)); d = ImageDraw.Draw(im)
    bw, bh = 0.40 * px, 0.20 * px
    for r in range(int(4 / 0.20)):
        off = (r % 2) * bw / 2
        for c in range(-1, int(4 / 0.40) + 1):
            x0 = c * bw + off; y0 = r * bh
            t = R.random()
            g = int(128 + R.gauss(0, 10)) if t > .12 else int(100 + R.gauss(0, 8))
            tint = (g + R.randint(-3, 3), g + R.randint(-3, 3), g + 4 + R.randint(-3, 3))
            if R.random() < .05: tint = (g + 18, g + 10, g - 2)        # a few warm tiles
            d.rectangle([x0 + 1.5, y0 + 1.5, x0 + bw - 1.5, y0 + bh - 1.5], fill=tint)
    a = np.asarray(im, np.float32) / 255
    a *= (0.86 + 0.18 * tileable(noise(N, N, 6, 4, 3)))[..., None]   # grime
    a += (NP.random((N, N, 1)).astype(np.float32) - .5) * 0.05
    return save(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), 'pavers.jpg')

def concrete():
    N = 512
    v = 0.62 + 0.12 * (tileable(noise(N, N, 6, 5, 9)) - .5) + (NP.random((N, N)).astype(np.float32) - .5) * 0.05
    stain = tileable(noise(N, N, 2, 3, 4)); v *= 0.9 + 0.1 * stain
    return save(Image.fromarray((np.clip(np.dstack([v, v * .99, v * .97]), 0, 1) * 255).astype(np.uint8)), 'concrete.jpg')

# ---------------------------------------------------------------- facades
# one texture = 4 bays (3 m) x 4 floors (3.4 m) = 12 x 13.6 m; repeats; buildings shift the UV so neighbours differ
FW, FH = 1024, 1024
BAY, FLOOR = FW / 4, FH / 4
def sky_glass(w, h, tint=(0.55, 0.66, 0.78), dark=0.35):
    y = np.linspace(0, 1, h)[:, None]
    g = np.ones((h, w, 3), np.float32) * np.array(tint, np.float32)
    g *= (1.15 - y * 0.7)[..., None]
    streak = (np.sin(np.linspace(0, 3.1, w) * R.uniform(1, 3) + R.uniform(0, 6))[None, :] * 0.08)
    g += streak[..., None]
    return np.clip(g * (1 - dark) + dark * 0.15, 0, 1)

def window(im, em, box, kind, lit_p=0.35, frame=(70, 72, 76)):
    """paint one window into the colour image and (if lit) into the night emission image"""
    x0, y0, x1, y1 = [int(v) for v in box]; w, h = x1 - x0, y1 - y0
    d = ImageDraw.Draw(im); de = ImageDraw.Draw(em)
    d.rectangle(box, fill=frame)
    gx0, gy0, gx1, gy1 = x0 + 4, y0 + 4, x1 - 4, y1 - 4
    gw, gh = gx1 - gx0, gy1 - gy0
    tint = {'office': (0.48, 0.58, 0.68), 'flat': (0.40, 0.46, 0.52), 'glass': (0.36, 0.56, 0.62), 'warm': (0.50, 0.52, 0.55)}[kind]
    g = sky_glass(gw, gh, tint, R.uniform(.2, .5))
    lit = R.random() < lit_p
    r = R.random()
    if r < .35:                                         # blinds
        for k in range(0, gh, 6): g[k:k + 3] = g[k:k + 3] * .55 + .4 * np.array([.85, .84, .80])
    elif r < .55:                                       # curtains
        cc = np.array(R.choice([(.85, .82, .72), (.7, .75, .8), (.9, .9, .88), (.75, .65, .55)]))
        cw = int(gw * R.uniform(.25, .5)); g[:, :cw] = g[:, :cw] * .25 + cc * .75
    im.paste(Image.fromarray((g * 255).astype(np.uint8)), (gx0, gy0))
    d.line([(gx0 + gw // 2, gy0), (gx0 + gw // 2, gy1)], fill=frame, width=3)  # mullion
    if lit:
        col = R.choice([(255, 236, 196), (255, 245, 225), (220, 236, 255), (255, 220, 170)])
        b = R.uniform(.55, 1.0)
        de.rectangle([gx0, gy0, gx1, gy1], fill=tuple(int(c * b) for c in col))

def facade(style):
    im = Image.new('RGB', (FW, FH)); em = Image.new('RGB', (FW, FH), (0, 0, 0))
    a = np.zeros((FH, FW, 3), np.float32)
    wall = {0: (.80, .74, .64), 1: (.86, .85, .82), 2: (.30, .36, .40), 3: (.55, .38, .30), 4: (.66, .67, .68)}[style]
    a[:] = wall
    if style in (0, 3):                                 # small wall tiles
        ty = np.arange(FH)[:, None] % 12 < 1; tx = np.arange(FW)[None, :] % 24 < 1
        a *= (1 - (ty | tx) * 0.12)[..., None]
        a *= (0.94 + 0.08 * NP.random((FH // 12 + 1, FW // 24 + 1)).repeat(12, 0).repeat(24, 1)[:FH, :FW])[..., None]
    a *= (0.9 + 0.14 * noise(FH, FW, 4, 4, style + 20))[..., None]
    streaks = noise(1, FW, 40, 3, style + 30)[0]          # rain streaks below sills
    a *= (1 - 0.10 * np.clip(streaks * 1.4 - .4, 0, 1))[None, :, None]
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for f in range(4):
        y0 = f * FLOOR
        if style == 0:      # beige office: ribbon windows and a spandrel
            for b in range(4):
                window(im, em, (b * BAY + 8, y0 + 50, b * BAY + BAY - 8, y0 + FLOOR - 40), 'office', .45)
            d.rectangle([0, y0 + FLOOR - 40, FW, y0 + FLOOR - 34], fill=(150, 140, 125))
        elif style == 1:    # white apartments: door + window per bay, balcony front drawn
            for b in range(4):
                bx = b * BAY
                window(im, em, (bx + 20, y0 + 30, bx + 150, y0 + FLOOR - 60), 'flat', .35)
                window(im, em, (bx + 170, y0 + 30, bx + 236, y0 + FLOOR - 60), 'warm', .25)
                if R.random() < .5:   # laundry / a futon on the rail
                    c = R.choice([(230, 230, 236), (120, 160, 210), (220, 120, 120), (240, 220, 160)])
                    d.rectangle([bx + 30 + R.randint(0, 80), y0 + FLOOR - 100, bx + 110 + R.randint(0, 90), y0 + FLOOR - 66], fill=c)
                d.rectangle([bx + 4, y0 + FLOOR - 62, bx + BAY - 4, y0 + FLOOR - 4], fill=(205, 204, 200))   # balcony parapet
                d.line([(bx + 4, y0 + FLOOR - 62), (bx + BAY - 4, y0 + FLOOR - 62)], fill=(150, 150, 150), width=3)
                if R.random() < .6: d.rectangle([bx + 190, y0 + FLOOR - 58, bx + 240, y0 + FLOOR - 22], fill=(215, 215, 210))  # AC unit
        elif style == 2:    # glass curtain wall with mullions
            g = sky_glass(FW, int(FLOOR - 14), (.30, .50, .58), .25)
            im.paste(Image.fromarray((g * 255).astype(np.uint8)), (0, int(y0 + 7)))
            for b in range(9): d.line([(b * FW / 8, y0), (b * FW / 8, y0 + FLOOR)], fill=(60, 66, 70), width=6)
            d.rectangle([0, y0, FW, y0 + 10], fill=(70, 76, 80))
            de = ImageDraw.Draw(em)
            for b in range(8):
                if R.random() < .5: de.rectangle([b * FW / 8 + 4, y0 + 12, (b + 1) * FW / 8 - 4, y0 + FLOOR - 10], fill=(int(200 * R.uniform(.4, 1)),) * 2 + (int(220 * R.uniform(.5, 1)),))
        elif style == 3:    # brown tile, punched windows
            for b in range(4):
                bx = b * BAY
                window(im, em, (bx + 40, y0 + 46, bx + BAY - 40, y0 + FLOOR - 56), 'warm', .4, frame=(50, 45, 42))
                d.rectangle([bx + 34, y0 + FLOOR - 58, bx + BAY - 34, y0 + FLOOR - 50], fill=(170, 160, 150))
        else:               # grey mixed-use: pairs of windows, signs fixed between them
            for b in range(4):
                bx = b * BAY
                window(im, em, (bx + 14, y0 + 40, bx + 118, y0 + FLOOR - 50), 'office', .5)
                window(im, em, (bx + 138, y0 + 40, bx + 242, y0 + FLOOR - 50), 'office', .5)
            d.rectangle([0, y0 + FLOOR - 16, FW, y0 + FLOOR - 8], fill=(120, 122, 124))
    em = em.filter(ImageFilter.GaussianBlur(1))
    save(im, f'facade{style}.jpg'); save(em, f'facade{style}_e.jpg', 80)

# ---------------------------------------------------------------- shop fronts: 4 x 4 atlas, each 512 x 256 = 9 x 4.5 m
SHOPS = [  # (sign text, sub, sign colour, text colour, kind)
    ('特価市場', 'まるとく', (200, 30, 40), (255, 255, 255), 'market'),
    ('らーめん 一番星', '営業中', (30, 30, 34), (255, 210, 80), 'food'),
    ('サクラ薬局', 'くすり・化粧品', (40, 120, 200), (255, 255, 255), 'pharmacy'),
    ('居酒屋 たぬき', '生ビール', (120, 30, 20), (255, 240, 220), 'izakaya'),
    ('ミドリマート', '24時間', (20, 140, 80), (255, 255, 255), 'konbini'),
    ('喫茶 こもれび', 'COFFEE', (90, 60, 40), (250, 230, 200), 'cafe'),
    ('東都銀行', 'ATM', (20, 50, 110), (255, 255, 255), 'bank'),
    ('寿司 海鮮丸', '回転', (240, 240, 235), (20, 30, 90), 'food'),
    ('カラオケ ソラ', '1時間 300円', (150, 40, 160), (255, 240, 120), 'karaoke'),
    ('不動産 あおば', '賃貸・売買', (240, 200, 40), (30, 30, 30), 'office'),
    ('本の森', 'BOOKS', (30, 80, 60), (240, 240, 220), 'books'),
    ('靴のヤマト', 'SHOES', (220, 110, 30), (255, 255, 255), 'shop'),
    ('定食 かもめ', 'ランチ 780円', (250, 245, 230), (160, 30, 30), 'food'),
    ('電器のヒカリ', '家電', (230, 40, 40), (255, 240, 60), 'shop'),
    ('', '', (90, 90, 92), (0, 0, 0), 'shutter'),
    ('駐輪場', 'P', (40, 90, 170), (255, 255, 255), 'parking'),
]
def fit_text(d, text, fpath, maxw, maxh):
    s = maxh
    while s > 8:
        f = font(fpath, s); w = d.textlength(text, font=f)
        if w <= maxw: return f
        s -= 2
    return font(fpath, 8)

def shops():
    W, H = 2048, 1024; pw, ph = 512, 256
    im = Image.new('RGB', (W, H), (60, 60, 60)); em = Image.new('RGB', (W, H), (0, 0, 0))
    for i, (name, sub, sc, tc, kind) in enumerate(SHOPS):
        ox, oy = (i % 4) * pw, (i // 4) * ph
        d = ImageDraw.Draw(im); de = ImageDraw.Draw(em)
        d.rectangle([ox, oy, ox + pw, oy + ph], fill=(70, 70, 72))
        if kind == 'shutter':
            for y in range(oy + 40, oy + ph, 6): d.line([(ox + 10, y), (ox + pw - 10, y)], fill=(150, 152, 155) if (y // 6) % 2 else (120, 122, 125), width=3)
            d.rectangle([ox, oy, ox + pw, oy + 40], fill=(100, 100, 102))
            d.text((ox + 30, oy + 120), 'SHUTTER', fill=(0, 0, 0, 0))
            for _ in range(3):  # a little graffiti tag
                x, y = ox + R.randint(60, 380), oy + R.randint(110, 200)
                d.line([(x, y), (x + 30, y - 20), (x + 60, y + 5), (x + 90, y - 15)], fill=R.choice([(40, 90, 200), (200, 50, 60), (30, 30, 30)]), width=5)
            continue
        # sign band
        d.rectangle([ox, oy, ox + pw, oy + 72], fill=sc)
        f = fit_text(d, name, F_BLACK, pw - 40, 52)
        tw = d.textlength(name, font=f); d.text((ox + (pw - tw) / 2, oy + 8), name, font=f, fill=tc)
        de.rectangle([ox, oy, ox + pw, oy + 72], fill=tuple(int(c * .55) for c in sc))
        de.text((ox + (pw - tw) / 2, oy + 8), name, font=f, fill=tc)
        # glazed shop front with an interior
        gx0, gy0, gx1, gy1 = ox + 8, oy + 82, ox + pw - 8, oy + ph - 4
        inside = np.zeros((gy1 - gy0, gx1 - gx0, 3), np.float32)
        warm = {'izakaya': (1.0, .75, .45), 'bar': (1, .7, .4), 'cafe': (1, .82, .6)}.get(kind, (.95, .96, 1.0))
        inside[:] = np.array(warm) * .75
        hh, ww = inside.shape[:2]
        for k in range(R.randint(5, 9)):   # shelves / counters / people as soft blocks
            x = R.randint(0, ww - 40); y = R.randint(hh // 3, hh - 20); w = R.randint(30, 110); h = R.randint(14, 60)
            col = np.array([R.uniform(.2, .9), R.uniform(.2, .9), R.uniform(.2, .9)])
            inside[y:y + h, x:x + w] = inside[y:y + h, x:x + w] * .3 + col * .7
        inside[: max(4, hh // 7)] = np.array(warm) * 1.0                       # ceiling lights
        refl = sky_glass(ww, hh, (.6, .66, .72), .0) * .35
        glass = np.clip(inside * .75 + refl, 0, 1)
        im.paste(Image.fromarray((glass * 255).astype(np.uint8)), (gx0, gy0))
        em.paste(Image.fromarray((np.clip(inside * .9, 0, 1) * 255).astype(np.uint8)), (gx0, gy0))
        for x in range(gx0, gx1, 120): d.line([(x, gy0), (x, gy1)], fill=(40, 40, 44), width=5)
        d.rectangle([gx0 + pw // 2 - 60, gy0 + 20, gx0 + pw // 2 + 40, gy1], outline=(40, 40, 44), width=5)   # door
        if sub:
            fs = font(F_BOLD, 22); sw = d.textlength(sub, font=fs)
            d.rectangle([gx0 + 14, gy0 + 14, gx0 + 34 + sw, gy0 + 46], fill=(255, 255, 255)); d.text((gx0 + 24, gy0 + 14), sub, font=fs, fill=sc if sum(sc) < 600 else (30, 30, 30))
        if kind == 'izakaya':   # red lanterns
            for lx in (ox + 40, ox + pw - 60):
                d.ellipse([lx, oy + 80, lx + 26, oy + 130], fill=(210, 40, 30)); de.ellipse([lx, oy + 80, lx + 26, oy + 130], fill=(255, 90, 50))
        if kind == 'konbini':   # stripes under the sign
            for k, c in enumerate([(240, 150, 30), (20, 140, 80), (220, 40, 40)]): d.rectangle([ox, oy + 72 + k * 3, ox + pw, oy + 75 + k * 3], fill=c)
    save(im, 'shops.jpg'); save(em.filter(ImageFilter.GaussianBlur(1.2)), 'shops_e.jpg', 80)

# ---------------------------------------------------------------- vertical signs: 16 of 128 x 1024 (0.9 x 7.2 m)
VSIGNS = [('カラオケ', (150, 30, 160), (255, 240, 90)), ('焼肉', (200, 20, 30), (255, 255, 255)), ('歯科', (255, 255, 255), (20, 90, 170)),
          ('英会話', (20, 120, 200), (255, 255, 255)), ('居酒屋', (30, 30, 30), (255, 200, 60)), ('ホテル', (40, 40, 120), (255, 255, 255)),
          ('麻雀', (20, 110, 60), (255, 255, 255)), ('整体', (240, 240, 230), (180, 40, 40)), ('ゲーム', (230, 60, 140), (255, 255, 255)),
          ('学習塾', (255, 210, 40), (30, 30, 30)), ('中華', (220, 50, 30), (255, 230, 100)), ('美容室', (250, 250, 250), (40, 40, 40)),
          ('BAR', (20, 20, 22), (90, 220, 255)), ('質屋', (60, 40, 30), (255, 220, 160)), ('漫画喫茶', (30, 160, 140), (255, 255, 255)), ('ラーメン', (250, 220, 40), (200, 20, 20))]
def vsigns():
    W, H = 2048, 1024; sw = 128
    im = Image.new('RGB', (W, H)); em = Image.new('RGB', (W, H))
    for i, (txt, bg, fg) in enumerate(VSIGNS):
        ox = i * sw; d = ImageDraw.Draw(im); de = ImageDraw.Draw(em)
        d.rectangle([ox, 0, ox + sw, H], fill=bg); d.rectangle([ox + 4, 4, ox + sw - 5, H - 5], outline=fg, width=4)
        de.rectangle([ox, 0, ox + sw, H], fill=tuple(int(c * .5) for c in bg))
        chars = list(txt) if not txt.isascii() else [txt]
        if txt.isascii():   # rotated latin text
            f = font(F_BLACK, 90); t = Image.new('RGBA', (H - 60, sw), (0, 0, 0, 0)); dt = ImageDraw.Draw(t)
            tw = dt.textlength(txt, font=f); dt.text(((H - 60 - tw) / 2, -8), txt, font=f, fill=fg + (255,))
            t = t.rotate(90, expand=True); im.paste(t, (ox, 30), t); em.paste(t, (ox, 30), t)
            continue
        n = len(chars); cell = min(150, (H - 60) / n); f = font(F_BLACK, int(cell * .78))
        y = (H - cell * n) / 2
        for c in chars:
            cw = d.textlength(c, font=f); d.text((ox + (sw - cw) / 2, y), c, font=f, fill=fg); de.text((ox + (sw - cw) / 2, y), c, font=f, fill=fg); y += cell
    save(im, 'vsigns.jpg'); save(em.filter(ImageFilter.GaussianBlur(1.5)), 'vsigns_e.jpg', 80)

# ---------------------------------------------------------------- billboards: 4 of 1024 x 256 (12 x 3 m)
def billboards():
    W, H = 1024, 1024
    im = Image.new('RGB', (W, H)); em = Image.new('RGB', (W, H))
    ads = [('夏まつり 8.15', 'SUMMER FESTIVAL', (255, 120, 40), (40, 20, 80)), ('はやい・うまい・やすい', '牛丼 めし屋', (250, 200, 40), (160, 20, 20)),
           ('新生活応援セール', 'ヒカリ電器', (30, 60, 140), (255, 255, 255)), ('おいしい水', 'MIZU 500ml', (120, 200, 240), (20, 60, 120))]
    for i, (a, b, bg, fg) in enumerate(ads):
        oy = i * 256; d = ImageDraw.Draw(im); de = ImageDraw.Draw(em)
        g = np.linspace(0, 1, W)[None, :, None]
        grad = (np.array(bg) * (1 - g * .35) + np.array(fg) * g * .1).repeat(256, 0)
        im.paste(Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8)), (0, oy))
        f = fit_text(d, a, F_BLACK, W - 120, 110); d.text((50, oy + 30), a, font=f, fill=fg)
        f2 = font(F_BOLD, 54); d.text((54, oy + 160), b, font=f2, fill=fg)
        d.ellipse([W - 230, oy + 30, W - 40, oy + 220], fill=tuple(min(255, c + 60) for c in bg), outline=fg, width=6)
        crop = im.crop((0, oy, W, oy + 256)); em.paste(Image.eval(crop, lambda v: int(v * .7)), (0, oy))
    save(im, 'billboards.jpg'); save(em, 'billboards_e.jpg', 80)

# ---------------------------------------------------------------- street signs atlas 1024 x 1024 (4 x 4 of 256)
def streetsigns():
    W = 1024; c = 256
    im = Image.new('RGBA', (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # 0 no parking (blue disc, red ring, red slash)
    d.ellipse([8, 8, 248, 248], fill=(220, 30, 40)); d.ellipse([34, 34, 222, 222], fill=(20, 70, 170)); d.line([(64, 64), (192, 192)], fill=(220, 30, 40), width=26)
    # 1 pedestrian crossing: yellow diamond with walking figure
    ox = c; d.polygon([(ox + 128, 6), (ox + 250, 128), (ox + 128, 250), (ox + 6, 128)], fill=(250, 205, 0), outline=(20, 20, 20))
    d.polygon([(ox + 128, 22), (ox + 234, 128), (ox + 128, 234), (ox + 22, 128)], outline=(20, 20, 20), width=6)
    d.ellipse([ox + 116, 70, ox + 140, 94], fill=(20, 20, 20)); d.line([(ox + 128, 96), (ox + 122, 150), (ox + 104, 186)], fill=(20, 20, 20), width=12); d.line([(ox + 122, 150), (ox + 146, 184)], fill=(20, 20, 20), width=12); d.line([(ox + 104, 118), (ox + 150, 126)], fill=(20, 20, 20), width=10)
    # 2 blue pedestrian-only disc
    ox = 2 * c; d.ellipse([ox + 8, 8, ox + 248, 248], fill=(20, 80, 180), outline=(255, 255, 255), width=8)
    d.ellipse([ox + 116, 60, ox + 140, 84], fill=(255, 255, 255)); d.line([(ox + 128, 88), (ox + 128, 150), (ox + 110, 196)], fill=(255, 255, 255), width=12); d.line([(ox + 128, 150), (ox + 148, 196)], fill=(255, 255, 255), width=12)
    # 3 speed limit 40
    ox = 3 * c; d.ellipse([ox + 8, 8, ox + 248, 248], fill=(220, 30, 40)); d.ellipse([ox + 36, 36, ox + 220, 220], fill=(255, 255, 255))
    f = font(F_BLACK, 110); d.text((ox + 62, 52), '40', font=f, fill=(30, 60, 160))
    # row 2: direction board (blue, 2 tiles wide) "中央通り / Chuo-dori"
    d.rectangle([0, c, 2 * c - 1, 2 * c - 1], fill=(20, 70, 170)); d.rectangle([6, c + 6, 2 * c - 7, 2 * c - 7], outline=(255, 255, 255), width=5)
    f = font(F_BLACK, 70); d.text((40, c + 30), '中央通り', font=f, fill=(255, 255, 255)); f2 = font(F_BOLD, 40); d.text((44, c + 150), 'Chuo-dori Ave.', font=f2, fill=(255, 255, 255))
    # row 2 right: street name plate "みなと町 3丁目"
    ox = 2 * c; d.rectangle([ox, c + 60, ox + 2 * c - 1, c + 196], fill=(240, 240, 240)); d.rectangle([ox + 4, c + 64, ox + 2 * c - 5, c + 192], outline=(20, 70, 170), width=6)
    d.text((ox + 30, c + 78), 'みなと町 3丁目', font=font(F_BOLD, 56), fill=(20, 40, 90))
    # row 3: overpass banner "歩道橋  みなと橋" (4 tiles wide)
    d.rectangle([0, 2 * c + 70, W - 1, 2 * c + 186], fill=(30, 90, 160)); d.text((40, 2 * c + 80), 'みなと歩道橋   MINATO FOOTBRIDGE', font=font(F_BOLD, 64), fill=(255, 255, 255))
    # row 4: crossing / bus stop plate
    d.ellipse([20, 3 * c + 20, 236, 3 * c + 236], fill=(240, 240, 240), outline=(20, 110, 60), width=14); d.text((58, 3 * c + 72), 'バス', font=font(F_BLACK, 70), fill=(20, 110, 60))
    save(im, 'streetsigns.png')

if __name__ == '__main__':
    asphalt(); pavers(); concrete()
    for s in range(5): facade(s)
    shops(); vsigns(); billboards(); streetsigns()
    print('textures in', OUT, sorted(os.listdir(OUT)))
