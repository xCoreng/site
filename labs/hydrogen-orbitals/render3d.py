"""Ray-marched isosurfaces of |psi|^2 enclosing 90%, front quarter removed. Writes RGBA PNGs."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hydrogen as h

LEVELS = {r["orbital"]: r for r in json.load(open(HERE / "results.json"))["extent90"]}
POS, NEG = np.array([255, 98, 92]) / 255, np.array([62, 132, 255]) / 255


def render(n, l, size=700, cut=True, out=None, steps=520, az=-52.0, el=20.0, pos=POS, neg=NEG):
    nm = h.name(n, l)
    level, rmax = LEVELS[nm]["iso_level"], LEVELS[nm]["iso_max_radius"] * 1.02
    rt = np.linspace(0, rmax * 2, 40001)
    Rt = h.radial(n, l, rt)
    mt = np.linspace(-1, 1, 4001)
    At = h.angular_real(l, 0, np.arccos(mt))

    def psi(p):
        r = np.sqrt((p * p).sum(-1))
        return np.interp(r, rt, Rt) * np.interp(p[..., 2] / np.maximum(r, 1e-9), mt, At)

    a, e = np.radians(az), np.radians(el)
    fwd = -np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])  # towards the scene
    right = np.cross(fwd, [0, 0, 1.0]); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    half = rmax * 1.03
    xs = np.linspace(-half, half, size)
    o = (xs[None, :, None] * right + xs[::-1][:, None, None] * up - fwd * rmax * 2.2).reshape(-1, 3)
    ts = np.linspace(rmax * 1.0, rmax * 3.4, steps)

    def inside(p):
        v = psi(p) ** 2 >= level
        if cut:  # remove the wedge facing the viewer: x > 0 and y < 0
            v &= ~((p[..., 0] > 0) & (p[..., 1] < 0))
        return v

    hit = np.full(o.shape[0], -1)
    alive = np.arange(o.shape[0])
    alive = alive[(o[alive] @ right) ** 2 + (o[alive] @ up) ** 2 <= (rmax * 1.02) ** 2]
    for k, t in enumerate(ts):
        if alive.size == 0:
            break
        ins = inside(o[alive] + t * fwd)
        hit[alive[ins]] = k
        alive = alive[~ins]
    idx = np.flatnonzero(hit > 0)
    lo, hi = ts[hit[idx] - 1], ts[hit[idx]]
    for _ in range(14):
        mid = (lo + hi) / 2
        ins = inside(o[idx] + mid[:, None] * fwd)
        hi = np.where(ins, mid, hi); lo = np.where(ins, lo, mid)
    p = o[idx] + hi[:, None] * fwd

    # normals: outward = minus gradient of density, or the cut plane where the ray entered a cut face
    eps = rmax * 1e-3
    grad = np.stack([psi(p + d) ** 2 - psi(p - d) ** 2 for d in np.eye(3) * eps], -1)
    nrm = -grad / np.maximum(np.linalg.norm(grad, axis=-1, keepdims=True), 1e-30)
    face = np.zeros(idx.size, bool)
    if cut:
        capped = psi(p) ** 2 > level * 1.015
        on_x = capped & (np.abs(p[:, 0]) < np.abs(p[:, 1])) & (p[:, 1] < 0)
        on_y = capped & ~on_x
        nrm[on_x] = [1, 0, 0]
        nrm[on_y] = [0, -1, 0]
        face = capped
    view = -fwd
    light = view + 0.75 * up - 0.55 * right; light /= np.linalg.norm(light)
    fill = view + 0.2 * up + 0.9 * right; fill /= np.linalg.norm(fill)
    diff = np.clip(nrm @ light, 0, 1); d2 = np.clip(nrm @ fill, 0, 1)
    half_v = light + view; half_v /= np.linalg.norm(half_v)
    spec = np.clip(nrm @ half_v, 0, 1) ** 45
    rim = (1 - np.clip(nrm @ view, 0, 1)) ** 3
    base = np.where((psi(p) >= 0)[:, None], pos, neg)
    col = base * (0.24 + 0.72 * diff + 0.2 * d2)[:, None] + (0.5 * spec)[:, None] + (0.35 * rim)[:, None] * np.array([0.55, 0.8, 1.0])
    # cut faces: paler, flat, so inner shells read as cross sections
    # brightness on a cut face follows log density, so each lobe shows where it is concentrated
    inner = np.clip(np.log(psi(p[face]) ** 2 / level + 1e-30) / np.log(60.0), 0, 1)[:, None]
    col[face] = base[face] * (0.55 + 0.35 * inner) + 0.55 * inner**2
    rgba = np.zeros((size * size, 4))
    rgba[idx, :3] = np.clip(col, 0, 1); rgba[idx, 3] = 1
    im = Image.fromarray((rgba.reshape(size, size, 4) * 255).astype(np.uint8), "RGBA")
    # 2x supersampling for smooth edges
    im = im.convert("RGBa").resize((size // 2, size // 2), Image.LANCZOS).convert("RGBA")
    im.save(out or f"orb-{nm}.png")


if __name__ == "__main__":
    for n, l in h.GRID:
        render(n, l, size=900)
        print(h.name(n, l), flush=True)
