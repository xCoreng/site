"""Constant-pressure heating of air in a piston: Q = dH = dU + p dV."""
from common import AIR, gas

MASS = 1.0e-3  # kg of air
P = 500e3  # Pa
T1, T2 = 600.0, 1800.0  # K


def run():
    g = gas(["O2", "N2"])
    states = []
    for T in (T1, T2):
        g.TPX = T, P, AIR
        states.append(dict(T_K=T, V_m3=MASS * g.v, h_J_kg=g.enthalpy_mass,
                           u_J_kg=g.int_energy_mass, pv_J_kg=P * g.v))
    a, b = states
    dH = MASS * (b["h_J_kg"] - a["h_J_kg"])
    dU = MASS * (b["u_J_kg"] - a["u_J_kg"])
    W = P * (b["V_m3"] - a["V_m3"])
    return dict(mass_kg=MASS, p_Pa=P, state1=a, state2=b, Q_J=dH, dH_J=dH,
                dU_J=dU, p_dV_J=W, closure_error_J=dH - dU - W,
                note="h is on the NASA basis (elements at 298.15 K = 0); "
                     "only differences are physical. Composition frozen.")
