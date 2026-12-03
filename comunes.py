"""REDESA · Lima Jardín Residencial — escena de áreas comunes (sin casas).

Uso:  blender -b -P comunes.py -- <vistas|all> <ancho> <alto> <muestras> [preview]
Ejemplo: blender -b -P comunes.py -- all 2560 1440 384
Los renders salen en la carpeta ./renders
"""
import bpy, bmesh, json, math, random, os, sys, time, urllib.request
import numpy as np
from mathutils import Vector, Euler, Matrix
from mathutils.geometry import tessellate_polygon

BASE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
VIEWS_ARG = ARGS[0] if len(ARGS) > 0 else 'all'
RW = int(ARGS[1]) if len(ARGS) > 1 else 2560
RH = int(ARGS[2]) if len(ARGS) > 2 else 1440
SPP = int(ARGS[3]) if len(ARGS) > 3 else 384
PREVIEW = len(ARGS) > 4 and ARGS[4] == 'preview'
OUT = os.path.join(BASE, 'renders'); os.makedirs(OUT, exist_ok=True)
CACHE = os.path.join(BASE, 'assets'); os.makedirs(CACHE, exist_ok=True)
T0 = time.time()
def log(*a): print('[REDESA %6.1fs]' % (time.time() - T0), *a, flush=True)

D = json.load(open(os.path.join(BASE, 'site.json')))
R = random.Random(7)
UH, VH, O = np.array(D['uh']), np.array(D['vh']), np.array(D['O'])
C = np.array(D['site']).mean(0)
PHI = math.atan2(UH[1], UH[0])
def UV(u, v, z=None):
    e = O + u * UH + v * VH
    return (e[0] - C[0], e[1] - C[1]) if z is None else (e[0] - C[0], e[1] - C[1], z)
def EN2(e, n): return (e - C[0], n - C[1])
def toUVp(p): e = p[0] - O[0]; n = p[1] - O[1]; return (e * UH[0] + n * UH[1], e * VH[0] + n * VH[1])
SITEUV = [toUVp(p) for p in D['site']]
def pip(poly, x, y):
    """vectorised point-in-polygon (even-odd). poly: list of (x,y); x,y arrays"""
    x = np.asarray(x, float); y = np.asarray(y, float); c = np.zeros(x.shape, bool); n = len(poly)
    for i in range(n):
        ax, ay = poly[i]; bx, by = poly[i - 1]
        cond = ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / ((by - ay) if by != ay else 1e-9) + ax)
        c ^= cond
    return c
def in_site(u, v): return bool(pip(SITEUV, [u], [v])[0])
# east boundary (entrance side): line P5->P6 in UV
P5, P6 = np.array([321.2, -11.9]), np.array([302.07, 57.78])
DB = (P6 - P5) / np.linalg.norm(P6 - P5); NB = np.array([DB[1], -DB[0]])  # NB points outward (east)
def uB(v): return P5[0] + (v - P5[1]) / DB[1] * DB[0]
def site_vtop(u):
    vs = np.arange(0, 130, 0.25); m = pip(SITEUV, np.full_like(vs, u), vs); return vs[m].max()

# ---------------------------------------------------------------- reset / gpu
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
def setup_gpu():
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try:
                prefs.compute_device_type = t
                try: prefs.refresh_devices()
                except Exception: prefs.get_devices()
                devs = [d for d in prefs.devices if d.type == t]
                if devs:
                    for d in prefs.devices: d.use = (d.type == t)
                    scene.cycles.device = 'GPU'
                    log('GPU:', t, [d.name for d in devs]); return True
            except Exception: pass
    except Exception as e: log('gpu', e)
    scene.cycles.device = 'CPU'; log('Render en CPU'); return False
GPU = setup_gpu()

# ---------------------------------------------------------------- Poly Haven (texturas y cielos reales)
UA = {'User-Agent': 'REDESA-LimaJardin-render/1.0'}
OFFLINE = False
def http_json(url, cache=None, max_age=86400 * 30):
    if cache:
        cp = os.path.join(CACHE, cache)
        if os.path.exists(cp) and time.time() - os.path.getmtime(cp) < max_age: return json.load(open(cp, encoding='utf-8'))
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r: data = json.loads(r.read().decode('utf-8'))
    if cache: json.dump(data, open(os.path.join(CACHE, cache), 'w', encoding='utf-8'))
    return data
def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000: return path
    log('descargando', os.path.basename(path))
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r, open(path + '.part', 'wb') as f:
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b)
    os.replace(path + '.part', path); return path
PHIDX = {}
def ph_index(t):
    global OFFLINE
    if OFFLINE: return {}
    if t not in PHIDX:
        try: PHIDX[t] = http_json('https://api.polyhaven.com/assets?t=' + t, cache='ph_%s.json' % t)
        except Exception as e:
            log('Poly Haven no disponible (se usan materiales procedurales):', repr(e)[:120]); OFFLINE = True; PHIDX[t] = {}
    return PHIDX[t]
def ph_rank(t, words, avoid=(), need=()):
    idx = ph_index(t); res = []
    for aid, a in idx.items():
        hay = ' '.join([aid.replace('_', ' '), a.get('name', '').lower()] + [x.lower() for x in a.get('tags', [])] + [x.lower() for x in a.get('categories', [])])
        if any(w in hay for w in avoid): continue
        if need and not all(w in hay for w in need): continue
        s = 0
        for i, w in enumerate(words):
            if w in hay: s += (len(words) - i) * 2 + (2 if w in aid.replace('_', ' ') else 0)
        if s <= 0: continue
        s += min(a.get('download_count', 0), 300000) / 300000.0
        res.append((s, aid))
    res.sort(reverse=True); return [a for s, a in res]
def ph_files(aid): return http_json('https://api.polyhaven.com/files/' + aid, cache='phf_%s.json' % aid)
def ph_tex_maps(aid, res='2k'):
    f = ph_files(aid); out = {}
    for key, names in (('diff', ['Diffuse', 'diff']), ('rough', ['Rough', 'rough']), ('nor', ['nor_gl', 'Normal']), ('arm', ['arm'])):
        for n in names:
            if n in f:
                r = res if res in f[n] else sorted(f[n].keys())[0]
                d = f[n][r]; fmt = 'jpg' if 'jpg' in d else ('png' if 'png' in d else None)
                if fmt:
                    url = d[fmt]['url']; out[key] = download(url, os.path.join(CACHE, os.path.basename(url).split('?')[0])); break
    return out

# ---------------------------------------------------------------- texturas generadas (hojas, frondas, flores)
def np_image(name, arr):
    h, w, _ = arr.shape
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    img.pixels.foreach_set(arr.astype(np.float32).ravel()); img.pack(); return img
def gen_frond(n=1024):
    h, w = n * 2, n // 2
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); yn = y / h; xa = np.abs((x / w) * 2 - 1)   # xa: 0 rachis .. 1 edge (=1.0 m)
    rr = np.random.RandomState(3)
    N = 72
    y0 = yn - xa * 0.7 / 4.2
    idx = np.floor(y0 * N); ph = y0 * N - idx
    Lx = 0.96 * np.maximum(np.sin(np.pi * np.clip((y0 - 0.04) * 1.06, 0, 1)), 0) ** 0.65 + 0.03
    Lx = np.where(y0 < 0.04, 0, Lx)
    wf = 0.62 * np.clip(1 - xa / np.maximum(Lx, 1e-3), 0, 1) ** 0.45 + 0.06
    hsh = (np.sin(idx * 12.9898 + (x > w / 2) * 78.233) * 43758.5453) % 1.0
    inside = (xa < Lx) & (ph < wf) & (hsh > 0.07) & (y0 > 0.035)
    rach = (xa < 0.018 + 0.01 * (1 - yn)) & (yn < 0.985)
    a = (inside | rach).astype(np.float32)
    shade = 0.75 + 0.25 * np.clip(xa / np.maximum(Lx, 1e-3), 0, 1) + 0.15 * (hsh - 0.5)
    mid = np.abs(ph - wf * 0.5) < 0.05
    shade = np.where(mid & inside, shade * 1.15, shade)
    col = np.stack([0.26 * shade, 0.42 * shade, 0.12 * shade], -1)
    col = np.where(rach[..., None], np.array([0.55, 0.55, 0.25]), col)
    tipy = np.clip((xa / np.maximum(Lx, 1e-3) - 0.8) * 3, 0, 1)[..., None] * (hsh[..., None] > 0.6)
    col = col * (1 - 0.35 * tipy) + np.array([0.45, 0.38, 0.15]) * 0.35 * tipy
    return np_image('frond_tex', np.dstack([col, a]))
def gen_leafclump(n=256, nl=9, seed=1, narrow=1.0):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n - 0.5
    rr = np.random.RandomState(seed); A = np.zeros((n, n), np.float32); S = np.zeros((n, n), np.float32)
    for k in range(nl):
        ang = 2 * math.pi * k / nl + rr.uniform(-0.3, 0.3); L = rr.uniform(0.28, 0.44); Wd = rr.uniform(0.07, 0.11) * narrow
        c, s = math.cos(ang), math.sin(ang); px = x * c + y * s; py = -x * s + y * c
        t = px / L
        inside = (t > 0.05) & (t < 1) & (np.abs(py) < Wd * np.maximum(np.sin(np.pi * np.clip(t, 0, 1)), 0) ** 0.8)
        sh = rr.uniform(0.75, 1.0) * (0.85 + 0.15 * np.sign(py)) * (1 - 0.25 * (np.abs(py) < 0.006))
        A = np.where(inside, 1, A); S = np.where(inside, sh, S)
    col = np.stack([S, S, S], -1)
    return np.dstack([col, A])
def gen_blossom(n=256, seed=2):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n - 0.5
    rr = np.random.RandomState(seed); A = np.zeros((n, n), np.float32); S = np.zeros((n, n), np.float32)
    for k in range(70):
        r = 0.42 * math.sqrt(rr.uniform()); a = rr.uniform(0, 6.283); cx, cy = r * math.cos(a), r * math.sin(a); rad = rr.uniform(0.025, 0.05)
        d = np.hypot(x - cx, y - cy); ins = d < rad
        A = np.where(ins, 1, A); S = np.where(ins, rr.uniform(0.75, 1.0) * (1 - 0.3 * d / rad), S)
    return np.dstack([np.stack([S, S, S], -1), A])
def gen_bigleaf(n=512):
    h, w = n, n // 2
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); yn = y / h; xn = (x / w) * 2 - 1
    prof = np.maximum(np.sin(np.pi * np.clip(yn, 0, 1)), 0) ** 1.1
    inside = np.abs(xn) < prof * 0.95
    tears = (np.sin(yn * 23 + (xn > 0) * 2.0) > 0.985) & (np.abs(xn) > 0.45)
    A = (inside & ~tears & (yn > 0.02)).astype(np.float32)
    S = 0.8 + 0.2 * np.abs(xn) - 0.25 * (np.abs(xn) < 0.03) + 0.05 * np.sin(yn * 140 + xn * 6)
    return np.dstack([np.stack([S, S, S], -1), A])
log('generando texturas de vegetación')
FROND = gen_frond(512 if PREVIEW else 1024)
LEAF = np_image('leaf_tex', gen_leafclump(256, 9, 1))
LEAF2 = np_image('leaf2_tex', gen_leafclump(256, 14, 5, 0.6))
BLOSSOM = np_image('blossom_tex', gen_blossom(256))
BIGLEAF = np_image('bigleaf_tex', gen_bigleaf(512))

# ---------------------------------------------------------------- materiales
def new_mat(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; return m, nt.nodes, nt.links, nt.nodes.get('Principled BSDF')
def coord(ns, ln, scale=1.0, vec=None):
    tc = ns.new('ShaderNodeTexCoord'); mp = ns.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale) if not isinstance(scale, tuple) else scale
    ln.new(tc.outputs['Object'], mp.inputs['Vector']); return mp.outputs['Vector']
def noise(ns, ln, vec, scale, detail=6, rough=0.55):
    n = ns.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
    ln.new(vec, n.inputs['Vector']); return n
def mixc(ns, ln, fac, a, b, blend='MIX'):
    m = ns.new('ShaderNodeMix'); m.data_type = 'RGBA'; m.blend_type = blend
    for sock, val in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(val, (float, int)): sock.default_value = val
        elif isinstance(val, tuple): sock.default_value = (*val[:3], 1) if len(val) >= 3 else val
        else: ln.new(val, sock)
    return m.outputs[2]
def bump(ns, ln, p, h, strength=0.3, dist=0.05):
    b = ns.new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength; b.inputs['Distance'].default_value = dist
    ln.new(h, b.inputs['Height']); ln.new(b.outputs['Normal'], p.inputs['Normal']); return b
def simple(name, col, rough=0.8, metal=0.0, nz=None, bmp=None, emit=None, coat=0.0):
    m, ns, ln, p = new_mat(name)
    p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if coat: p.inputs['Coat Weight'].default_value = coat
    v = coord(ns, ln)
    if nz:  # (scale, col2, amount)
        n = noise(ns, ln, v, nz[0], 8); c = mixc(ns, ln, nz[2] if len(nz) > 2 else 1.0, col, nz[1]);
        m2 = ns.new('ShaderNodeMix'); m2.data_type = 'RGBA'; ln.new(n.outputs['Fac'], m2.inputs[0]); m2.inputs[6].default_value = (*col, 1); m2.inputs[7].default_value = (*nz[1], 1)
        ln.new(m2.outputs[2], p.inputs['Base Color'])
    if bmp:
        n2 = noise(ns, ln, v, bmp[0], 10); bump(ns, ln, p, n2.outputs['Fac'], bmp[1], bmp[2] if len(bmp) > 2 else 0.02)
    if emit:
        p.inputs['Emission Color'].default_value = (*emit[0], 1); p.inputs['Emission Strength'].default_value = emit[1]
    return m
def ph_material(name, words, fallback, size=None, tint=None, avoid=(), nor=1.0, rough_add=0.0, sat=1.0, val=1.0, need=(), prefer=()):
    """Material from a Poly Haven texture (downloaded in the PC). Falls back to a procedural material."""
    if not OFFLINE:
        try:
            idx = ph_index('textures'); first = [p for p in prefer if p in idx]
            for aid in (first or ph_rank('textures', words, avoid, need))[:1]:
                maps = ph_tex_maps(aid, '1k' if PREVIEW else '2k')
                if 'diff' not in maps: continue
                info = PHIDX['textures'].get(aid, {}); dims = info.get('dimensions') or [2000, 2000]
                sz = size or max(dims[0], 1) / 1000.0
                m, ns, ln, p = new_mat(name)
                vec = coord(ns, ln, 1.0 / sz)
                def img(path, cs):
                    t = ns.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True); t.image.colorspace_settings.name = cs
                    t.projection = 'BOX'; t.projection_blend = 0.25; ln.new(vec, t.inputs['Vector']); return t
                d = img(maps['diff'], 'sRGB')
                hsv = ns.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = sat; hsv.inputs['Value'].default_value = val
                ln.new(d.outputs['Color'], hsv.inputs['Color']); c = hsv.outputs['Color']
                if tint: c = mixc(ns, ln, 1.0, c, tint, 'MULTIPLY')
                # anti-repetición: variación suave a gran escala
                n = noise(ns, ln, coord(ns, ln, 1.0), 0.08, 3); c = mixc(ns, ln, 0.25, c, n.outputs['Color'], 'OVERLAY')
                ln.new(c, p.inputs['Base Color'])
                if 'rough' in maps:
                    r = img(maps['rough'], 'Non-Color')
                    if rough_add:
                        ma = ns.new('ShaderNodeMath'); ma.operation = 'ADD'; ma.use_clamp = True; ma.inputs[1].default_value = rough_add
                        ln.new(r.outputs['Color'], ma.inputs[0]); ln.new(ma.outputs[0], p.inputs['Roughness'])
                    else: ln.new(r.outputs['Color'], p.inputs['Roughness'])
                elif 'arm' in maps:
                    r = img(maps['arm'], 'Non-Color'); sp = ns.new('ShaderNodeSeparateColor'); ln.new(r.outputs['Color'], sp.inputs['Color']); ln.new(sp.outputs[1], p.inputs['Roughness'])
                if 'nor' in maps:
                    nn = img(maps['nor'], 'Non-Color'); nm = ns.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nor
                    ln.new(nn.outputs['Color'], nm.inputs['Color']); ln.new(nm.outputs['Normal'], p.inputs['Normal'])
                log('textura', name, '<-', aid); return m
        except Exception as e: log('textura falló', name, repr(e)[:120])
    return fallback()

def m_pavers():  # adoquín arena (banquetas y explanada)
    m, ns, ln, p = new_mat('adoquin'); v = coord(ns, ln)
    b = ns.new('ShaderNodeTexBrick'); ln.new(v, b.inputs['Vector']); b.offset = 0.5
    b.inputs['Scale'].default_value = 1.0; b.inputs['Brick Width'].default_value = 0.2; b.inputs['Row Height'].default_value = 0.1
    b.inputs['Mortar Size'].default_value = 0.004; b.inputs['Mortar Smooth'].default_value = 0.3
    b.inputs['Color1'].default_value = (0.62, 0.52, 0.40, 1); b.inputs['Color2'].default_value = (0.52, 0.43, 0.33, 1); b.inputs['Mortar'].default_value = (0.25, 0.22, 0.18, 1)
    n = noise(ns, ln, v, 6, 8); c = mixc(ns, ln, 0.3, b.outputs['Color'], n.outputs['Color'], 'OVERLAY'); ln.new(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.85; bump(ns, ln, p, b.outputs['Fac'], 0.5, 0.01); return m
def m_stamped():  # concreto estampado (avenida)
    m, ns, ln, p = new_mat('estampado'); v = coord(ns, ln)
    b = ns.new('ShaderNodeTexBrick'); ln.new(v, b.inputs['Vector']); b.offset = 0.0
    b.inputs['Scale'].default_value = 1.0; b.inputs['Brick Width'].default_value = 3.0; b.inputs['Row Height'].default_value = 1.5
    b.inputs['Mortar Size'].default_value = 0.012
    b.inputs['Color1'].default_value = (0.36, 0.30, 0.24, 1); b.inputs['Color2'].default_value = (0.33, 0.28, 0.22, 1); b.inputs['Mortar'].default_value = (0.20, 0.18, 0.15, 1)
    n = noise(ns, ln, v, 0.9, 10); n2 = noise(ns, ln, v, 18, 12)
    c = mixc(ns, ln, 0.35, b.outputs['Color'], n.outputs['Color'], 'OVERLAY'); c = mixc(ns, ln, 0.2, c, n2.outputs['Color'], 'OVERLAY')
    ln.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.8
    mh = ns.new('ShaderNodeMath'); mh.operation = 'ADD'; ln.new(b.outputs['Fac'], mh.inputs[0]); ln.new(n2.outputs['Fac'], mh.inputs[1])
    bump(ns, ln, p, mh.outputs[0], 0.25, 0.01); return m
def m_stonewall(name='piedra', scale=2.2, base=(0.42, 0.37, 0.31)):  # piedra braza
    m, ns, ln, p = new_mat(name); v = coord(ns, ln, (scale, scale, scale * 1.6))
    vo = ns.new('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; ln.new(v, vo.inputs['Vector'])
    vc = ns.new('ShaderNodeTexVoronoi'); ln.new(v, vc.inputs['Vector'])
    cr = ns.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements; e[0].position = 0.0; e[0].color = (0.18, 0.16, 0.14, 1); e[1].position = 0.07; e[1].color = (1, 1, 1, 1)
    ln.new(vo.outputs['Distance'], cr.inputs['Fac'])
    pal = ns.new('ShaderNodeValToRGB'); pe = pal.color_ramp.elements; pe[0].color = (*base, 1); pe[1].color = (base[0] * 1.35, base[1] * 1.3, base[2] * 1.25, 1)
    x = pal.color_ramp.elements.new(0.5); x.color = (base[0] * 0.8, base[1] * 0.78, base[2] * 0.75, 1)
    sp = ns.new('ShaderNodeSeparateColor'); ln.new(vc.outputs['Color'], sp.inputs['Color']); ln.new(sp.outputs[0], pal.inputs['Fac'])
    n = noise(ns, ln, v, 9, 10)
    c = mixc(ns, ln, 1.0, pal.outputs['Color'], cr.outputs['Color'], 'MULTIPLY'); c = mixc(ns, ln, 0.3, c, n.outputs['Color'], 'OVERLAY')
    ln.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.92
    mh = ns.new('ShaderNodeMath'); mh.operation = 'MULTIPLY_ADD'; ln.new(n.outputs['Fac'], mh.inputs[0]); mh.inputs[1].default_value = 0.15
    ln.new(cr.outputs['Color'], mh.inputs[2]); bump(ns, ln, p, mh.outputs[0], 0.8, 0.04); return m
def m_wood(name, base, dark, scale=5):
    m, ns, ln, p = new_mat(name); v = coord(ns, ln, (1, 1, 1))
    mp = ns.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale * 0.2, scale * 0.2, scale * 4)
    ln.new(v, mp.inputs['Vector'])
    wv = ns.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.inputs['Scale'].default_value = 3; wv.inputs['Distortion'].default_value = 6; wv.inputs['Detail'].default_value = 4
    ln.new(mp.outputs['Vector'], wv.inputs['Vector'])
    c = mixc(ns, ln, wv.outputs['Fac'], dark, base); ln.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.6
    bump(ns, ln, p, wv.outputs['Fac'], 0.15, 0.005); return m
def m_thatch(name='palapa'):
    m, ns, ln, p = new_mat(name); v = coord(ns, ln)
    mp = ns.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (55, 55, 2.5); ln.new(v, mp.inputs['Vector'])
    n = noise(ns, ln, mp.outputs['Vector'], 4, 12, 0.7)
    cr = ns.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements; e[0].color = (0.14, 0.09, 0.04, 1); e[0].position = 0.35; e[1].color = (0.52, 0.40, 0.21, 1); e[1].position = 0.7
    ln.new(n.outputs['Fac'], cr.inputs['Fac']); n2 = noise(ns, ln, v, 0.8, 4)
    c = mixc(ns, ln, 0.3, cr.outputs['Color'], n2.outputs['Color'], 'OVERLAY'); ln.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = 1.0
    bump(ns, ln, p, n.outputs['Fac'], 1.0, 0.05); return m
def m_water():
    m, ns, ln, p = new_mat('agua')
    p.inputs['Base Color'].default_value = (0.62, 0.92, 0.92, 1); p.inputs['Roughness'].default_value = 0.01
    p.inputs['Transmission Weight'].default_value = 1.0; p.inputs['IOR'].default_value = 1.333
    v = coord(ns, ln); n = noise(ns, ln, v, 1.6, 4); n2 = noise(ns, ln, v, 7, 3)
    mh = ns.new('ShaderNodeMath'); mh.operation = 'ADD'; ln.new(n.outputs['Fac'], mh.inputs[0]); ln.new(n2.outputs['Fac'], mh.inputs[1])
    bump(ns, ln, p, mh.outputs[0], 0.12, 0.02)
    return m
def m_pooltile():
    m, ns, ln, p = new_mat('azulejo'); v = coord(ns, ln)
    b = ns.new('ShaderNodeTexBrick'); ln.new(v, b.inputs['Vector']); b.offset = 0.0
    b.inputs['Brick Width'].default_value = 0.05; b.inputs['Row Height'].default_value = 0.05; b.inputs['Mortar Size'].default_value = 0.002
    b.inputs['Color1'].default_value = (0.32, 0.74, 0.78, 1); b.inputs['Color2'].default_value = (0.26, 0.68, 0.74, 1); b.inputs['Mortar'].default_value = (0.75, 0.8, 0.8, 1)
    ln.new(b.outputs['Color'], p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.15
    p.inputs['Emission Color'].default_value = (0.4, 0.85, 0.95, 1); p.inputs['Emission Strength'].default_value = 0.0
    return m
def m_lawn(name, c1, c2):
    m, ns, ln, p = new_mat(name); v = coord(ns, ln)
    n1 = noise(ns, ln, v, 0.25, 5); n2 = noise(ns, ln, v, 45, 10); n3 = noise(ns, ln, v, 3, 8)
    c = mixc(ns, ln, n1.outputs['Fac'], c1, c2); c = mixc(ns, ln, 0.35, c, n2.outputs['Color'], 'OVERLAY')
    c = mixc(ns, ln, 0.2, c, n3.outputs['Color'], 'OVERLAY')
    ln.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.95; bump(ns, ln, p, n2.outputs['Fac'], 0.4, 0.01); return m
def m_foliage(name, tex_leaf, tex_fl, transl=0.35):
    """Card foliage: per-vertex color 'col', flower selector 'fl'."""
    m, ns, ln, p = new_mat(name)
    uvn = ns.new('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
    tl = ns.new('ShaderNodeTexImage'); tl.image = tex_leaf; tl.interpolation = 'Closest' if False else 'Linear'; ln.new(uvn.outputs['UV'], tl.inputs['Vector'])
    tf = ns.new('ShaderNodeTexImage'); tf.image = tex_fl; ln.new(uvn.outputs['UV'], tf.inputs['Vector'])
    ac = ns.new('ShaderNodeAttribute'); ac.attribute_name = 'col'; af = ns.new('ShaderNodeAttribute'); af.attribute_name = 'fl'
    tex = mixc(ns, ln, af.outputs['Fac'], tl.outputs['Color'], tf.outputs['Color'])
    col = mixc(ns, ln, 1.0, tex, ac.outputs['Color'], 'MULTIPLY')
    am = ns.new('ShaderNodeMix'); am.data_type = 'FLOAT'; ln.new(af.outputs['Fac'], am.inputs[0]); ln.new(tl.outputs['Alpha'], am.inputs[2]); ln.new(tf.outputs['Alpha'], am.inputs[3])
    ln.new(col, p.inputs['Base Color']); ln.new(am.outputs[0], p.inputs['Alpha']); p.inputs['Roughness'].default_value = 0.5
    p.inputs['Subsurface Weight'].default_value = 0.0
    # translucency for backlit leaves
    out = ns.get('Material Output'); tr = ns.new('ShaderNodeBsdfTranslucent'); ln.new(col, tr.inputs['Color'])
    tp = ns.new('ShaderNodeBsdfTransparent'); mx1 = ns.new('ShaderNodeMixShader'); mx1.inputs[0].default_value = transl
    ln.new(p.outputs['BSDF'], mx1.inputs[1]); ln.new(tr.outputs['BSDF'], mx1.inputs[2])
    mx2 = ns.new('ShaderNodeMixShader'); ln.new(am.outputs[0], mx2.inputs[0]); ln.new(tp.outputs['BSDF'], mx2.inputs[1]); ln.new(mx1.outputs['Shader'], mx2.inputs[2])
    ln.new(mx2.outputs['Shader'], out.inputs['Surface'])
    return m
def m_frond(name, tint=(1, 1, 1), dry=0.0):
    m, ns, ln, p = new_mat(name)
    uvn = ns.new('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
    t = ns.new('ShaderNodeTexImage'); t.image = FROND; ln.new(uvn.outputs['UV'], t.inputs['Vector'])
    oi = ns.new('ShaderNodeObjectInfo')
    hsv = ns.new('ShaderNodeHueSaturation'); ln.new(t.outputs['Color'], hsv.inputs['Color'])
    mr = ns.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.8; mr.inputs['To Max'].default_value = 1.15; ln.new(oi.outputs['Random'], mr.inputs['Value']); ln.new(mr.outputs['Result'], hsv.inputs['Value'])
    c = mixc(ns, ln, 1.0, hsv.outputs['Color'], tint, 'MULTIPLY')
    if dry: c = mixc(ns, ln, dry, c, (0.32, 0.22, 0.10))
    ln.new(c, p.inputs['Base Color']); ln.new(t.outputs['Alpha'], p.inputs['Alpha']); p.inputs['Roughness'].default_value = 0.45
    out = ns.get('Material Output'); tr = ns.new('ShaderNodeBsdfTranslucent'); ln.new(c, tr.inputs['Color'])
    tp = ns.new('ShaderNodeBsdfTransparent'); mx1 = ns.new('ShaderNodeMixShader'); mx1.inputs[0].default_value = 0.3
    ln.new(p.outputs['BSDF'], mx1.inputs[1]); ln.new(tr.outputs['BSDF'], mx1.inputs[2])
    mx2 = ns.new('ShaderNodeMixShader'); ln.new(t.outputs['Alpha'], mx2.inputs[0]); ln.new(tp.outputs['BSDF'], mx2.inputs[1]); ln.new(mx1.outputs['Shader'], mx2.inputs[2])
    ln.new(mx2.outputs['Shader'], out.inputs['Surface']); return m
def m_trunk(name, base, rings=True, smooth=False):
    m, ns, ln, p = new_mat(name); v = coord(ns, ln)
    n = noise(ns, ln, v, 30, 10)
    if rings:
        sep = ns.new('ShaderNodeSeparateXYZ'); ln.new(v, sep.inputs['Vector'])
        wv = ns.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 3.0; wv.inputs['Distortion'].default_value = 1.5
        ln.new(v, wv.inputs['Vector'])
        c = mixc(ns, ln, 0.18, base, wv.outputs['Color'], 'MULTIPLY'); h = wv.outputs['Fac']
    else:
        c = base; h = n.outputs['Fac']
    c = mixc(ns, ln, 0.3, c, n.outputs['Color'], 'OVERLAY'); ln.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = 0.85
    bump(ns, ln, p, h, 0.6 if rings else 0.2, 0.02); return m
def m_glowlamp(name, col=(1.0, 0.72, 0.42)):
    m, ns, ln, p = new_mat(name); p.inputs['Base Color'].default_value = (*col, 1)
    p.inputs['Emission Color'].default_value = (*col, 1); p.inputs['Emission Strength'].default_value = 0.0; return m

log('materiales')
MAT = {}
MAT['adoquin'] = ph_material('adoquin', ['paving', 'cobblestone', 'pavement'], m_pavers, size=None, avoid=('wet', 'moss', 'grass', 'snow'), need=('floor',))
MAT['estampado'] = m_stamped()
MAT['calle'] = ph_material('calle', ['cobblestone', 'cobble', 'paving stones'], m_pavers, avoid=('wet', 'moss', 'grass', 'snow', 'mossy'), sat=0.8, need=('floor',))
MAT['banqueta'] = ph_material('banqueta', ['concrete floor', 'concrete', 'pavement'], lambda: simple('banqueta', (0.66, 0.62, 0.55), 0.85, nz=(4, (0.58, 0.55, 0.50)), bmp=(50, 0.15)), avoid=('wet', 'moss', 'damaged', 'broken', 'dirty', 'painted'), tint=(1.0, 0.95, 0.86))
MAT['piedra'] = ph_material('piedra', ['stone wall', 'rock wall', 'stone', 'wall'], m_stonewall, avoid=('brick', 'moss', 'snow', 'mossy', 'plaster', 'tiles', 'roof'), need=('wall',))
MAT['cantera'] = ph_material('cantera', ['travertine', 'limestone', 'sandstone', 'stone tiles', 'floor tiles'], lambda: simple('cantera', (0.60, 0.53, 0.43), 0.75, nz=(6, (0.50, 0.44, 0.35)), bmp=(80, 0.15)), avoid=('wall', 'brick', 'moss', 'dirty', 'damaged', 'broken', 'rough', 'marble', 'black', 'roof'), tint=(0.95, 0.88, 0.76), sat=0.6, size=2.0, prefer=('sandstone_blocks_08', 'sandstone_blocks_04', 'red_sandstone_pavement'))
MAT['estuco'] = ph_material('estuco', ['plaster', 'stucco', 'painted plaster'], lambda: simple('estuco', (0.80, 0.70, 0.56), 0.92, nz=(2.5, (0.74, 0.64, 0.50)), bmp=(30, 0.12)), avoid=('brick', 'damaged', 'broken', 'tiles', 'dirty', 'graffiti'), tint=(0.93, 0.84, 0.70), sat=0.4)
MAT['tzalam'] = ph_material('tzalam', ['wood planks', 'planks', 'wood'], lambda: m_wood('tzalam', (0.46, 0.27, 0.14), (0.30, 0.16, 0.08)), avoid=('painted', 'floor tiles', 'rotten', 'old', 'grey', 'gray'), tint=(0.95, 0.75, 0.6), need=('wood',))
MAT['viga'] = m_wood('viga', (0.30, 0.17, 0.08), (0.17, 0.09, 0.04), 3)
MAT['palapa'] = ph_material('palapa', ['thatch'], m_thatch, prefer=('thatch_roof_angled',), size=1.2, sat=0.9)
MAT['agua'] = m_water(); MAT['azulejo'] = m_pooltile()
MAT['cesped'] = ph_material('cesped', ['lawn', 'grass'], lambda: m_lawn('cesped', (0.10, 0.20, 0.04), (0.20, 0.30, 0.07)), avoid=('rock', 'path', 'dead', 'dry', 'snow', 'leaves', 'flowers', 'mud', 'dirt', 'moss', 'thatch', 'roof'), size=3.0, prefer=('leafy_grass',), tint=(0.82, 1.0, 0.66), sat=1.15)
MAT['lote'] = ph_material('lote', ['grass', 'meadow', 'lawn'], lambda: m_lawn('lote', (0.16, 0.22, 0.06), (0.26, 0.29, 0.10)), avoid=('rock', 'path', 'snow', 'leaves', 'flowers', 'mud', 'moss', 'stone', 'thatch', 'roof'), size=4.0, sat=1.05, val=0.95, tint=(0.88, 1.0, 0.7), prefer=('leafy_grass',))
MAT['tierra'] = ph_material('tierra', ['dry dirt', 'dirt road', 'dirt', 'soil'], lambda: simple('tierra', (0.32, 0.24, 0.16), 1.0, nz=(1.0, (0.24, 0.18, 0.12)), bmp=(30, 0.4)), avoid=('grass', 'leaves', 'snow', 'wet', 'mud', 'forest', 'rocks', 'rock', 'stones', 'pebbles'))
MAT['corteza'] = simple('corteza', (0.24, 0.14, 0.07), 1.0, nz=(25, (0.14, 0.08, 0.04)), bmp=(60, 0.8))
MAT['grava'] = ph_material('grava', ['gravel', 'pebbles'], lambda: simple('grava', (0.62, 0.58, 0.52), 0.9, nz=(40, (0.45, 0.42, 0.38)), bmp=(60, 0.6)), avoid=('grass', 'snow', 'wet', 'moss'))
MAT['adobe'] = simple('adobe', (0.55, 0.33, 0.20), 0.95, nz=(3, (0.46, 0.27, 0.16)), bmp=(12, 0.4))
MAT['bronce'] = simple('bronce', (0.26, 0.17, 0.10), 0.35, metal=0.9)
MAT['metal'] = simple('metal', (0.08, 0.08, 0.08), 0.4, metal=0.6)
MAT['vidrio'] = simple('vidrio', (0.05, 0.07, 0.08), 0.03, coat=1.0)
MAT['cojin'] = simple('cojin', (0.86, 0.80, 0.68), 0.95, bmp=(150, 0.1))
MAT['cojin2'] = simple('cojin2', (0.70, 0.36, 0.18), 0.95, bmp=(150, 0.1))
MAT['cojin3'] = simple('cojin3', (0.78, 0.58, 0.20), 0.95, bmp=(150, 0.1))
MAT['tela'] = simple('tela', (0.90, 0.86, 0.78), 0.9)
MAT['teal'] = simple('teal', (0.05, 0.34, 0.36), 0.45)
MAT['concreto'] = simple('concreto', (0.56, 0.54, 0.50), 0.85, nz=(3, (0.48, 0.46, 0.43)), bmp=(40, 0.15))
MAT['mojonera'] = simple('mojonera', (0.82, 0.80, 0.76), 0.8)
MAT['roca'] = simple('roca', (0.36, 0.33, 0.29), 0.9, nz=(2, (0.25, 0.23, 0.20)), bmp=(5, 0.9, 0.1))
MAT['cascada'] = simple('cascada', (0.85, 0.92, 0.95), 0.25, nz=(30, (0.55, 0.70, 0.75)))
MAT['farol'] = m_glowlamp('farol'); MAT['foco'] = m_glowlamp('foco', (1.0, 0.78, 0.5)); MAT['letras_luz'] = m_glowlamp('letras_luz', (1.0, 0.75, 0.45))
MAT['bolardo'] = m_glowlamp('bolardo', (1.0, 0.78, 0.5))
MAT['fuego'] = m_glowlamp('fuego', (1.0, 0.42, 0.08))
MAT['coco_tronco'] = m_trunk('coco_tronco', (0.30, 0.26, 0.21), True)
MAT['real_tronco'] = m_trunk('real_tronco', (0.33, 0.32, 0.30), False)
MAT['capitel'] = simple('capitel', (0.18, 0.32, 0.10), 0.35, nz=(10, (0.13, 0.25, 0.07)))
MAT['corteza_arbol'] = m_trunk('corteza_arbol', (0.30, 0.25, 0.20), False)
MAT['fronda'] = m_frond('fronda', (1, 1, 1)); MAT['fronda_real'] = m_frond('fronda_real', (0.92, 1.05, 0.9)); MAT['fronda_seca'] = m_frond('fronda_seca', (1, 1, 1), 0.85)
MAT['coco'] = simple('coco', (0.45, 0.42, 0.12), 0.5)
MAT['tallo'] = simple('tallo', (0.13, 0.15, 0.06), 0.8, nz=(8, (0.20, 0.16, 0.08)))
MAT['follaje'] = m_foliage('follaje', LEAF, BLOSSOM)
MAT['follaje_fino'] = m_foliage('follaje_fino', LEAF2, BLOSSOM)
MAT['hoja_grande'] = m_foliage('hoja_grande', BIGLEAF, BIGLEAF, 0.45)
MAT['teja_barro'] = ph_material('teja_barro', ['roof tiles', 'clay roof', 'terracotta roof', 'roof'], lambda: simple('teja_barro', (0.46, 0.20, 0.10), 0.8, nz=(2, (0.38, 0.16, 0.08)), bmp=(6, 0.5)), avoid=('slate', 'metal', 'shingle', 'thatch', 'wood', 'concrete'), need=('roof',))
MAT['shingle'] = ph_material('shingle', ['shingle', 'roof shingles', 'asphalt shingles'], lambda: simple('shingle', (0.07, 0.07, 0.075), 0.9, nz=(20, (0.11, 0.11, 0.115)), bmp=(25, 0.6)), avoid=('wood shingle', 'clay', 'terracotta', 'thatch'), need=('roof',), sat=0.2, val=0.55)
m_, ns_, ln_, p_ = new_mat('vidrio_claro'); p_.inputs['Base Color'].default_value = (0.85, 0.92, 0.92, 1); p_.inputs['Roughness'].default_value = 0.02
p_.inputs['Transmission Weight'].default_value = 1.0; p_.inputs['IOR'].default_value = 1.45; MAT['vidrio_claro'] = m_
MAT['led'] = m_glowlamp('led', (1.0, 0.80, 0.55)); MAT['led_color'] = m_glowlamp('led_color', (0.35, 0.30, 1.0))
MAT['tierra_clara'] = simple('tierra_clara', (0.62, 0.50, 0.37), 1.0, nz=(1.5, (0.55, 0.43, 0.31)), bmp=(40, 0.4))
MAT['canto'] = simple('canto', (0.55, 0.54, 0.52), 0.6, nz=(8, (0.40, 0.40, 0.39)))
MAT['cactus'] = simple('cactus', (0.12, 0.22, 0.10), 0.7, bmp=(40, 0.3))
MAT['tela_osc'] = simple('tela_osc', (0.16, 0.15, 0.14), 0.95, bmp=(120, 0.15))
MAT['tierra_campo'] = None

# ---------------------------------------------------------------- constructor de geometría
class MB:
    def __init__(self): self.g = {}
    def _g(self, m):
        if m not in self.g: self.g[m] = ([], [])
        return self.g[m]
    def poly(self, m, verts, faces):
        V, F = self._g(m); o = len(V); V.extend([tuple(map(float, v)) for v in verts]); F.extend([[i + o for i in f] for f in faces])
    def box(self, m, cx, cy, z0, sx, sy, sz, ang=PHI):
        ca, sa = math.cos(ang), math.sin(ang); vs = []
        for dz in (0, sz):
            for (dx, dy) in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
                vs.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca, z0 + dz))
        self.poly(m, vs, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    def ubox(self, m, u0, u1, v0, v1, z0, z1):
        cx, cy = UV((u0 + u1) / 2, (v0 + v1) / 2); self.box(m, cx, cy, z0, abs(u1 - u0), abs(v1 - v0), z1 - z0)
    def seg(self, m, a, b, z0, z1, th):  # wall segment between xy points
        a = np.array(a, float); b = np.array(b, float); L = np.linalg.norm(b - a)
        if L < 1e-3: return
        c = (a + b) / 2; self.box(m, c[0], c[1], z0, L, th, z1 - z0, math.atan2(b[1] - a[1], b[0] - a[0]))
    def prism(self, m, outer, holes, z0, z1, sides=True):
        rings = [list(outer)] + [list(h) for h in (holes or [])]
        allv = [p for r in rings for p in r]
        tri = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in r] for r in rings])
        n = len(allv)
        verts = [(x, y, z1) for x, y in allv] + [(x, y, z0) for x, y in allv]
        faces = []
        for t in tri:
            a, b, c = (allv[i] for i in t)
            cr = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            faces.append(list(t) if cr > 0 else list(t)[::-1])
        if sides:
            st = 0
            for r in rings:
                k = len(r)
                for i in range(k):
                    j = (i + 1) % k; faces.append([st + i, st + j, n + st + j, n + st + i])
                st += k
        self.poly(m, verts, faces)
    def cyl(self, m, x, y, z0, z1, r0, r1=None, seg=12, cap=True):
        r1 = r0 if r1 is None else r1; vs = []
        for z, r in ((z0, r0), (z1, r1)):
            for k in range(seg): a = 2 * math.pi * k / seg; vs.append((x + r * math.cos(a), y + r * math.sin(a), z))
        f = [[k, (k + 1) % seg, seg + (k + 1) % seg, seg + k] for k in range(seg)]
        if cap: f += [list(range(seg))[::-1], list(range(seg, 2 * seg))]
        self.poly(m, vs, f)
    def tube(self, m, a, b, r0, r1, seg=6):  # tapered cylinder between 3d points
        a = Vector(a); b = Vector(b); d = b - a; L = d.length
        if L < 1e-4: return
        q = d.normalized().to_track_quat('Z', 'Y'); vs = []
        for p, r in ((a, r0), (b, r1)):
            for k in range(seg):
                ang = 2 * math.pi * k / seg; vs.append(tuple(p + q @ Vector((r * math.cos(ang), r * math.sin(ang), 0))))
        self.poly(m, vs, [[k, (k + 1) % seg, seg + (k + 1) % seg, seg + k] for k in range(seg)])
    def cone(self, m, x, y, z0, h, r, seg=24, jag=0.0, rr=None):
        vs = [(x, y, z0 + h)]
        for k in range(seg):
            a = 2 * math.pi * k / seg; rj = r * (1 + (rr.uniform(-jag, jag) if rr else 0)); vs.append((x + rj * math.cos(a), y + rj * math.sin(a), z0 + (rr.uniform(-0.12, 0.05) if rr else 0)))
        self.poly(m, vs, [[0, 1 + k, 1 + (k + 1) % seg] for k in range(seg)][::-1] and [[0, 1 + (k + 1) % seg, 1 + k][::-1] for k in range(seg)])
    def hip(self, m, u0, u1, v0, v1, z, h):
        lu, lv = u1 - u0, v1 - v0
        if lu >= lv: r0 = (u0 + lv / 2, (v0 + v1) / 2); r1 = (u1 - lv / 2, (v0 + v1) / 2)
        else: r0 = ((u0 + u1) / 2, v0 + lu / 2); r1 = ((u0 + u1) / 2, v1 - lu / 2)
        P = [UV(u0, v0), UV(u1, v0), UV(u1, v1), UV(u0, v1), UV(*r0), UV(*r1)]
        vs = [(p[0], p[1], z) for p in P[:4]] + [(P[4][0], P[4][1], z + h), (P[5][0], P[5][1], z + h)]
        if lu >= lv: f = [[0, 1, 5, 4], [1, 2, 5], [2, 3, 4, 5], [3, 0, 4], [0, 3, 2, 1]]
        else: f = [[0, 1, 4], [1, 2, 5, 4], [2, 3, 5], [3, 0, 4, 5], [0, 3, 2, 1]]
        self.poly(m, vs, f)
    def dome(self, m, x, y, z0, r, hscale=1.0, seg=24, rings=10):
        vs = []; f = []
        for i in range(rings + 1):
            th = (math.pi / 2) * i / rings
            for k in range(seg):
                a = 2 * math.pi * k / seg; vs.append((x + r * math.cos(th) * math.cos(a), y + r * math.cos(th) * math.sin(a), z0 + r * hscale * math.sin(th)))
        for i in range(rings):
            for k in range(seg):
                a = i * seg + k; b = i * seg + (k + 1) % seg; f.append([a, b, b + seg, a + seg])
        self.poly(m, vs, f)
    def build(self, name, smooth=(), coll=None):
        objs = []
        for m, (V, F) in self.g.items():
            if not F: continue
            me = bpy.data.meshes.new(name + '_' + m); me.from_pydata(V, [], F); me.validate(); me.update()
            if m in smooth: me.shade_smooth()
            o = bpy.data.objects.new(name + '_' + m, me); o.data.materials.append(MAT[m]); (coll or scene.collection).objects.link(o); objs.append(o)
        self.g = {}; return objs

def mesh_obj(name, V, F, mat, uvs=None, attrs=None, coll=None, link=True, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.update()
    if uvs is not None:
        ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', np.asarray(uvs, np.float32).ravel())
    for an, (kind, arr) in (attrs or {}).items():
        if kind == 'col':
            ca = me.color_attributes.new(an, 'FLOAT_COLOR', 'POINT'); a4 = np.ones((len(V), 4), np.float32); a4[:, :3] = arr; ca.data.foreach_set('color', a4.ravel())
        else:
            fa = me.attributes.new(an, 'FLOAT', 'POINT'); fa.data.foreach_set('value', np.asarray(arr, np.float32))
    if smooth: me.shade_smooth()
    me.materials.append(MAT[mat])
    if not link: return me
    o = bpy.data.objects.new(name, me); (coll or scene.collection).objects.link(o); return o

# ---------------------------------------------------------------- palmeras
def frond_geo(top, az, elev, L, droop, fold, twist, rr, nseg=14):
    V = []; F = []; UVs = []
    ca, sa = math.cos(az), math.sin(az); fwd = np.array([ca, sa, 0.0]); side0 = np.array([-sa, ca, 0.0])
    pts = []; s = 0.0
    for i in range(nseg + 1):
        t = i / nseg; s = L * t
        z = math.sin(elev) * s - droop * (s ** 2) / L
        h = math.cos(elev) * s
        pts.append(np.array(top) + fwd * h + np.array([0, 0, z]))
    for i in range(nseg + 1):
        p = pts[i]; t = i / nseg
        d = (pts[min(i + 1, nseg)] - pts[max(i - 1, 0)]); d /= np.linalg.norm(d)
        side = side0 * math.cos(twist * t) + np.cross(d, side0) * math.sin(twist * t)
        up = np.cross(side, d); up /= (np.linalg.norm(up) + 1e-9)
        fa = fold * (0.6 + 0.4 * t)
        hw = 1.0
        left = p - side * hw * math.cos(fa) - up * hw * math.sin(fa)
        right = p + side * hw * math.cos(fa) - up * hw * math.sin(fa)
        V.extend([left, p + up * 0.01, right])
    F = []; U = []
    for i in range(nseg):
        a = 3 * i; b = 3 * (i + 1)
        F.append([a, a + 1, b + 1, b]); U.extend([(0, i / nseg), (0.5, i / nseg), (0.5, (i + 1) / nseg), (0, (i + 1) / nseg)])
        F.append([a + 1, a + 2, b + 2, b + 1]); U.extend([(0.5, i / nseg), (1, i / nseg), (1, (i + 1) / nseg), (0.5, (i + 1) / nseg)])
    return V, F, U
def make_palm(name, kind, H, seed):
    rr = random.Random(seed); mb = MB(); parts = []
    if kind == 'coco':
        lean = rr.uniform(0.8, 2.2); segs, sides = 28, 12; V = []; Fc = []
        for i in range(segs + 1):
            t = i / segs; z = H * t; x = lean * (t ** 1.8); r = 0.17 + 0.05 * (1 - t) + 0.12 * max(0, 0.12 - t) / 0.12
            for k in range(sides): a = 2 * math.pi * k / sides; V.append((x + r * math.cos(a), r * math.sin(a), z))
        for i in range(segs):
            for k in range(sides): a = i * sides + k; b = i * sides + (k + 1) % sides; Fc.append([a, b, b + sides, a + sides])
        parts.append(mesh_obj(name + '_tronco', V, Fc, 'coco_tronco', link=False, smooth=True))
        top = (lean, 0, H); nf = 22; Lr = (3.6, 4.6); elev = (0.2, 0.85); droop = (0.45, 0.95)
        # cocos
        for k in range(7):
            a = rr.uniform(0, 6.28); mb.dome('coco', lean + 0.28 * math.cos(a), 0.28 * math.sin(a), H - 0.55 - rr.uniform(0, 0.25), 0.13, 1.6, 10, 5)
        parts.append(None)
    else:  # palma real (Roystonea)
        segs, sides = 24, 14; V = []; Fc = []; ht = H - 2.0
        for i in range(segs + 1):
            t = i / segs; z = ht * t; r = 0.24 + 0.08 * math.sin(math.pi * min(1, t * 1.2)) + 0.1 * max(0, 0.08 - t) / 0.08
            for k in range(sides): a = 2 * math.pi * k / sides; V.append((r * math.cos(a), r * math.sin(a), z))
        for i in range(segs):
            for k in range(sides): a = i * sides + k; b = i * sides + (k + 1) % sides; Fc.append([a, b, b + sides, a + sides])
        parts.append(mesh_obj(name + '_tronco', V, Fc, 'real_tronco', link=False, smooth=True))
        mb.cyl('capitel', 0, 0, ht - 0.05, H, 0.26, 0.2, 14, cap=True)
        top = (0, 0, H); nf = 17; Lr = (4.2, 5.2); elev = (0.45, 1.05); droop = (0.55, 1.0)
    # fronds
    V = []; F = []; U = []
    for f in range(nf):
        az = 2 * math.pi * f / nf + rr.uniform(-0.2, 0.2)
        e = rr.uniform(*elev); L = rr.uniform(*Lr)
        v, fc, u = frond_geo(top, az, e, L, rr.uniform(*droop), rr.uniform(0.35, 0.6), rr.uniform(-0.6, 0.6), rr)
        o = len(V); V.extend(v); F.extend([[i + o for i in q] for q in fc]); U.extend(u)
    # young spear
    v, fc, u = frond_geo(top, rr.uniform(0, 6.28), 1.35, 2.6, 0.3, 0.7, 0.2, rr); o = len(V); V.extend(v); F.extend([[i + o for i in q] for q in fc]); U.extend(u)
    parts.append(mesh_obj(name + '_frondas', V, F, 'fronda' if kind == 'coco' else 'fronda_real', uvs=U, link=False, smooth=True))
    if kind == 'coco':
        V = []; F = []; U = []
        for f in range(3):
            v, fc, u = frond_geo((top[0], 0, H - 0.3), rr.uniform(0, 6.28), -0.9, 2.8, 0.2, 0.3, 0.3, rr); o = len(V); V.extend(v); F.extend([[i + o for i in q] for q in fc]); U.extend(u)
        parts.append(mesh_obj(name + '_secas', V, F, 'fronda_seca', uvs=U, link=False, smooth=True))
    for m, (Vv, Ff) in mb.g.items():
        me = bpy.data.meshes.new(name + '_' + m); me.from_pydata(Vv, [], Ff); me.shade_smooth(); me.materials.append(MAT[m]); parts.append(me)
    return [p for p in parts if p is not None]

# ---------------------------------------------------------------- árboles y arbustos (tarjetas de follaje)
SPECIES = {
    #            H    hb   forma      R    Rz   hoja(lineal)            flor(lineal)          ff    nclus cards  card   mat
    'primavera': (10, 4.2, 'oval',    3.0, 3.4, (0.07, 0.15, 0.025), (0.85, 0.58, 0.02), 0.72, 22, 170, 0.55, 'follaje'),
    'rosamorada':(8.5, 3.2, 'round',  3.6, 2.7, (0.06, 0.14, 0.025), (0.80, 0.30, 0.52), 0.62, 22, 170, 0.5, 'follaje'),
    'jacaranda': (9, 3.0, 'vase',     4.2, 2.8, (0.05, 0.13, 0.03), (0.38, 0.28, 0.75), 0.62, 24, 170, 0.5, 'follaje_fino'),
    'flamboyan': (7, 2.6, 'umbrella', 5.2, 1.7, (0.06, 0.15, 0.03), (0.85, 0.12, 0.02), 0.55, 26, 160, 0.5, 'follaje_fino'),
    'parota':    (12, 3.8, 'umbrella', 7.8, 2.8, (0.05, 0.13, 0.025), (0, 0, 0), 0.0, 34, 190, 0.6, 'follaje_fino'),
    'ficus':     (6.5, 2.0, 'round',  3.0, 2.6, (0.03, 0.09, 0.02), (0, 0, 0), 0.0, 20, 170, 0.45, 'follaje'),
    'bugambilia':(1.8, 0.0, 'shrub',  1.3, 0.9, (0.05, 0.12, 0.03), (0.70, 0.04, 0.30), 0.72, 6, 120, 0.4, 'follaje'),
    'arbusto':   (1.3, 0.0, 'shrub',  1.0, 0.7, (0.04, 0.11, 0.02), (0, 0, 0), 0.0, 5, 110, 0.35, 'follaje'),
    'cubre':     (0.45, 0.0, 'shrub', 0.7, 0.25, (0.05, 0.12, 0.025), (0.75, 0.55, 0.10), 0.25, 4, 70, 0.3, 'follaje_fino'),
}
def make_tree(name, sp, seed):
    H, hb, shape, Rx, Rz, leaf, flc, ff, ncl, ncard, cs, mat = SPECIES[sp]
    rr = random.Random(seed); mb = MB(); lean = rr.uniform(-0.3, 0.3)
    if PREVIEW: ncard = int(ncard * 0.6)
    ctop = Vector((lean, 0, hb))
    # cluster centres
    cl = []
    for k in range(ncl):
        a = rr.uniform(0, 6.283)
        if shape == 'umbrella':
            r = Rx * math.sqrt(rr.uniform(0.05, 1)); z = H - Rz * 0.6 + rr.uniform(-Rz * 0.4, Rz * 0.4) - 0.6 * (r / Rx) ** 2
        elif shape == 'vase':
            r = Rx * math.sqrt(rr.uniform(0.15, 1)); z = hb + Rz * 0.5 + rr.uniform(0, Rz) + 0.6 * r / Rx
        elif shape == 'shrub':
            r = Rx * math.sqrt(rr.uniform(0, 1)); z = Rz * 0.4 + rr.uniform(0, Rz) * (1 - 0.5 * r / Rx)
        else:
            th = math.acos(rr.uniform(-0.6, 1)); r = Rx * math.sin(th) * rr.uniform(0.6, 1); z = (H - Rz) + Rz * math.cos(th) * rr.uniform(0.7, 1)
        cl.append(Vector((r * math.cos(a) + lean, r * math.sin(a), z)))
    # trunk & branches
    if hb > 0:
        mb.tube('corteza_arbol', (0, 0, -0.1), ctop, 0.22 * H / 9 + 0.08, 0.15 * H / 9 + 0.05, 9)
        for c in cl[:min(len(cl), 9)]:
            mid = ctop + (c - ctop) * 0.55 + Vector((0, 0, 0.4))
            mb.tube('corteza_arbol', ctop, mid, 0.12 * H / 9 + 0.03, 0.08, 7); mb.tube('corteza_arbol', mid, c, 0.08, 0.03, 5)
    V = []; F = []; U = []; COL = []; FL = []
    up = np.array([0, 0, 1.0])
    for c in cl:
        rc = (0.9 if shape != 'shrub' else 0.55) * (Rx / 3.2) ** 0.5 * rr.uniform(0.8, 1.2) * (1.4 if shape == 'umbrella' else 1.0)
        nfl = ff * rr.uniform(0.6, 1.3)
        for k in range(ncard):
            d = np.array([rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0, 1) * 0.8 + 0.2]); d /= np.linalg.norm(d)
            p = np.array(c) + d * rc * (rr.uniform(0.35, 1.0) ** 0.5)
            n = d * 0.7 + up * 0.5 + np.array([rr.gauss(0, 0.4), rr.gauss(0, 0.4), rr.gauss(0, 0.4)]); n /= np.linalg.norm(n)
            t1 = np.cross(n, [0.3, 0.7, 0.1]); t1 /= np.linalg.norm(t1) + 1e-9; t2 = np.cross(n, t1)
            s = cs * rr.uniform(0.75, 1.25) / 2; o = len(V)
            V.extend([p - t1 * s - t2 * s, p + t1 * s - t2 * s, p + t1 * s + t2 * s, p - t1 * s + t2 * s])
            F.append([o, o + 1, o + 2, o + 3]); U.extend([(0, 0), (1, 0), (1, 1), (0, 1)])
            isf = rr.random() < nfl and ff > 0
            if isf: col = np.array(flc) * rr.uniform(0.75, 1.15)
            else:
                j = rr.uniform(0.7, 1.35); col = np.array(leaf) * np.array([j * rr.uniform(0.9, 1.25), j, j * rr.uniform(0.8, 1.1)])
                if p[2] > H - Rz * 0.3: col = col * 1.15
            COL.extend([col] * 4); FL.extend([1.0 if isf else 0.0] * 4)
    fol = mesh_obj(name + '_follaje', V, F, mat, uvs=U, attrs={'col': ('col', np.array(COL)), 'fl': ('f', FL)}, link=False)
    parts = [fol]
    for m, (Vv, Ff) in mb.g.items():
        me = bpy.data.meshes.new(name + '_' + m); me.from_pydata(Vv, [], Ff); me.shade_smooth(); me.materials.append(MAT[m]); parts.append(me)
    return parts
def make_bigleaf(name, kind, seed):
    """platano / ave del paraíso: large leaf blades on short stems."""
    rr = random.Random(seed); V = []; F = []; U = []; COL = []; FL = []; mb = MB()
    n = 9 if kind == 'platano' else 14
    for k in range(n):
        a = 2 * math.pi * k / n + rr.uniform(-0.3, 0.3)
        if kind == 'platano':
            base = np.array([0, 0, rr.uniform(1.4, 2.4)]); L = rr.uniform(1.6, 2.3); Wd = 0.45; el = rr.uniform(0.2, 0.9)
            mb.tube('tallo', (0, 0, 0), tuple(base), 0.12, 0.08, 6)
        else:
            base = np.array([0, 0, rr.uniform(0.5, 1.1)]); L = rr.uniform(0.5, 0.75); Wd = 0.16; el = rr.uniform(0.5, 1.2)
            mb.tube('capitel', (0.1 * math.cos(a), 0.1 * math.sin(a), 0), tuple(base * 0.98 + np.array([0.15 * math.cos(a), 0.15 * math.sin(a), 0])), 0.015, 0.012, 4)
            base = base + np.array([0.15 * math.cos(a), 0.15 * math.sin(a), 0])
        fwd = np.array([math.cos(a), math.sin(a), 0]); side = np.array([-math.sin(a), math.cos(a), 0]); segs = 6
        o = len(V)
        for i in range(segs + 1):
            t = i / segs; s = L * t; p = base + fwd * math.cos(el) * s + np.array([0, 0, math.sin(el) * s - 0.5 * s * s / L])
            V.extend([p - side * Wd, p + side * Wd]); 
        for i in range(segs):
            a0 = o + 2 * i; F.append([a0, a0 + 1, a0 + 3, a0 + 2]); U.extend([(0, i / segs), (1, i / segs), (1, (i + 1) / segs), (0, (i + 1) / segs)])
        col = np.array((0.06, 0.16, 0.03) if kind == 'platano' else (0.04, 0.11, 0.035)) * rr.uniform(0.8, 1.2)
        COL.extend([col] * (2 * segs + 2)); FL.extend([0.0] * (2 * segs + 2))
    if kind == 'ave':  # flores naranjas
        for k in range(4):
            a = rr.uniform(0, 6.28); p = np.array([0.25 * math.cos(a), 0.25 * math.sin(a), 1.15]); o = len(V)
            V.extend([p, p + np.array([0.18, 0, 0.05]), p + np.array([0.18, 0.02, 0.15]), p + np.array([0, 0, 0.08])]); F.append([o, o + 1, o + 2, o + 3]); U.extend([(0.3, 0.2), (0.7, 0.2), (0.7, 0.8), (0.3, 0.8)])
            COL.extend([np.array((0.9, 0.35, 0.03))] * 4); FL.extend([0.0] * 4)
    parts = [mesh_obj(name + '_hojas', V, F, 'hoja_grande', uvs=U, attrs={'col': ('col', np.array(COL)), 'fl': ('f', FL)}, link=False, smooth=True)]
    for m, (Vv, Ff) in mb.g.items():
        me = bpy.data.meshes.new(name + '_' + m); me.from_pydata(Vv, [], Ff); me.shade_smooth(); me.materials.append(MAT[m]); parts.append(me)
    return parts

log('vegetación')
VEG = bpy.data.collections.new('vegetacion'); scene.collection.children.link(VEG)
LIB = {}
for i, h in enumerate([8.5, 10.5, 12.0, 9.5]): LIB['coco%d' % i] = make_palm('coco%d' % i, 'coco', h, 40 + i)
for i, h in enumerate([13.0, 14.5, 12.0]): LIB['real%d' % i] = make_palm('real%d' % i, 'real', h, 60 + i)
for sp in SPECIES:
    for i in range(2 if sp in ('primavera', 'rosamorada', 'jacaranda', 'flamboyan', 'bugambilia', 'arbusto', 'cubre') else 1):
        LIB['%s%d' % (sp, i)] = make_tree('%s%d' % (sp, i), sp, hash(sp) % 1000 + i * 17)
LIB['platano0'] = make_bigleaf('platano0', 'platano', 3); LIB['platano1'] = make_bigleaf('platano1', 'platano', 4)
LIB['ave0'] = make_bigleaf('ave0', 'ave', 5); LIB['ave1'] = make_bigleaf('ave1', 'ave', 6)
PLACED = []
def plant(key, x, y, z=0.0, s=None, rot=None):
    if key not in LIB:
        opts = [k for k in LIB if k.rstrip('0123456789') == key]; key = R.choice(opts)
    s = s if s is not None else R.uniform(0.85, 1.12); rot = R.uniform(0, 6.283) if rot is None else rot
    for me in LIB[key]:
        o = bpy.data.objects.new(me.name, me); o.location = (x, y, z); o.rotation_euler = (0, 0, rot); o.scale = (s, s, s); VEG.objects.link(o)
    PLACED.append((key, x, y))
def plantUV(key, u, v, z=0.2, s=None, rot=None): x, y = UV(u, v); plant(key, x, y, z, s, rot)

# ---------------------------------------------------------------- terreno y contexto
log('terreno')
EU = Vector((UH[0], UH[1], 0)); EV = Vector((VH[0], VH[1], 0)); EZ = Vector((0, 0, 1))
def W3(u, v, z): return Vector(UV(u, v, z))
def obox(mb, m, c, ax, ay, az, hx, hy, hz):
    """oriented box: centre c (Vector), unit axes ax/ay/az, half sizes"""
    vs = []
    for sz in (-1, 1):
        for (sx, sy) in ((-1, -1), (1, -1), (1, 1), (-1, 1)): vs.append(tuple(c + ax * (sx * hx) + ay * (sy * hy) + az * (sz * hz)))
    mb.poly(m, vs, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, -0.12)); farm = bpy.context.object; farm.name = 'campo'
fm, ns, ln, p = new_mat('campo'); it = ns.new('ShaderNodeTexImage'); it.image = bpy.data.images.load(os.path.join(BASE, 'farm.jpg')); it.interpolation = 'Cubic'
hs = ns.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = 0.95; hs.inputs['Value'].default_value = 0.62
ln.new(it.outputs['Color'], hs.inputs['Color']); ln.new(hs.outputs['Color'], p.inputs['Base Color']); p.inputs['Roughness'].default_value = 1
n = noise(ns, ln, coord(ns, ln), 3, 10); bump(ns, ln, p, n.outputs['Fac'], 0.3, 0.05); farm.data.materials.append(fm)
def noise2(x, y):
    return (np.sin(x * 0.0021 + 1.3) * np.cos(y * 0.0017 - 0.4) + 0.5 * np.sin(x * 0.0053 + y * 0.0041) + 0.25 * np.cos(x * 0.011 - y * 0.009) + 0.12 * np.sin(x * 0.023 + y * 0.019))
def terrain_h(X, Y):
    r = np.hypot(X, Y); ang = np.arctan2(Y, X)
    bias = 1 + 0.55 * np.cos(ang + 0.9) + 0.25 * np.cos(2 * ang)
    t = np.clip((r - 1400) / 2600, 0, 1)
    h = t ** 1.4 * (300 + bias * 300) * (0.65 + 0.35 * noise2(X, Y)) + t * 38 * noise2(Y * 3, X * 3) + t * 7 * noise2(X * 9 + 50, Y * 9)
    return np.where(r > 1400, h, -0.5) - 0.5
n_t = 300 if PREVIEW else 520
xs = np.linspace(-7000, 7000, n_t); X, Y = np.meshgrid(xs, xs); Z = terrain_h(X, Y)
Vt = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
Ft = [[i * n_t + j, i * n_t + j + 1, (i + 1) * n_t + j + 1, (i + 1) * n_t + j] for i in range(n_t - 1) for j in range(n_t - 1)]
mm, ns, ln, p = new_mat('sierra'); v = coord(ns, ln)
n1 = noise(ns, ln, v, 0.004, 12, 0.65); cr = ns.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
e[0].color = (0.03, 0.065, 0.022, 1); e[0].position = 0.35; e[1].color = (0.09, 0.13, 0.045, 1); e[1].position = 0.62; x_ = cr.color_ramp.elements.new(0.78); x_.color = (0.19, 0.16, 0.10, 1)
ln.new(n1.outputs['Fac'], cr.inputs['Fac']); ln.new(cr.outputs['Color'], p.inputs['Base Color']); p.inputs['Roughness'].default_value = 1
n2 = noise(ns, ln, v, 0.08, 14); bump(ns, ln, p, n2.outputs['Fac'], 0.6, 8)
MAT['sierra'] = mm
mesh_obj('sierra', Vt, Ft, 'sierra', smooth=True)

# ---------------------------------------------------------------- base del fraccionamiento
log('calles, banquetas y lotes')
def en_list(poly): return [EN2(p[0], p[1]) for p in poly]
def uv_list(pts): return [UV(u, v) for (u, v) in pts]
mb = MB()
siteXY = en_list(D['site'])
mb.prism('calle', siteXY, None, -0.06, 0.02, sides=False)
uW = lambda v: v * (-3.9 / 110.9)
band = [(uW(30.8), 30.8), (uB(30.8), 30.8), (uB(39.2), 39.2), (uW(39.2), 39.2)]
mb.prism('estampado', uv_list(band), None, 0.0, 0.03, sides=False)
# franja central de cantera y ciclovía terracota (lado norte)
mb.ubox('cantera', uW(35) + 2, 258.0, 34.88, 35.12, 0.0, 0.035)
MAT['ciclovia'] = simple('ciclovia', (0.42, 0.20, 0.11), 0.8, nz=(8, (0.36, 0.17, 0.09)), bmp=(60, 0.15))
mb.ubox('ciclovia', uW(38) + 1, 258.0, 37.55, 39.15, 0.0, 0.036)
# [vA] bulevar de acceso: entre u=ZU0 y el lindero, de lote a lote (v 30.0-40.0) solo calzada + camellón
ZU0, ZV0, ZV1 = 267.0, 30.0, 40.0   # [vA-c] bulevar recto hasta la calle transversal
def _clip(P, a, b, c):   # Sutherland-Hodgman contra el semiplano a*u+b*v+c >= 0
    out = []
    for i in range(len(P)):
        A = P[i - 1]; B = P[i]; fa = a * A[0] + b * A[1] + c; fb = a * B[0] + b * B[1] + c
        if fb >= 0:
            if fa < 0: t = fa / (fa - fb); out.append((A[0] + t * (B[0] - A[0]), A[1] + t * (B[1] - A[1])))
            out.append(B)
        elif fa >= 0: t = fa / (fa - fb); out.append((A[0] + t * (B[0] - A[0]), A[1] + t * (B[1] - A[1])))
    return out
def _fuera_zona(poly_en):
    P = [toUVp(q) for q in poly_en]; res = []
    r1 = _clip(P, -1, 0, ZU0)                                    # u <= ZU0
    r2 = _clip(_clip(P, 1, 0, -ZU0), 0, -1, ZV0)                 # u >= ZU0, v <= ZV0
    r3 = _clip(_clip(P, 1, 0, -ZU0), 0, 1, -ZV1)                 # u >= ZU0, v >= ZV1
    return [r for r in (r1, r2, r3) if len(r) >= 3]
for p_ in D['sidewalk']:
    for r in _fuera_zona(p_['o']): mb.prism('adoquin', uv_list(r), None, 0.0, 0.16)
for p_ in D['strip']:
    for r in _fuera_zona(p_['o']): mb.prism('cesped', uv_list(r), None, 0.0, 0.175, sides=False)
sys.path.insert(0, BASE)
from layout import LAYOUT as _LY
POOLS = []
for _Z in _LY.values():
    for (_t, _p, _l) in _Z['items']:
        if _t == 'alberca': POOLS.append(_p['rect'])
        if _t == 'jacuzzi': POOLS.append((_p['c'][0] - _p['r'], _p['c'][0] + _p['r'], _p['c'][1] - _p['r'], _p['c'][1] + _p['r']))
ZONES_UV = {k: [toUVp(q) for q in p_] for k, p_ in D['zones'].items()}
ZONES_UV['av3'] = [(20, 0), (158, 0), (158, 10), (20, 10)]; ZONES_UV.pop('av2', None)   # parque sur continuo
for k, zpts in ZONES_UV.items():
    p_ = [tuple(np.array(O) + q[0] * UH + q[1] * VH) for q in zpts]
    zuv = zpts; zu = [q[0] for q in zuv]; zv = [q[1] for q in zuv]
    holes = [uv_list([(a - 0.36, c - 0.36), (b + 0.36, c - 0.36), (b + 0.36, d + 0.36), (a - 0.36, d + 0.36)]) for (a, b, c, d) in POOLS if min(zu) < a and b < max(zu) and min(zv) < c and d < max(zv)]
    mb.prism('cesped', en_list(p_), holes, 0.0, 0.2)
CORNERS = set()
for l in D['lots']:
    P = en_list(l['poly']); c = np.mean(P, 0)
    mb.prism('lote', [tuple(c + (np.array(q) - c) * 0.996) for q in P], None, 0.0, 0.19)
    for q in l['poly']: CORNERS.add((round(q[0], 1), round(q[1], 1)))
for (e_, n_) in CORNERS:
    x, y = EN2(e_, n_); mb.box('mojonera', x, y, 0.1, 0.14, 0.14, 0.32)
mb.build('base')
# isla de acceso con piedra bola (primeros 25 m)
mb = MB(); ug = uB(35)
mb.build('isla')   # [vA] camellón corto original eliminado

# ---------------------------------------------------------------- barda perimetral
mb = MB()
for line in D['wall']:
    for i in range(len(line) - 1):
        a = np.array(EN2(*line[i])); b = np.array(EN2(*line[i + 1])); L = np.linalg.norm(b - a)
        if L < 0.2: continue
        mb.seg('piedra', a, b, 0.0, 0.75, 0.34); mb.seg('estuco', a, b, 0.75, 2.45, 0.26); mb.seg('cantera', a, b, 2.45, 2.55, 0.36)
        k = int(L // 6.5); d = (b - a) / L
        for s in range(1, k + 1):
            q = a + d * (L * s / (k + 1)); mb.box('piedra', q[0], q[1], 0, 0.48, 0.48, 2.62, math.atan2(d[1], d[0])); mb.box('cantera', q[0], q[1], 2.62, 0.56, 0.56, 0.08, math.atan2(d[1], d[0]))
mb.build('barda')

# ---------------------------------------------------------------- acceso
LAMPS = []       # (x,y,z, energy_W, radius, kind)
log('acceso')
mb = MB()
def bp(v, out=0.0): return np.array([uB(v), v]) + NB * out   # point in UV at boundary
Gs, Gn = bp(28.5), bp(41.5)
fs_end = Gs + NB * 8.5 - DB * 5.0; fn_end = Gn + NB * 8.5 + DB * 5.0
for (a, b) in ((Gs, fs_end), (Gn, fn_end)):
    A, B = np.array(UV(*a)), np.array(UV(*b))
    mb.seg('piedra', A, B, 0.0, 3.3, 0.7); mb.seg('cantera', A, B, 3.3, 3.45, 0.82)
    mb.seg('cantera', A, B, 0.0, 0.25, 0.95)
# espejo de agua al pie del muro sur
dS = (fs_end - Gs) / np.linalg.norm(fs_end - Gs); nS = np.array([dS[1], -dS[0]])  # outward-facing normal of south wall (towards road)
if np.dot(nS, DB) < 0: nS = -nS
c1 = Gs + dS * 1.2 + nS * 0.5; c2 = fs_end - dS * 1.2 + nS * 0.5
pts = [c1, c2, c2 + nS * 1.4, c1 + nS * 1.4]
mb.prism('cantera', uv_list(pts), None, 0.0, 0.5)
inner = [c1 + dS * 0.15 + nS * 0.15, c2 - dS * 0.15 + nS * 0.15, c2 - dS * 0.15 + nS * 1.25, c1 + dS * 0.15 + nS * 1.25]
mb.prism('corteza', uv_list(inner), None, 0.1, 0.52)
JARD = [c1 + dS * t * np.linalg.norm(c2 - c1) + nS * 0.7 for t in np.linspace(0.06, 0.94, 7)]
# explanada de adoquín hasta el camino exterior
# [vA-d] esquinas de la boca: los carriles siguen rectos (eje u) hasta la orilla de la carretera y cada esquina
# lleva una curva de giro de radio RG tangente a la orilla del carril y a la orilla del asfalto (out = 9.4).
RG, OUT_R = 4.0, 9.4
def _out(q): return float((np.array(q) - P5) @ NB)
def _fillet(vl, side):   # side=-1 esquina sur (v<vl), +1 esquina norte (v>vl)
    cv = vl + side * RG; cu = P5[0] + ((OUT_R - RG) - (cv - P5[1]) * NB[1]) / NB[0]
    c = np.array([cu, cv]); a0 = math.atan2(-side, 0.0); a1 = math.atan2(NB[1], NB[0])
    return [tuple(c + RG * np.array([math.cos(a), math.sin(a)])) for a in np.linspace(a0, a1, 14)]
FIL_S = _fillet(31.0, -1); FIL_N = _fillet(39.0, 1)
def _uL(v, out): return P5[0] + (out - (v - P5[1]) * NB[1]) / NB[0]
_pl_s = [bp(25.5, -0.5), (_uL(31.0, -0.5), 31.0)] + FIL_S + [bp(25.5, OUT_R) - DB * 5.5]
_pl_n = [(_uL(39.0, -0.5), 39.0), bp(44.5, -0.5), bp(44.5, OUT_R) + DB * 5.5] + FIL_N[::-1]
for exp in (_pl_s, _pl_n):
    mb.prism('adoquin', uv_list(exp), None, -0.04, 0.12, sides=False)
for line in ([(_uL(31.0, -0.5), 31.0)] + FIL_S + [bp(25.5, OUT_R) - DB * 5.5], [(_uL(39.0, -0.5), 39.0)] + FIL_N + [bp(44.5, OUT_R) + DB * 5.5]):
    for k in range(len(line) - 1):
        A = np.array(UV(*line[k])); B = np.array(UV(*line[k + 1])); mb.seg('cantera', A, B, 0.0, 0.14, 0.15)
# camino exterior de terracería
a0 = P5 + NB * 13 - DB * 330; a1 = P5 + NB * 13 + DB * 560
road = [a0 - NB * 3.6, a1 - NB * 3.6, a1 + NB * 3.6, a0 + NB * 3.6]
MAT['asfalto'] = simple('asfalto', (0.11, 0.11, 0.115), 0.9, nz=(25, (0.08, 0.08, 0.085)), bmp=(80, 0.2))   # [vA]
MAT['pintura'] = simple('pintura', (0.86, 0.86, 0.83), 0.6)
MAT['pluma_roja'] = simple('pluma_roja', (0.62, 0.05, 0.04), 0.45)
mb.prism('asfalto', uv_list(road), None, -0.1, 0.05, sides=False)
for t in range(-330, 560, 6):
    A = np.array(UV(*(P5 + NB * 13 + DB * t))); B = np.array(UV(*(P5 + NB * 13 + DB * (t + 3)))); mb.seg('pintura', A, B, 0.05, 0.055, 0.12)
# [vA] BULEVAR DE ACCESO. Eje de la avenida v=35. Carril de salida (sur) v 30.5-33.8, camellón 33.8-36.2,
# carril de entrada (norte) 36.2-39.5. Ambos carriles rectos desde la carretera hasta u=290; de 290 a 280 la calzada
# se angosta a la de la avenida (v 32.0-38.5) y el camellón termina en punta. Margen lote-calzada: pasto + guarnición.
# [vA-b] con banqueta de 1.0 m en ambos lados: carriles 3.0 m (31.0-34.0 y 36.0-39.0), camellón 2.0 m (34.0-36.0)
def _sv(u): return 31.0      # orilla sur de calzada (recta, sin angostamientos)
def _nv(u): return 39.0
def _si(u): return 30.0      # paño de la banqueta del lado del lote
def _ni(u): return 40.0
UE = uB(35) + 10.0            # hasta la carretera
us = [ZU0, UE]
T2s = np.array(FIL_S[-1]); T2n = np.array(FIL_N[-1])
cal = [(ZU0, 31.0)] + FIL_S + [tuple(T2s + NB * 0.6), tuple(T2n + NB * 0.6)] + FIL_N[::-1] + [(ZU0, 39.0)]
mb.prism('estampado', uv_list(cal), None, -0.03, 0.04, sides=False)
# boca abierta hacia la carretera (radios de giro)
# banquetas de 1.0 m (adoquín, como el resto del fraccionamiento) con guarnición; pasto en el angostamiento
for side in (0, 1):
    uu = us[:-1] + [uB(30.0 if side == 0 else 40.0)]
    outer = [(u, _sv(u) if side == 0 else _nv(u)) for u in uu]
    inner = [(u, _si(u) if side == 0 else _ni(u)) for u in uu]
    mb.prism('adoquin', uv_list(outer + inner[::-1]), None, 0.0, 0.16)
    for k in range(len(outer) - 1):
        A = np.array(UV(*outer[k])); B = np.array(UV(*outer[k + 1])); mb.seg('cantera', A, B, 0.0, 0.17, 0.15)
# camellón: nariz redondeada en el lindero, cuerpo hasta u=290, punta en u=279
_tail = [(270.0 - 1.0 * math.sin(a), 35.0 + 1.0 * math.cos(a)) for a in np.linspace(0, math.pi, 9)]   # remate redondo
cam = [(uB(35) + 0.6, 34.6), (uB(35) + 1.1, 35.0), (uB(35) + 0.6, 35.4), (uB(35) - 0.1, 36.0)] + _tail + [(uB(35) - 0.1, 34.0)]
mb.prism('cantera', uv_list(cam), None, 0.0, 0.2)
mb.prism('cesped', uv_list([(min(max(q[0], 270.3), uB(35) - 0.3), 35 + (q[1] - 35) * 0.84) for q in cam]), None, 0.2, 0.23, sides=False)
# caseta sobre el camellón, ventana grande hacia el carril de entrada (norte)
uc = uB(35) - 4.2
mb.ubox('cantera', uc - 1.7, uc + 1.7, 34.0, 36.0, 0.2, 0.3)
mb.ubox('estuco', uc - 1.3, uc + 1.3, 34.2, 35.8, 0.3, 2.95)
mb.ubox('vidrio', uc - 0.9, uc + 0.9, 35.80, 35.83, 0.95, 2.35)
mb.ubox('vidrio', uc - 0.6, uc + 0.6, 34.17, 34.20, 1.1, 2.35)
mb.ubox('vidrio', uc + 1.30, uc + 1.33, 34.5, 35.5, 0.95, 2.35)
for k in range(11): mb.ubox('tzalam', uc - 1.37, uc - 1.31, 34.22 + k * 0.155, 34.27 + k * 0.155, 0.3, 2.95)
mb.ubox('tzalam', uc - 1.75, uc + 1.75, 33.85, 36.15, 2.93, 3.06)
def _bol(u, v, z0):
    x, y = UV(u, v); mb.cyl('metal', x, y, z0, z0 + 0.68, 0.06, 0.06, 10); mb.cyl('bolardo', x, y, z0 + 0.53, z0 + 0.65, 0.065, 0.065, 10); LAMPS.append((Vector((x, y, z0 + 0.6)), 5.0, 0.05, 'bollard'))
for uu in (uB(35) - 0.6, uc - 3.0, uc - 6.0): _bol(uu, 34.12, 0.2); _bol(uu, 35.88, 0.2)
# plumas: entrada (norte) justo antes de la ventana; salida (sur) a la altura de la caseta
for (ub, v0, v1) in ((uc - 1.0, 35.85, 38.85), (uc + 1.0, 34.15, 31.15)):
    mb.ubox('metal', ub - 0.17, ub + 0.17, v0 - 0.15, v0 + 0.15, 0.2, 1.2)
    n = 6; dv = (v1 - v0) / n
    for k in range(n):
        A = np.array(UV(ub, v0 + dv * k)); B = np.array(UV(ub, v0 + dv * (k + 1))); mb.seg('pluma_roja' if k % 2 == 0 else 'pintura', A, B, 1.02, 1.11, 0.07)
# flechas y líneas de alto
def _flecha(u0, v, sg, z=0.041):
    A = np.array(UV(u0, v)); B = np.array(UV(u0 + sg * 2.4, v)); mb.seg('pintura', A, B, z, z + 0.006, 0.16)
    for sd in (-1, 1):
        T = np.array(UV(u0 + sg * 3.3, v)); Q = np.array(UV(u0 + sg * 2.4, v + sd * 0.5)); mb.seg('pintura', Q, T, z, z + 0.006, 0.16)
_flecha(uB(37.5) + 6.5, 37.5, -1); _flecha(285.0, 37.5, -1)
_flecha(282.0, 32.5, 1); _flecha(uB(32.5) + 2.0, 32.5, 1)
for (ul, v0, v1) in ((uc - 0.6, 36.1, 38.9), (uc + 0.6, 31.1, 33.9)):
    A = np.array(UV(ul, v0)); B = np.array(UV(ul, v1)); mb.seg('pintura', A, B, 0.041, 0.047, 0.3)
mb.build('acceso', smooth=())
mbp = MB(); rrp = random.Random(4)
_ap = W3(uc, 35.0, 4.25); _cs = [W3(uc + a_ * 1.9, 35.0 + b_ * 1.32, 3.06) for (a_, b_) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
mbp.poly('shingle', [_ap] + _cs, [[0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4]]); mbp.poly('shingle', [_ap] + _cs, [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]]); mbp.build('caseta_techo')
# vegetación del camellón: palmas reales y cubresuelos
for uu in (297.5, 290.5, 283.5, 276.5): plantUV('real', uu, 35.0, 0.23, R.uniform(0.95, 1.05))
for uu in (300.0, 294.0, 287.0, 280.0, 272.5): plantUV('cubre', uu, 35.0, 0.23, 0.8)
for uu in (292.2, 278.2): plantUV('ave', uu, 35.0, 0.23, 0.6)
# letras
for (txt, size, z, dz) in (('LIMA JARDÍN', 0.62, 2.2, 0.0), ('R E S I D E N C I A L', 0.2, 1.62, 0.0)):
    bpy.ops.object.text_add(location=(0, 0, 0)); t = bpy.context.object
    t.data.body = txt; t.data.size = size; t.data.extrude = 0.025; t.data.align_x = 'CENTER'; t.data.align_y = 'CENTER'
    t.data.materials.append(MAT['bronce'])
    mid = (Gs + fs_end) / 2 + nS * 0.45; x, y = UV(*mid)
    wd = np.array(UV(*(mid + dS))) - np.array([x, y]); a_ = math.atan2(wd[1], wd[0])
    t.location = (x, y, z); t.rotation_euler = (math.pi / 2, 0, a_)
    # make letters face outward
    nrm = Vector((0, -1, 0)); nrm.rotate(Euler((0, 0, a_))); out = Vector((*(np.array(UV(*(mid + nS))) - np.array([x, y])), 0))
    if nrm.dot(out) < 0: t.rotation_euler = (math.pi / 2, 0, a_ + math.pi)
# franja de luz detrás de las letras (halo)
mb = MB(); A = np.array(UV(*(Gs + dS * 1.0 + nS * 0.39))); B = np.array(UV(*(fs_end - dS * 1.0 + nS * 0.39)))
mb.seg('estuco', A, B, 1.3, 2.8, 0.08)
A2 = np.array(UV(*(Gs + dS * 0.85 + nS * 0.37))); B2 = np.array(UV(*(fs_end - dS * 0.85 + nS * 0.37)))
mb.seg('letras_luz', A2, B2, 1.18, 2.92, 0.04)
mb.seg('cantera', A2, B2, 2.92, 3.0, 0.2); mb.seg('cantera', A2, B2, 1.1, 1.18, 0.2)
mb.build('letrero')
_m = (Gs + fs_end) / 2 + nS * 2.2
for _d in (-1.6, 1.6): LAMPS.append((W3(*(_m + dS * _d), 0.35), 35.0, 0.2, 'warm'))
# palmas reales del acceso
for k, vv in enumerate((20.5, 22.0, 48.0, 49.5)):
    q = bp(vv, 3.0 + (k % 2) * 4.0); plantUV('real', q[0], q[1], 0.05, R.uniform(0.95, 1.05))
for k, q in enumerate(JARD): plantUV(['ave', 'platano', 'cubre', 'ave', 'cubre', 'platano', 'ave'][k], q[0], q[1], 0.52, 0.55 if k in (1, 5) else 0.85)
for k in range(6):
    t = (k + 0.5) / 6; q = Gs + (fs_end - Gs) * t - nS * 1.0; plantUV('bugambilia', q[0], q[1], 0.0, R.uniform(0.7, 0.9))
    q = Gn + (fn_end - Gn) * t + np.array([0, 0]) - np.array([-(fn_end - Gn)[1], (fn_end - Gn)[0]]) / np.linalg.norm(fn_end - Gn) * 1.0
    plantUV('bugambilia', q[0], q[1], 0.0, R.uniform(0.7, 0.9))
UPLIGHTS = [(bp(vv, 3.0 + (k % 2) * 4.0)) for k, vv in enumerate((20.5, 22.0, 48.0, 49.5))]

# ---------------------------------------------------------------- amenidades
log('amenidades')
BULBS = MB()      # emissive bulbs
def L3(u, v, du, dv, z):  # local offset helper
    return W3(u + du, v + dv, z)
def lounger(mb, u, v, face=1, cush='cojin'):
    """camastro de tzalam; face=+1 respaldo hacia +v"""
    c = W3(u, v, 0.3); obox(mb, 'tzalam', c, EU, EV, EZ, 0.36, 0.98, 0.04)
    for du in (-0.3, 0.3):
        for dv in (-0.85, 0.85): obox(mb, 'tzalam', W3(u + du, v + dv, 0.15), EU, EV, EZ, 0.04, 0.04, 0.15)
    obox(mb, cush, W3(u, v - face * 0.18, 0.39), EU, EV, EZ, 0.34, 0.72, 0.05)
    t = math.radians(52); ay = (EV * math.cos(t) * face + EZ * math.sin(t)).normalized(); az = EU.cross(ay).normalized()
    obox(mb, cush, W3(u, v + face * 0.68, 0.36) + ay * 0.36 * face * 0 + ay * 0.32, EU, ay, az, 0.34, 0.34, 0.05)
def table_set(mb, u, v, n=4, r=0.55):
    x, y = UV(u, v); mb.cyl('tzalam', x, y, 0.72, 0.76, r, r, 20); mb.cyl('metal', x, y, 0.2, 0.72, 0.05, 0.05, 8)
    for k in range(n):
        a = 2 * math.pi * k / n + 0.4; cx, cy = x + (r + 0.35) * math.cos(a), y + (r + 0.35) * math.sin(a)
        mb.box('tzalam', cx, cy, 0.42, 0.45, 0.45, 0.05, a); 
        bx, by = cx + 0.22 * math.cos(a), cy + 0.22 * math.sin(a); mb.box('tzalam', bx, by, 0.45, 0.05, 0.45, 0.45, a)
        for (dx, dy) in ((-0.18, -0.18), (0.18, -0.18), (0.18, 0.18), (-0.18, 0.18)):
            ca, sa = math.cos(a), math.sin(a); mb.box('tzalam', cx + dx * ca - dy * sa, cy + dx * sa + dy * ca, 0.2, 0.04, 0.04, 0.22, a)
def bench(mb, u, v, along_u=True, L=1.8, z=0.0):
    if along_u:
        mb.ubox('tzalam', u - L / 2, u + L / 2, v - 0.22, v + 0.22, z + 0.42, z + 0.48); mb.ubox('concreto', u - L / 2 + 0.1, u - L / 2 + 0.3, v - 0.2, v + 0.2, z + 0.2, z + 0.42); mb.ubox('concreto', u + L / 2 - 0.3, u + L / 2 - 0.1, v - 0.2, v + 0.2, z + 0.2, z + 0.42)
    else:
        mb.ubox('tzalam', u - 0.22, u + 0.22, v - L / 2, v + L / 2, z + 0.42, z + 0.48); mb.ubox('concreto', u - 0.2, u + 0.2, v - L / 2 + 0.1, v - L / 2 + 0.3, z + 0.2, z + 0.42); mb.ubox('concreto', u - 0.2, u + 0.2, v + L / 2 - 0.3, v + L / 2 - 0.1, z + 0.2, z + 0.42)
def string_lights(points, sag=0.35, step=0.55):
    for a, b in zip(points[:-1], points[1:]):
        a = Vector(a); b = Vector(b); L = (b - a).length; n = max(2, int(L / step))
        prev = None
        for i in range(13):
            t = i / 12; q = a + (b - a) * t; q.z -= sag * 4 * t * (1 - t)
            if prev is not None: BULBS.tube('metal', prev, q, 0.006, 0.006, 4)
            prev = q
        for i in range(n + 1):
            t = i / n; p = a + (b - a) * t; p.z -= sag * 4 * t * (1 - t)
            BULBS.dome('foco', p.x, p.y, p.z - 0.05, 0.045, 1.0, 8, 3); BULBS.cyl('metal', p.x, p.y, p.z - 0.01, p.z + 0.02, 0.012, 0.012, 4, False)
        LAMPS.append(((a + b) / 2 - Vector((0, 0, sag * 0.9)), 18.0 * L / 5, 0.3, 'string'))
def palapa(mb, u, v, r=2.9, h0=2.65, posts=True, seed=1):
    rr = random.Random(seed); x, y = UV(u, v)
    if posts:
        for (du, dv) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            px, py = UV(u + du * r * 0.55, v + dv * r * 0.55); mb.cyl('viga', px, py, 0.2, h0 + 0.1, 0.11, 0.1, 8)
        mb.cyl('viga', x, y, 0.2, h0 + 2.0, 0.13, 0.11, 8)
        for (du, dv, eu) in ((0, -1, True), (0, 1, True), (-1, 0, False), (1, 0, False)):
            if eu: mb.ubox('viga', u - r * 0.6, u + r * 0.6, v + dv * r * 0.55 - 0.08, v + dv * r * 0.55 + 0.08, h0 - 0.1, h0 + 0.12)
            else: mb.ubox('viga', u + du * r * 0.55 - 0.08, u + du * r * 0.55 + 0.08, v - r * 0.6, v + r * 0.6, h0 - 0.1, h0 + 0.12)
    m2 = MB(); m2.cone('palapa', x, y, h0, r * 0.95, r, 32, 0.05, rr); m2.cone('palapa', x, y, h0 + 0.06, r * 0.9, r * 0.97, 32, 0.03, rr); m2.build('palapa_%d' % seed)
    LAMPS.append((W3(u, v, h0 - 0.25), 60.0, 0.15, 'warm'))
def sombrilla_palma(mb, u, v, seed):
    x, y = UV(u, v); mb.cyl('viga', x, y, 0.2, 2.5, 0.05, 0.045, 6)
    m2 = MB(); m2.cone('palapa', x, y, 2.25, 0.75, 1.35, 20, 0.06, random.Random(seed)); m2.build('sombrilla_%d' % seed)
def pool_club(u0, u1, v0, v1, palapa_side=-1, seed=0):
    mb = MB()
    # deck de cantera + sección de tzalam
    du0, du1, dv0, dv1 = u0 - 3.2, u1 + 3.2, v0 - 1.4, min(v1 + 2.4, 9.85)
    hole = [(u0 - 0.35, v0 - 0.35), (u1 + 0.35, v0 - 0.35), (u1 + 0.35, v1 + 0.35), (u0 - 0.35, v1 + 0.35)]
    mb.prism('cantera', uv_list([(du0, dv0), (du1, dv0), (du1, dv1), (du0, dv1)]), [uv_list(hole)], 0.18, 0.24)
    mb.ubox('tzalam', u0 - 0.6, u1 + 0.6, v1 + 0.5, dv1 - 0.1, 0.24, 0.27)
    # coping
    for (a0, a1, b0, b1) in ((u0 - 0.35, u1 + 0.35, v0 - 0.35, v0), (u0 - 0.35, u1 + 0.35, v1, v1 + 0.35), (u0 - 0.35, u0, v0, v1), (u1, u1 + 0.35, v0, v1)):
        mb.ubox('cantera', a0, a1, b0, b1, 0.24, 0.3)
    # vaso: paredes y fondo de azulejo; asoleadero de 1.4 m en un extremo
    mb.ubox('azulejo', u0, u1, v0, v1, -1.45, -1.35)
    for (a0, a1, b0, b1) in ((u0, u1, v0 - 0.05, v0), (u0, u1, v1, v1 + 0.05), (u0 - 0.05, u0, v0, v1), (u1, u1 + 0.05, v0, v1)):
        mb.ubox('azulejo', a0, a1, b0, b1, -1.45, 0.24)
    shelf_u = u1 - 1.4 if palapa_side < 0 else u0
    mb.ubox('azulejo', shelf_u, shelf_u + 1.4, v0, v1, -1.45, -0.05)
    mb.ubox('agua', u0 + 0.005, u1 - 0.005, v0 + 0.005, v1 - 0.005, -1.35, 0.17)
    for i, uu in enumerate(np.linspace(u0 + 0.6, u1 - 0.6, 3)):
        lounger(mb, uu, v1 + 1.45, 1, ['cojin', 'cojin3', 'cojin'][i])
    pu = (u0 - 2.0) if palapa_side < 0 else (u1 + 2.0)
    sombrilla_palma(mb, (u0 + u1) / 2 - 1.2, v1 + 1.5, seed * 10 + 1)
    for k, dv in enumerate((-0.9, 0.9)): table_set(mb, pu, (v0 + v1) / 2 + dv * 0.0 + (0.8 if k else -0.8), 2, 0.4) if False else None
    table_set(mb, pu, (v0 + v1) / 2, 4, 0.5)
    mb.build('alberca_%d' % seed)
    palapa(MB(), pu, (v0 + v1) / 2, 2.4, 2.55, True, 100 + seed) if False else None
    mbp = MB(); palapa(mbp, pu, (v0 + v1) / 2, 2.3, 2.5, True, 100 + seed); mbp.build('palapa_postes_%d' % seed)
    for uu in np.linspace(u0 + 0.5, u1 - 0.5, 3): LAMPS.append((W3(uu, v0 + 0.1, -0.5), 25.0, 0.1, 'pool'))
    plantUV('coco', du0 - 0.8, dv1 - 0.6, 0.2); plantUV('coco', du1 + 0.9, dv1 - 3.2, 0.2); plantUV('coco', du1 + 1.4, dv1 - 0.5, 0.2)
    for k in range(4): plantUV('ave', du0 + 0.5 + k * 0.9, dv1 + 0.0, 0.2, 0.8)
    plantUV('platano', du1 + 0.6, dv1 - 1.8, 0.2, 0.9)
def pergola_terrace(u0, u1, v0, v1, seed=0):
    mb = MB(); mb.ubox('adoquin', u0 - 0.4, u1 + 0.4, v0 - 0.4, v1 + 0.4, 0.18, 0.25)
    for (u, v) in ((u0 + 0.3, v0 + 0.3), (u1 - 0.3, v0 + 0.3), (u0 + 0.3, v1 - 0.3), (u1 - 0.3, v1 - 0.3), ((u0 + u1) / 2, v0 + 0.3), ((u0 + u1) / 2, v1 - 0.3)):
        mb.ubox('viga', u - 0.12, u + 0.12, v - 0.12, v + 0.12, 0.25, 3.0)
    mb.ubox('viga', u0 - 0.3, u1 + 0.3, v0 + 0.18, v0 + 0.42, 2.75, 3.05); mb.ubox('viga', u0 - 0.3, u1 + 0.3, v1 - 0.42, v1 - 0.18, 2.75, 3.05)
    u = u0 + 0.1
    while u < u1: mb.ubox('tzalam', u - 0.04, u + 0.04, v0 - 0.4, v1 + 0.4, 3.05, 3.23); u += 0.42
    n = max(1, int((u1 - u0) // 4.2))
    for k in range(n): table_set(mb, u0 + (u1 - u0) * (k + 0.5) / n, (v0 + v1) / 2, 4, 0.55)
    mb.build('terraza_%d' % seed)
    string_lights([W3(u0 + 0.3, (v0 + v1) / 2, 2.7), W3(u1 - 0.3, (v0 + v1) / 2, 2.7)], 0.25)
def asadores(u0, v0, seed=0):
    mb = MB(); L = 4.6
    mb.ubox('adoquin', u0 - 1.0, u0 + L + 1.0, v0 - 1.2, v0 + 2.6, 0.18, 0.24)
    mb.ubox('piedra', u0, u0 + L, v0, v0 + 0.75, 0.24, 0.92); mb.ubox('concreto', u0 - 0.05, u0 + L + 0.05, v0 - 0.05, v0 + 0.8, 0.92, 1.0)
    for k in range(2): mb.ubox('metal', u0 + 0.4 + k * 2.3, u0 + 1.5 + k * 2.3, v0 + 0.08, v0 + 0.67, 1.0, 1.12)
    for k in range(4): x, y = UV(u0 + 0.6 + k * 1.1, v0 + 1.25); mb.cyl('tzalam', x, y, 0.24, 0.72, 0.18, 0.18, 12)
    table_set(mb, u0 + L / 2, v0 + 2.0 + 0.0, 4, 0.5) if False else None
    posts = [(u0 - 0.6, v0 - 0.8), (u0 + L + 0.6, v0 - 0.8), (u0 + L + 0.6, v0 + 2.3), (u0 - 0.6, v0 + 2.3)]
    for (u, v) in posts: x, y = UV(u, v); mb.cyl('viga', x, y, 0.24, 2.9, 0.07, 0.06, 8)
    mb.build('asadores_%d' % seed)
    string_lights([W3(u, v, 2.85) for (u, v) in posts + [posts[0]]], 0.3)
def playground(u0, u1, v0, v1, seed=0, surface=True, swings=True):
    mb = MB()
    if surface:
        mb.ubox('corteza', u0, u1, v0, v1, 0.18, 0.24)
        for (a0, a1, b0, b1) in ((u0 - 0.15, u1 + 0.15, v0 - 0.15, v0), (u0 - 0.15, u1 + 0.15, v1, v1 + 0.15), (u0 - 0.15, u0, v0, v1), (u1, u1 + 0.15, v0, v1)):
            mb.ubox('viga', a0, a1, b0, b1, 0.18, 0.36)
    cu, cv = u0 + 2.4, (v0 + v1) / 2
    for du in (-0.9, 0.9):
        for dv in (-0.9, 0.9): mb.ubox('viga', cu + du - 0.07, cu + du + 0.07, cv + dv - 0.07, cv + dv + 0.07, 0.24, 3.1)
    mb.ubox('tzalam', cu - 1.0, cu + 1.0, cv - 1.0, cv + 1.0, 1.45, 1.55)
    for dv in (-0.95, 0.95): mb.ubox('tzalam', cu - 0.95, cu + 0.95, cv + dv - 0.03, cv + dv + 0.03, 1.55, 2.3)
    # techo a dos aguas
    for sgn in (-1, 1):
        a = W3(cu - 1.2, cv, 3.6); b = W3(cu + 1.2, cv, 3.6); c = W3(cu + 1.2, cv + sgn * 1.25, 2.95); d = W3(cu - 1.2, cv + sgn * 1.25, 2.95)
        mb.poly('teal', [a, b, c, d], [[0, 1, 2, 3]]); mb.poly('teal', [a + Vector((0, 0, -0.04)), b + Vector((0, 0, -0.04)), c + Vector((0, 0, -0.04)), d + Vector((0, 0, -0.04))], [[3, 2, 1, 0]])
    # resbaladilla
    w = 0.32; a = W3(cu + 1.0, cv - w, 1.5); b = W3(cu + 1.0, cv + w, 1.5); c = W3(cu + 4.0, cv + w, 0.42); d = W3(cu + 4.0, cv - w, 0.42)
    mb.poly('teal', [a, b, c, d], [[0, 1, 2, 3]])
    for s_ in (-1, 1):
        p0 = W3(cu + 1.0, cv + s_ * w, 1.5); p1 = W3(cu + 4.0, cv + s_ * w, 0.42); mb.tube('teal', p0, p1, 0.03, 0.03, 6); mb.tube('teal', p0 + Vector((0, 0, 0.18)), p1 + Vector((0, 0, 0.18)), 0.02, 0.02, 6)
    # escalera
    for k in range(6): mb.ubox('tzalam', cu - 1.6 - k * 0.0, cu - 1.0, cv - 0.35, cv + 0.35, 0.24 + k * 0.22, 0.27 + k * 0.22) if False else mb.ubox('tzalam', cu - 1.05 - (6 - k) * 0.1, cu - 1.0, cv - 0.35, cv + 0.35, 0.24 + k * 0.22, 0.28 + k * 0.22)
    # columpios en A
    su = u1 - 2.0
    for vv in ((v0 + 0.6, v1 - 0.6) if swings else ()):
        for s_ in (-0.7, 0.7): mb.tube('viga', W3(su + s_, vv, 0.22), W3(su, vv, 2.5), 0.06, 0.05, 6)
    if swings: mb.tube('viga', W3(su, v0 + 0.5, 2.5), W3(su, v1 - 0.5, 2.5), 0.07, 0.07, 8)
    for vv in (((v0 + v1) / 2 - 0.7, (v0 + v1) / 2 + 0.7) if swings else ()):
        mb.ubox('tzalam', su - 0.22, su + 0.22, vv - 0.25, vv + 0.25, 0.55, 0.6)
        for dv in (-0.22, 0.22): mb.tube('metal', W3(su, vv + dv, 0.6), W3(su, vv + dv, 2.48), 0.008, 0.008, 4)
    mb.build('juegos_%d' % seed)
def cascade(u, v, seed=0):
    mb = MB()
    mb.ubox('piedra', u - 3.2, u + 3.2, v + 0.6, v + 1.35, 0.2, 2.25); mb.ubox('cantera', u - 3.3, u + 3.3, v + 0.5, v + 1.45, 2.25, 2.35)
    mb.ubox('cantera', u - 3.4, u + 3.4, v - 1.7, v + 0.6, 0.2, 0.55)
    mb.ubox('agua', u - 3.1, u + 3.1, v - 1.45, v + 0.6, -0.4, 0.5)
    # lámina de agua que cae
    pts = []
    for k in range(9):
        t = k / 8; pts.append((v + 0.48 - 0.35 * t * t, 2.2 - 1.7 * t))
    V = []; F = []
    for (vv, z) in pts: V.extend([W3(u - 1.1, vv, z), W3(u + 1.1, vv, z)])
    for k in range(8): F.append([2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2])
    mb.poly('cascada', V, F)
    mb.ubox('cantera', u - 1.2, u + 1.2, v + 0.45, v + 0.65, 2.15, 2.25)
    mb.build('cascada_%d' % seed)
    rr = random.Random(seed); mr = MB()
    for k in range(14):
        a = rr.uniform(-3.8, 3.8); x, y = UV(u + a, v - 1.9 - rr.uniform(0, 0.6)); mr.dome('roca', x, y, 0.15, rr.uniform(0.2, 0.45), rr.uniform(0.5, 0.8), 10, 4)
    mr.build('rocas_%d' % seed, smooth=('roca',))
    plantUV('platano', u - 4.6, v + 1.0, 0.2); plantUV('platano', u + 4.4, v + 1.2, 0.2, 0.85)
    for k in range(3): plantUV('ave', u - 3.0 + k * 3.0, v + 1.9, 0.2, 0.9)
    LAMPS.append((W3(u, v - 0.6, 0.3), 30.0, 0.2, 'warm'))
def temazcal(u, v):
    mb = MB(); x, y = UV(u, v)
    mb.ubox('cantera', u - 3.4, u + 3.4, v - 3.4, v + 3.4, 0.18, 0.24)
    mb.dome('adobe', x, y, 0.24, 1.75, 0.92, 28, 12)
    mb.ubox('adobe', u - 0.55, u + 0.55, v - 2.35, v - 1.3, 0.24, 1.2); mb.ubox('viga', u - 0.38, u + 0.38, v - 2.4, v - 2.33, 0.24, 1.05)
    # biombo de carrizo en semicírculo
    for k in range(70):
        a = math.pi * (0.15 + 0.7 * k / 69); px, py = UV(u + 3.0 * math.cos(a), v + 3.0 * math.sin(a)); mb.cyl('viga', px, py, 0.24, 2.0 + 0.1 * math.sin(k), 0.025, 0.02, 5, False)
    # fogón de piedras
    for k in range(10): a = 2 * math.pi * k / 10; px, py = UV(u + 2.6 + 0.6 * math.cos(a), v - 2.6 + 0.6 * math.sin(a)); mb.dome('roca', px, py, 0.22, 0.17, 0.8, 8, 3)
    mb.build('temazcal', smooth=('adobe', 'roca'))
    for k in range(3): bench(MB(), 0, 0) if False else None
    mb = MB(); bench(mb, u - 3.0, v - 4.2, True, 1.6); bench(mb, u + 0.6, v - 4.2, True, 1.6); mb.build('bancas_temazcal')
def fire_terrace(u0, u1, v0, v1):
    mb = MB(); mb.ubox('tzalam', u0, u1, v0, v1, 0.2, 0.42)
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2; x, y = UV(cu, cv)
    mb.cyl('piedra', x, y, 0.42, 0.85, 0.75, 0.75, 20); mb.cyl('roca', x, y, 0.8, 0.86, 0.55, 0.55, 20)
    rrf = random.Random(9)
    for k in range(14):
        aa = rrf.uniform(0, 6.28); rr_ = rrf.uniform(0, 0.3); mb.cone('fuego', x + rr_ * math.cos(aa), y + rr_ * math.sin(aa), 0.86, rrf.uniform(0.12, 0.38), rrf.uniform(0.03, 0.07), 6)
    for k in range(6):
        aa = rrf.uniform(0, 6.28); mb.tube('viga', W3(cu + 0.3 * math.cos(aa), cv + 0.3 * math.sin(aa), 0.88), W3(cu - 0.3 * math.cos(aa), cv - 0.3 * math.sin(aa), 0.95), 0.05, 0.05, 6)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2; bu, bv = cu + 2.2 * math.cos(a), cv + 2.2 * math.sin(a); bench(mb, bu, bv, abs(math.cos(a)) < 0.7, 1.8, 0.22)
    mb.build('mirador')
    LAMPS.append((W3(cu, cv, 1.0), 120.0, 0.3, 'fire'))

# ---------------------------------------------------------------- nueva distribución (layout.py)
sys.path.insert(0, BASE)
from layout import LAYOUT
MAT['hule'] = simple('hule', (0.62, 0.26, 0.12), 0.9, nz=(6, (0.50, 0.20, 0.10)), bmp=(80, 0.2))
MAT['hule2'] = simple('hule2', (0.10, 0.42, 0.42), 0.9, bmp=(80, 0.2))
m_, ns_, ln_, p_ = new_mat('chorro'); p_.inputs['Base Color'].default_value = (0.9, 0.97, 1.0, 1); p_.inputs['Roughness'].default_value = 0.05
p_.inputs['Transmission Weight'].default_value = 0.85; p_.inputs['IOR'].default_value = 1.33; MAT['chorro'] = m_
MAT['puerta'] = m_wood('puerta', (0.30, 0.17, 0.08), (0.18, 0.10, 0.05), 6)
def circ(c, r, n=32): return [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
def rrect(u0, u1, v0, v1, rad, n=6):
    pts = []
    for (cu, cv, a0) in ((u1 - rad, v0 + rad, -90), (u1 - rad, v1 - rad, 0), (u0 + rad, v1 - rad, 90), (u0 + rad, v0 + rad, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cu + rad * math.cos(a), cv + rad * math.sin(a)))
    return pts
def rect_pts(u0, u1, v0, v1): return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
def paseo(pts, w, mb):
    P = np.array(pts, float); L = []; R_ = []
    for i in range(len(P)):
        d0 = P[i] - P[i - 1] if i > 0 else P[1] - P[0]; d1 = P[i + 1] - P[i] if i < len(P) - 1 else d0
        d0 = d0 / np.linalg.norm(d0); d1 = d1 / np.linalg.norm(d1); t = d0 + d1; t /= np.linalg.norm(t)
        n = np.array([-t[1], t[0]]); s = 1.0 / max(0.5, np.dot(n, np.array([-d0[1], d0[0]])))
        L.append(P[i] + n * w / 2 * s); R_.append(P[i] - n * w / 2 * s)
    for i in range(len(P) - 1):
        poly = [L[i], R_[i], R_[i + 1], L[i + 1]]
        V = [W3(q[0], q[1], 0.225) for q in poly] + [W3(q[0], q[1], 0.17) for q in poly]
        mb.poly('adoquin', V, [[0, 1, 2, 3][::-1], [4, 5, 6, 7], [0, 4, 7, 3][::-1], [1, 2, 6, 5][::-1]])
        for (a, b) in ((L[i], L[i + 1]), (R_[i], R_[i + 1])):
            A = np.array(UV(*a)); B = np.array(UV(*b)); mb.seg('cantera', A, B, 0.17, 0.24, 0.12)
def bolardos_along(pts, w, step=8.0):
    P = np.array(pts, float); acc = 0; out = []
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]; d = b - a; L = np.linalg.norm(d); d /= L; n = np.array([-d[1], d[0]]); s = step / 2 - acc
        while s < L:
            q = a + d * s + n * (w / 2 + 0.35); out.append(q); s += step
        acc = (acc + L) % step
    return out
def pool(rect, aso=None, jac=None, deck=None, seed=0, deck_mat='cantera'):
    u0, u1, v0, v1 = rect; mb = MB()
    hole = [(u0 - 0.35, v0 - 0.35), (u1 + 0.35, v0 - 0.35), (u1 + 0.35, v1 + 0.35), (u0 - 0.35, v1 + 0.35)]
    holes = [uv_list(hole)]
    if jac: holes.append(uv_list(circ(jac['c'], jac['r'] + 0.3, 24)))
    if deck: mb.prism(deck_mat, uv_list(rect_pts(*deck)), holes, 0.18, 0.24)
    mb.prism('cantera', uv_list(hole), [uv_list(rect_pts(u0, u1, v0, v1))], 0.24, 0.3)
    mb.ubox('azulejo', u0, u1, v0, v1, -1.45, -1.35)
    for (a0, a1, b0, b1) in ((u0, u1, v0 - 0.05, v0), (u0, u1, v1, v1 + 0.05), (u0 - 0.05, u0, v0, v1), (u1, u1 + 0.05, v0, v1)):
        mb.ubox('azulejo', a0, a1, b0, b1, -1.45, 0.24)
    if aso: mb.ubox('azulejo', aso[0], aso[1], v0, v1, -1.45, -0.08)
    mb.ubox('agua', u0 + 0.005, u1 - 0.005, v0 + 0.005, v1 - 0.005, -1.35, 0.17)
    if jac:
        x, y = UV(*jac['c']); r = jac['r']
        mb.prism('cantera', uv_list(circ(jac['c'], r + 0.3, 24)), [uv_list(circ(jac['c'], r, 24))], 0.24, 0.34)
        mb.cyl('azulejo', x, y, -0.8, 0.24, r, r, 24, cap=False); mb.cyl('azulejo', x, y, -0.85, -0.8, r, r, 24)
        mb.cyl('agua', x, y, -0.8, 0.18, r - 0.01, r - 0.01, 24)
        LAMPS.append((W3(jac['c'][0], jac['c'][1], -0.4), 15.0, 0.1, 'pool'))
    mb.build('alberca_%d' % seed)
    for uu in np.linspace(u0 + 0.8, u1 - 0.8, max(2, int((u1 - u0) // 6) + 1)): LAMPS.append((W3(uu, v0 + 0.15, -0.6), 25.0, 0.1, 'pool'))
def camastros(u0, u1, v, n, seed=0):
    mb = MB(); us = np.linspace(u0, u1, n)
    for i, uu in enumerate(us): lounger(mb, uu, v, 1, ['cojin', 'cojin3', 'cojin', 'cojin2'][i % 4])
    mb.build('camastros_%d' % seed)
    for k, uu in enumerate((us[:-1] + us[1:]) / 2):
        if k % 2 == 0: sombrilla_palma(MB(), uu, v + 0.2, seed * 31 + k)
def edificio(rect, nombre, cocineta=None):
    u0, u1, v0, v1 = rect; mb = MB(); t = 0.2; H = 2.9
    for (a0, a1, b0, b1) in ((u0, u1, v0, v0 + t), (u0, u1, v1 - t, v1), (u0, u0 + t, v0, v1), (u1 - t, u1, v0, v1)):
        if cocineta and abs(b0 - cocineta[0]) < 0.01 and b1 - b0 < 0.3: continue
        mb.ubox('estuco', a0, a1, b0, b1, 0.18, H); mb.ubox('piedra', a0 - 0.03, a1 + 0.03, b0 - 0.03, b1 + 0.03, 0.18, 0.9)
    mb.ubox('concreto', u0 - 0.7, u1 + 0.7, v0 - 1.4, v1 + 0.5, H, H + 0.22)
    mb.ubox('tzalam', u0 - 0.72, u1 + 0.72, v0 - 1.42, v1 + 0.52, H + 0.05, H + 0.17)
    mb.ubox('adoquin', u0 - 0.6, u1 + 0.6, v0 - 1.3, v1 + 0.3, 0.18, 0.24)
    if cocineta:  # muro divisorio, barra abierta hacia el sur y bancos
        c0, c1 = cocineta; mb.ubox('estuco', u0, u1, c1 - 0.1, c1 + 0.1, 0.18, H)
        mb.ubox('concreto', u0 + 0.6, u1 - 0.6, c0 + 0.1, c0 + 0.75, 0.18, 1.05); mb.ubox('cantera', u0 + 0.5, u1 - 0.5, c0 + 0.05, c0 + 0.8, 1.05, 1.1)
        for k in range(4): x, y = UV(u0 + 1.5 + k * (u1 - u0 - 3) / 3, c0 - 0.45); mb.cyl('tzalam', x, y, 0.24, 0.78, 0.18, 0.18, 12)
        # puertas de baños en la cara este y oeste
        for uu in (u0 - 0.02, u1 + 0.02):
            mb.ubox('puerta', uu - 0.02, uu + 0.02, c1 + 0.6, c1 + 1.5, 0.24, 2.3)
        LAMPS.append((W3((u0 + u1) / 2, c0 + 1.2, 2.6), 60.0, 0.2, 'warm'))
    else:
        for uu in (u0 + (u1 - u0) * 0.3, u0 + (u1 - u0) * 0.7): mb.ubox('puerta', uu - 0.45, uu + 0.45, v1 + 0.0, v1 + 0.05, 0.24, 2.3)
    mb.build('edificio_' + nombre)
def chapoteadero(rect, seed=0):
    u0, u1, v0, v1 = rect; mb = MB(); rr = random.Random(seed)
    outer = rrect(u0, u1, v0, v1, 1.5); inner = rrect(u0 + 0.3, u1 - 0.3, v0 + 0.3, v1 - 0.3, 1.2)
    mb.prism('cantera', uv_list(outer), [uv_list(inner)], 0.18, 0.34); mb.prism('azulejo', uv_list(inner), None, 0.18, 0.2); mb.prism('agua', uv_list(inner), None, 0.2, 0.25)
    for x_ in np.linspace(u0 + 1.0, u1 - 1.0, 4):
        for y_ in np.linspace(v0 + 1.0, v1 - 1.0, 3):
            h = rr.uniform(0.5, 1.4); x, y = UV(x_, y_); mb.cyl('chorro', x, y, 0.25, 0.25 + h, 0.035, 0.015, 8); mb.dome('chorro', x, y, 0.25 + h - 0.05, 0.09, 0.6, 8, 3)
    for (du, col) in ((1.6, 'teal'), (-1.8, 'hule')):
        x, y = UV((u0 + u1) / 2 + du, (v0 + v1) / 2); mb.cyl(col, x, y, 0.25, 1.6, 0.08, 0.08, 10); mb.dome(col, x, y, 1.55, 0.65, 0.45, 18, 5)
    mb.build('chapoteadero')
def juegos(c, r, seed=0):
    mb = MB(); mb.prism('hule', uv_list(circ(c, r, 40)), None, 0.18, 0.24); mb.prism('viga', uv_list(circ(c, r + 0.15, 40)), [uv_list(circ(c, r, 40))], 0.18, 0.34)
    mb.prism('hule2', uv_list(circ((c[0] + 1.2, c[1] - 0.6), 1.3, 24)), None, 0.24, 0.245)
    mb.build('piso_juegos'); playground(c[0] - r + 0.4, c[0] + r + 0.4, c[1] - r + 0.6, c[1] + r - 0.6, seed, surface=False, swings=False)
    mb = MB()
    for (du, dv, col) in ((-2.2, 1.6, 'teal'), (-1.8, -1.9, 'hule2')):
        x, y = UV(c[0] + du, c[1] + dv); mb.cyl('metal', x, y, 0.24, 0.5, 0.03, 0.03, 6); mb.dome(col, x, y, 0.45, 0.28, 1.2, 12, 4)
    mb.build('montables')
def palapa_area(c, r, seed, lounge=False):
    mb = MB(); mb.prism('adoquin', uv_list(circ(c, r + 0.4, 32)), None, 0.18, 0.25); palapa(mb, c[0], c[1], r, 2.6, True, seed)
    if lounge:
        for (du, dv) in ((-1.6, 0), (1.6, 0)): mb.ubox('tzalam', c[0] + du - 0.45, c[0] + du + 0.45, c[1] - 1.1, c[1] + 1.1, 0.25, 0.45); mb.ubox('cojin', c[0] + du - 0.42, c[0] + du + 0.42, c[1] - 1.05, c[1] + 1.05, 0.45, 0.6)
        mb.ubox('tzalam', c[0] - 0.5, c[0] + 0.5, c[1] - 0.5, c[1] + 0.5, 0.25, 0.6)
        table_set(mb, c[0], c[1] + r - 1.2, 4, 0.5); table_set(mb, c[0], c[1] - r + 1.2, 4, 0.5)
    else: table_set(mb, c[0], c[1], 4, 0.55)
    mb.build('palapa_area_%d' % seed)
def plaza(rect, tree_c):
    u0, u1, v0, v1 = rect; mb = MB(); mb.ubox('adoquin', u0, u1, v0, v1, 0.18, 0.25); mb.ubox('cantera', u0 - 0.1, u1 + 0.1, v1, v1 + 0.15, 0.18, 0.3)
    bench(mb, u0 + 1.6, v1 - 0.6, True, 1.8, 0.0); bench(mb, u1 - 1.6, v1 - 0.6, True, 1.8, 0.0)
    mb.prism('cantera', uv_list(circ(tree_c, 1.3, 24)), [uv_list(circ(tree_c, 1.05, 24))], 0.25, 0.65); mb.prism('corteza', uv_list(circ(tree_c, 1.05, 24)), None, 0.25, 0.55)
    mb.build('plaza'); plantUV('primavera', tree_c[0], tree_c[1], 0.55, 1.0)
    for k in range(4): plantUV('cubre', tree_c[0] + 0.6 * math.cos(k * 1.57), tree_c[1] + 0.6 * math.sin(k * 1.57), 0.55, 0.6)
def fuente(c, r):
    mb = MB(); x, y = UV(*c)
    mb.prism('adoquin', uv_list(circ(c, r + 1.0, 48)), None, 0.18, 0.25)
    mb.prism('cantera', uv_list(circ(c, r, 48)), [uv_list(circ(c, r - 0.35, 48))], 0.25, 0.7)
    mb.cyl('agua', x, y, 0.25, 0.58, r - 0.35, r - 0.35, 48); mb.cyl('azulejo', x, y, 0.24, 0.26, r - 0.35, r - 0.35, 48)
    mb.cyl('cantera', x, y, 0.58, 1.15, 0.32, 0.28, 16); mb.cyl('cantera', x, y, 1.15, 1.3, 0.95, 0.85, 24); mb.cyl('agua', x, y, 1.2, 1.28, 0.82, 0.82, 24)
    mb.cyl('chorro', x, y, 1.28, 2.3, 0.05, 0.02, 8); mb.dome('chorro', x, y, 2.2, 0.16, 0.8, 10, 3)
    for k in range(8):
        a = 2 * math.pi * k / 8; p0 = W3(c[0] + (r - 0.55) * math.cos(a), c[1] + (r - 0.55) * math.sin(a), 0.58); p1 = W3(c[0] + 0.7 * math.cos(a), c[1] + 0.7 * math.sin(a), 1.0)
        mid = (p0 + p1) / 2 + Vector((0, 0, 0.45)); mb.tube('chorro', p0, mid, 0.025, 0.02, 6); mb.tube('chorro', mid, p1, 0.02, 0.015, 6)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2; bu, bv = c[0] + (r + 0.6) * math.cos(a), c[1] + (r + 0.6) * math.sin(a)
        if bv < 0.8 or bv > 9.6: continue
        bench(mb, bu, bv, abs(math.cos(a)) < 0.7, 1.4, 0.0)
    mb.build('fuente'); LAMPS.append((W3(c[0], c[1], 0.65), 30.0, 0.1, 'pool'))
def fogatero(c, r):
    mb = MB(); x, y = UV(*c); cu, cv = c
    mb.prism('adoquin', uv_list(circ(c, r, 40)), None, 0.18, 0.26)
    mb.cyl('piedra', x, y, 0.26, 0.65, 0.7, 0.7, 20); mb.cyl('roca', x, y, 0.6, 0.66, 0.52, 0.52, 20)
    rrf = random.Random(9)
    for k in range(14):
        aa = rrf.uniform(0, 6.28); rr_ = rrf.uniform(0, 0.28); mb.cone('fuego', x + rr_ * math.cos(aa), y + rr_ * math.sin(aa), 0.66, rrf.uniform(0.12, 0.36), rrf.uniform(0.03, 0.07), 6)
    for k in range(5):
        aa = rrf.uniform(0, 6.28); mb.tube('viga', W3(cu + 0.28 * math.cos(aa), cv + 0.28 * math.sin(aa), 0.68), W3(cu - 0.28 * math.cos(aa), cv - 0.28 * math.sin(aa), 0.74), 0.045, 0.045, 6)
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3; ce = W3(cu + (r - 0.75) * math.cos(a), cv + (r - 0.75) * math.sin(a), 0.47)
        rad = (EU * math.cos(a) + EV * math.sin(a)).normalized(); tan = EZ.cross(rad).normalized()
        obox(mb, 'tzalam', ce, tan, rad, EZ, 0.85, 0.25, 0.04); obox(mb, 'cojin', ce + EZ * 0.07, tan, rad, EZ, 0.8, 0.23, 0.04)
        obox(mb, 'concreto', ce - EZ * 0.23, tan, rad, EZ, 0.6, 0.18, 0.2)
    mb.build('fogatero_%d' % int(cu)); LAMPS.append((W3(cu, cv, 0.9), 110.0, 0.3, 'fire'))
def zen(rect, temazcal_c):
    u0, u1, v0, v1 = rect; mb = MB(); rr = random.Random(5)
    mb.ubox('grava', u0, u1, v0, v1, 0.18, 0.22); mb.ubox('cantera', u0 - 0.12, u1 + 0.12, v0 - 0.12, v0, 0.18, 0.28); mb.ubox('cantera', u0 - 0.12, u1 + 0.12, v1, v1 + 0.12, 0.18, 0.28)
    for k in range(7):
        uu, vv = rr.uniform(u0 + 1, u1 - 1), rr.uniform(v0 + 0.8, v1 - 0.8)
        if math.hypot(uu - temazcal_c[0], vv - temazcal_c[1]) < 4.2: continue
        x, y = UV(uu, vv); mb.dome('roca', x, y, 0.15, rr.uniform(0.35, 0.7), rr.uniform(0.45, 0.7), 12, 5)
    mb.build('zen', smooth=('roca',))
    for k in range(6): plantUV('cubre', u0 + 1 + k * (u1 - u0 - 2) / 5, v1 - 0.6, 0.22, 0.7)
    for k in range(3): plantUV('ave', u0 + 2 + k * 4, v0 + 0.7, 0.22, 0.8)

# ---------------------------------------------------------------- v3: cambios de diseño acordados
# plantas nuevas
SPECIES['lavanda'] = (0.8, 0.0, 'shrub', 0.55, 0.45, (0.10, 0.14, 0.08), (0.42, 0.30, 0.72), 0.75, 5, 80, 0.22, 'follaje_fino')
SPECIES['petunia'] = (0.45, 0.0, 'shrub', 0.5, 0.25, (0.05, 0.12, 0.03), (0.80, 0.12, 0.45), 0.7, 4, 70, 0.22, 'follaje')
SPECIES['agapando'] = (0.7, 0.0, 'shrub', 0.45, 0.4, (0.05, 0.13, 0.03), (0.25, 0.35, 0.85), 0.55, 4, 60, 0.22, 'follaje_fino')
for sp in ('lavanda', 'petunia', 'agapando'): LIB[sp + '0'] = make_tree(sp + '0', sp, hash(sp) % 977)
def make_blades(name, kind, seed):
    rr = random.Random(seed); V = []; F = []; U = []; COL = []; FL = []
    n, Lr, Wd, el, col0 = {'agave': (18, (0.6, 1.0), 0.09, (0.6, 1.3), (0.16, 0.24, 0.20)), 'pasto': (34, (0.6, 1.1), 0.03, (1.0, 1.45), (0.22, 0.24, 0.10))}[kind]
    for k in range(n):
        a = 2 * math.pi * k / n + rr.uniform(-0.3, 0.3); L = rr.uniform(*Lr); e = rr.uniform(*el)
        fwd = np.array([math.cos(a), math.sin(a), 0]); side = np.array([-math.sin(a), math.cos(a), 0]); segs = 5; o = len(V)
        for i in range(segs + 1):
            t = i / segs; s = L * t; w = Wd * (1 - t * 0.9)
            p = np.array([0, 0, 0.05]) + fwd * math.cos(e) * s + np.array([0, 0, math.sin(e) * s - (0.25 if kind == 'pasto' else 0.08) * s * s / L])
            V.extend([p - side * w, p + side * w])
        for i in range(segs):
            a0 = o + 2 * i; F.append([a0, a0 + 1, a0 + 3, a0 + 2]); U.extend([(0.3, 0.2), (0.7, 0.2), (0.7, 0.8), (0.3, 0.8)])
        col = np.array(col0) * rr.uniform(0.8, 1.2); COL.extend([col] * (2 * segs + 2)); FL.extend([0.0] * (2 * segs + 2))
    return [mesh_obj(name, V, F, 'hoja_grande', uvs=U, attrs={'col': ('col', np.array(COL)), 'fl': ('f', FL)}, link=False, smooth=True)]
LIB['agave0'] = make_blades('agave0', 'agave', 3); LIB['agave1'] = make_blades('agave1', 'agave', 4)
LIB['pasto0'] = make_blades('pasto0', 'pasto', 5); LIB['pasto1'] = make_blades('pasto1', 'pasto', 6)
# bigleaf texture is opaque-ish blade: use full-width alpha region (u 0.3-0.7) ok
def cactus(mb, u, v, h, rr):
    x, y = UV(u, v); mb.cyl('cactus', x, y, 0.18, 0.18 + h, 0.14, 0.12, 10); mb.dome('cactus', x, y, 0.18 + h - 0.05, 0.12, 0.8, 10, 3)
    for k in range(rr.randint(0, 2)):
        a = rr.uniform(0, 6.28); hz = rr.uniform(0.5, h * 0.7); bx, by = x + 0.35 * math.cos(a), y + 0.35 * math.sin(a)
        mb.tube('cactus', (x, y, 0.18 + hz), (bx, by, 0.18 + hz + 0.05), 0.08, 0.08, 8); mb.cyl('cactus', bx, by, 0.18 + hz, 0.18 + hz + 0.6, 0.09, 0.08, 8); mb.dome('cactus', bx, by, 0.18 + hz + 0.55, 0.08, 0.8, 8, 3)
def sofa_u(mb, u, v, L, face, cush='cojin'):
    """sofá alineado con u; face=+1 mira hacia +v"""
    mb.ubox('tzalam', u - L / 2, u + L / 2, v - 0.42, v + 0.42, 0.24, 0.42)
    mb.ubox(cush, u - L / 2 + 0.12, u + L / 2 - 0.12, v - 0.38, v + 0.38, 0.42, 0.56)
    bv = v - face * 0.32; mb.ubox(cush, u - L / 2 + 0.12, u + L / 2 - 0.12, bv - 0.1, bv + 0.1, 0.56, 0.92)
    for s_ in (-1, 1): mb.ubox('tzalam', u + s_ * (L / 2 - 0.06) - 0.06, u + s_ * (L / 2 - 0.06) + 0.06, v - 0.42, v + 0.42, 0.42, 0.72)
def sombrilla_osc(mb, u, v, seed=0):
    x, y = UV(u, v); mb.cyl('tzalam', x, y, 0.2, 2.55, 0.05, 0.045, 8)
    h0 = 2.2; r = 1.45; apex = W3(u, v, h0 + 0.62)
    ca = [W3(u + r * math.cos(a), v + r * math.sin(a), h0) for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)]
    mb.poly('tela_osc', [apex] + ca, [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]])
    mb.poly('tela_osc', [apex - Vector((0, 0, 0.03))] + [c_ - Vector((0, 0, 0.03)) for c_ in ca], [[0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4]])
def camastros(u0, u1, v, n, seed=0):
    mb = MB(); us = np.linspace(u0, u1, n)
    for i, uu in enumerate(us): lounger(mb, uu, v, 1, ['cojin', 'cojin', 'cojin3', 'cojin'][i % 4])
    for uu in (us[:-1] + us[1:]) / 2:
        x, y = UV(uu, v + 0.3); mb.cyl('tzalam', x, y, 0.24, 0.62, 0.03, 0.03, 6); mb.cyl('tzalam', x, y, 0.62, 0.66, 0.24, 0.24, 14)
    for k, uu in enumerate((us[:-1] + us[1:]) / 2):
        if k % 2 == 0: sombrilla_osc(mb, uu, v + 0.25, seed + k)
    mb.build('camastros_%d' % seed)
def casa_club(lr, br):
    """pabellón de vidrio (sala y cocineta) + baños cerrados atrás + techo de teja a cuatro aguas"""
    u0, u1, v0, v1 = lr; b0, b1 = br[2], br[3]; mb = MB(); H = 3.0
    mb.ubox('cantera', u0 - 0.9, u1 + 0.9, v0 - 0.9, b1 + 0.1, 0.18, 0.27)
    # baños: volumen cerrado de piedra y estuco
    for (a0, a1, c0, c1) in ((u0, u1, b1 - 0.2, b1), (u0, u0 + 0.2, b0, b1), (u1 - 0.2, u1, b0, b1), (u0, u1, b0 - 0.1, b0 + 0.1)):
        mb.ubox('estuco', a0, a1, c0, c1, 0.27, H); mb.ubox('piedra', a0 - 0.03, a1 + 0.03, c0 - 0.03, c1 + 0.03, 0.27, 1.0)
    for uu in (u0 - 0.02, u1 + 0.02): mb.ubox('puerta', uu - 0.025, uu + 0.025, b0 + 0.45, b0 + 1.4, 0.27, 2.35)
    # fachadas de vidrio con montantes
    for (a0, a1, c0, c1, along_u) in ((u0, u1, v0, v0 + 0.04, True), (u0, u0 + 0.04, v0, b0, False), (u1 - 0.04, u1, v0, b0, False)):
        mb.ubox('vidrio_claro', a0, a1, c0, c1, 0.27, H - 0.15)
        n = int(((a1 - a0) if along_u else (c1 - c0)) // 1.4) + 1
        for k in range(n + 1):
            t = k / n
            if along_u: uu = a0 + (a1 - a0) * t; mb.ubox('bronce', uu - 0.04, uu + 0.04, c0 - 0.03, c1 + 0.03, 0.27, H - 0.1)
            else: vv = c0 + (c1 - c0) * t; mb.ubox('bronce', a0 - 0.03, a1 + 0.03, vv - 0.04, vv + 0.04, 0.27, H - 0.1)
    mb.ubox('bronce', u0, u1, v0 - 0.03, v0 + 0.07, H - 0.15, H)
    # interior: sala, cocineta con isla, librero
    sofa_u(mb, u0 + 2.0, v0 + 1.0, 2.4, -1); mb.ubox('tzalam', u0 + 1.4, u0 + 2.6, v0 + 1.9, v0 + 2.5, 0.27, 0.6)
    sofa_u(mb, u0 + 2.0, v0 + 2.9, 2.0, 1)
    mb.ubox('cantera', u1 - 3.4, u1 - 0.9, v0 + 1.2, v0 + 2.0, 0.27, 1.0); mb.ubox('concreto', u1 - 3.3, u1 - 1.0, v0 + 1.3, v0 + 1.9, 0.27, 0.95)
    for k in range(3): x, y = UV(u1 - 3.0 + k * 0.85, v0 + 0.85); mb.cyl('tzalam', x, y, 0.27, 0.95, 0.17, 0.17, 12)
    mb.ubox('tzalam', u1 - 3.6, u1 - 0.4, b0 - 0.45, b0 - 0.1, 0.27, 2.3); mb.ubox('concreto', u1 - 3.6, u1 - 0.4, b0 - 0.75, b0 - 0.1, 0.27, 0.9)
    # alero, plafón y techo de teja a cuatro aguas
    ru0, ru1, rv0, rv1 = u0 - 1.0, u1 + 1.0, v0 - 0.95, min(b1 + 0.35, 9.98)
    mb.ubox('tzalam', ru0, ru1, rv0, rv1, H, H + 0.14)
    for (uu, vv) in ((ru0 + 0.25, rv0 + 0.25), (ru1 - 0.25, rv0 + 0.25)): mb.ubox('tzalam', uu - 0.12, uu + 0.12, vv - 0.12, vv + 0.12, 0.27, H)
    mb.build('casa_club')
    mr = MB(); mr.hip('teja_barro', ru0 - 0.1, ru1 + 0.1, rv0 - 0.1, rv1 + 0.05, H + 0.14, 2.1); mr.build('techo_casa_club')
    LAMPS.append((W3((u0 + u1) / 2, v0 + 1.6, 2.6), 90.0, 0.4, 'warm')); LAMPS.append((W3((u0 + u1) / 2, v0 - 0.5, 2.7), 30.0, 0.2, 'warm'))
def gazebo(c, r, seed=0):
    mb = MB(); cu, cv = c; x, y = UV(cu, cv)
    mb.prism('adoquin', uv_list(circ(c, r + 0.35, 40)), None, 0.18, 0.26)
    pts = [(cu + (r - 0.25) * math.cos(math.pi / 8 + k * math.pi / 4), cv + (r - 0.25) * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
    for (pu, pv) in pts: px, py = UV(pu, pv); mb.box('tzalam', px, py, 0.26, 0.2, 0.2, 2.45, PHI)
    for k in range(8):
        a = np.array(UV(*pts[k])); b = np.array(UV(*pts[(k + 1) % 8])); mb.seg('tzalam', a, b, 2.45, 2.7, 0.18); mb.seg('led', a, b, 2.42, 2.45, 0.06)
    mr = MB(); mr.cone('shingle', x, y, 2.7, 1.45, r + 0.45, 8); mr.build('techo_gazebo_%d' % seed)
    sofa_u(mb, cu, cv + 1.1, 2.0, -1, 'cojin'); sofa_u(mb, cu - 1.2, cv - 1.0, 0.85, 1); sofa_u(mb, cu + 1.2, cv - 1.0, 0.85, 1)
    mb.ubox('tzalam', cu - 0.6, cu + 0.6, cv - 0.25, cv + 0.25, 0.26, 0.6)
    mb.build('gazebo_%d' % seed); LAMPS.append((W3(cu, cv, 2.3), 45.0, 0.3, 'warm'))
def juegos_grande(rect, seed=0):
    u0, u1, v0, v1 = rect; mb = MB(); cv = (v0 + v1) / 2
    mb.prism('hule', uv_list(rrect(u0, u1, v0, v1, 1.2)), None, 0.18, 0.24)
    mb.prism('viga', uv_list(rrect(u0 - 0.15, u1 + 0.15, v0 - 0.15, v1 + 0.15, 1.3)), [uv_list(rrect(u0, u1, v0, v1, 1.2))], 0.18, 0.34)
    mb.prism('hule2', uv_list(circ((u0 + 16.5, cv), 2.0, 32)), None, 0.24, 0.245)
    def tower(cu, h, roofm):
        for du in (-0.75, 0.75):
            for dv in (-0.75, 0.75): mb.ubox('viga', cu + du - 0.07, cu + du + 0.07, cv + dv - 0.07, cv + dv + 0.07, 0.24, h + 1.5)
        mb.ubox('tzalam', cu - 0.85, cu + 0.85, cv - 0.85, cv + 0.85, h, h + 0.08)
        for dv in (-0.8, 0.8): mb.ubox('tzalam', cu - 0.8, cu + 0.8, cv + dv - 0.03, cv + dv + 0.03, h + 0.08, h + 0.85)
        mb.hip(roofm, cu - 1.05, cu + 1.05, cv - 1.05, cv + 1.05, h + 1.5, 0.8)
        for k in range(int(h / 0.25)): mb.ubox('tzalam', cu - 0.35, cu + 0.35, cv - 0.95 - 0.0, cv - 0.85, 0.24 + k * 0.25, 0.28 + k * 0.25) if False else None
    ta, tb = u0 + 5.0, u0 + 11.0; tower(ta, 1.4, 'teal'); tower(tb, 1.9, 'hule2')
    # puente
    n = 14
    for k in range(n):
        t0 = k / n; uu = ta + 0.85 + (tb - ta - 1.7) * t0; zz = 1.48 + 0.5 * t0
        mb.ubox('tzalam', uu, uu + (tb - ta - 1.7) / n - 0.04, cv - 0.5, cv + 0.5, zz, zz + 0.05)
    for s_ in (-0.5, 0.5): mb.tube('metal', W3(ta + 0.85, cv + s_, 2.3), W3(tb - 0.85, cv + s_, 2.8), 0.02, 0.02, 6)
    # resbaladillas
    def slide(p_top, p_bot, w=0.32, m='teal'):
        d = (p_bot - p_top); side = Vector((-d.y, d.x, 0)).normalized() * w
        mb.poly(m, [p_top - side, p_top + side, p_bot + side, p_bot - side], [[0, 1, 2, 3]]); mb.poly(m, [p_top - side, p_bot - side, p_bot + side, p_top + side], [[0, 1, 2, 3]])
        for s_ in (-1, 1): mb.tube(m, p_top + side * s_ + Vector((0, 0, 0.12)), p_bot + side * s_ + Vector((0, 0, 0.12)), 0.035, 0.035, 6)
    slide(W3(ta - 0.85, cv, 1.45), W3(ta - 3.9, cv, 0.4), m='teal')
    slide(W3(tb + 0.85, cv - 0.3, 1.95), W3(tb + 4.4, cv - 1.6, 0.4), m='hule')
    # escalador
    p0 = W3(tb - 0.6, cv + 0.85, 1.9); p1 = W3(tb - 0.6, cv + 2.4, 0.24); p2 = W3(tb + 0.6, cv + 2.4, 0.24); p3 = W3(tb + 0.6, cv + 0.85, 1.9)
    mb.poly('hule2', [p0, p1, p2, p3], [[0, 1, 2, 3], [3, 2, 1, 0]])
    rr = random.Random(seed)
    for k in range(9):
        t = rr.uniform(0.15, 0.85); s = rr.uniform(-0.45, 0.45); q = p0.lerp(p1, t) + (p3 - p0).normalized() * (0.6 + s)
        mb.dome(rr.choice(['hule', 'teal', 'yellow' if 'yellow' in MAT else 'hule']), q.x, q.y, q.z, 0.07, 0.8, 8, 3)
    # columpios (movimiento a lo largo de u)
    su = u1 - 3.2
    for vv in (v0 + 0.9, v1 - 0.9):
        for s_ in (-0.9, 0.9): mb.tube('viga', W3(su + s_, vv, 0.24), W3(su, vv, 2.5), 0.06, 0.05, 6)
    mb.tube('viga', W3(su, v0 + 0.8, 2.5), W3(su, v1 - 0.8, 2.5), 0.07, 0.07, 8)
    for vv in (cv - 0.85, cv + 0.85):
        mb.ubox('hule', su - 0.25, su + 0.25, vv - 0.22, vv + 0.22, 0.55, 0.6)
        for dv in (-0.2, 0.2): mb.tube('metal', W3(su, vv + dv, 0.6), W3(su, vv + dv, 2.48), 0.008, 0.008, 4)
    # montables y bancas
    for (uu, vv, m) in ((u1 - 6.2, v0 + 1.0, 'teal'), (u1 - 6.2, v1 - 1.0, 'hule2')):
        x, y = UV(uu, vv); mb.cyl('metal', x, y, 0.24, 0.5, 0.03, 0.03, 6); mb.dome(m, x, y, 0.45, 0.3, 1.2, 12, 4)
    bench(mb, u0 + 2.0, v1 - 0.45, True, 1.8, 0.0); bench(mb, u0 + 14.0, v1 - 0.45, True, 1.8, 0.0)
    mb.build('juegos_grande')
def fuente2(c, r):
    mb = MB(); x, y = UV(*c); cu, cv = c
    mb.prism('adoquin', uv_list(circ(c, r + 1.2, 56)), None, 0.18, 0.25)
    mb.prism('piedra', uv_list(circ(c, r, 56)), [uv_list(circ(c, r - 0.32, 56))], 0.25, 0.72)
    mb.prism('cantera', uv_list(circ(c, r + 0.04, 56)), [uv_list(circ(c, r - 0.36, 56))], 0.72, 0.8)
    mb.cyl('led_color', x, y, 0.25, 0.27, r - 0.34, r - 0.34, 48); mb.cyl('agua', x, y, 0.27, 0.62, r - 0.33, r - 0.33, 48)
    mb.cyl('piedra', x, y, 0.62, 0.95, 0.55, 0.5, 20); mb.cyl('cantera', x, y, 0.95, 1.02, 0.7, 0.7, 20)
    rr = random.Random(2)
    # chorro central escalonado
    for (h, rad) in ((3.0, 0.07), (2.2, 0.05), (1.6, 0.04)):
        for k in range(6 if rad < 0.07 else 1):
            a = 2 * math.pi * k / 6; ox = (0.18 if rad < 0.07 else 0) * math.cos(a); oy = (0.18 if rad < 0.07 else 0) * math.sin(a)
            mb.cyl('chorro', x + ox, y + oy, 1.02, 1.02 + h, rad, rad * 0.4, 8)
    for k in range(70):
        a = rr.uniform(0, 6.28); rad = rr.uniform(0, 0.6); z = rr.uniform(1.6, 4.0)
        mb.dome('chorro', x + rad * math.cos(a) * (z / 4), y + rad * math.sin(a) * (z / 4), z - 0.04, rr.uniform(0.04, 0.09), 1.0, 6, 2)
    for k in range(10):
        a = 2 * math.pi * k / 10; p0 = W3(cu + (r - 0.45) * math.cos(a), cv + (r - 0.45) * math.sin(a), 0.62); p1 = W3(cu + 0.75 * math.cos(a), cv + 0.75 * math.sin(a), 0.85)
        mid = (p0 + p1) / 2 + Vector((0, 0, 0.7)); mb.tube('chorro', p0, mid, 0.028, 0.022, 6); mb.tube('chorro', mid, p1, 0.022, 0.015, 6)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2; bu, bv = cu + (r + 0.75) * math.cos(a), cv + (r + 0.75) * math.sin(a)
        if bv < 0.8 or bv > 9.6: continue
        bench(mb, bu, bv, abs(math.cos(a)) < 0.7, 1.5, 0.0)
    mb.build('fuente2')
    LAMPS.append((W3(cu, cv, 0.5), 60.0, 0.4, 'color')); LAMPS.append((W3(cu, cv, 1.3), 25.0, 0.2, 'color'))
    for k in range(14):
        a = 2 * math.pi * k / 14 + 0.1; pu, pv = cu + (r + 1.65) * math.cos(a), cv + (r + 1.65) * math.sin(a)
        if pv < 0.9 or pv > 9.7 or abs(math.cos(a)) > 0.92: continue
        plantUV(['petunia', 'agapando', 'arbusto', 'lavanda'][k % 4], pu, pv, 0.2, R.uniform(0.75, 1.0))
def xerofilo(rect, temazcal_c):
    u0, u1, v0, v1 = rect; mb = MB(); rr = random.Random(11)
    mb.ubox('tierra_clara', u0, u1, v0, v1, 0.18, 0.215)
    for k in range(7):
        uu, vv = rr.uniform(u0 + 0.8, u1 - 0.8), rr.uniform(v0 + 0.6, v1 - 0.6)
        if math.hypot(uu - temazcal_c[0], vv - temazcal_c[1]) < 4.3: continue
        x, y = UV(uu, vv); mb.dome('roca', x, y, 0.12, rr.uniform(0.45, 0.85), rr.uniform(0.5, 0.75), 12, 5)
    for k in range(140):
        uu, vv = u0 + 0.5 + rr.random() * 4.0, v0 + 0.4 + rr.random() * 2.5
        x, y = UV(uu, vv); mb.dome('canto', x, y, 0.2, rr.uniform(0.05, 0.12), 0.6, 8, 2)
    for k in range(6):
        uu, vv = rr.uniform(u0 + 0.8, u1 - 0.8), rr.uniform(v0 + 0.5, v1 - 0.5)
        if math.hypot(uu - temazcal_c[0], vv - temazcal_c[1]) < 4.0: continue
        if math.hypot(uu - 234.8, vv + 2.6) < 8.0: continue
        cactus(mb, uu, vv, rr.uniform(0.9, 1.8), rr)
    mb.build('xerofilo', smooth=('roca', 'canto'))
    for k in range(10):
        uu, vv = rr.uniform(u0 + 0.6, u1 - 0.6), rr.uniform(v0 + 0.5, v1 - 0.5)
        if math.hypot(uu - temazcal_c[0], vv - temazcal_c[1]) < 4.0: continue
        plantUV(['agave', 'lavanda', 'agave', 'cubre', 'lavanda'][k % 5], uu, vv, 0.215, rr.uniform(0.8, 1.15))
def temazcal2(u, v):
    mb = MB(); x, y = UV(u, v)
    mb.ubox('cantera', u - 3.0, u + 3.0, v - 3.0, v + 2.6, 0.18, 0.24)
    mb.dome('adobe', x, y, 0.24, 1.75, 0.92, 28, 12)
    mb.ubox('adobe', u - 0.6, u + 0.6, v - 2.4, v - 1.3, 0.24, 1.3); mb.ubox('puerta', u - 0.36, u + 0.36, v - 2.44, v - 2.38, 0.24, 1.15)
    mb.ubox('led', u - 0.4, u + 0.4, v - 2.45, v - 2.4, 1.18, 1.21); LAMPS.append((W3(u, v - 2.7, 1.25), 12.0, 0.05, 'warm'))
    # biombo alto de duelas de madera
    for k in range(46):
        a = math.pi * (0.12 + 0.76 * k / 45); pu, pv = u + 2.75 * math.cos(a), v + 2.75 * math.sin(a); px, py = UV(pu, pv)
        mb.box('tzalam', px, py, 0.24, 0.09, 0.05, 2.5 + 0.12 * math.sin(k * 1.3), PHI + a + math.pi / 2)
    for k in range(10): a = 2 * math.pi * k / 10; px, py = UV(u + 2.4 + 0.55 * math.cos(a), v - 2.4 + 0.55 * math.sin(a)); mb.dome('roca', px, py, 0.22, 0.17, 0.8, 8, 3)
    mb.build('temazcal2', smooth=('adobe', 'roca'))
    mb = MB(); bench(mb, u - 2.6, v - 3.6, True, 1.6); bench(mb, u + 0.4, v - 3.6, True, 1.6); mb.build('bancas_temazcal')
    # jardineras colgantes en la barda sur (cara interior)
    vb = lambda uu: -15.2 + (uu - 233.9) * (3.3 / 87.3)
    mb = MB()
    for uu in (238.5, 242.5, 246.5):
        mb.ubox('concreto', uu - 0.7, uu + 0.7, vb(uu) + 0.15, vb(uu) + 0.55, 1.6, 1.95)
    mb.build('jardineras_barda')
    for uu in (238.5, 242.5, 246.5):
        for d in (-0.35, 0.35): plantUV('cubre', uu + d, vb(uu) + 0.35, 1.95, 0.75)
def pergola_lounge(u0, u1, v0, v1, seed=0):
    mb = MB(); mb.ubox('adoquin', u0 - 0.4, u1 + 0.4, v0 - 0.4, v1 + 0.4, 0.18, 0.25)
    for (u, v) in ((u0 + 0.3, v0 + 0.3), (u1 - 0.3, v0 + 0.3), (u0 + 0.3, v1 - 0.3), (u1 - 0.3, v1 - 0.3)):
        mb.ubox('viga', u - 0.12, u + 0.12, v - 0.12, v + 0.12, 0.25, 3.0)
    mb.ubox('viga', u0 - 0.3, u1 + 0.3, v0 + 0.18, v0 + 0.42, 2.75, 3.05); mb.ubox('viga', u0 - 0.3, u1 + 0.3, v1 - 0.42, v1 - 0.18, 2.75, 3.05)
    u = u0 + 0.1
    while u < u1: mb.ubox('tzalam', u - 0.04, u + 0.04, v0 - 0.4, v1 + 0.4, 3.05, 3.23); u += 0.42
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    sofa_u(mb, cu, cv + 1.4, 2.6, -1); sofa_u(mb, cu - 1.7, cv - 1.0, 0.9, 1); sofa_u(mb, cu + 1.7, cv - 1.0, 0.9, 1)
    mb.ubox('tzalam', cu - 0.8, cu + 0.8, cv - 0.3, cv + 0.4, 0.25, 0.62)
    mb.build('pergola_lounge_%d' % seed)
    string_lights([W3(u0 + 0.3, cv - 1.2, 2.75), W3(u1 - 0.3, cv - 1.2, 2.75)], 0.25); string_lights([W3(u0 + 0.3, cv + 1.2, 2.75), W3(u1 - 0.3, cv + 1.2, 2.75)], 0.25)
# barda del parque sur forrada de piedra con tira de luz LED
mb = MB()
mb.ubox('piedra', 20, 158, 0.13, 0.2, 0.75, 2.45); mb.ubox('cantera', 20, 158, 0.13, 0.33, 0.9, 0.96); mb.ubox('led', 20, 158, 0.2, 0.26, 0.86, 0.9)
mb.build('barda_parque')
for u in np.arange(26, 158, 12): LAMPS.append((W3(u, 0.4, 0.8), 10.0, 0.3, 'warm'))

ALL_ITEMS = []
for zk, Z in LAYOUT.items():
    it = {t: [] for t in ('x',)}
    pool_rect = None; deck = None; jac = None; aso = None
    for (typ, p, lab) in Z['items']:
        ALL_ITEMS.append((zk, typ, p))
        if typ == 'deck': deck = p['rect']
        if typ == 'jacuzzi': jac = p
        if typ == 'alberca': pool_rect = p['rect']; aso = p.get('asoleadero')
    if pool_rect: pool(pool_rect, aso, jac, deck, seed=len(zk), deck_mat=('tzalam' if zk == 'sur' else 'cantera'))
    mb = MB()
    tem_c = None
    for (typ, p, lab) in Z['items']:
        if typ == 'paseo': paseo(p['pts'], p['w'], mb)
        elif typ == 'temazcal': tem_c = p['c']
    mb.build('paseo_' + zk)
    for (typ, p, lab) in Z['items']:
        if typ == 'camastros': camastros(p['u0'], p['u1'], p['v'], p['n'], seed=len(zk) * 7)
        elif typ == 'juegos': juegos_grande(p['rect'], 1)
        elif typ == 'gazebo': gazebo(p['c'], p['r'], 1)
        elif typ == 'palapa': palapa_area(p['c'], p['r'], int(p['c'][0]), lounge=(zk == 'av1'))
        elif typ == 'plaza': plaza(p['rect'], (64, 2.4))
        elif typ == 'fuente': fuente2(p['c'], p['r'])
        elif typ == 'pergola': u0, u1, v0, v1 = p['rect']; (pergola_lounge if zk == 'av2' else pergola_terrace)(u0, u1, v0, v1, int(u0))
        elif typ == 'asadores': u0, u1, v0, v1 = p['rect']; asadores(u0 + 0.6, v0 - 0.3 if zk == 'sur' else v0, int(u0))
        elif typ == 'fogatero': fogatero(p['c'], p['r'])
        elif typ == 'zen': xerofilo(p['rect'], (243, -8.6))
        elif typ == 'temazcal': temazcal2(p['c'][0], p['c'][1])
        elif typ == 'palmar':
            for (u, v) in p['pts']: plantUV('coco', u, v, 0.2)
        elif typ == 'arbol' and zk == 'av2': plantUV('parota', p['c'][0], p['c'][1], 0.2, 0.7)
    if zk == 'sur':
        casa_club((72, 80.5, 4.2, 7.6), (72, 80.5, 7.6, 9.6))
    if zk in ('av1', 'av2'):
        for (typ, p, lab) in Z['items']:
            if typ == 'banos': edificio(p['rect'], 'banos_' + zk)
# palmas y jardinería del parque sur
for (u, v) in [(20.6, 9.6), (44.6, 9.5), (54, 9.3), (57, 4.8), (71, 9.3), (71, 2.9), (81.6, 9.4), (104.9, 9.4), (107.6, 8.6), (110.5, 9.3), (117.5, 9.3), (121.5, 2.8), (138.5, 9.4), (147.5, 9.4), (157, 9.3), (157, 3.2)]:
    plantUV('coco', u, v, 0.2)
for u in np.arange(22, 157, 5.0):
    if 58 < u < 70: continue
    plantUV('bugambilia', u, 0.5, 0.15, R.uniform(0.55, 0.75))
for (u, v) in [(45.5, 3.0), (53.5, 7.8), (68.5, 8.8), (106.8, 8.0), (120.5, 8.6), (122, 5.5), (138.5, 4.5)]: plantUV('ave', u, v, 0.2, 0.85)
for (u, v) in [(221, 62.5), (257, 62.6)]: plantUV('rosamorada', u, v, 0.2, 0.75)
for (u, v) in [(231.5, 70.5), (252.5, 70.6), (219.5, 66)]: plantUV('coco', u, v, 0.2, 0.9)
for u in np.arange(221, 256, 2.6):
    plantUV(['lavanda', 'arbusto', 'agapando'][int(u) % 3], u, 62.2, 0.2, R.uniform(0.8, 1.0))
for u in (224, 236, 250): plantUV('bugambilia', u, min(site_vtop(u) - 0.8, 76), 0.15, 0.8)
BOLL = []
for Z in LAYOUT.values():
    for (typ, p, lab) in Z['items']:
        if typ == 'paseo': BOLL += bolardos_along(p['pts'], p['w'])
BULBS.build('focos')


# ---------------------------------------------------------------- vegetación urbana, luminarias, remates
log('árboles de calle y luminarias')
STREETS = [(8, 20), (58, 70), (108, 120), (158, 170), (208.6, 218), (258, 268)]
STREET_SP = ['jacaranda', 'primavera', 'rosamorada', 'flamboyan', 'primavera', 'jacaranda']
lightsUV = [toUVp(p) for p in D['lights']]
UPL = []
for p in D['streetTrees']:
    u, v = toUVp(p)
    if min((u - a) ** 2 + (v - b) ** 2 for a, b in lightsUV) < 2.5 ** 2: continue
    if 28.0 < v < 42.0:
        if u > ZU0 - 2: continue   # [vA]
        plantUV('real', u, v, 0.17, R.uniform(0.92, 1.06)); UPL.append((u, v)); continue
    st = [i for i, (a, b) in enumerate(STREETS) if a - 1 < u < b + 1]
    if st and v > 9.5:
        sp = STREET_SP[st[0]]; plantUV(sp, u, v, 0.17, R.uniform(0.75, 0.9) if sp == 'flamboyan' else R.uniform(0.85, 1.0))
    else:
        plantUV('coco', u, v, 0.17, R.uniform(0.85, 1.05))
mb_av = MB()
for (u, v) in UPL:
    for du in (-1.7, 1.7): plantUV('pasto', u + du, v, 0.17, R.uniform(0.85, 1.1))
    plantUV('lavanda', u + 3.4, v, 0.17, 0.9)
    x, y = UV(u + 5.5, v); mb_av.cyl('metal', x, y, 0.17, 0.42, 0.06, 0.06, 10); mb_av.cyl('bolardo', x, y, 0.32, 0.4, 0.062, 0.062, 10); LAMPS.append((Vector((x, y, 0.36)), 4.0, 0.05, 'bollard'))
mb_av.build('avenida_jardin')
mb = MB()
BOLL = [q for q in BOLL if not (q[0] > ZU0 - 1 and ZV0 - 0.5 < q[1] < ZV1 + 0.5)]   # [vA]
lightsUV = [q for q in lightsUV if not (q[0] > ZU0 - 1 and ZV0 - 0.5 < q[1] < ZV1 + 0.5)] + [(294.0, 35.0), (287.0, 35.0), (280.0, 35.0), (273.0, 35.0)]
for (u, v) in lightsUV:
    x, y = UV(u, v)
    mb.cyl('bronce', x, y, 0.16, 0.5, 0.11, 0.09, 10); mb.cyl('bronce', x, y, 0.5, 3.9, 0.055, 0.05, 10)
    mb.box('bronce', x, y, 3.88, 0.34, 0.34, 0.05, PHI); mb.box('farol', x, y, 3.93, 0.26, 0.26, 0.42, PHI); mb.box('bronce', x, y, 4.35, 0.4, 0.4, 0.06, PHI)
    mb.cyl('bronce', x, y, 4.41, 4.55, 0.12, 0.02, 10)
    LAMPS.append((Vector((x, y, 4.1)), 70.0, 0.12, 'street'))
# bolardos a lo largo de los paseos
for (u, v) in BOLL: x, y = UV(u, v); mb.cyl('concreto', x, y, 0.2, 0.8, 0.07, 0.07, 10); mb.cyl('bolardo', x, y, 0.62, 0.74, 0.072, 0.072, 10); LAMPS.append((Vector((x, y, 0.68)), 6.0, 0.05, 'bollard'))
mb.build('luminarias')
# remates norte de cada calle: plazoleta, banca y árbol
mb = MB()
for i, (a, b) in enumerate(STREETS):
    uc = (a + b) / 2; vt = min(site_vtop(a + 0.5), site_vtop(b - 0.5)) - 0.5
    mb.ubox('adoquin', a + 0.2, b - 0.2, vt - 5.5, vt, 0.0, 0.17); mb.ubox('cantera', a + 0.2, b - 0.2, vt - 5.7, vt - 5.5, 0.0, 0.2)
    bench(mb, uc, vt - 3.0, True, 2.0)
    plantUV(STREET_SP[i], uc - 3.6, vt - 1.6, 0.17, 0.75); plantUV('bugambilia', uc + 3.6, vt - 1.0, 0.17, 0.85); plantUV('bugambilia', uc + 1.2, vt - 0.8, 0.17, 0.7)
mb.build('remates')

# ---------------------------------------------------------------- contexto: huertas, árboles sueltos, poblado
log('contexto')
patches = [(-180, 160, 120, 90), (60, 190, 140, 80), (260, 150, 110, 110), (-330, -20, 100, 140), (380, 40, 90, 120), (-80, -230, 160, 70), (-420, 220, 160, 120), (520, -120, 120, 160)]
for (x, y, w, h) in patches:
    for i in np.arange(-w / 2, w / 2, 9):
        for j in np.arange(-h / 2, h / 2, 9):
            if R.random() < 0.15: continue
            plant('ficus', x + i + R.uniform(-1, 1), y + j + R.uniform(-1, 1), 0, R.uniform(0.75, 1.0))
for i in range(260):
    a = R.uniform(0, 6.283); r = R.uniform(230, 1100); x, y = math.cos(a) * r, math.sin(a) * r
    plant('coco' if R.random() < 0.3 else ('parota' if R.random() < 0.3 else 'ficus'), x, y, 0, R.uniform(0.8, 1.2))
mb = MB(); MAT['pueblo'] = simple('pueblo', (0.75, 0.70, 0.62), 0.9, nz=(0.5, (0.62, 0.55, 0.45))); MAT['teja'] = simple('teja', (0.45, 0.18, 0.09), 0.85, nz=(0.4, (0.36, 0.30, 0.26)))
for gx in range(-9, 10):
    for gy in range(-8, 9):
        if math.hypot(gx, gy * 1.2) > 9 or R.random() < 0.15: continue
        x = 430 + gx * 24 + R.uniform(-4, 4); y = -380 + gy * 24 + R.uniform(-4, 4)
        w, d, h = R.uniform(6, 11), R.uniform(8, 13), R.choice([2.8, 2.8, 3.0, 5.8])
        mb.box('pueblo', x, y, 0, w, d, h, -0.2); mb.box('teja', x, y, h, w + 0.3, d + 0.3, 0.15, -0.2)
mb.build('poblado')

# ---------------------------------------------------------------- luces
LIGHTS = []
for i, (p, wv, rad, kind) in enumerate(LAMPS):
    ld = bpy.data.lights.new('l_%s_%d' % (kind, i), 'POINT'); ld.shadow_soft_size = rad
    ld.color = {'street': (1.0, 0.78, 0.52), 'string': (1.0, 0.72, 0.42), 'warm': (1.0, 0.70, 0.40), 'pool': (0.55, 0.9, 1.0), 'fire': (1.0, 0.45, 0.15), 'bollard': (1.0, 0.75, 0.5), 'color': (0.45, 0.35, 1.0)}[kind]
    lo = bpy.data.objects.new(ld.name, ld); lo.location = p; scene.collection.objects.link(lo); LIGHTS.append((lo, wv, kind))
for (u, v) in UPL + [tuple(q) for q in UPLIGHTS]:
    ld = bpy.data.lights.new('up', 'SPOT'); ld.spot_size = math.radians(28); ld.spot_blend = 0.6; ld.color = (1.0, 0.82, 0.6); ld.shadow_soft_size = 0.05
    lo = bpy.data.objects.new('up', ld); lo.location = W3(u + 0.6, v, 0.3); lo.rotation_euler = (math.radians(-8), 0, 0)
    scene.collection.objects.link(lo); LIGHTS.append((lo, 140.0, 'up'))
sunL = bpy.data.lights.new('sol', 'SUN'); sunL.angle = math.radians(0.9); sunO = bpy.data.objects.new('sol', sunL); scene.collection.objects.link(sunO)

# ---------------------------------------------------------------- mundo: cielo HDRI real (PC) o cielo físico con nubes
world = bpy.data.worlds.new('cielo'); scene.world = world
try: world.use_nodes = True
except Exception: pass
wn = world.node_tree.nodes; wl = world.node_tree.links
for nd in list(wn):
    if nd.type != 'OUTPUT_WORLD': wn.remove(nd)
wout = [nd for nd in wn if nd.type == 'OUTPUT_WORLD'][0]
bg = wn.new('ShaderNodeBackground')
wl.new(bg.outputs['Background'], wout.inputs['Surface'])
sky = wn.new('ShaderNodeTexSky')
try: sky.sky_type = 'MULTIPLE_SCATTERING'
except Exception:
    try: sky.sky_type = 'NISHITA'
    except Exception: pass
sky.sun_disc = False
try: sky.altitude = 100; sky.air_density = 1.0; sky.aerosol_density = 1.5
except Exception: pass
# nubes procedurales
tcw = wn.new('ShaderNodeTexCoord'); sxyz = wn.new('ShaderNodeSeparateXYZ'); wl.new(tcw.outputs['Generated'], sxyz.inputs['Vector'])
zz = wn.new('ShaderNodeMath'); zz.operation = 'ADD'; zz.inputs[1].default_value = 0.06; wl.new(sxyz.outputs['Z'], zz.inputs[0])
dx = wn.new('ShaderNodeMath'); dx.operation = 'DIVIDE'; wl.new(sxyz.outputs['X'], dx.inputs[0]); wl.new(zz.outputs[0], dx.inputs[1])
dy = wn.new('ShaderNodeMath'); dy.operation = 'DIVIDE'; wl.new(sxyz.outputs['Y'], dy.inputs[0]); wl.new(zz.outputs[0], dy.inputs[1])
cxyz = wn.new('ShaderNodeCombineXYZ'); wl.new(dx.outputs[0], cxyz.inputs['X']); wl.new(dy.outputs[0], cxyz.inputs['Y'])
cn = wn.new('ShaderNodeTexNoise'); cn.inputs['Scale'].default_value = 0.9; cn.inputs['Detail'].default_value = 10; cn.inputs['Roughness'].default_value = 0.62
wl.new(cxyz.outputs['Vector'], cn.inputs['Vector'])
cramp = wn.new('ShaderNodeValToRGB'); cramp.color_ramp.elements[0].position = 0.55; cramp.color_ramp.elements[0].color = (0, 0, 0, 1); cramp.color_ramp.elements[1].position = 0.78
wl.new(cn.outputs['Fac'], cramp.inputs['Fac'])
hz = wn.new('ShaderNodeMath'); hz.operation = 'MULTIPLY'; hz.use_clamp = True; hz.inputs[1].default_value = 7.0; wl.new(sxyz.outputs['Z'], hz.inputs[0])
cm = wn.new('ShaderNodeMath'); cm.operation = 'MULTIPLY'; wl.new(cramp.outputs['Color'], cm.inputs[0]); wl.new(hz.outputs[0], cm.inputs[1])
cov = wn.new('ShaderNodeMath'); cov.operation = 'MULTIPLY'; cov.inputs[1].default_value = 0.85; wl.new(cm.outputs[0], cov.inputs[0])
bw = wn.new('ShaderNodeRGBToBW'); wl.new(sky.outputs['Color'], bw.inputs['Color'])
cg = wn.new('ShaderNodeMath'); cg.operation = 'MULTIPLY'; cg.inputs[1].default_value = 1.5; wl.new(bw.outputs['Val'], cg.inputs[0])
ctint = wn.new('ShaderNodeMix'); ctint.data_type = 'RGBA'; ctint.blend_type = 'MULTIPLY'; ctint.inputs[0].default_value = 1.0
wl.new(cg.outputs[0], ctint.inputs[6]); ctint.inputs[7].default_value = (1, 1, 1, 1)
csky = wn.new('ShaderNodeMix'); csky.data_type = 'RGBA'; wl.new(cov.outputs[0], csky.inputs[0]); wl.new(sky.outputs['Color'], csky.inputs[6]); wl.new(ctint.outputs[2], csky.inputs[7])
env = wn.new('ShaderNodeTexEnvironment'); envmap = wn.new('ShaderNodeMapping'); envtc = wn.new('ShaderNodeTexCoord')
wl.new(envtc.outputs['Generated'], envmap.inputs['Vector']); wl.new(envmap.outputs['Vector'], env.inputs['Vector'])
def use_sky_procedural(elev, az, cloud_tint=(1, 1, 1), strength=0.3, coverage=0.85):
    for lk in list(bg.inputs['Color'].links): wl.remove(lk)
    wl.new(csky.outputs[2], bg.inputs['Color']); bg.inputs['Strength'].default_value = strength
    sky.sun_elevation = math.radians(max(elev, -4)); sky.sun_rotation = math.radians(az)
    ctint.inputs[7].default_value = (*cloud_tint, 1); cov.inputs[1].default_value = coverage
def use_hdri(img, rot_rad, strength=1.0):
    env.image = img
    for lk in list(bg.inputs['Color'].links): wl.remove(lk)
    wl.new(env.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = strength
    envmap.inputs['Rotation'].default_value = (0, 0, rot_rad)
def set_sun(elev, az, energy, color):
    s = Vector((math.sin(math.radians(az)) * math.cos(math.radians(elev)), math.cos(math.radians(az)) * math.cos(math.radians(elev)), math.sin(math.radians(elev))))
    sunO.rotation_euler = (-s).to_track_quat('-Z', 'Y').to_euler(); sunL.energy = energy; sunL.color = color
    sunO.hide_render = energy <= 0
HDRI = {}
def hdri_info(path):
    img = bpy.data.images.load(path, check_existing=True); w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    lum = 0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]
    upper = lum[h // 2:, :]
    i = np.argmax(upper); yy, xx = divmod(i, w); yy += h // 2
    th = (xx / w - 0.5) * 2 * math.pi; az = math.degrees(math.atan2(-math.cos(th), math.sin(th))) % 360
    el = math.degrees((yy / h - 0.5) * math.pi)
    return dict(az=az, el=el, peak=float(upper.max()), mean=float(upper.mean()))
def find_hdri(preset):
    if OFFLINE: return None
    if preset in HDRI: return HDRI[preset]
    words = {'dia': ['partly cloudy', 'cloudy', 'clear', 'sunny', 'midday'], 'dorado': ['sunset', 'evening', 'golden', 'late afternoon', 'sunrise'], 'azul': ['dusk', 'twilight', 'blue hour', 'after sunset', 'evening']}[preset]
    pref = {'dia': ['kloofendal_48d_partly_cloudy_puresky', 'kloofendal_38d_partly_cloudy_puresky', 'qwantani_mid_morning_puresky'],
            'dorado': ['qwantani_late_afternoon_puresky', 'rosendal_park_sunset_puresky', 'qwantani_sunset_puresky', 'industrial_sunset_puresky'],
            'azul': ['qwantani_dusk_2_puresky', 'qwantani_dusk_1_puresky', 'kloppenheim_07_puresky']}[preset]
    idx = ph_index('hdris')
    cands = [a for a in pref if a in idx] + [a for a in ph_rank('hdris', words) if 'puresky' in a and a not in pref][:6]
    if not cands: cands = [a for a in ph_rank('hdris', words, avoid=('indoor', 'interior', 'studio', 'urban', 'street'))][:6]
    for aid in cands:
        try:
            f = ph_files(aid); url = f['hdri']['1k']['hdr']['url']; pth = download(url, os.path.join(CACHE, os.path.basename(url)))
            inf = hdri_info(pth); log('hdri', aid, inf)
            ok = {'dia': 25 <= inf['el'] <= 75 and inf['peak'] > 200, 'dorado': 2 <= inf['el'] <= 25 and inf['peak'] > 30, 'azul': inf['peak'] < 60}[preset]
            if not ok: continue
            res = '2k' if PREVIEW else '4k'
            url = f['hdri'][res]['hdr']['url']; big = download(url, os.path.join(CACHE, os.path.basename(url)))
            img = bpy.data.images.load(big, check_existing=True)
            HDRI[preset] = (img, inf, aid); return HDRI[preset]
        except Exception as e: log('hdri falló', aid, repr(e)[:100])
    HDRI[preset] = None; return None

# ---------------------------------------------------------------- pasto real (pelo) cerca de cámara
gm, gns, gln, gp = new_mat('pasto_pelo'); gp.inputs['Roughness'].default_value = 0.55
hi = gns.new('ShaderNodeHairInfo'); gcr = gns.new('ShaderNodeValToRGB')
gcr.color_ramp.elements[0].color = (0.03, 0.07, 0.012, 1); gcr.color_ramp.elements[1].color = (0.19, 0.31, 0.06, 1)
gmx = gns.new('ShaderNodeMix'); gmx.data_type = 'RGBA'; gmx.inputs[7].default_value = (0.30, 0.31, 0.11, 1)
gln.new(hi.outputs['Intercept'], gcr.inputs['Fac']); gln.new(gcr.outputs['Color'], gmx.inputs[6])
grnd = gns.new('ShaderNodeMath'); grnd.operation = 'GREATER_THAN'; grnd.inputs[1].default_value = 0.88
gln.new(hi.outputs['Random'], grnd.inputs[0]); gln.new(grnd.outputs[0], gmx.inputs[0]); gln.new(gmx.outputs[2], gp.inputs['Base Color'])
MAT['pasto_pelo'] = gm
EXCL = []
PASEOS = []
for (_zk, _t, _p) in ALL_ITEMS:
    if _t == 'paseo': PASEOS.append((np.array(_p['pts'], float), _p['w'] / 2 + 0.25)); continue
    if 'rect' in _p: a0, a1, b0, b1 = _p['rect']; EXCL.append((a0 - 0.4, a1 + 0.4, b0 - 0.4, b1 + 0.4))
    elif 'c' in _p and _t not in ('arbol',): (cu_, cv_), r_ = _p['c'], _p['r'] + (1.1 if _t in ('fuente',) else 0.5); EXCL.append((cu_ - r_, cu_ + r_, cv_ - r_, cv_ + r_))
EXCL.append((58.8, 69.2, 0.4, 3.8)); EXCL.append((19.5, 158.5, 0.0, 0.95)); EXCL.append((71.2, 81.3, 2.7, 10.1))
def grass_polys():
    polys = []
    for l in D['lots']: polys.append(([toUVp(q) for q in l['poly']], []))
    for k, p_ in D['zones'].items(): polys.append(([toUVp(q) for q in p_], []))
    for p_ in D['strip']: polys.append(([toUVp(q) for q in p_['o']], [[toUVp(q) for q in h] for h in p_['h']]))
    return polys
GP = grass_polys()
def grass_cells(cu, cv, radius, fwd, step=0.5):
    us = np.arange(cu - radius, cu + radius, step); vs = np.arange(cv - radius, cv + radius, step)
    U, Vv = np.meshgrid(us + step / 2, vs + step / 2); U = U.ravel(); Vv = Vv.ravel()
    m = (U - cu) ** 2 + (Vv - cv) ** 2 < radius ** 2
    m &= ((U - cu) * fwd[0] + (Vv - cv) * fwd[1]) > -4.0
    U, Vv = U[m], Vv[m]; keep = np.zeros(U.shape, bool)
    for (o, holes) in GP:
        a = np.array(o); bb = (U >= a[:, 0].min()) & (U <= a[:, 0].max()) & (Vv >= a[:, 1].min()) & (Vv <= a[:, 1].max())
        if not bb.any(): continue
        ins = pip(o, U[bb], Vv[bb])
        for h in holes: ins &= ~pip(h, U[bb], Vv[bb])
        keep[np.where(bb)[0][ins]] = True
    for (a0, a1, b0, b1) in EXCL: keep &= ~((U > a0) & (U < a1) & (Vv > b0) & (Vv < b1))
    for (P_, hw) in PASEOS:
        for k_ in range(len(P_) - 1):
            A_, B_ = P_[k_], P_[k_ + 1]; d_ = B_ - A_; L2 = d_ @ d_
            t_ = np.clip(((U - A_[0]) * d_[0] + (Vv - A_[1]) * d_[1]) / L2, 0, 1)
            keep &= np.hypot(U - (A_[0] + t_ * d_[0]), Vv - (A_[1] + t_ * d_[1])) > hw
    return U[keep], Vv[keep]
def add_grass(cu, cv, radius, fwd):
    U, Vv = grass_cells(cu, cv, radius, fwd, 0.5)
    if len(U) == 0: return None
    h = 0.25; Vt = []; Ft = []
    for i, (u, v) in enumerate(zip(U, Vv)):
        o = len(Vt); z = 0.2 if True else 0
        Vt.extend([W3(u - h, v - h, 0.197), W3(u + h, v - h, 0.197), W3(u + h, v + h, 0.197), W3(u - h, v + h, 0.197)]); Ft.append([o, o + 1, o + 2, o + 3])
    me = bpy.data.meshes.new('pasto'); me.from_pydata([tuple(p) for p in Vt], [], Ft); me.update()
    me.materials.append(MAT['cesped']); me.materials.append(MAT['pasto_pelo'])
    ob = bpy.data.objects.new('pasto', me); scene.collection.objects.link(ob)
    area = len(U) * 0.25
    ps = ob.modifiers.new('pasto', 'PARTICLE_SYSTEM').particle_system.settings
    ps.type = 'HAIR'; ps.count = int(area * (12 if PREVIEW else 170)); ps.hair_length = 0.035; ps.material = 2
    ps.child_type = 'INTERPOLATED'; ps.child_percent = 3 if PREVIEW else 10; ps.rendered_child_count = 3 if PREVIEW else 10
    ps.child_length = 0.85; ps.child_length_threshold = 0.4
    ps.use_advanced_hair = True; ps.normal_factor = 0.035; ps.factor_random = 0.015
    ps.roughness_2 = 0.015; ps.roughness_endpoint = 0.015
    ps.display_step = 2; ps.render_step = 3; ps.root_radius = 1.0; ps.tip_radius = 0.0; ps.radius_scale = 0.0035
    log('pasto: %.0f m2, %d pelos' % (area, ps.count * (1 + ps.rendered_child_count)))
    return ob

# ---------------------------------------------------------------- render
cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam); scene.camera = cam
c = scene.cycles
c.max_bounces = 10; c.diffuse_bounces = 4; c.glossy_bounces = 4; c.transmission_bounces = 8; c.transparent_max_bounces = 48
c.caustics_reflective = False; c.caustics_refractive = False; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.012
c.use_denoising = True
try: c.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
try: c.sample_clamp_indirect = 6.0
except Exception: pass
try: scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_depth = '8'
scene.view_layers[0].use_pass_mist = True; scene.render.use_compositing = True
ms = world.mist_settings; ms.start = 120; ms.depth = 2600; ms.falloff = 'LINEAR'
COMP = None
try:
    ct = bpy.data.node_groups.new('comp', 'CompositorNodeTree'); scene.compositing_node_group = ct
    ct.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ct.nodes.new('CompositorNodeRLayers'); go = ct.nodes.new('NodeGroupOutput')
    mxh = ct.nodes.new('ShaderNodeMix'); mxh.data_type = 'RGBA'; mxh.inputs[7].default_value = (0.74, 0.82, 0.90, 1)
    mul = ct.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.3
    ct.links.new(rl.outputs['Mist'], mul.inputs[0]); ct.links.new(mul.outputs[0], mxh.inputs[0]); ct.links.new(rl.outputs['Image'], mxh.inputs[6])
    gl = ct.nodes.new('CompositorNodeGlare')
    try: gl.inputs['Type'].default_value = 'Bloom'
    except Exception: pass
    try: gl.inputs['Strength'].default_value = 0.15; gl.inputs['Threshold'].default_value = 1.0
    except Exception: pass
    ct.links.new(mxh.outputs[2], gl.inputs[0]); ct.links.new(gl.outputs[0], go.inputs[0])
    COMP = (mxh, mul, gl)
except Exception as e:
    log('compositor no disponible', e); scene.render.use_compositing = False

try:
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BASE, 'LimaJardin_comunes.blend'), compress=True)
except Exception as e: log('no se guardó .blend', e)
log('escena lista:', len(bpy.data.objects), 'objetos')

PRESETS = {
    'dia':    dict(elev=48, energy=5.0, color=(1.0, 0.95, 0.88), skystr=0.32, tint=(1, 1, 1), haze=(0.74, 0.82, 0.90), hz=0.28, lamps=0.0, target=0.44, cov=0.8),
    'dorado': dict(elev=8, energy=3.6, color=(1.0, 0.70, 0.45), skystr=0.42, tint=(1.15, 0.85, 0.65), haze=(0.98, 0.76, 0.58), hz=0.40, lamps=0.25, target=0.38, cov=0.75),
    'azul':   dict(elev=-3, energy=0.0, color=(1.0, 0.6, 0.4), skystr=0.9, tint=(0.75, 0.65, 0.8), haze=(0.35, 0.42, 0.62), hz=0.30, lamps=1.0, target=0.26, cov=0.6),
}
VIEWS = {
    'acceso_top': dict(cam=('B', 26.0, 34.0, 30.0), tgt=('B', 35.5, -14.0, 0.0), lens=22, preset='dia', sun_rel=120, grass=0),
    'acceso':  dict(cam=('B', 25.5, 15.5, 1.6), tgt=('B', 34.0, -1.0, 2.6), lens=22, preset='azul', sun_rel=0, grass=0),
    'avenida': dict(cam=(291.0, 32.9, 1.6), tgt=(200.0, 35.6, 3.6), lens=26, preset='dorado', sun_rel=-28, grass=34),
    'alberca': dict(cam=(106.8, 2.3, 1.45), tgt=(89.0, 6.4, 0.5), lens=24, preset='dorado', sun_rel=-35, grass=36),
    'juegos':  dict(cam=(55.5, 2.2, 1.6), tgt=(37.0, 6.4, 0.9), lens=24, preset='dia', sun_rel=130, grass=36),
    'terraza': dict(cam=(157.0, 2.0, 1.65), tgt=(137.0, 6.6, 1.6), lens=24, preset='dorado', sun_rel=20, grass=36),
    'club':    dict(cam=(306.0, -2.4, 1.6), tgt=(272.0, -8.6, 1.0), lens=24, preset='dorado', sun_rel=25, grass=40),
    'temazcal':dict(cam=(234.8, -2.6, 1.6), tgt=(255.0, -9.0, 1.3), lens=24, preset='dia', sun_rel=140, grass=36),
    'calle':   dict(cam=(114.3, 12.6, 1.65), tgt=(114.0, 4.8, 1.2), lens=24, preset='dia', sun_rel=100, grass=34),
    'mirador': dict(cam=(257.0, 62.0, 1.6), tgt=(236.0, 67.2, 0.8), lens=24, preset='azul', sun_rel=10, grass=34),
    'aerea':   dict(cam=(345.0, -62.0, 58.0), tgt=(222.0, 26.0, 0.0), lens=24, preset='dorado', sun_abs=250, grass=0),
    'aerea2':  dict(cam=(335.0, -84.0, 74.0), tgt=(224.0, 34.0, 0.0), lens=19, preset='dorado', sun_abs=250, grass=0),
    'parque':  dict(cam=(112.0, -24.0, 26.0), tgt=(96.0, 9.0, 0.0), lens=24, preset='dorado', sun_abs=250, grass=0),
}
def resolve(p):
    if p[0] == 'B': q = bp(p[1], p[2]); return W3(q[0], q[1], p[3])
    return W3(*p)
def set_lamps(level, preset):
    for lo, wv, kind in LIGHTS:
        on = level > 0 and (kind not in ('street', 'up', 'bollard') or preset == 'azul')
        lo.hide_render = not on; lo.data.energy = wv * level * (1.0 if kind != 'string' else 1.2)
    em = {'farol': 6.0, 'foco': 18.0, 'letras_luz': 2.5, 'bolardo': 6.0, 'azulejo': 0.6, 'fuego': 14.0, 'led': 8.0, 'led_color': 10.0}
    for k, v in em.items():
        p = MAT[k].node_tree.nodes.get('Principled BSDF')
        on = level > 0 and (k not in ('farol', 'bolardo', 'letras_luz', 'led_color') or preset == 'azul')
        p.inputs['Emission Strength'].default_value = v * level if on else 0.0
def render_to(path, w, h, spp, denoise=True):
    r = scene.render; r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = 100; scene.cycles.samples = spp
    scene.cycles.use_denoising = denoise; r.filepath = path; bpy.ops.render.render(write_still=True)
def measure(path):
    img = bpy.data.images.load(path); px = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(px)
    bpy.data.images.remove(img); px = px.reshape(-1, 4)
    lum = 0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]
    return float(np.mean(lum)), float(np.percentile(lum, 97))
todo = list(VIEWS) if VIEWS_ARG == 'all' else [v for v in VIEWS_ARG.replace('+', ',').split(',') if v in VIEWS]
for name in todo:
    V = VIEWS[name]; P = PRESETS[V['preset']]; t1 = time.time()
    cpos = resolve(V['cam']); ctgt = resolve(V['tgt']); d = ctgt - cpos
    cam.location = cpos; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = V['lens']; cam_d.clip_start = 0.1; cam_d.clip_end = 30000
    cam_d.dof.use_dof = V['grass'] > 0; cam_d.dof.focus_distance = min(d.length, 18.0); cam_d.dof.aperture_fstop = 5.6
    face = math.degrees(math.atan2(d.x, d.y)) % 360
    sun_az = V['sun_abs'] if 'sun_abs' in V else (face + V['sun_rel']) % 360
    hd = find_hdri(V['preset'])
    if hd:
        img, inf, aid = hd; rot = math.radians(sun_az - inf['az'])
        use_hdri(img, rot, 1.0); set_sun(inf['el'], sun_az, 0.0, P['color'])
        log(name, 'cielo HDRI', aid)
    else:
        use_sky_procedural(P['elev'], sun_az, P['tint'], P['skystr'], P['cov']); set_sun(P['elev'], sun_az, P['energy'], P['color'])
    set_lamps(P['lamps'], V['preset'])
    if COMP:
        mxh, mul, gl = COMP; mxh.inputs[7].default_value = (*P['haze'], 1); mul.inputs[1].default_value = P['hz'] * (0.35 if name.startswith('ae') else 0.75 if name == 'parque' else 1.0)
    grass = None
    if V['grass'] > 0:
        cu, cv = toUVp((cpos.x + C[0], cpos.y + C[1])); fu, fv = d.x * UH[0] + d.y * UH[1], d.x * VH[0] + d.y * VH[1]; nrm = math.hypot(fu, fv)
        grass = add_grass(cu, cv, V['grass'] * (0.6 if PREVIEW else 1.0), (fu / nrm, fv / nrm))
    # exposición automática con un render pequeño
    scene.view_settings.exposure = 0.0
    tmp = os.path.join(OUT, '_expo.png')
    for it_ in range(2):
        render_to(tmp, 240, int(240 * RH / RW), 12 if PREVIEW else 24, True)
        mean, p97 = measure(tmp); adj = 2.2 * math.log2(max(P['target'], 1e-3) / max(mean, 1e-4))
        adj = max(-4, min(4, adj)); scene.view_settings.exposure += adj
        log(name, 'exposición', round(scene.view_settings.exposure, 2), 'media', round(mean, 3))
        if abs(adj) < 0.15: break
    try: os.remove(tmp)
    except Exception: pass
    out = os.path.join(OUT, name + ('_prev' if PREVIEW else '') + '.png')
    render_to(out, RW, RH, SPP, True)
    if grass:
        me = grass.data; bpy.data.objects.remove(grass); bpy.data.meshes.remove(me)
    log('LISTO', name, '%.0f s' % (time.time() - t1), out)
log('TERMINADO')
