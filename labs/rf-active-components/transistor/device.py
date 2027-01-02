"""Generic Si/SiGe RF NPN. NOT a real part: values are chosen to be typical of a ~20 GHz fT discrete device."""
import numpy as np
from scipy.optimize import least_squares
from mna import K_B, Q_E

P = dict(IS=2e-16, BF=100.0, BR=5.0, VAF=30.0, IKF=0.08, EG=1.11, XTI=3.0, XTB=1.5,
         RB=12.0, RE=0.5, RC=4.0,
         CJE=0.45e-12, TF=6e-12, CJC=0.12e-12, CCS=0.08e-12,
         LB=0.5e-9, LE=0.20e-9, LC=0.5e-9, CBEP=0.08e-12, CCEP=0.08e-12, CBCP=0.015e-12)
T0 = 300.15

BIAS = dict(VCC=3.3, R1=3600.0, R2=2700.0, RE=130.0, RC=150.0, RFEED=1000.0)


def vt(T):
    return K_B * T / Q_E


def temp_params(p, T):
    r = T / T0
    IS = p["IS"] * r ** p["XTI"] * np.exp(p["EG"] / vt(T) * (r - 1))
    return IS, p["BF"] * r ** p["XTB"], p["BR"] * r ** p["XTB"]


def currents(vbe, vbc, T, p=P):
    """SPICE Gummel-Poon DC core (no leakage diodes). Returns IC, IB."""
    IS, bf, br = temp_params(p, T)
    v = vt(T)
    ibe = IS * np.expm1(np.minimum(vbe / v, 80))
    ibc = IS * np.expm1(np.minimum(vbc / v, 80))
    q1 = 1 / (1 - vbc / p["VAF"])
    q2 = ibe / p["IKF"]
    qb = q1 / 2 * (1 + np.sqrt(1 + 4 * q2))
    return (ibe - ibc) / qb - ibc / br, ibe / bf + ibc / br


def dc_solve(T=T0, p=P, b=BIAS):
    """Unknowns: external base, collector, emitter voltages and internal vbe, vbc."""
    def F(x):
        vb, vc, ve, vbe, vbc = x
        ic, ib = currents(vbe, vbc, T, p)
        ie = ic + ib
        vbi = ve + ie * p["RE"] + vbe
        vth = b["VCC"] * b["R2"] / (b["R1"] + b["R2"])
        rth = b["R1"] * b["R2"] / (b["R1"] + b["R2"])
        return [(vth - ib * (rth + b["RFEED"]) - vb) ,
                (vb - ib * p["RB"] - vbi),
                (b["VCC"] - ic * b["RC"] - vc),
                (ie * b["RE"] - ve),
                (vbi - vbc - (vc - ic * p["RC"]))]
    sol = least_squares(F, [1.3, 2.5, 0.5, 0.8, -1.2], xtol=1e-15, ftol=1e-15, gtol=1e-15)
    vb, vc, ve, vbe, vbc = sol.x
    ic, ib = currents(vbe, vbc, T, p)
    assert max(abs(np.array(F(sol.x)))) < 1e-7
    i_r1 = (b["VCC"] - (vb + ib * b["RFEED"])) / b["R1"]        # divider current from the supply
    return dict(VB=vb, VC=vc, VE=ve, VBE=vbe, VBC=vbc, VCE=vc - ve, IC=ic, IB=ib, ICC=ic + i_r1, T=T)


def small_signal(dc, p=P):
    """Numerical linearisation of the DC core at the operating point."""
    T, vbe, vbc, h = dc["T"], dc["VBE"], dc["VBC"], 1e-6
    vce = vbe - vbc
    f = lambda a, c: np.array(currents(a, a - c, T, p))
    d_be = (f(vbe + h, vce) - f(vbe - h, vce)) / (2 * h)
    d_ce = (f(vbe, vce + h) - f(vbe, vce - h)) / (2 * h)
    gm, gpi, go, gmu = d_be[0], d_be[1], d_ce[0], d_ce[1]
    return dict(gm=gm, rpi=1 / gpi, ro=1 / go, gmu=max(-gmu, 0.0),
                cpi=p["CJE"] + p["TF"] * gm, cmu=p["CJC"], ccs=p["CCS"],
                beta_ac=gm / gpi, IC=dc["IC"], IB=dc["IB"])


def add_bjt(net, b, c, e, ss, p=P, package=True, extrinsic=True):
    """Hybrid-pi between external nodes b, c, e. Returns internal nodes."""
    if package:
        bx, cx, ex = net.node(), net.node(), net.node()
        net.Lw(b, bx, p["LB"]); net.Lw(c, cx, p["LC"]); net.Lw(e, ex, p["LE"])
        net.C(b, e, p["CBEP"]); net.C(c, e, p["CCEP"]); net.C(b, c, p["CBCP"])
    else:
        bx, cx, ex = b, c, e
    bi = net.node(); net.R(bx, bi, p["RB"])
    if extrinsic:
        ci, ei = net.node(), net.node()
        net.R(cx, ci, p["RC"]); net.R(ex, ei, p["RE"])
        net.C(ci, "0", ss["ccs"])
    else:
        ci, ei = cx, ex
    net.R(bi, ei, ss["rpi"], noisy=False)
    net.C(bi, ei, ss["cpi"])
    net.C(bi, ci, ss["cmu"])
    net.R(ci, ei, ss["ro"], noisy=False)
    net.G(ci, ei, bi, ei, ss["gm"])
    net.noise += [(bi, ei, 2 * Q_E * ss["IB"]), (ci, ei, 2 * Q_E * ss["IC"])]
    return bi, ci, ei
