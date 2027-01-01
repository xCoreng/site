"""Numerical experiments. Every number quoted in the article comes from results.json."""
import json

import numpy as np
from scipy.integrate import simpson
from scipy.linalg import eigh_tridiagonal

import hydrogen as h


def r_grid(n, points=20001):
    return np.linspace(0.0, 12 * n * n + 20, points)


def orthonormality():
    """Largest deviation from the identity of the radial overlap matrix, per l."""
    r = r_grid(4, 40001)
    worst = 0.0
    for l in range(4):
        fs = [h.radial(n, l, r) for n in range(l + 1, 5)]
        for i, a in enumerate(fs):
            for j, b in enumerate(fs):
                worst = max(worst, abs(simpson(a * b * r * r, x=r) - (i == j)))
    th = np.linspace(0, np.pi, 4001)
    ang = 0.0
    for m in range(4):
        fs = [h.angular_real(l, m, th) for l in range(m, 4)]
        w = 2 * np.pi if m == 0 else np.pi  # phi integral of 1 or cos^2
        for i, a in enumerate(fs):
            for j, b in enumerate(fs):
                ang = max(ang, abs(w * simpson(a * b * np.sin(th), x=th) - (i == j)))
    return {"radial_max_error": float(worst), "angular_max_error": float(ang)}


def fd_eigenvalues(l, count, rmax=120.0, step=0.01):
    """Solve -u''/2 + [l(l+1)/2r^2 - 1/r] u = E u by second order finite differences."""
    r = np.arange(step, rmax, step)
    d = 1.0 / step**2 + l * (l + 1) / (2 * r * r) - 1.0 / r
    e = np.full(r.size - 1, -0.5 / step**2)
    return eigh_tridiagonal(d, e, select="i", select_range=(0, count - 1))[0]


def eigen_table():
    rows = []
    for l in range(4):
        for k, e in enumerate(fd_eigenvalues(l, 4 - l)):
            n = l + 1 + k
            exact = h.energy(n)
            rows.append({"orbital": h.name(n, l), "numeric": float(e), "exact": exact,
                         "rel_error": float(abs(e - exact) / abs(exact))})
    return rows


def convergence():
    return [{"step": s, "E1s": float(fd_eigenvalues(0, 1, step=s)[0])} for s in (0.08, 0.04, 0.02, 0.01, 0.005)]


def sign_changes(v):
    v = v[np.abs(v) > 1e-12 * np.abs(v).max()]
    return int(np.sum(np.sign(v[1:]) != np.sign(v[:-1])))


def node_table():
    th = np.linspace(1e-6, np.pi - 1e-6, 20000)
    rows = []
    for n, l in h.GRID:
        r = r_grid(n)[1:]
        r = r[r < 4 * n * n + 10]  # outside this the function only decays
        rad, ang = sign_changes(h.radial(n, l, r)), sign_changes(h.angular_real(l, 0, th))
        rows.append({"orbital": h.name(n, l), "radial": rad, "angular": ang, "total": rad + ang})
    return rows


def angular_node_degrees():
    out = {}
    th = np.linspace(1e-6, np.pi - 1e-6, 200001)
    for l in range(1, 4):
        v = h.angular_real(l, 0, th)
        idx = np.where(np.sign(v[1:]) != np.sign(v[:-1]))[0]
        out[h.LETTERS[l]] = [round(float(np.degrees(th[i])), 2) for i in idx]
    return out


def extent(n, l, fraction=0.90, nr=6000, nth=721):
    """Two readings of '90 percent surface' for the m = 0 orbital.

    iso_max_radius: farthest point of the |psi|^2 level set that encloses `fraction`.
    sphere_radius: radius of the sphere holding `fraction` of the radial probability.
    """
    rmax = 4 * n * n + 20
    dr, dth = rmax / nr, np.pi / nth
    r = (np.arange(nr) + 0.5) * dr
    th = (np.arange(nth) + 0.5) * dth
    R, T = np.meshgrid(r, th, indexing="ij")
    dens = (h.radial(n, l, R) * h.angular_real(l, 0, T)) ** 2
    mass = dens * 2 * np.pi * R**2 * np.sin(T) * dr * dth
    order = np.argsort(dens, axis=None)[::-1]
    cum = np.cumsum(mass.ravel()[order])
    level = dens.ravel()[order][np.searchsorted(cum, fraction)]
    iso = float(R[dens >= level].max())
    radial_cum = np.cumsum(mass.sum(axis=1))
    sphere = float(r[np.searchsorted(radial_cum, fraction)])
    return {"orbital": h.name(n, l), "iso_level": float(level), "iso_max_radius": iso,
            "sphere_radius": sphere, "total_probability": float(cum[-1])}


def radial_facts():
    rows = []
    for n, l in h.GRID:
        r = r_grid(n, 200001)
        p = (r * h.radial(n, l, r)) ** 2
        rows.append({"orbital": h.name(n, l), "most_probable_r": float(r[p.argmax()]),
                     "mean_r_numeric": float(simpson(p * r, x=r)), "mean_r_formula": h.mean_radius(n, l)})
    r = r_grid(1, 200001)
    p = (r * h.radial(1, 0, r)) ** 2
    inside = float(simpson(p[r <= 1.0], x=r[r <= 1.0]))
    return {"table": rows, "P_1s_inside_a0": inside}


def monte_carlo(n=4, l=2, samples=200000, seed=7):
    """Inverse transform sampling of r, compared with the analytic mean radius."""
    rng = np.random.default_rng(seed)
    r = r_grid(n, 200001)
    cdf = np.cumsum((r * h.radial(n, l, r)) ** 2)
    cdf /= cdf[-1]
    s = np.interp(rng.random(samples), cdf, r)
    return {"orbital": h.name(n, l), "samples": samples, "seed": seed, "mean_r": float(s.mean()),
            "std_error": float(s.std(ddof=1) / np.sqrt(samples)), "exact": h.mean_radius(n, l)}


def energies():
    return [{"n": n, "eV_infinite_mass": h.energy_ev(n), "eV_reduced_mass": h.energy_ev(n, True),
             "states_without_spin": n * n} for n in range(1, 5)]


def run():
    return {
        "orthonormality": orthonormality(),
        "eigenvalues": eigen_table(),
        "convergence": convergence(),
        "nodes": node_table(),
        "angular_node_degrees": angular_node_degrees(),
        "extent90": [extent(n, l) for n, l in h.GRID],
        "radial": radial_facts(),
        "monte_carlo": monte_carlo(),
        "energies": energies(),
    }


if __name__ == "__main__":
    res = run()
    with open("results.json", "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))
