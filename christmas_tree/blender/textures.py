"""Shared textures for the Blender scene and the three.js page.
galaxy.jpg  – face-on spiral (emissive, black background)
nebula.jpg  – equirectangular deep-space backdrop, no stars
planet_*.jpg – equirectangular ornament skins
"""
import numpy as np, cv2, os, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "tex"
os.makedirs(OUT, exist_ok=True)
PITCH = np.radians(21)          # arm pitch angle, also used by scene.py
rng = np.random.default_rng(12)


def fbm(size, base, octaves, seed, gain=.52):
    """Tileable value-noise fBm in 0..1"""
    r = np.random.default_rng(seed)
    out = np.zeros((size, size), np.float32); a = 1; tot = 0
    for o in range(octaves):
        n = base * 2 ** o
        if n >= size: break
        g = r.random((n, n)).astype(np.float32)
        g = np.pad(g, 2, mode="wrap")
        k = size // n
        big = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        big = big[2 * k:2 * k + size, 2 * k:2 * k + size]
        big = cv2.resize(big, (size, size))
        out += a * big; tot += a; a *= gain
    out /= tot
    lo, hi = np.percentile(out, [.5, 99.5])
    return np.clip((out - lo) / (hi - lo), 0, 1)


def sample(tex, x, y):
    n = tex.shape[0]
    return cv2.remap(tex, ((x % 1) * n).astype(np.float32), ((y % 1) * n).astype(np.float32),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def save(name, rgb, q=92):
    img = np.clip(rgb, 0, 1) ** (1 / 2.2)
    cv2.imwrite(f"{OUT}/{name}", (img[..., ::-1] * 255 + rng.random(img.shape) * .8).clip(0, 255).astype(np.uint8),
                [cv2.IMWRITE_JPEG_QUALITY, q])


C = lambda *v: np.array(v, np.float32)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

n1, n2, n3 = fbm(2048, 4, 9, 1), fbm(2048, 6, 8, 2), fbm(2048, 16, 7, 3)


def galaxy(N=2048):
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    x = (x + .5) / N * 2 - 1; y = -((y + .5) / N * 2 - 1)
    r = np.hypot(x, y) + 1e-5; th = np.arctan2(y, x)
    wind = np.log(r / .1) / np.tan(PITCH)          # arm angle at this radius
    c, s = np.cos(-wind * .82), np.sin(-wind * .82)
    u, v = x * c - y * s, x * s + y * c            # sheared space: noise streaks along arms
    A = sample(n1, u * .55 + .3, v * .55); B = sample(n2, u * .9, v * .9 + .4); D = sample(n3, u * .8 + .1, v * .8)
    fine = sample(n3, x * .9, y * .9)
    phase = th - wind + (A - .5) * .9
    arm = lambda k, w, off=0: np.exp((np.cos(k * (phase - off)) - 1) * w)
    main = arm(2, 2.6); minor = arm(4, 3.2, .75) * .38
    dust = arm(2, 7, -.42) * smooth(.06, .2, r) * (.35 + .9 * B)
    env = np.exp(-r / .34) * smooth(1, .62, r)
    gas = (main + minor) * env * (.18 + 1.5 * A ** 1.6 * (.4 + B))
    haze = np.exp(-r / .16) * .26 * (.6 + .6 * A) * smooth(1, .5, r)
    bulge = np.exp(-(r / .085) ** 1.15) * 1.6 + np.exp(-r / .13) * .55
    cool = smooth(.1, .55, r)[..., None]
    gascol = C(1., .72, .42) * (1 - cool) + C(.17, .56, 1.) * cool
    img = gas[..., None] * gascol * 2.3
    img += haze[..., None] * C(1, .74, .46)
    img += (main * env * smooth(.55, .95, D) * smooth(.12, .3, r))[..., None] * C(.55, .85, 1) * 1.1
    # pink star-forming knots strung along the arms
    hii = np.zeros((N, N, 3), np.float32)
    for _ in range(330):
        rr = .16 + .66 * rng.random() ** 1.1
        a = np.log(rr / .1) / np.tan(PITCH) + np.pi * rng.integers(2) + rng.normal(0, .2)
        px, py = rr * np.cos(a), rr * np.sin(a)
        cv2.circle(hii, (int((px + 1) / 2 * N), int((1 - py) / 2 * N)), int(rng.uniform(2, 9)),
                   (float(1.), float(.22), float(.42)), -1, cv2.LINE_AA)
    hii = cv2.GaussianBlur(hii, (0, 0), 5) + cv2.GaussianBlur(hii, (0, 0), 20) * 1.3
    img += hii * (.3 + B[..., None]) * np.exp(-r / .55)[..., None] * .95
    img *= (1 - np.clip(dust, 0, .82))[..., None] ** C(.8, 1.0, 1.15)
    img += bulge[..., None] * C(1, .80, .52)
    # resolved stars
    st = np.zeros((N, N, 3), np.float32)
    for _ in range(17000):
        rr = min(.98, rng.exponential(.30) + .02)
        a = np.log(rr / .1) / np.tan(PITCH) + np.pi * rng.integers(2) + rng.normal(0, .55)
        px, py = int((rr * np.cos(a) + 1) / 2 * N), int((1 - rr * np.sin(a)) / 2 * N)
        if 1 < px < N - 2 and 1 < py < N - 2:
            m = rng.pareto(2.2) * .22 + .06
            col = C(1, .85, .62) if rng.random() < .35 else C(.72, .87, 1)
            st[py, px] += min(m, 3) * col
    st = st * 1.6 + cv2.GaussianBlur(st, (0, 0), 1.1) * 3
    img += st * smooth(1, .8, r)[..., None]
    img *= smooth(1, .72, r + (fine - .5) * .12)[..., None]
    img = 1 - np.exp(-img * 1.25)
    save("galaxy.jpg", img)


def nebula_rows(W, H, y0, y1):
    lon = (np.arange(W, dtype=np.float32) + .5) / W * 2 * np.pi - np.pi
    lat = np.pi / 2 - (np.arange(y0, y1, dtype=np.float32) + .5) / H * np.pi
    lon, lat = np.meshgrid(lon, lat)
    dx, dy, dz = np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)
    # triplanar noise keeps the poles and seam clean
    def tri(t, f, o):
        wx, wy, wz = dx ** 4, dy ** 4, dz ** 4; s = wx + wy + wz
        return (sample(t, dy * f + o, dz * f) * wx + sample(t, dx * f, dz * f + o) * wy + sample(t, dx * f + o, dy * f + .3) * wz) / s
    a = tri(n1, .62, .1); b = tri(n2, 1.05, .6); c = tri(n1, 1.7, .35); d = tri(n3, .9, .2)
    # galactic plane rising behind the tree: a tilted great circle
    nrm = C(.224, .528, .82); nrm /= np.linalg.norm(nrm)
    dist = np.abs(dx * nrm[0] + dy * nrm[1] + dz * nrm[2] - .075 + (a - .5) * .20 + (c - .5) * .05)
    band = np.exp(-(dist / .17) ** 1.4); core = np.exp(-(dist / .062) ** 1.3)
    rift = smooth(.42, .75, b * .6 + c * .55) * np.exp(-(dist / .085) ** 2)
    teal = C(.015, .10, .125); blue = C(.03, .085, .19); rose = C(.42, .08, .16); gold = C(.52, .33, .15)
    img = C(.0012, .0030, .0052) * np.ones((y1 - y0, W, 1), np.float32)
    img = img + (smooth(.4, .98, a) ** 2 * .16)[..., None] * teal
    img = img + (band * (.06 + 1.5 * c ** 1.7 * b))[..., None] * blue * 1.7
    img = img + (core * (.08 + 1.6 * b ** 1.5 * c))[..., None] * gold * 1.9
    img = img + (band * smooth(.45, 1.0, d) * smooth(.4, .9, a) * (.15 + 1.3 * c ** 1.6 * b))[..., None] * rose * 1.5
    img = img + (band * smooth(.6, .95, c) * smooth(.3, .8, b))[..., None] * teal * 1.1
    img *= (1 - .85 * rift)[..., None] ** C(.8, 1, 1.1)
    img = np.clip(img * .85, 0, 1).astype(np.float32) ** (1 / 2.2)
    return (img[..., ::-1] * 255 + rng.random(img.shape, np.float32) * .8).clip(0, 255).astype(np.uint8)


def nebula(W=8192, H=4096, step=256):
    im = np.vstack([nebula_rows(W, H, y, y + step) for y in range(0, H, step)])
    cv2.imwrite(f"{OUT}/nebula_8k.jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 93])
    cv2.imwrite(f"{OUT}/nebula.jpg", cv2.resize(im, (4096, 2048), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])


def planets(W=1024, H=512):
    v, u = np.mgrid[0:H, 0:W].astype(np.float32); u /= W; v /= H
    def ramp(t, stops):
        t = np.clip(t, 0, 1); xs = [s[0] for s in stops]
        return np.stack([np.interp(t, xs, [s[1][i] for s in stops]) for i in range(3)], -1).astype(np.float32)
    def bands(seed, f, warp, stops):
        w = fbm(2048, 2, 8, seed); w2 = fbm(2048, 8, 7, seed + 50); w3 = fbm(1024, 1, 6, seed + 90)
        q = sample(w, u, v * .5); q2 = sample(w2, u, v * 1.0)
        t = sample(w3, np.full_like(u, .37) + (q - .5) * warp * .3, v * f + (q - .5) * warp + (q2 - .5) * warp * .35)
        return ramp(t * .85 + q2 * .15, stops)
    champagne = bands(21, 2.6, .20, [(0, (.10, .035, .02)), (.3, (.46, .20, .10)), (.5, (.86, .58, .33)), (.72, (.97, .84, .64)), (1, (1, .95, .85))])
    ice = bands(33, 1.7, .26, [(0, (.004, .03, .10)), (.35, (.015, .14, .32)), (.6, (.10, .42, .66)), (.82, (.55, .85, .95)), (1, (.95, 1, 1))])
    garnet = bands(47, 1.8, .42, [(0, (.03, .001, .006)), (.4, (.22, .008, .03)), (.65, (.52, .05, .07)), (.85, (.90, .42, .28)), (1, (1, .86, .66))])
    emerald = bands(58, 1.3, .6, [(0, (.001, .02, .018)), (.4, (.004, .11, .085)), (.66, (.03, .30, .21)), (.86, (.62, .66, .34)), (1, (1, .93, .66))])
    for k, im in dict(champagne=champagne, ice=ice, garnet=garnet, emerald=emerald).items():
        save(f"planet_{k}.jpg", im, 90)


galaxy(); nebula(); planets()
