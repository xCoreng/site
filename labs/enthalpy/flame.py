"""Adiabatic flame temperature in air: constant pressure (HP) vs volume (UV)."""
from common import AIR, P_REF, PRODUCTS, T_REF, gas

FUELS = {"iso-octane": "C8H18,isooctane", "ethanol": "C2H5OH"}
PHI = [round(0.6 + 0.05 * i, 2) for i in range(21)]  # 0.6 .. 1.6


def flame(fuel, phi, mode):
    g = gas(PRODUCTS + [FUELS[fuel]])
    g.TP = T_REF, P_REF
    g.set_equivalence_ratio(phi, FUELS[fuel], AIR)
    g.equilibrate(mode)  # "HP" or "UV"
    return g.T, g.P


def run():
    out = {}
    for fuel in FUELS:
        rows = []
        for phi in PHI:
            t_p, _ = flame(fuel, phi, "HP")
            t_v, p_v = flame(fuel, phi, "UV")
            rows.append(dict(phi=phi, T_const_p_K=t_p, T_const_v_K=t_v,
                             p_const_v_bar=p_v / 1e5))
        out[fuel] = dict(
            curve=rows,
            at_phi_1=next(r for r in rows if r["phi"] == 1.0),
            peak_const_p=max(rows, key=lambda r: r["T_const_p_K"]),
            peak_const_v=max(rows, key=lambda r: r["T_const_v_K"]))
    return out
