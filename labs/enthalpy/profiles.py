"""Curves for the figures: p-v traces of the two cycles and the RS-25 nozzle stations.

Same models and assumptions as cycles.py and rocket.py (air-standard cycles;
1-D shifting-equilibrium nozzle). Nothing here is a measurement.
"""
from scipy.optimize import brentq

import cycles
import rocket

N = 40
AREA_RATIOS = [1.5, 2.0, 3.0, 5.0, 8.0, 12.0, 20.0, 35.0, 50.0, 69.0]


def pv(kind, r, q=cycles.Q_IN):
    """(v/v1, p in bar) along each leg of the variable-property cycle."""
    g = cycles.air()
    v1, s1 = g.v, g.entropy_mass
    v2 = v1 / r

    def isentrope(s, va, vb):
        pts = []
        for i in range(N + 1):
            v = va * (vb / va) ** (i / N)
            g.SV = s, v
            pts.append([v / v1, g.P / 1e5])
        return pts

    comp = isentrope(s1, v1, v2)
    u2, h2, p2 = g.int_energy_mass, g.enthalpy_mass, g.P
    heat = []
    for i in range(N + 1):
        f = i / N
        if kind == "otto":
            g.UV = u2 + f * q, v2
        else:
            g.HP = h2 + f * q, p2
        heat.append([g.v / v1, g.P / 1e5])
    v3, s3 = g.v, g.entropy_mass
    exp = isentrope(s3, v3, v1)
    return dict(r=r, compression=comp, heat_addition=heat, expansion=exp)


def nozzle_stations(name="RS-25 (LOX/LH2)"):
    e = rocket.ENGINES[name]
    pc = e["pc_bar"] * 1e5
    g = rocket.chamber(e["fuel"], e["of"], pc)
    hc, s = g.enthalpy_mass, g.entropy_mass

    def flow(p):
        rocket.expand(g, s, p, True)
        return (2 * max(hc - g.enthalpy_mass, 0.0)) ** 0.5, g.density

    def row(station, area, p):
        u, _ = flow(p)
        return dict(station=station, area_ratio=area, p_bar=p / 1e5, T_K=g.T,
                    h_J_kg=g.enthalpy_mass, u_m_s=u,
                    enthalpy_drop_J_kg=hc - g.enthalpy_mass)

    p_t = rocket.nozzle(e["fuel"], e["of"], pc, e["eps"], "shifting")["p_throat_bar"] * 1e5
    u_t, rho_t = flow(p_t)
    flux_t = u_t * rho_t

    rows = [row("chamber", None, pc), row("throat", 1.0, p_t)]
    for area in AREA_RATIOS:
        def err(p, area=area):
            u, rho = flow(p)
            return flux_t / (rho * u) - area

        rows.append(row("nozzle", area, brentq(err, pc * 2e-5, 0.999 * p_t, xtol=1e-6)))
    return rows


def run():
    return dict(pv=dict(otto=pv("otto", cycles.R_OTTO), diesel=pv("diesel", cycles.R_DIESEL)),
                rs25_stations=nozzle_stations())
