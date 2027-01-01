"""Ideal rocket performance: HP equilibrium chamber + isentropic nozzle.

1-D, infinite-area combustor, no losses. "shifting" re-equilibrates at every
pressure; "frozen" keeps the chamber composition; "frozen_throat" keeps
equilibrium up to the throat and freezes after it.
"""
import cantera as ct
from scipy.optimize import brentq, minimize_scalar

from common import G0, gas, molar_mass

CAL = 4.184
# Reactant enthalpy (J/mol) and state. Cryogens: CEA propellant cards.
REACTANTS = {
    "H2(L)": dict(elem=dict(H=2), h=-2154.0 * CAL, T_K=20.27,
                  source="https://rocketcea.readthedocs.io/en/latest/std_examples.html"),
    "O2(L)": dict(elem=dict(O=2), h=-3102.0 * CAL, T_K=90.18,
                  source="https://rocketcea.readthedocs.io/en/latest/std_examples.html"),
    "CH4(L)": dict(elem=dict(C=1, H=4), h=-21390.0 * CAL, T_K=111.66,
                   source="https://rocketcea.readthedocs.io/en/latest/temperature_adjust.html"),
    "C12H26(L)": dict(elem=dict(C=12, H=26), h=-352.1e3, T_K=298.15,
                      source="https://webbook.nist.gov/cgi/cbook.cgi?ID=C112403&Mask=2FF"),
}

SPECIES = ["H2", "H", "O", "O2", "OH", "H2O", "HO2", "H2O2"]
CARBON = ["CO", "CO2", "HCO", "HCHO,formaldehy", "CH4", "CH3",
          "C2H2,acetylene", "C2H4", "COOH"]

ENGINES = {
    "RS-25 (LOX/LH2)": dict(
        fuel="H2(L)", of=6.03, pc_bar=2994 * 0.0689476, eps=69.0,
        isp_published_s=452.3, assumed=[],
        source="https://www.l3harris.com/sites/default/files/2024-07/l3harris-ar-rs-25-spec-sheet.pdf"),
    "Merlin 1D Vac (LOX/kerosene)": dict(
        fuel="C12H26(L)", of=2.36, pc_bar=97.0, eps=165.0,
        isp_published_s=348.0, assumed=["of"],
        source="https://en.wikipedia.org/wiki/SpaceX_Merlin"),
    "Raptor Vac, 2016 design target (LOX/CH4)": dict(
        fuel="CH4(L)", of=3.6, pc_bar=300.0, eps=200.0,
        isp_published_s=382.0, assumed=["pc_bar"],
        source="https://en.wikipedia.org/wiki/SpaceX_Raptor"),
}


def mixture_enthalpy(fuel, of):
    """J per kg of propellant."""
    f, o = REACTANTS[fuel], REACTANTS["O2(L)"]
    h_f = f["h"] / molar_mass(f["elem"]) * 1000
    h_o = o["h"] / molar_mass(o["elem"]) * 1000
    return (h_f + of * h_o) / (1 + of)


def chamber(fuel, of, pc):
    elem = REACTANTS[fuel]["elem"]
    has_c = "C" in elem
    g = gas(SPECIES + (CARBON if has_c else []))
    n_f = 1.0 / molar_mass(elem)
    n_o2 = of / molar_mass(dict(O=2))
    # any composition with the right element totals, used as a starting point
    start = {"O2": n_o2, "H2": n_f * elem["H"] / 2}
    if has_c:
        n_c = n_f * elem["C"]
        start["CO"] = n_c
        start["O2"] = n_o2 - n_c / 2
    g.TPX = 3000.0, pc, start
    g.equilibrate("TP")
    g.HP = mixture_enthalpy(fuel, of), pc
    g.equilibrate("HP")
    return g


def expand(g, s, p, shifting):
    g.SP = s, p
    if shifting:
        g.equilibrate("SP")
    return g


def nozzle(fuel, of, pc, eps, mode):
    g = chamber(fuel, of, pc)
    hc, s, Tc, Xc = g.enthalpy_mass, g.entropy_mass, g.T, g.X.copy()
    mw_c, gamma_frozen = g.mean_molecular_weight, g.cp_mass / g.cv_mass

    def flow(p, shifting):
        expand(g, s, p, shifting)
        u = (2 * max(hc - g.enthalpy_mass, 0.0)) ** 0.5
        return u, g.density

    def throat(shifting):
        res = minimize_scalar(
            lambda p: -flow(p, shifting)[0] * flow(p, shifting)[1],
            bounds=(0.4 * pc, 0.75 * pc), method="bounded",
            options=dict(xatol=pc * 1e-6))
        u, rho = flow(res.x, shifting)
        return res.x, u * rho

    g.X = Xc
    shift_throat = mode != "frozen"
    p_t, flux_t = throat(shift_throat)
    T_t = g.T
    shift_exit = mode == "shifting"
    if mode == "frozen_throat":
        expand(g, s, p_t, True)  # leaves the throat composition in g

    def area_error(p):
        u, rho = flow(p, shift_exit)
        return flux_t / (rho * u) - eps

    p_e = brentq(area_error, pc * 2e-5, 0.2 * pc, xtol=1e-6)
    u_e, rho_e = flow(p_e, shift_exit)
    c_eff = u_e + p_e / (rho_e * u_e)
    return dict(T_chamber_K=Tc, M_chamber_g_mol=mw_c,
                gamma_frozen_chamber=gamma_frozen,
                h_chamber_J_kg=hc, h_exit_J_kg=g.enthalpy_mass,
                p_throat_bar=p_t / 1e5, T_throat_K=T_t,
                p_exit_bar=p_e / 1e5, T_exit_K=g.T,
                u_exit_m_s=u_e, c_star_m_s=pc / flux_t,
                isp_vac_s=c_eff / G0)


MODES = ("shifting", "frozen_throat", "frozen")

# NASA CEA reference case, as printed in the RocketCEA documentation.
CEA_CASE = dict(fuel="H2(L)", of=6.0, pc_bar=1000 * 0.0689476, eps=40.0,
                T_chamber_K=3483.35, isp_vac_shifting_s=451.7,
                isp_vac_frozen_throat_s=436.7,
                source="https://rocketcea.readthedocs.io/en/latest/std_examples.html")


def performance(case):
    return {m: nozzle(case["fuel"], case["of"], case["pc_bar"] * 1e5,
                      case["eps"], m) for m in MODES}


def run():
    engines = {name: dict(inputs=e, **performance(e))
               for name, e in ENGINES.items()}
    cea = performance(CEA_CASE)
    return dict(reactants=REACTANTS, engines=engines,
                cea_check=dict(reference=CEA_CASE, computed=cea))
