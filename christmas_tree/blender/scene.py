"""Snow Christmas tree on pure black – complete Blender scene, built from code (Blender / bpy 5.x).

  python3 scene.py            build, save galaxy_tree.blend, export tree.glb + layout.json
  python3 scene.py render W H SAMPLES out.png [hero|detail|top]
Run inside Blender instead:   blender --background --python scene.py
"""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex")
argv = sys.argv[1:] if "bpy" in sys.modules and not bpy.app.binary_path.endswith("blender") else []
rng = np.random.default_rng(2412)
TAU = math.tau; GOLDEN = math.pi * (3 - math.sqrt(5))
GAL_R = 7.6; TANP = math.tan(math.radians(21))
Z0, Z1 = .62, 6.45                                  # foliage from / to
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def cone(z):
    t = np.clip((z - Z0) / (Z1 - Z0), 0, 1)
    return 2.42 * (1 - t) ** .94 + .05


# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
cols = {}
def coll(name):
    if name not in cols:
        cols[name] = bpy.data.collections.new(name); scn.collection.children.link(cols[name])
    return cols[name]

def add(name, data, where, mat=None, matrix=None):
    o = bpy.data.objects.new(name, data); coll(where).objects.link(o)
    if mat and data and not data.materials: data.materials.append(mat)
    if matrix is not None: o.matrix_world = matrix
    return o

def mesh(name, v, f, smooth_shade=True, col=None, uv=None):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(p) for p in v], [], f); m.update()
    m.polygons.foreach_set("use_smooth", [smooth_shade] * len(m.polygons))
    if col is not None:
        a = m.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.asarray(col, np.float32).ravel())
        m.color_attributes.active_color = a
    if uv is not None:
        l = m.uv_layers.new(name="UVMap"); idx = np.empty(len(m.loops), int); m.loops.foreach_get("vertex_index", idx)
        l.data.foreach_set("uv", np.asarray(uv, np.float32)[idx].ravel())
    return m


# ---------------------------------------------------------------- materials
def mat(name, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for k, v in kw.items(): b.inputs[k.replace("_", " ")].default_value = v
    return m

def hexlin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04 else x / 12.92 for x in c) + (1,)

def emit(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = color; e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0]); m.cycles.emission_sampling = "NONE"
    return m

def textured(name, img, **kw):
    m = mat(name, **kw); nt = m.node_tree; t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, img), check_existing=True)
    nt.links.new(t.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m

GOLD = mat("gold", Base_Color=(1., .60, .235, 1), Metallic=1, Roughness=.09)
SATIN = mat("champagne", Base_Color=(1., .72, .46, 1), Metallic=1, Roughness=.34)
PEARL = mat("pearl", Base_Color=(.90, .88, .86, 1), Metallic=.15, Roughness=.16, Coat_Weight=1, Coat_Roughness=.03,
            Thin_Film_Thickness=420, Thin_Film_IOR=1.45)
DIAMOND = mat("diamond", Base_Color=(.93, .98, 1, 1), Transmission_Weight=1, Roughness=0, IOR=2.1,
              Transmission_Dispersion_Scale=1, Transmission_Dispersion_Abbe_Number=18, Emission_Color=(.55, .82, 1, 1), Emission_Strength=.045)
GLASS = mat("glass", Base_Color=(.97, .99, 1, 1), Transmission_Weight=1, Roughness=0, IOR=1.18)
RINGM = mat("ring_dust", Base_Color=(.42, .25, .13, 1), Metallic=.6, Roughness=.5)
def ring_bands(m):
    """Fine dust bands by radius, with see-through gaps"""
    nt = m.node_tree; N = nt.nodes; Lk = nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; mr = N.new("ShaderNodeMapRange")
    mr.inputs[1].default_value = 1.35; mr.inputs[2].default_value = 2.15; Lk.new(tc.outputs["Object"], ln.inputs[0]); Lk.new(ln.outputs["Value"], mr.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); el = cr.color_ramp.elements
    stops = [(0, (.10, .05, .02), .15), (.10, (.30, .16, .07), .75), (.20, (.62, .36, .17), .95), (.29, (.34, .18, .08), .8), (.36, (.80, .52, .28), 1), (.46, (.46, .26, .12), .9),
             (.55, (.70, .44, .22), .95), (.60, (.02, .01, .01), .04), (.66, (.02, .01, .01), .04), (.70, (.52, .30, .14), .85), (.80, (.72, .47, .26), .8), (.90, (.36, .20, .09), .5), (1, (.2, .1, .05), 0)]
    el[0].position = 0; el[1].position = 1
    for p, c, a in stops[1:-1]: el.new(p)
    for e, (p, c, a) in zip(el, stops): e.position = p; e.color = (*c, a)
    Lk.new(mr.outputs[0], cr.inputs[0]); Lk.new(cr.outputs[0], b.inputs["Base Color"]); Lk.new(cr.outputs[1], b.inputs["Alpha"])
ring_bands(RINGM); RINGM.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = .25
BARK = mat("bark", Base_Color=(.030, .017, .010, 1), Roughness=.75)
LACQ = {"midnight": mat("box_midnight", Base_Color=hexlin("#0a1b33"), Roughness=.3, Coat_Weight=1, Coat_Roughness=.04),
        "garnet": mat("box_garnet", Base_Color=hexlin("#6e0f22"), Roughness=.3, Coat_Weight=1, Coat_Roughness=.04),
        "ivory": mat("box_ivory", Base_Color=hexlin("#d8cbb8"), Roughness=.4, Coat_Weight=.6, Coat_Roughness=.1),
        "emerald": mat("box_emerald", Base_Color=hexlin("#07382f"), Roughness=.3, Coat_Weight=1, Coat_Roughness=.04)}
PLANET = {k: textured("planet_" + k, f"planet_{k}.jpg", Roughness=.42, Coat_Weight=1, Coat_Roughness=.03)
          for k in ("champagne", "ice", "garnet", "emerald")}

def snow_material():
    """Soft, slightly translucent snow with tiny mirror-like grains"""
    m = mat("snow", Base_Color=(.93, .96, .99, 1), Roughness=.62, Subsurface_Weight=.55, Subsurface_Radius=(.35, .55, 1.0), Subsurface_Scale=.045)
    nt = m.node_tree; N = nt.nodes; Lk = nt.links; b = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 38; nz.inputs["Detail"].default_value = 5
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .28; bp.inputs["Distance"].default_value = .02
    Lk.new(geo.outputs["Position"], nz.inputs["Vector"]); Lk.new(nz.outputs[0], bp.inputs["Height"]); Lk.new(bp.outputs[0], b.inputs["Normal"])
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 210; Lk.new(geo.outputs["Position"], vo.inputs["Vector"])
    sub = N.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = (.5, .5, .5); Lk.new(vo.outputs["Color"], sub.inputs[0])
    add_ = N.new("ShaderNodeVectorMath"); add_.operation = "ADD"; sc = N.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = 1.5
    Lk.new(sub.outputs[0], sc.inputs[0]); Lk.new(sc.outputs[0], add_.inputs[0]); Lk.new(geo.outputs["Normal"], add_.inputs[1])
    nrm = N.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"; Lk.new(add_.outputs[0], nrm.inputs[0])
    gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = .12; Lk.new(nrm.outputs[0], gl.inputs["Normal"])
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = .11; Lk.new(b.outputs[0], mx.inputs[1]); Lk.new(gl.outputs[0], mx.inputs[2]); Lk.new(mx.outputs[0], N["Material Output"].inputs[0])
    return m
SNOW = snow_material()
ICE = mat("snowflake_ice", Base_Color=(.90, .97, 1, 1), Transmission_Weight=.72, Roughness=.06, IOR=1.31, Coat_Weight=1, Coat_Roughness=.02,
          Thin_Film_Thickness=330, Thin_Film_IOR=1.38, Emission_Color=(.58, .82, 1, 1), Emission_Strength=.30)

def needle_material():
    m = mat("needles", Roughness=.36, Coat_Weight=.35, Coat_Roughness=.15); nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    at = N.new("ShaderNodeVertexColor"); at.layer_name = "Col"
    sep = N.new("ShaderNodeSeparateColor"); L.new(at.outputs[0], sep.inputs[0])
    rnd = N.new("ShaderNodeObjectInfo")
    base = N.new("ShaderNodeValToRGB")                     # per-sprig hue drift
    base.color_ramp.elements[0].color = (.0030, .052, .036, 1); base.color_ramp.elements[1].color = (.010, .135, .066, 1)
    L.new(rnd.outputs["Random"], base.inputs[0])
    geo = N.new("ShaderNodeNewGeometry"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sx.inputs[0])
    up = N.new("ShaderNodeMapRange"); up.inputs[1].default_value = -.20; up.inputs[2].default_value = .85; up.inputs[3].default_value = .0
    L.new(sx.outputs[2], up.inputs[0])
    tip = N.new("ShaderNodeMapRange"); tip.inputs[1].default_value = .40; tip.inputs[2].default_value = 1.18; L.new(sep.outputs[0], tip.inputs[0])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(up.outputs[0], mul.inputs[0]); L.new(tip.outputs[0], mul.inputs[1])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    L.new(mul.outputs[0], mix.inputs["Factor"]); L.new(base.outputs[0], mix.inputs[6]); mix.inputs[7].default_value = (.66, .84, .94, 1)
    L.new(mix.outputs[2], b.inputs["Base Color"])
    return m
NEEDLE = needle_material()


# ---------------------------------------------------------------- meshes
def frame(d, up=(0, 0, 1)):
    d = np.asarray(d, float); d = d / np.linalg.norm(d)
    x = np.cross(d, up); x = x / (np.linalg.norm(x) + 1e-9); return x, d, np.cross(x, d)

def sprig(seed, n=128, L=.5, lite=False):
    """One fir twig along +Y: stem plus tapered needles. Col.r = 0 at needle base, 1 at tip; Col.g = random."""
    r = np.random.default_rng(seed); V, F, Cc = [], [], []
    for i in range(6):
        a = i / 5
        for k in range(4):
            w = .0085 * (1 - .75 * a); V.append((w * math.cos(k * TAU / 4), a * L, w * math.sin(k * TAU / 4) + .02 * a * a)); Cc.append((0, .5, 1, 1))
        if i:
            for k in range(4): p = (i - 1) * 4; F.append((p + k, p + (k + 1) % 4, p + 4 + (k + 1) % 4, p + 4 + k))
    for i in range(n):
        s = (i + .6) / n; az = i * GOLDEN + r.normal(0, .25)
        rad = np.array([math.cos(az), 0, math.sin(az) * .72 + .22])
        fwd = .55 + 1.5 * s ** 5 + r.normal(0, .08)
        d = rad + np.array([0, fwd, 0]); d /= np.linalg.norm(d)
        ln = (.108 - .040 * s) * r.uniform(.85, 1.15)
        o = np.array([0, s * L, .02 * s * s]); x, _, z = frame(d, (0.01, 1, .02)); w = .0062 if not lite else .0092; j = len(V); g = r.random()
        for k in range(3): V.append(o + w * (math.cos(k * TAU / 3) * x + math.sin(k * TAU / 3) * z)); Cc.append((0, g, 0, 1))
        if lite:
            V.append(o + d * ln * 1.08); Cc.append((1, g, 0, 1)); F += [(j + k_, j + (k_ + 1) % 3, j + 3) for k_ in range(3)]; continue
        m = o + d * ln * .6
        for k in range(3): V.append(m + w * .8 * (math.cos(k * TAU / 3) * x + math.sin(k * TAU / 3) * z)); Cc.append((.6, g, 0, 1))
        V.append(o + d * ln + np.array([0, 0, .004])); Cc.append((1, g, 0, 1))
        for k in range(3):
            k2 = (k + 1) % 3; F.append((j + k, j + k2, j + 3 + k2, j + 3 + k)); F.append((j + 3 + k, j + 3 + k2, j + 6))
    return mesh(f"sprig{seed}" + ("_lite" if lite else ""), V, F, True, Cc)

def lathe(name, prof, seg=48, flute=0, smooth_shade=True):
    V, F, U = [], [], []
    for i, (r, z) in enumerate(prof):
        for k in range(seg + 1):
            a = k / seg * TAU; rr = r * (1 + flute * (math.cos(a * seg / 4)))
            V.append((rr * math.cos(a), rr * math.sin(a), z)); U.append((k / seg, i / (len(prof) - 1)))
    n = seg + 1
    for i in range(len(prof) - 1):
        for k in range(seg): F.append((i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k))
    return mesh(name, V, F, smooth_shade, None, U)

def ball(name, r=1, seg=48, rings=32):
    return lathe(name, [(r * math.sin(i / rings * math.pi) + 1e-6, -r * math.cos(i / rings * math.pi)) for i in range(rings + 1)], seg)

def torus(name, R, r, seg=160, sec=10, flat=1.0):
    V, F = [], []
    for i in range(seg):
        a = i / seg * TAU
        for k in range(sec):
            b = k / sec * TAU; rr = R + r * math.cos(b); V.append((rr * math.cos(a), rr * math.sin(a), r * flat * math.sin(b)))
    for i in range(seg):
        for k in range(sec):
            F.append((i * sec + k, ((i + 1) % seg) * sec + k, ((i + 1) % seg) * sec + (k + 1) % sec, i * sec + (k + 1) % sec))
    return mesh(name, V, F)

def tube(name, paths, radii, sides=6):
    V, F = [], []
    for P, R in zip(paths, radii):
        P = np.asarray(P); T = np.gradient(P, axis=0); b = len(V)
        for i, (p, t, r) in enumerate(zip(P, T, R)):
            x, _, z = frame(t, (0.01, .02, 1) if abs(t[2]) < .95 * np.linalg.norm(t) else (1, 0, 0))
            for k in range(sides): V.append(p + r * (math.cos(k * TAU / sides) * x + math.sin(k * TAU / sides) * z))
            if i:
                for k in range(sides): F.append((b + (i - 1) * sides + k, b + (i - 1) * sides + (k + 1) % sides, b + i * sides + (k + 1) % sides, b + i * sides + k))
    return mesh(name, V, F)

def star_mesh():
    """Eight-pointed star, long lower ray, every facet flat"""
    lens = [.74, .30, .58, .30, 1.0, .30, .58, .30]; V, F = [(0, -.115, 0), (0, .115, 0)], []
    for i in range(8):
        a = math.pi / 2 - i * TAU / 8; V.append((lens[i] * math.cos(a), 0, lens[i] * math.sin(a)))
        a -= TAU / 16; V.append((.105 * math.cos(a), 0, .105 * math.sin(a)))
    for i in range(16):
        a, b = 2 + i, 2 + (i + 1) % 16; F += [(0, b, a), (1, a, b)]
    return mesh("star", V, F, False)

def briolette():
    V, F = [], []; prof = [(.0, .5), (.07, .40), (.17, .10), (.20, -.10), (.13, -.27), (0, -.36)]; n = 8
    for i, (r, z) in enumerate(prof):
        for k in range(n): a = (k + (i % 2) * .5) / n * TAU; V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(len(prof) - 1):
        for k in range(n):
            a, b, c, d = i * n + k, i * n + (k + 1) % n, (i + 1) * n + k, (i + 1) * n + (k + 1) % n
            F += [(a, c, b), (b, c, d)] if i % 2 == 0 else [(a, c, d), (a, d, b)]
    m = mesh("briolette", V, F, False); m.validate(); return m

def rounded_box():
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.035, segments=3, affect="EDGES", profile=.6)
    m = bpy.data.meshes.new("giftbox"); bm.to_mesh(m); bm.free(); m.polygons.foreach_set("use_smooth", [True] * len(m.polygons)); return m

def bow():
    """Gift ribbon bow: six satin loops and two tails"""
    V, F = [], []
    def strip(P, side, w):
        b = len(V)
        for i, p in enumerate(P):
            ww = w * (.55 + .45 * math.sin(math.pi * min(1, i / (len(P) - 1)))); V.extend([p - side * ww, p + side * ww])
            if i: F.append((b + 2 * i - 2, b + 2 * i - 1, b + 2 * i + 1, b + 2 * i))
    for k in range(6):
        a = k / 6 * TAU + .3; d = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-d[1], d[0], 0]); e = .23 + .05 * (k % 2)
        strip([d * e * (math.sin(t) ** 1.0) * (1 if t < math.pi else 0) + np.array([0, 0, .12 * math.sin(t / 1) * (1 + math.cos(t)) + .02 + .05 * (k % 2)]) * 1.0 for t in np.linspace(.0, math.pi, 14)], s, .055)
    m = mesh("bow", V, F); return m

def cushion(seed, ns=15, nc=12):
    """Snow lying along one twig (+Y, 0.5 long): lumpy on top, nearly flat below"""
    r = np.random.default_rng(900 + seed); a, b, c, e = r.uniform(0, TAU, 4); V, F = [], []
    for i in range(ns):
        t = i / (ns - 1); s = .05 + 1.0 * t; body = max(1e-3, math.sin(math.pi * min(1, .04 + .94 * t)) ** .46)
        lump = 1 + .24 * math.sin(8.2 * s + a) + .15 * math.sin(19 * s + b); w = .070 * body * lump * (1.10 - .30 * t); h = .060 * body * (1 + .30 * math.sin(10.5 * s + c) + .14 * math.sin(23 * s + e))
        cx = .012 * math.sin(6 * s + b)
        for k in range(nc):
            f = k / nc * TAU; zz = math.sin(f); V.append((cx + w * math.cos(f) * (1 + .10 * math.sin(3 * f + 9 * s + a)), s * .5, h * zz + .012 if zz > 0 else .30 * h * zz + .012))
        if i:
            for k in range(nc): p = (i - 1) * nc; F.append((p + k, p + nc + k, p + nc + (k + 1) % nc, p + (k + 1) % nc))
    F += [tuple(range(nc)), tuple(reversed(range((ns - 1) * nc, ns * nc)))]
    return np.array(V), F

def snow_hat(seed=0, seg=36):
    """Snow resting on the top of a unit sphere"""
    r = np.random.default_rng(700 + seed); a, b = r.uniform(0, TAU, 2); V, F = [(0, 0, 1.072)], []
    rings = [(.18, 1.070), (.36, 1.062), (.55, 1.050), (.74, 1.034), (.90, 1.014), (1.0, .994)]
    for f, rad in rings:
        for k in range(seg):
            q = k / seg * TAU; edge = .60 * (1 + .13 * math.sin(3 * q + a) + .09 * math.sin(5 * q + b) + .05 * math.sin(9 * q)); th = f * edge
            V.append((rad * math.sin(th) * math.cos(q), rad * math.sin(th) * math.sin(q), rad * math.cos(th)))
    F += [(0, 1 + k, 1 + (k + 1) % seg) for k in range(seg)]
    for i in range(len(rings) - 1):
        for k in range(seg): p = 1 + i * seg; F.append((p + k, p + seg + k, p + seg + (k + 1) % seg, p + (k + 1) % seg))
    return mesh(f"snow_hat{seed}", V, F)

def snow_slab():
    """Snow on a unit box lid, centred on the lid: bulging edge, dimpled top"""
    n = 22; V, F = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n * 2 - 1, j / n * 2 - 1; ex = 1 - max(abs(u), abs(v)) ** 5; h = max(0, ex) ** .42
            k = .505 + .018 * math.sin(5 * u + 3 * v + 1); V.append((u * k, v * k, .105 * h * (1 + .18 * math.sin(4.1 * u + 1.7) * math.sin(3.3 * v + .6)) - .035 * (1 - h) * (1 + math.sin(7 * u + 5 * v))))
    for j in range(n):
        for i in range(n): p = j * (n + 1) + i; F.append((p, p + 1, p + n + 2, p + n + 1))
    return mesh("snow_slab", V, F)

def drift():
    """The snow the tree stands in"""
    rr = np.r_[0, np.linspace(.05, 1, 34)]; seg = 128; V, F = [], []
    bumps = [(rng2.uniform(0, TAU), rng2.uniform(5, 13), rng2.uniform(0, TAU)) for _ in range(16)]
    for f in rr:
        for k in range(seg):
            q = k / seg * TAU; R = 1.60 * (1 + .05 * math.sin(3 * q + .7) + .035 * math.sin(5 * q + 2) + .015 * math.sin(11 * q)); x, y = f * R * math.cos(q), f * R * math.sin(q)
            lump = sum(math.sin(w * (x * math.cos(a) + y * math.sin(a)) + ph) / w for a, w, ph in bumps) * .085
            V.append((x, y, (.36 * math.exp(-(f * 1.45) ** 2) + .05 + lump * .8) * max(0, 1 - f ** 5) - .03))
    for i in range(len(rr) - 1):
        for k in range(seg): F.append((i * seg + k, (i + 1) * seg + k, (i + 1) * seg + (k + 1) % seg, i * seg + (k + 1) % seg))
    return mesh("drift", V, F)

def snowflake(kind):
    """Six-fold ice crystal of radius 1 in the XZ plane, every rib a faceted ridge"""
    V, F = [], []
    def rib(p, q, w0, w1, d0, d1):
        p, q = np.array(p, float), np.array(q, float); t = (q - p) / np.linalg.norm(q - p); n = np.array([-t[1], t[0]]); b = len(V)
        for c, w, d in ((p, w0, d0), (q, w1, d1)): V.extend([(*(c + n * w), 0), (*c, d), (*(c - n * w), 0), (*c, -d)])
        V.append((*(q + t * w1 * 1.7), 0))
        for k in range(4): k2 = (k + 1) % 4; F.append((b + k, b + k2, b + 4 + k2, b + 4 + k)); F.append((b + 4 + k, b + 4 + k2, b + 8))
    def plate(c, R, d, rot=0):
        b = len(V); V.extend([(c[0] + R * math.cos(rot + k * TAU / 6), c[1] + R * math.sin(rot + k * TAU / 6), 0) for k in range(6)]); V.extend([(c[0] + .55 * R * math.cos(rot + k * TAU / 6), c[1] + .55 * R * math.sin(rot + k * TAU / 6), z) for z in (d, -d) for k in range(6)]); V.extend([(c[0], c[1], d * .55), (c[0], c[1], -d * .55)])
        for k in range(6):
            k2 = (k + 1) % 6
            for o, m_, fl in ((6, 18, 0), (12, 19, 1)):
                for f in ((b + k, b + k2, b + o + k2, b + o + k), (b + o + k, b + o + k2, b + m_)): F.append(f[::-1] if fl else f)
    spec = {0: ([(.26, .20), (.42, .34), (.58, .30), (.73, .20), (.86, .11)], .034, .15, 0), 1: ([(.34, .16), (.50, .40), (.72, .24)], .046, .23, .5), 2: ([(.22, .13), (.32, .22), (.42, .29), (.52, .31), (.62, .28), (.72, .22), (.82, .14)], .026, .10, .3),
            3: ([(.55, .30), (.78, .17)], .055, .32, 0), 4: ([(.40, .12), (.60, .36), (.80, .15)], .038, .19, .8)}[kind]
    twigs, w, core, sub = spec
    for a in range(6):
        t = a * TAU / 6 + math.pi / 2; d = np.array([math.cos(t), math.sin(t)]); rib(d * core * .5, d * .95, w * 1.15, w * .55, .040, .016)
        for s, ln in twigs:
            for sg in (-1, 1):
                u = np.array([math.cos(t + sg * TAU / 6), math.sin(t + sg * TAU / 6)]); p = d * s; q = p + u * ln; rib(p, q, w * .85, w * .38, .026, .010)
                if sub and ln > .22: rib(p + u * ln * .55, p + u * ln * .55 + d * ln * .42 * sub * 1.4, w * .55, w * .28, .016, .007)
        if kind in (1, 4): plate(d * .93, .085, .022, t)
    plate((0, 0), core, .046, math.pi / 2)
    if kind == 3: plate((0, 0), core * .5, .062, 0)
    m = mesh(f"flake{kind}", [(x, z, y) for x, y, z in V], [f[::-1] for f in F], False); m.materials.append(ICE); return m

SPRIGS = [sprig(i) for i in range(3)]
for m in SPRIGS: m.materials.append(NEEDLE)
BALL = ball("ball"); CAP = lathe("cap", [(0, .16), (.10, .16), (.115, .14), (.115, .0), (.13, -.02)], 24)
LOOP = torus("loop", .05, .012, 24, 8)
BRIO, STAR, BOX, BOW = briolette(), star_mesh(), rounded_box(), bow()
RING = lathe("saturn", [(1.35, 0), (1.62, .004), (1.66, 0), (1.74, 0), (2.15, 0)], 96)

# ---------------------------------------------------------------- the tree
rng2 = np.random.default_rng(77); snowbits = []          # its own dice, so the tree itself keeps its shape
layout = dict(snow=[], hats=[], flakes=[], sprigs=[], ornaments=[], drops=[], lights=[], beads=[], gifts=[], orbits=[], meta=dict(galaxy=GAL_R))
def rec(M):
    p, q, s = M.decompose(); return [round(v, 4) for v in (*p, q.x, q.y, q.z, q.w, s.x)]

paths, radii, tips, twigpts = [], [], [], []
paths.append([(0, 0, z) for z in np.linspace(.2, 6.55, 14)]); radii.append(np.linspace(.17, .018, 14))
NB = 212
for i in range(NB):
    t = ((i + .5) / NB) ** .86                         # denser towards the crown
    z = Z0 + .10 + (Z1 - Z0 - .12) * t; az = i * GOLDEN + rng.normal(0, .08)
    L = float(cone(z)) * rng.uniform(.88, 1.06) + .04
    rise = -.20 + 1.05 * t ** 1.5 + rng.normal(0, .04); curl = .16 + .10 * rng.random()
    out = np.array([math.cos(az), math.sin(az), 0])
    P = [out * L * s * (1 - .05 * s) + np.array([0, 0, z + L * (rise * s + curl * s ** 2.4 - .16 * math.sin(s * math.pi))]) for s in np.linspace(0, 1, 9)]
    paths.append(P); radii.append(np.linspace(.030 * (.4 + .6 * L / 2.4), .006, 9)); P = np.array(P)
    at = lambda s: np.array([np.interp(s * 8, range(9), P[:, k]) for k in range(3)])
    tips.append((P[-1], out, L, z))
    n = max(2, int(L / .092)); 
    for j in range(n + 1):
        s = .16 + .84 * j / n; p = at(s); tan = at(min(1, s + .05)) - at(max(0, s - .05)); tan /= np.linalg.norm(tan)
        side = (-1) ** j; sidev = np.cross(tan, (0, 0, 1)); sidev /= np.linalg.norm(sidev)
        if j == n: d, ln = tan, 1.0
        else: d = tan * (.75 + .5 * s) + sidev * side * 1.0 + np.array([0, 0, rng.normal(.02, .16)]); ln = .52 + .95 * (1 - s) * min(1, L / 1.7) + rng.uniform(-.08, .1)
        ln *= .62 + .38 * min(1, L / 1.1); d = d / np.linalg.norm(d)
        x, y, zz = frame(d); roll = rng.normal(0, .3)
        M = Matrix(((x[0], y[0], zz[0], 0), (x[1], y[1], zz[1], 0), (x[2], y[2], zz[2], 0), (0, 0, 0, 1))) @ Matrix.Rotation(roll, 4, "Y")
        M = Matrix.Translation(p) @ M @ Matrix.Scale(ln, 4); v = int(rng.integers(3))
        add("sprig", SPRIGS[v], "Tree / needles", matrix=M); layout["sprigs"].append(rec(M) + [v])
        twigpts.append(p + d * ln * .5)
        reach = np.hypot(*(p + d * ln * .3)[:2]) / float(cone(p[2] + d[2] * ln * .3)); amt = float(smooth(.30, .80, reach)) * rng2.uniform(.55, 1.35) * (1 - .75 * max(0, d[2])) * (.80 + .20 * min(1, L))
        if amt > .40 and rng2.random() < .74: snowbits.append((p + zz * .030 + y * ln * rng2.uniform(.02, .12), x, y, zz, ln * rng2.uniform(.55, .92), amt, int(rng2.integers(4))))
# leader at the crown
for j in range(9):
    a = j * GOLDEN; d = np.array([math.cos(a) * .55, math.sin(a) * .55, .9]); d /= np.linalg.norm(d); x, y, zz = frame(d)
    M = Matrix.Translation((0, 0, 6.12 + .045 * j)) @ Matrix(((x[0], y[0], zz[0], 0), (x[1], y[1], zz[1], 0), (x[2], y[2], zz[2], 0), (0, 0, 0, 1))) @ Matrix.Scale(.55 - .02 * j, 4)
    add("sprig", SPRIGS[0], "Tree / needles", matrix=M); layout["sprigs"].append(rec(M) + [0])
twigpts = np.array(twigpts)
def bulk_mesh(name, parts):
    """Many (vertices, faces) pieces in one mesh, fast"""
    Vs, loops, starts, sizes, o = [], [], [], [], 0
    for V, F in parts:
        Vs.append(V)
        for f in F: starts.append(len(loops)); sizes.append(len(f)); loops.extend([i + o for i in f])
        o += len(V)
    Vs = np.concatenate(Vs).astype(np.float32); m = bpy.data.meshes.new(name); m.vertices.add(len(Vs)); m.vertices.foreach_set("co", Vs.ravel()); m.loops.add(len(loops)); m.loops.foreach_set("vertex_index", loops)
    m.polygons.add(len(starts)); m.polygons.foreach_set("loop_start", starts); m.update(calc_edges=True); m.validate(); return m
CUSH = [cushion(i) for i in range(4)]; parts = []
for p, x, y, zz, ln, amt, v in snowbits:
    V, F = CUSH[v]; w = ln * (.44 + .36 * amt); h = .36 + .34 * amt; parts.append((p + V[:, :1] * w * x + V[:, 1:2] * ln * y + V[:, 2:] * h * zz, F))
    q = Matrix((x, y, zz)).transposed().to_quaternion(); layout["snow"].append([round(float(k), 4) for k in (*p, q.x, q.y, q.z, q.w, w, ln, h)] + [v])
for j in range(2):                                     # a little on the leader
    a = j * GOLDEN; V, F = cushion(j % 4); parts.append((np.array([.05 * math.cos(a), .05 * math.sin(a), 6.24 + .045 * j]) + V[:, [0, 1, 2]] @ np.array(Matrix.Rotation(a, 3, "Z").transposed()) * .34, F))
SN = add("snow", bulk_mesh("snow", parts), "Snow", SNOW)
rm = SN.modifiers.new("melt together", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = .0105; rm.use_smooth_shade = True
sm = SN.modifiers.new("soften", "SMOOTH"); sm.factor = .5; sm.iterations = 2
add("drift", drift(), "Snow", SNOW)
WOOD = add("wood", tube("wood", paths, radii), "Tree / wood", BARK)
POT = add("pot", lathe("pot", [(0, .02), (.30, .02), (.33, .05), (.30, .09), (.27, .13), (.36, .24), (.46, .40), (.49, .47), (.47, .50), (.43, .48), (0, .46)], 96, .018), "Tree / wood", GOLD)

# ---------------------------------------------------------------- ornaments on branch tips
KINDS = ["pearl", "champagne", "galaxy", "pearl", "gold", "pearl", "galaxy", "champagne"]
used = []
def hang(obj_r, tip, out): return tip + out * .02 + np.array([0, 0, -obj_r * 1.17 - .055])
HATS = [snow_hat(i) for i in range(3)]
FLAKES = [snowflake(i) for i in range(5)]
def disc_material(name, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes; Lk = nt.links
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(TEX, "galaxy.jpg"), check_existing=True); t.extension = "CLIP"
    e = N.new("ShaderNodeEmission"); e.inputs[1].default_value = strength; tr = N.new("ShaderNodeBsdfTransparent"); a = N.new("ShaderNodeAddShader"); o = N.new("ShaderNodeOutputMaterial")
    g = N.new("ShaderNodeGamma"); g.inputs[1].default_value = 1.35; h = N.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = 1.35
    Lk.new(t.outputs[0], g.inputs[0]); Lk.new(g.outputs[0], h.inputs["Color"]); Lk.new(h.outputs[0], e.inputs[0]); Lk.new(e.outputs[0], a.inputs[0]); Lk.new(tr.outputs[0], a.inputs[1]); Lk.new(a.outputs[0], o.inputs[0])
    m.cycles.emission_sampling = "NONE"; return m
def quad(name, s): return mesh(name, [(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [(0, 1, 2, 3)], True, None, [(0, 0), (1, 0), (1, 1), (0, 1)])
ORBQ = quad("orbdisc", 1); ORBQ.materials.append(disc_material("orb_galaxy_glow", 5))

def bauble(kind, p, r, spin, where="Ornaments", cap=True):
    base = Matrix.Translation(p) @ Matrix.Rotation(spin, 4, "Z") @ Matrix.Rotation(.35, 4, "X")
    material = {"gold": GOLD, "champagne": SATIN, "pearl": PEARL, "galaxy": GLASS, "ice": PLANET["ice"], "garnet": PLANET["garnet"],
                "emerald": PLANET["emerald"], "planet_champagne": PLANET["champagne"]}[kind]
    me = bpy.data.meshes.get("ball_" + kind)
    if not me: me = BALL.copy(); me.name = "ball_" + kind; me.materials.append(material)
    o = add("bauble " + kind, me, where, matrix=base @ Matrix.Scale(r, 4))
    if kind == "galaxy": add("orb galaxy", ORBQ, where, matrix=Matrix.Translation(p) @ Matrix.Rotation(spin, 4, "Z") @ Matrix.Rotation(.75, 4, "X") @ Matrix.Scale(r * .93, 4))
    if kind == "planet_champagne": add("ring", RING, where, RINGM, matrix=base @ Matrix.Scale(r * .82, 4))
    if cap:
        top = Matrix.Translation(Vector(p) + Vector((0, 0, r * .97))) @ Matrix.Scale(max(r, .12) * 1.25, 4)
        add("cap", CAP, where, GOLD, matrix=top); add("loop", LOOP, where, GOLD, matrix=top @ Matrix.Translation((0, 0, .2)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    return o

tz = np.array([t[0] for t in tips]); NO = 38; k = 0
for i in range(NO):
    f = ((i + .5) / NO) ** .80; z = Z0 + .15 + f * 5.2; a = i * GOLDEN * 1.0 + .4
    want = np.array([cone(z) * math.cos(a), cone(z) * math.sin(a), z])
    r = float(np.interp(z, [.7, 6], [.265, .115]) * rng.choice([1.12, .92, .72], p=[.3, .4, .3]))
    for idx in np.argsort(((tz - want) ** 2).sum(1))[:7]:
        tip, out, L, _ = tips[idx]; p = hang(r, tip, out)
        if all(np.linalg.norm(p - q) > (r + rr) * 1.45 for q, rr in used) and idx not in [u for u in ()]:
            kind = KINDS[k % len(KINDS)]; k += 1; used.append((p, r)); spin = rng.uniform(0, TAU)
            bauble(kind, p, r, spin); layout["ornaments"].append([round(float(v), 4) for v in (*p, r, spin)] + [kind])
            if len(used) % 3 == 0: add("snow hat", HATS[len(used) % 3], "Snow", SNOW, Matrix.Translation(p) @ Matrix.Rotation(spin, 4, "Z") @ Matrix.Scale(r, 4)); layout["hats"].append([len(layout["ornaments"]) - 1, len(used) % 3])
            break
for i in range(36):                                    # crystal drops
    idx = int(rng.integers(len(tips))); tip, out, L, _ = tips[idx]; s = float(rng.uniform(.20, .33) * (1 if tip[2] < 4 else .75))
    p = tip * np.array([.97, .97, 1]) + np.array([0, 0, -s * .5 - .045]) + rng.normal(0, .03, 3)
    if all(np.linalg.norm(p - q) > rr + s * .55 for q, rr in used):
        used.append((p, s * .4)); sp = rng.uniform(0, TAU)
        add("crystal", BRIO, "Ornaments", DIAMOND, Matrix.Translation(p) @ Matrix.Rotation(sp, 4, "Z") @ Matrix.Scale(s, 4))
        layout["drops"].append([round(float(v), 4) for v in (*p, s, sp)])

nf = 0
for i in range(400):                                   # crystal snowflakes hung among the baubles
    z = Z0 + .5 + 5.0 * ((nf + .5) / 20) ** .85; a = nf * GOLDEN * 1.6 + 5.0 + rng2.normal(0, .5); want = np.array([cone(z) * math.cos(a), cone(z) * math.sin(a), z]); j = np.argsort(((tz - want) ** 2).sum(1))[int(rng2.integers(4))]
    tip, out, L, _ = tips[j]; R = float(np.interp(z, [.8, 5.8], [.235, .13]) * rng2.uniform(.85, 1.1)); p = tip + out * .05 + np.array([0, 0, -R - .05])
    if all(np.linalg.norm(p - q) > rr + R * .95 for q, rr in used):
        used.append((p, R)); v = nf % 5; yaw = math.atan2(out[1], out[0]) + math.pi / 2 + rng2.normal(0, .25)
        add("snowflake ornament", FLAKES[v], "Snowflakes", ICE, Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(R, 4)); layout["flakes"].append([round(float(k), 4) for k in (*p, R, yaw)] + [v]); nf += 1
        if nf == 20: break

# ---------------------------------------------------------------- the galaxy arm that becomes the garland
TURNS = 3.15; TH1 = math.log(3.25 / (.1 * GAL_R)) / TANP
def arm_path(th, off):
    th = np.asarray(th, float); rd = .1 * GAL_R * np.exp(th * TANP); zc = .95 + (TH1 - th) / (TAU * TURNS) * 5.35
    zc_ = np.clip(zc, .7, 6.75); rc = cone(np.minimum(zc_, 6.42)) + .13; s = smooth(TH1 + 1.15, TH1 - .75, th)
    r = rd * (1 - s) + rc * s; z = .07 * (1 - s) + zc_ * s; a = th + off
    return np.stack([r * np.cos(a), r * np.sin(a), z], -1), s
TH_TOP = TH1 - TAU * TURNS
layout["meta"].update(turns=TURNS, th1=TH1, tanp=TANP)

def points(name, P, R, Ccol, strength, where):
    pc = bpy.data.pointclouds.new(name); pc.resize(len(P))
    pc.attributes["position"].data.foreach_set("vector", np.asarray(P, np.float32).ravel())
    ra = pc.attributes.get("radius") or pc.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", np.asarray(R, np.float32))
    ca = pc.attributes.new("star", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", np.concatenate([Ccol, np.ones((len(P), 1))], 1).astype(np.float32).ravel())
    m = emit(name, (1, 1, 1, 1), strength); at = m.node_tree.nodes.new("ShaderNodeAttribute"); at.attribute_name = "star"
    m.node_tree.links.new(at.outputs[0], m.node_tree.nodes["Emission"].inputs[0])
    o = add(name, pc, where, m); o.visible_diffuse = False; o.visible_shadow = False; return o

GOLDC, ICEC, ROSE, WHITE = np.array([1, .40, .07]), np.array([.08, .46, 1.]), np.array([1, .12, .30]), np.array([1, .84, .62])
def starcol(n, mix):
    pick = rng.choice(4, n, p=mix); return np.array([GOLDC, ICEC, ROSE, WHITE])[pick] * rng.uniform(.45, 1.5, (n, 1))

for arm, (off, mixc) in enumerate([(0, (.55, .00, .00, .45))]):
    n = 4200; th = rng.uniform(TH_TOP, TH1 - .55, n)
    P, s = arm_path(th, off); sig = .026
    heavy = np.where(rng.random(n) < .22, 2.6, 1.0)
    P = P + rng.normal(0, 1, (n, 3)) * (sig * heavy)[:, None] * np.array([1, 1, .8])
    R = np.minimum(.0032 + .0030 * rng.pareto(2.1, n), .021); points(f"garland dust {arm}", P, R, starcol(n, mixc), 3.4, "Galaxy")
# jewelled chain on the golden arm
th = np.linspace(TH1 - .55, TH_TOP + .25, 6000); P, _ = arm_path(th, 0); sag = np.abs(np.sin(np.linspace(0, 1, 6000) ** .8 * 62)); P[:, 2] += -.03 + .055 * (1 - sag) ** 1.0
seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; nb = int(seg[-1] / .066)
BEAD = ball("bead", 1, 14, 9); BEAD.materials.append(GOLD); BEADP = BEAD.copy(); BEADP.name = "bead_pearl"; BEADP.materials[0] = PEARL
for i, d in enumerate(np.linspace(0, seg[-1], nb)):
    p = np.array([np.interp(d, seg, P[:, k]) for k in range(3)]); big = i % 9 == 0; r = (.047 if big else .027) * (1 - .35 * d / seg[-1])
    add("bead", BEADP if big else BEAD, "Garland", matrix=Matrix.Translation(p) @ Matrix.Scale(r, 4)); layout["beads"].append([round(float(v), 4) for v in (*p, r)] + [int(big)])

# ---------------------------------------------------------------- fairy lights
FAIRY = ball("fairy", 1, 12, 8); FAIRY.materials.append(emit("fairy_warm", (1, .60, .26, 1), 80))
FAIRYC = FAIRY.copy(); FAIRYC.name = "fairy_cool"; FAIRYC.materials[0] = emit("fairy_cool", (.55, .82, 1, 1), 42)
outer = np.where(np.hypot(twigpts[:, 0], twigpts[:, 1]) > .70 * cone(twigpts[:, 2]))[0]
for i, idx in enumerate(rng.choice(outer, 330, replace=False)):
    c = 0; p = twigpts[idx] + np.array([0, 0, .03]); o = add("fairy", [FAIRY, FAIRYC][c], "Fairy lights", matrix=Matrix.Translation(p) @ Matrix.Scale(.0135, 4))
    o.visible_diffuse = False; layout["lights"].append([round(float(v), 4) for v in p] + [c])

# ---------------------------------------------------------------- star, armillary rings, planets in orbit
STARZ = 7.34; rig = bpy.data.objects.new("Star rig", None); coll("Star").objects.link(rig); rig.location = (0, 0, STARZ)
SM = mat("star_gold", Base_Color=(1, .74, .40, 1), Metallic=1, Roughness=.13, Emission_Color=(1, .62, .26, 1), Emission_Strength=.9)
so = add("star", STAR, "Star", SM); so.parent = rig
core = add("star core", FAIRY.copy(), "Star"); core.data.materials[0] = emit("star_core", (1, .86, .62, 1), 380); core.scale = (.036,) * 3; core.parent = rig; core.location = (0, -.13, 0)
layout["star"] = STARZ
# ---------------------------------------------------------------- presents
SLAB = snow_slab(); RIBBON = BOX.copy(); RIBBON.name = "ribbon_box"
GIFTS = [(-1.62, -1.45, .54, .42, .54, .35, "ivory"), (-1.12, -2.08, .34, .27, .34, -.3, "emerald"), (1.52, -1.62, .56, .36, .44, -.35, "ivory")]
for x, y, w, h, d, rot, c in GIFTS:
    M = Matrix.Translation((x, y, h / 2 + .012)) @ Matrix.Rotation(rot, 4, "Z")
    me = BOX.copy(); me.name = "box_" + c; add("gift", me, "Presents", LACQ[c], M @ Matrix.Diagonal((w, d, h, 1)))
    rib = min(w, d) * .13
    add("ribbon", RIBBON, "Presents", GOLD, M @ Matrix.Diagonal((rib, d * 1.012, h * 1.015, 1))); add("ribbon", RIBBON, "Presents", GOLD, M @ Matrix.Diagonal((w * 1.012, rib, h * 1.015, 1)))
    add("bow", BOW, "Presents", GOLD, M @ Matrix.Translation((0, 0, h / 2 + min(w, d) * .030)) @ Matrix.Scale(min(w, d) * 1.25, 4)); layout["gifts"].append([x, y, w, h, d, rot, c]); add("gift snow", SLAB, "Snow", SNOW, M @ Matrix.Translation((0, 0, h / 2)) @ Matrix.Diagonal((w, d, min(w, d) * .48, 1)))

# ---------------------------------------------------------------- galaxy disc, mirror lake, stars
WATER = mat("obsidian", Base_Color=(0, 0, 0, 1), Roughness=.09, IOR=1.45)
nt = WATER.node_tree; N = nt.nodes; Lk = nt.links; geo = N.new("ShaderNodeNewGeometry"); ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
fd = N.new("ShaderNodeMapRange"); fd.interpolation_type = "SMOOTHERSTEP"; fd.inputs[1].default_value = 3.2; fd.inputs[2].default_value = 6.5; tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
Lk.new(geo.outputs["Position"], ln.inputs[0]); Lk.new(ln.outputs["Value"], fd.inputs[0]); Lk.new(fd.outputs[0], mx.inputs[0]); Lk.new(N["Principled BSDF"].outputs[0], mx.inputs[1]); Lk.new(tr.outputs[0], mx.inputs[2])
Lk.new(mx.outputs[0], N["Material Output"].inputs[0])
w = add("mirror lake", quad("lake", 13), "Galaxy", WATER)
def tumble(p, R, v): return Matrix.Translation(p) @ Matrix.LocRotScale(None, Quaternion(rng2.normal(0, 1, 4)).normalized(), None) @ Matrix.Scale(R, 4)
k = 0
while k < 104:
    p = np.array([rng2.uniform(-6.5, 6.5), rng2.uniform(-6.5, 5.5), rng2.uniform(.35, 8.8)])
    if math.hypot(p[0], p[1]) > cone(p[2]) + .45: add("snowflake", FLAKES[k % 5], "Snowflakes", ICE, tumble(p, float(min(.13, .042 + .024 * rng2.pareto(2.4))), 0)); k += 1
EYE = np.array([0, -18.6 * math.cos(math.radians(23)), 3.3 + 18.6 * math.sin(math.radians(23))]); LOOK = np.array([0, 0, 3.55]); fw = (LOOK - EYE) / np.linalg.norm(LOOK - EYE); rt = np.array([1., 0, 0]); upv = np.cross(rt, fw)
for sx, sy, dist, R, v in [(-.41, .30, 7.0, .105, 0), (.36, .37, 8.0, .10, 1), (.44, -.05, 6.6, .085, 2), (-.36, -.10, 9.0, .10, 4), (-.62, .08, 7.6, .11, 2), (.66, .24, 8.0, .12, 0), (.60, -.30, 7.4, .09, 1), (-.58, -.34, 8.4, .10, 3), (-.20, .44, 9.4, .085, 1), (.24, .10, 10.5, .06, 0)]:
    c0 = EYE + dist * (fw + rt * sx * .6 + upv * sy * .6)     # a few drift past the lens, faces turned to it
    face = Matrix((rt, -fw * -1, upv)).transposed().to_4x4(); add("near snowflake", FLAKES[v], "Snowflakes", ICE, Matrix.Translation(c0) @ face @ Matrix.Rotation(rng2.normal(0, .5), 4, "X") @ Matrix.Rotation(rng2.normal(0, .5), 4, "Z") @ Matrix.Rotation(rng2.uniform(0, 1), 4, "Y") @ Matrix.Scale(R, 4))
n = 2100; P = np.stack([rng2.uniform(-7.5, 7.5, n), rng2.uniform(-8.5, 6, n), rng2.uniform(.1, 9.4, n)], -1); keep = np.hypot(P[:, 0], P[:, 1]) > cone(P[:, 2]) + .12; P = P[keep]
points("snowfall", P, np.minimum(.0048 + .0036 * rng2.pareto(2.4, len(P)), .018), np.array([.72, .86, 1.]) * rng2.uniform(.35, 1.1, (len(P), 1)), 1.15, "Snowflakes")

# ---------------------------------------------------------------- light
def light(name, kind, loc, power, color, size=.1, target=None):
    d = bpy.data.lights.new(name, kind); d.energy = power; d.color = color
    if kind == "AREA": d.shape = "RECTANGLE"; d.size, d.size_y = size
    else: d.shadow_soft_size = size
    o = add(name, d, "Lights"); o.location = loc
    if target: o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o
light("glow at the foot", "POINT", (0, -1.5, .95), 26, (1, .72, .44), .35)
light("star light", "POINT", (0, -.5, STARZ), 46, (1, .84, .62), .12)
light("key", "AREA", (-4.6, -8, 11.0), 1080, (1, .975, .95), (3.2, 4), (0, 0, 3))
light("sky", "AREA", (.6, -1.5, 13.5), 640, (.93, .97, 1), (5, 5), (0, 0, 2))
light("ice rim", "AREA", (6.8, 3.8, 6.2), 820, (.62, .82, 1), (1.6, 7), (0, 0, 3.2))
light("rim left", "AREA", (-6.8, 4.2, 5.4), 520, (.72, .87, 1), (1.6, 7), (0, 0, 3))
nolake = bpy.data.collections.new("all but the lake"); nolake.objects.link(w); nolake.collection_objects[0].light_linking.link_state = "EXCLUDE"
for l in ("ice rim", "rim left", "key", "sky", "glow at the foot", "star light"): bpy.data.objects[l].light_linking.receiver_collection = nolake
th = np.linspace(TH1 - .7, TH_TOP + .5, 16); P, _ = arm_path(th, 0); P[:, :2] *= 1.07
for p in P: light("garland light", "POINT", p, 5.5 * (.35 + .65 * (1 - p[2] / 7)), (1, .66, .34), .05)

world = bpy.data.worlds.new("Pure black"); scn.world = world; world.use_nodes = True; nt = world.node_tree
nt.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)

# ---------------------------------------------------------------- cameras
def camera(name, loc, target, lens, fstop=None, focus=None):
    c = bpy.data.cameras.new(name); c.lens = lens; c.sensor_fit = "VERTICAL"; c.sensor_height = 30; c.clip_end = 400; o = add(name, c, "Cameras"); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if fstop: c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = focus
    return o
el = math.radians(23); D = 18.6
CAMS = dict(hero=camera("Hero camera", (0, -D * math.cos(el), 3.3 + D * math.sin(el)), (0, 0, 3.55), 50),
            detail=camera("Detail camera", (-2.6, -6.6, 3.3), (-.45, -1.0, 2.75), 62, .55, 5.35),
            top=camera("Crown camera", (1.6, -6.4, 7.0), (0, 0, 6.55), 62, .7, 6.4))
orbit = bpy.data.objects.new("Turntable (parent the hero camera to this)", None); coll("Cameras").objects.link(orbit)
CAMS["hero"].parent = orbit
orbit.rotation_euler = (0, 0, 0); orbit.keyframe_insert("rotation_euler", frame=1); orbit.rotation_euler = (0, 0, TAU); orbit.keyframe_insert("rotation_euler", frame=301)
rig.keyframe_insert("rotation_euler", frame=1); rig.rotation_euler = (0, 0, TAU); rig.keyframe_insert("rotation_euler", frame=301)
for act in bpy.data.actions:
    for lay in act.layers:
        for st in lay.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
scn.frame_start, scn.frame_end = 1, 300; scn.frame_set(1); scn.camera = CAMS["hero"]

# ---------------------------------------------------------------- render setup
scn.render.engine = "CYCLES"; c = scn.cycles; c.samples = 192; c.use_adaptive_sampling = True; c.adaptive_threshold = .02
c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.max_bounces = 10; c.transparent_max_bounces = 16; c.transmission_bounces = 8; c.glossy_bounces = 5; c.diffuse_bounces = 2
c.sample_clamp_indirect = 4; c.sample_clamp_direct = 0; c.caustics_reflective = False; c.caustics_refractive = False; c.use_light_tree = True
scn.view_settings.view_transform = "AgX"; scn.view_settings.look = "AgX - Medium High Contrast"; scn.view_settings.exposure = .18
scn.render.resolution_x, scn.render.resolution_y = 1600, 2000; scn.render.image_settings.file_format = "PNG"
ng = bpy.data.node_groups.new("Glow", "CompositorNodeTree"); ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
N, Lk = ng.nodes, ng.links; rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput")
def glare(kind, **kw):
    g = N.new("CompositorNodeGlare"); g.inputs["Type"].default_value = kind; g.inputs["Quality"].default_value = "High"
    for k_, v_ in kw.items(): g.inputs[k_.replace("_", " ")].default_value = v_
    return g
bloom = glare("Bloom", Threshold=1.1, Smoothness=.3, Strength=.26, Size=.5, Maximum=40.0, Clamp=True)
fog = glare("Streaks", Threshold=60.0, Strength=.07, Streaks=4, Iterations=4, Fade=.945, Color_Modulation=.12, Streaks_Angle=0.0)
Lk.new(rl.outputs["Image"], fog.inputs[0]); Lk.new(fog.outputs[0], bloom.inputs[0]); Lk.new(bloom.outputs[0], out.inputs[0]); scn.compositing_node_group = ng

if __name__ == "__main__":
    if argv[:1] == ["render"]:
        W, H, S, path = int(argv[1]), int(argv[2]), int(argv[3]), argv[4]; cam = argv[5] if len(argv) > 5 else "hero"
        scn.render.resolution_x, scn.render.resolution_y = W, H; c.samples = S; scn.camera = CAMS[cam]; scn.render.filepath = os.path.abspath(path)
        bpy.ops.render.render(write_still=True)
    else:
        json.dump(layout, open(os.path.join(HERE, "layout.json"), "w"), separators=(",", ":"))
        for im in bpy.data.images:
            if im.filepath: im.pack()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "galaxy_tree.blend"), compress=True)
        # one copy of each unique mesh for three.js; placements travel in layout.json
        ex = bpy.data.collections.new("export"); scn.collection.children.link(ex)
        for me in [sprig(i, 78, .5, True) for i in range(3)] + [mesh(f"cushion{i}", *cushion(i, 8, 7)) for i in range(4)] + HATS + FLAKES + [SLAB, bpy.data.meshes["drift"]] + [WOOD.data, POT.data, STAR, BRIO, BOX, BOW, CAP, LOOP]:
            o = bpy.data.objects.new(me.name, me); ex.objects.link(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in ex.objects: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "tree.glb"), use_selection=True, export_format="GLB", export_yup=True,
                                  export_animations=False, export_cameras=False, export_lights=False, export_materials="NONE", export_vertex_color="ACTIVE", export_all_vertex_colors=False)
        print("sprigs", len(layout["sprigs"]), "ornaments", len(layout["ornaments"]), "drops", len(layout["drops"]), "beads", len(layout["beads"]))
