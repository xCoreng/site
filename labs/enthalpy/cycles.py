"""Air-standard Otto and Diesel cycles and an ideal turbocharger turbine.

Variable-property model: NASA cp(T), frozen composition, no losses.
Textbook model: constant gamma = 1.4.
"""
from common import AIR, P_REF, T_REF, gas

T1, P1 = 300.0, 100e3
Q_IN = 1.8e6  # J/kg of air, same in both models
R_OTTO, R_DIESEL = 10.0, 18.0
GAMMA = 1.4


def air():
    g = gas(["O2", "N2"])
    g.TPX = T1, P1, AIR
    return g


def cycle(kind, r, q=Q_IN):
    """Variable-property Otto or Diesel cycle."""
    g = air()
    s1, u1, v1 = g.entropy_mass, g.int_energy_mass, g.v
    g.SV = s1, v1 / r
    T2, u2, h2, p2 = g.T, g.int_energy_mass, g.enthalpy_mass, g.P
    if kind == "otto":
        g.UV = u2 + q, v1 / r
    else:
        g.HP = h2 + q, p2
    T3, p3, v3, s3 = g.T, g.P, g.v, g.entropy_mass
    g.SV = s3, v1
    T4, p4, h4 = g.T, g.P, g.enthalpy_mass
    eta = 1 - (g.int_energy_mass - u1) / q
    return dict(r=r, T2_K=T2, T3_K=T3, T4_K=T4, p3_bar=p3 / 1e5,
                p4_bar=p4 / 1e5, h4_J_kg=h4, cutoff_ratio=v3 / (v1 / r),
                efficiency=eta)


def textbook(kind, r, q=Q_IN):
    """Constant-gamma closed-form efficiency."""
    g = air()
    cp = GAMMA / (GAMMA - 1) * 8314.462618 / g.mean_molecular_weight
    T2 = T1 * r ** (GAMMA - 1)
    if kind == "otto":
        return dict(r=r, T3_K=T2 + q / (cp / GAMMA),
                    efficiency=1 - r ** (1 - GAMMA))
    T3 = T2 + q / cp
    rc = T3 / T2
    eta = 1 - r ** (1 - GAMMA) * (rc ** GAMMA - 1) / (GAMMA * (rc - 1))
    return dict(r=r, T3_K=T3, cutoff_ratio=rc, efficiency=eta)


# Turbocharger assumptions
T_EXH, P_EXH, P_OUT = 900.0, 250e3, 105e3
BOOST_P = 200e3
PHI_EXH = 0.65


def turbo():
    """Ideal (isentropic) turbine on lean iso-octane-like exhaust."""
    fuel = "C8H18,isooctane"
    g = gas(["N2", "O2", "CO2", "H2O", fuel])
    g.set_equivalence_ratio(PHI_EXH, fuel, AIR)
    y_fuel = g[fuel].Y[0]
    far = y_fuel / (1 - y_fuel)
    # complete lean combustion products
    n_f = g[fuel].X[0]
    n_o2, n_n2 = g["O2"].X[0], g["N2"].X[0]
    g.TPX = T_EXH, P_EXH, {"CO2": 8 * n_f, "H2O": 9 * n_f,
                           "O2": n_o2 - 12.5 * n_f, "N2": n_n2}
    h3, s3 = g.enthalpy_mass, g.entropy_mass
    cp, cv = g.cp_mass, g.cv_mass
    g.SP = s3, P_OUT
    h4, T4 = g.enthalpy_mass, g.T
    w_t = h3 - h4
    a = air()
    a.TP = T_REF, P1  # compressor inlet, 1 bar
    h1, s1 = a.enthalpy_mass, a.entropy_mass
    a.SP = s1, BOOST_P
    w_c = a.enthalpy_mass - h1
    k = cp / cv
    return dict(T3_K=T_EXH, p3_bar=P_EXH / 1e5, p4_bar=P_OUT / 1e5,
                phi=PHI_EXH, fuel_air_ratio=far, T4s_K=T4,
                turbine_work_J_kg_exhaust=w_t,
                turbine_work_J_kg_exhaust_const_gamma_1p4=(
                    1.4 / 0.4 * 8314.462618 / g.mean_molecular_weight * T_EXH
                    * (1 - (P_OUT / P_EXH) ** (0.4 / 1.4))),
                gamma_at_inlet=k,
                boost_bar=BOOST_P / 1e5, compressor_work_J_kg_air=w_c,
                turbine_work_J_kg_air=w_t * (1 + far),
                surplus_ratio=w_t * (1 + far) / w_c)


def run():
    out = {}
    for kind, r in (("otto", R_OTTO), ("diesel", R_DIESEL)):
        out[kind] = dict(variable=cycle(kind, r), constant_gamma=textbook(kind, r))
    ratios = {"otto": [6, 8, 10, 12, 14], "diesel": [14, 16, 18, 20, 22]}
    out["sweep"] = {k: [dict(r=r, variable=cycle(k, r)["efficiency"],
                             constant_gamma=textbook(k, r)["efficiency"])
                        for r in rs] for k, rs in ratios.items()}
    out["q_in_J_kg_air"] = Q_IN
    out["turbocharger"] = turbo()
    return out
