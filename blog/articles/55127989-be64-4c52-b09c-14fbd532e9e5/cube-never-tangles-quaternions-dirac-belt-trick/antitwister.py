"""The anti-twister motion in closed form, with checks of every claim in the article.

Units: radii in units of the hub radius; phi is the cube's rotation angle.
Quaternions are (w, x, y, z).
"""
import numpy as np

R0, R1 = 1.0, 4.0          # hub sphere radius and anchor sphere radius


def qmul(a, b):
    aw, av = a[..., :1], a[..., 1:]
    bw, bv = b[..., :1], b[..., 1:]
    w = aw * bw - np.sum(av * bv, axis=-1, keepdims=True)
    v = aw * bv + bw * av + np.cross(av, bv)
    return np.concatenate([w, v], axis=-1)


def qconj(q):
    return q * np.array([1.0, -1.0, -1.0, -1.0])


def gamma(r, smooth=True):
    """Layer angle: pi/2 on the hub, 0 on the anchors."""
    u = np.clip((np.asarray(r, float) - R0) / (R1 - R0), 0.0, 1.0)
    if smooth:
        u = u * u * (3.0 - 2.0 * u)
    return 0.5 * np.pi * (1.0 - u)


def q_layer(g, phi):
    """q = n(g, phi/2) * conj(n(g, 0))."""
    g, phi = np.broadcast_arrays(np.asarray(g, float), np.asarray(phi, float))
    psi, s, c = phi / 2.0, np.sin(g), np.cos(g)
    n = np.stack([0 * s, s * np.cos(psi), s * np.sin(psi), c], axis=-1)
    n0 = np.stack([0 * s, s, 0 * s, c], axis=-1)
    return qmul(n, qconj(n0))


def rotate(q, x):
    v = np.concatenate([np.zeros(x.shape[:-1] + (1,)), x], axis=-1)
    return qmul(qmul(q, v), qconj(q))[..., 1:]


def motion(x, phi, smooth=True):
    r = np.linalg.norm(x, axis=-1)
    return rotate(q_layer(gamma(r, smooth), phi), x)


def omega(g, phi, w=1.0):
    """Closed-form angular velocity of a layer when phi = w t."""
    psi, s, c = phi / 2.0, np.sin(g), np.cos(g)
    return w * np.array([-s * c * np.cos(psi), -s * c * np.sin(psi), s * s])


AXES = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)


def checks():
    rng = np.random.default_rng(2027)
    g = rng.uniform(0, np.pi / 2, 100_000)
    phi = rng.uniform(-20, 20, 100_000)
    q = q_layer(g, phi)
    print("max | |q|-1 |:", np.abs(np.linalg.norm(q, axis=1) - 1).max())

    # closed form of the components
    psi = phi / 2
    s, c = np.sin(g), np.cos(g)
    cf = np.stack([c**2 + s**2 * np.cos(psi), -s * c * np.sin(psi),
                   -s * c * (1 - np.cos(psi)), s**2 * np.sin(psi)], axis=1)
    print("closed form error:", np.abs(cf - q).max())

    hub = np.stack([np.cos(psi), 0 * psi, 0 * psi, np.sin(psi)], axis=1)
    print("hub is a spin about z:", np.abs(q_layer(np.full_like(phi, np.pi / 2), phi) - hub).max())
    print("anchor is identity:", np.abs(q_layer(0 * phi, phi) - [1, 0, 0, 0]).max())

    x = rng.normal(size=(20_000, 3))
    x *= (rng.uniform(R0, R1, 20_000) / np.linalg.norm(x, axis=1))[:, None]
    for k in (1, 2):
        d = np.abs(motion(x, 2 * np.pi * k) - x).max()
        print(f"max displacement after {k} turn(s): {d:.3e}")

    # Jacobian determinant by central differences
    h, dets = 1e-6, []
    for p, f in zip(x[:2000], rng.uniform(0, 4 * np.pi, 2000)):
        J = np.column_stack([(motion(p + h * e, f) - motion(p - h * e, f)) / (2 * h)
                             for e in np.eye(3)])
        dets.append(np.linalg.det(J))
    print("det J range:", min(dets), max(dets))

    # angular velocity against finite differences
    err = 0.0
    for gg, f in zip(g[:2000], phi[:2000]):
        a, b = q_layer(gg, f + h), q_layer(gg, f - h)
        num = 2 * qmul((a - b) / (2 * h), qconj(q_layer(gg, f)))
        err = max(err, np.abs(num[1:] - omega(gg, f)).max(), abs(num[0]))
    print("angular velocity error:", err)

    # radial twist density |2 dq/dg conj(q)| = 4 |sin(phi/4)|
    a, b = q_layer(g + h, phi), q_layer(g - h, phi)
    k = 2 * qmul((a - b) / (2 * h), qconj(q))
    print("twist density error:", np.abs(np.linalg.norm(k[:, 1:], axis=1)
                                          - 4 * np.abs(np.sin(phi / 4))).max())


def ribbon(axis, r, across, half_width=0.18):
    """Rest position of a flat ribbon running radially along axis."""
    e = AXES[axis]
    w = np.roll(np.abs(e), 1)
    return (r[:, None, None] * e[None, None, :]
            + across[None, :, None] * half_width * w[None, None, :]).reshape(-1, 3)


def collision_test(frames=720):
    r = np.linspace(1.05, R1, 160)
    across = np.linspace(-1, 1, 7)
    ribbons = [ribbon(i, r, across) for i in range(6)]
    rest = min(_mindist(ribbons[i], ribbons[j]) for i in range(6) for j in range(i + 1, 6))
    worst = np.inf
    for phi in np.linspace(0, 4 * np.pi, frames, endpoint=False):
        moved = [motion(p, phi) for p in ribbons]
        for i in range(6):
            for j in range(i + 1, 6):
                worst = min(worst, _mindist(moved[i], moved[j]))
    print(f"ribbon separation: at rest {rest:.4f}, minimum over a period {worst:.4f}")


def _mindist(a, b):
    d2 = (a * a).sum(1)[:, None] + (b * b).sum(1)[None, :] - 2 * a @ b.T
    return float(np.sqrt(max(d2.min(), 0.0)))


def stretch_and_energy():
    r = np.linspace(R0, R1, 20001)
    for turns in (0.25, 0.5, 1.0, 1.5, 2.0):
        phi = 2 * np.pi * turns
        lengths = []
        for e in AXES:
            p = motion(r[:, None] * e, phi)
            lengths.append(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / (R1 - R0))
        print(f"turns {turns}: length ratio of centre lines min {min(lengths):.3f} max {max(lengths):.3f}")
    # energy of the linear profile, E = (C/2) int |kappa|^2 dr, C = 1
    L = R1 - R0
    for phi in (np.pi, 2 * np.pi, 3 * np.pi):
        g = gamma(r, smooth=False)
        a, b = q_layer(g[:-1], phi), q_layer(g[1:], phi)
        d = qmul(b, qconj(a))
        ang = 2 * np.arccos(np.clip(np.abs(d[:, 0]), -1, 1))
        E = 0.5 * np.sum((ang / np.diff(r)) ** 2 * np.diff(r))
        print(f"phi/pi={phi/np.pi:.0f}: energy numeric {E:.5f}, formula {2*np.pi**2*np.sin(phi/4)**2/L:.5f}")


def log_profile():
    """Profile with r*|dgamma/dr| constant: the smallest worst-case stretch."""
    for R in (4.0, 10.0, 100.0):
        r = np.geomspace(R0, R, 200001)
        g = 0.5 * np.pi * np.log(R / r) / np.log(R / R0)
        d = np.array([1.0, 0.0, 0.0])          # at right angles to the twist axis at one turn
        worst = 0.0
        for phi in np.linspace(0, 4 * np.pi, 81):
            p = rotate(q_layer(g, phi), r[:, None] * d)
            worst = max(worst, (np.linalg.norm(np.diff(p, axis=0), axis=1) / np.diff(r)).max())
        bound = np.sqrt(1 + (2 * np.pi / np.log(R / R0)) ** 2)
        print(f"log profile, R1/R0={R:g}: worst stretch of one strand {worst:.4f}, bound {bound:.4f}")


def worst_stretch():
    """Largest local stretch factor (top singular value of the Jacobian), smoothstep profile."""
    r = np.linspace(R0, R1, 3001)
    u = (r - R0) / (R1 - R0)
    dg = 0.5 * np.pi * 6 * u * (1 - u) / (R1 - R0)
    k = (r * 4 * dg).max()
    print(f"smoothstep profile at one turn: max r*|kappa| = {k:.3f}, radial stretch {np.sqrt(1 + k*k):.3f}, worst local stretch {k/2 + np.sqrt(1 + k*k/4):.3f}")


def spinor():
    sz = np.diag([1, -1])
    for turns in (1, 2):
        U = np.cos(np.pi * turns) * np.eye(2) - 1j * np.sin(np.pi * turns) * sz
        print(f"U after {turns} turn(s):", np.round(np.diag(U).real, 12))


if __name__ == "__main__":
    checks()
    collision_test()
    stretch_and_energy()
    log_profile()
    worst_stretch()
    spinor()
