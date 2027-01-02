"""Reproducible SIMULATION of a 915 MHz small-signal stage. Nothing here was built or measured.
Writes results.json. Run: python3 lab.py"""
import json, platform, sys
import numpy as np, scipy
from scipy.optimize import brentq, minimize
import amp, device as d, twoport as tp
from mna import Net, K_B, Q_E

F0 = amp.F0
db = lambda x: float(20 * np.log10(abs(x)))
db10 = lambda x: float(10 * np.log10(x))
cx = lambda z: [float(np.real(z)), float(np.imag(z))]
R = {}
P = d.P
dc, ss = amp.nominal_ss()


def err(closed, num):
    return dict(closed=float(closed), mna=float(num), error_pct=float(100 * (closed - num) / num))


# ---------------- 1. DC bias over temperature and beta ----------------
R["bias"] = dict(parts=d.BIAS, nominal=dc, small_signal=ss)
R["bias_vs_temperature_beta"] = []
for tc in (-40, 0, 27, 60, 85):
    for bf in (60, 100, 140):
        s = d.dc_solve(tc + 273.15, dict(P, BF=bf))
        g = d.small_signal(s, dict(P, BF=bf))
        R["bias_vs_temperature_beta"].append(dict(T_C=tc, BF=bf, IC_mA=s["IC"] * 1e3, ICC_mA=s["ICC"] * 1e3, VCE=s["VCE"], gm_mS=g["gm"] * 1e3))


# ---------------- device alone: three levels of parasitics ----------------
def device_net(level, s=ss, p=P):
    n = Net()
    if level == "intrinsic":      # rbb + rpi, cpi, cmu, ro, gm
        d.add_bjt(n, "b", "c", "0", s, p, package=False, extrinsic=False)
    elif level == "chip":         # + re, rc, ccs
        d.add_bjt(n, "b", "c", "0", s, p, package=False)
    else:                         # + bond leads and pad capacitances
        d.add_bjt(n, "b", "c", "0", s, p)
    n.port("p1", "b"); n.port("p2", "c")
    return n


gm, cpi, cmu, rbb = ss["gm"], ss["cpi"], ss["cmu"], P["RB"]
fT_simple = gm / (2 * np.pi * (cpi + cmu))
fT_rerc = 1 / (2 * np.pi * ((cpi + cmu) / gm + (P["RE"] + P["RC"]) * cmu))
fmax_simple = np.sqrt(fT_simple / (8 * np.pi * rbb * cmu))
cmp_ = {}
cmp_["gm_IC_over_VT_S"] = err(dc["IC"] / d.vt(d.T0), gm)
q2 = d.temp_params(P, d.T0)[0] * np.expm1(dc["VBE"] / d.vt(d.T0)) / P["IKF"]
sq = np.sqrt(1 + 4 * q2)
cmp_["gm_with_high_injection_S"] = err(dc["IC"] / d.vt(d.T0) * (1 - 2 * q2 / (sq * (1 + sq))), gm)
R["device"] = {}
for lv in ("intrinsic", "chip", "package"):
    n = device_net(lv)
    ft = brentq(lambda f: abs(tp.h21(n.s_params(f))) - 1, 1e9, 2e11)
    fm = brentq(lambda f: tp.mason_u(n.s_params(f)) - 1, 2e9, 4e11)
    S = n.s_params(F0)
    Y = tp.s2y(S)
    R["device"][lv] = dict(fT_GHz=ft / 1e9, fmax_U_GHz=fm / 1e9,
                           S=[[cx(S[i, j]) for j in range(2)] for i in range(2)],
                           Y_S=[[cx(Y[i, j]) for j in range(2)] for i in range(2)],
                           K=float(tp.rollett_k(S)), mu=float(tp.mu(S)), MSG_dB=db10(tp.msg(S)),
                           MAG_dB=db10(tp.mag(S)), U_dB=db10(tp.mason_u(S)))
    cmp_["fT_%s_gm_over_2piC_Hz" % lv] = err(fT_simple, ft)
    cmp_["fmax_%s_sqrt_Hz" % lv] = err(fmax_simple, fm)
    if lv != "intrinsic":
        cmp_["fT_%s_with_re_rc_Hz" % lv] = err(fT_rerc, ft)
    cmp_["U_915MHz_%s_(fmax/f)^2_dB" % lv] = dict(closed=db10((fmax_simple / F0) ** 2), mna=db10(tp.mason_u(S)),
                                                   error_dB=db10((fmax_simple / F0) ** 2) - db10(tp.mason_u(S)))

# ---------------- Miller effect (intrinsic, resistive load) ----------------
R["miller"] = []
for RL in (50.0, 200.0, 500.0):
    RLp = 1 / (1 / RL + 1 / ss["ro"])
    Cin_c = cpi + cmu * (1 + gm * RLp)
    Rs = 50.0
    Rp = 1 / (1 / (Rs + rbb) + 1 / ss["rpi"])

    def solve(f, RL=RL):
        w = 2j * np.pi * f
        # nodes B', C ; source Vs=1 behind Rs+rbb
        Y = np.array([[1 / (Rs + rbb) + 1 / ss["rpi"] + w * (cpi + cmu), -w * cmu],
                      [gm - w * cmu, 1 / RLp + w * cmu]])
        v = np.linalg.solve(Y, [1 / (Rs + rbb), 0])
        yin = (1 / (Rs + rbb)) * (1 - v[0]) / v[0] - 0
        return v, yin

    v, yin = solve(1e8)
    cin_num = yin.imag / (2 * np.pi * 1e8)
    a0 = abs(solve(1e3)[0][1])
    f3 = brentq(lambda f: abs(solve(f)[0][1]) - a0 / np.sqrt(2), 1e6, 2e10)
    R["miller"].append(dict(RL=RL, Av_mid=-gm * RLp, Cin_pF=err(Cin_c * 1e12, cin_num * 1e12),
                            f3dB_MHz=err(1 / (2 * np.pi * Rp * Cin_c) / 1e6, f3 / 1e6)))

# ---------------- stabilised stage and matching ----------------
stg = amp.stage_net(ss)
S = stg.s_params(F0)
raw = amp.stage_net(ss, dict(amp.STAGE, RSER=0.0, RPAR=None, RFB=None))
Sr = raw.s_params(F0)


def pack(S):
    D = tp.delta(S)
    o = dict(S=[[cx(S[i, j]) for j in range(2)] for i in range(2)], K=float(tp.rollett_k(S)), mu=float(tp.mu(S)),
             delta_mag=float(abs(D)), MSG_dB=db10(tp.msg(S)), MAG_dB=db10(tp.mag(S)))
    for name, f in (("source_circle", tp.source_circle), ("load_circle", tp.load_circle)):
        c, r = f(S)
        o[name] = dict(center=cx(c), radius=float(r))
    return o


R["stage_unstabilised_915"] = pack(Sr)
R["stage_stabilised_915"] = pack(S)
R["stability_circles_vs_f"] = {}
for f in (1e8, 3e8, 5e8, 915e6, 2e9):
    R["stability_circles_vs_f"]["%d_MHz" % (f / 1e6)] = dict(unstabilised=pack(raw.s_params(f)), stabilised=pack(stg.s_params(f)))

gs, gl = tp.sim_match(S)
zs, zl = 50 * (1 + gs) / (1 - gs), 50 * (1 + gl) / (1 - gl)
g_mna = stg.transducer_gain(F0, zs, zl)
S11u, S22u = abs(S[0, 0]), abs(S[1, 1])
GTU = abs(S[1, 0]) ** 2 / ((1 - S11u ** 2) * (1 - S22u ** 2))
u = abs(S[0, 1] * S[1, 0]) * S11u * S22u / ((1 - S11u ** 2) * (1 - S22u ** 2))
cmp_["MAG_formula_vs_MNA_conjugate_match_dB"] = dict(closed=db10(tp.mag(S)), mna=db10(g_mna), error_dB=db10(tp.mag(S)) - db10(g_mna))
cmp_["unilateral_GTUmax_vs_MAG_dB"] = dict(closed=db10(GTU), mna=db10(g_mna), error_dB=db10(GTU) - db10(g_mna),
                                           u=float(u), bound_dB=[db10(1 / (1 + u) ** 2), db10(1 / (1 - u) ** 2)])
R["simultaneous_match"] = dict(gamma_ms=cx(gs), gamma_ml=cx(gl), Zs_ohm=cx(zs), Zl_ohm=cx(zl),
                               gt_mna_dB=db10(g_mna), NF_dB=float(stg.noise_figure(F0, zs=zs)))

a = amp.amplifier(ss, amp.MATCH_IN, amp.MATCH_OUT)
Sa = a.s_params(F0)
R["amplifier_915"] = dict(pack(Sa), S21_dB=db(Sa[1, 0]), S11_dB=db(Sa[0, 0]), S22_dB=db(Sa[1, 1]),
                          S12_dB=db(Sa[0, 1]), NF_dB=float(a.noise_figure(F0)), match_in=amp.MATCH_IN, match_out=amp.MATCH_OUT)
cmp_["matched_gain_MAG_ideal_vs_E24_network_dB"] = dict(closed=db10(tp.mag(S)), mna=db(Sa[1, 0]), error_dB=db10(tp.mag(S)) - db(Sa[1, 0]))

# minimum NF of the stabilised stage over source impedance
r = minimize(lambda x: stg.noise_figure(F0, zs=np.exp(x[0]) + 1j * x[1]), [np.log(100), 30],
             method="Nelder-Mead", options=dict(maxiter=2000, xatol=1e-6, fatol=1e-9))
R["noise_min_stage"] = dict(NFmin_dB=float(r.fun), Zopt_ohm=[float(np.exp(r.x[0])), float(r.x[1])])


# ---------------- noise closed form (intrinsic device) ----------------
def nf_closed(f, Rs=50.0, T=290.0):
    Rt = Rs + rbb
    w = 2 * np.pi * f
    col = Q_E * ss["IC"] / (2 * K_B * T * Rs * gm ** 2) * ((1 + Rt / ss["rpi"]) ** 2 + (w * cpi * Rt) ** 2)
    base = Q_E * ss["IB"] * Rt ** 2 / (2 * K_B * T * Rs)
    return db10(1 + rbb / Rs + base + col)


ni = device_net("intrinsic")
for f in (1e8, F0, 3e9):
    c, m = nf_closed(f), float(ni.noise_figure(f))
    cmp_["NF_intrinsic_%d_MHz_dB" % (f / 1e6)] = dict(closed=c, mna=m, error_dB=c - m)
R["closed_vs_numeric"] = cmp_

# ---------------- frequency sweep 10 MHz to 6 GHz ----------------
fs = np.unique(np.append(np.logspace(7, np.log10(6e9), 240), F0))
sw = {k: [] for k in "f_Hz S21_dB S11_dB S22_dB S12_dB NF_dB mu_amp mu_stage K_stage MAG_or_MSG_dB mu_raw K_raw MSG_raw_dB ideal_S21_dB h21_dev_dB U_dev_dB".split()}
ai = amp.amplifier(ss, amp.MATCH_IN, amp.MATCH_OUT, st=amp.STAGE)
pk = device_net("package")
for f in fs:
    Sa_, Ss, Sw, Sd = a.s_params(f), stg.s_params(f), raw.s_params(f), pk.s_params(f)
    for k, v in zip(sw, (f, db(Sa_[1, 0]), db(Sa_[0, 0]), db(Sa_[1, 1]), db(Sa_[0, 1]), a.noise_figure(f),
                         tp.mu(Sa_), tp.mu(Ss), tp.rollett_k(Ss), db10(tp.mag(Ss)), tp.mu(Sw), tp.rollett_k(Sw), db10(tp.msg(Sw)),
                         None, db(tp.h21(Sd)), db10(abs(tp.mason_u(Sd))))):
        sw[k].append(None if v is None else round(float(v), 5))
del sw["ideal_S21_dB"]
R["sweep"] = sw
wide = np.logspace(6, np.log10(20e9), 1500)
R["stability_1MHz_20GHz"] = dict(min_mu_stage=float(min(tp.mu(stg.s_params(f)) for f in wide)),
                                 min_mu_amp=float(min(tp.mu(a.s_params(f)) for f in wide)),
                                 min_mu_unstabilised=float(min(tp.mu(raw.s_params(f)) for f in wide)))
band = [(tp.mu(stg.s_params(f)), f) for f in np.logspace(8, np.log10(6e9), 2000)]
R["stability_1MHz_20GHz"].update(min_mu_stage_100MHz_6GHz=float(min(band)[0]), at_MHz=float(min(band)[1] / 1e6))
g = np.array(sw["S21_dB"]); f_ = np.array(sw["f_Hz"])
ip = int(np.argmax(g))
lo = brentq(lambda f: db(a.s_params(f)[1, 0]) - (g[ip] - 3), 2e8, f_[ip])
hi = brentq(lambda f: db(a.s_params(f)[1, 0]) - (g[ip] - 3), f_[ip], 4e9)
R["bandwidth"] = dict(peak_dB=float(g[ip]), f_peak_MHz=float(f_[ip] / 1e6), f_lo_MHz=lo / 1e6, f_hi_MHz=hi / 1e6)

# ---------------- worst deterministic supply-current corner ----------------
corner = dict(d.BIAS, VCC=3.3 * 1.02, R1=d.BIAS["R1"] * .99, R2=d.BIAS["R2"] * 1.01, RE=d.BIAS["RE"] * .99, RC=d.BIAS["RC"] * .99)
cw = d.dc_solve(358.15, dict(P, BF=140, IS=P["IS"] * 1.3), corner)
R["supply_corner"] = dict(T_C=85, BF=140, IS_factor=1.3, IC_mA=cw["IC"] * 1e3, ICC_mA=cw["ICC"] * 1e3)

# ---------------- where the noise figure rise comes from ----------------
R["nf_3GHz"] = dict(amplifier=float(a.noise_figure(3e9)), stage_50ohm=float(stg.noise_figure(3e9)),
                    device_50ohm=float(device_net("package").noise_figure(3e9)))

# ---------------- internal poles (Rollett proviso) ----------------
R["poles_max_real_rad_s"] = {}
for name, net in (("stage", stg), ("amplifier", a)):
    for label, term in (("50ohm", 50.0), ("open", None), ("short", 0)):
        pl = net.poles(term)
        R["poles_max_real_rad_s"]["%s_%s" % (name, label)] = dict(n=len(pl), max_real=float(pl.real.max()))

# ---------------- ideal-part comparison ----------------
def amp_ideal():
    import mna
    keepI, keepC = mna.Net.Ind, mna.Net.Cap
    mna.Net.Ind = lambda self, x, y, l, **k: self.Lw(x, y, l)
    mna.Net.Cap = lambda self, x, y, c, **k: self.C(x, y, c)
    try:
        return amp.amplifier(ss, amp.MATCH_IN, amp.MATCH_OUT)
    finally:
        mna.Net.Ind, mna.Net.Cap = keepI, keepC


Si = amp_ideal().s_params(F0)
R["ideal_parts_915"] = dict(S21_dB=db(Si[1, 0]), S11_dB=db(Si[0, 0]), S22_dB=db(Si[1, 1]))


# ---------------- topology alternatives (device only, ideal bias) ----------------
def topo(kind):
    n = Net()
    if kind == "common_emitter":
        d.add_bjt(n, "i", "o", "0", ss)
    elif kind == "common_base":
        d.add_bjt(n, "0", "o", "i", ss)
    else:
        d.add_bjt(n, "i", "m", "0", ss); d.add_bjt(n, "0", "o", "m", ss)
    n.port("p1", "i"); n.port("p2", "o")
    return n


R["topologies_915"] = {}
for k in ("common_emitter", "common_base", "cascode"):
    n = topo(k); St = n.s_params(F0)
    R["topologies_915"][k] = dict(S12_dB=db(St[0, 1]), S21_dB=db(St[1, 0]), K=float(tp.rollett_k(St)), MSG_dB=db10(tp.msg(St)),
                                  MAG_dB=db10(tp.mag(St)), NF50_dB=float(n.noise_figure(F0)),
                                  min_mu_10M_6G=float(min(tp.mu(n.s_params(f)) for f in fs)),
                                  supply_note="cascode stacks two VCE drops" if k == "cascode" else "")


# ---------------- why the emitter needs 10 nF and not 100 pF ----------------
R["emitter_bypass_sweep"] = []
for ce in (100e-12, 1e-9, 10e-9):
    for label, st in (("unstabilised", dict(amp.STAGE, CE=ce, RSER=0.0, RPAR=None, RFB=None)), ("stabilised", dict(amp.STAGE, CE=ce))):
        n = amp.stage_net(ss, st)
        m = min((tp.mu(n.s_params(f)), f) for f in np.logspace(7, np.log10(6e9), 600))
        R["emitter_bypass_sweep"].append(dict(CE_pF=ce * 1e12, network=label, min_mu=float(m[0]), at_MHz=float(m[1] / 1e6)))


# ---------------- Monte Carlo ----------------
def monte(n_samples, temp_range, seed):
    rng = np.random.default_rng(seed)
    U = lambda tol: 1 + rng.uniform(-tol, tol)
    rows = []
    grid = np.logspace(7, np.log10(6e9), 40)
    for _ in range(n_samples):
        p = dict(P, BF=rng.uniform(60, 140), IS=P["IS"] * U(0.3))
        for k, t in (("RB", .2), ("TF", .15), ("CJE", .15), ("CJC", .15), ("CCS", .15), ("LB", .15), ("LE", .15), ("LC", .15)):
            p[k] = P[k] * U(t)
        bias = {k: v * (U(0.02 if k == "VCC" else 0.01)) for k, v in d.BIAS.items()}
        st = dict(amp.STAGE)
        for k, t in (("RSER", .01), ("RPAR", .01), ("RFB", .01), ("LCH", .05), ("CE", .1), ("CDEC", .1), ("CBLK", .05), ("LVIA", .3)):
            st[k] = amp.STAGE[k] * U(t)
        tol = lambda kind, v: v + rng.uniform(-0.1e-12, 0.1e-12) if kind == "C" else v * U(0.05)
        mi = [(k, pos, tol(k, v)) for k, pos, v in amp.MATCH_IN]
        mo = [(k, pos, tol(k, v)) for k, pos, v in amp.MATCH_OUT]
        T = rng.uniform(*temp_range) + 273.15
        c = d.dc_solve(T, p, bias)
        s = d.small_signal(c, p)
        n = amp.amplifier(s, mi, mo, st, p, bias)
        S_ = n.s_params(F0)
        mm = min(tp.mu(n.s_params(f)) for f in grid)
        rows.append((db(S_[1, 0]), db(S_[0, 0]), db(S_[1, 1]), n.noise_figure(F0), c["IC"] * 1e3, mm, c["ICC"] * 1e3))
    A = np.array(rows)
    out = dict(n=n_samples, seed=seed, T_C=temp_range)
    for i, k in enumerate("S21_dB S11_dB S22_dB NF_dB IC_mA min_mu ICC_mA".split()):
        x = A[:, i]
        h, e = np.histogram(x, 30)
        out[k] = dict(mean=float(x.mean()), std=float(x.std()), min=float(x.min()), p1=float(np.percentile(x, 1)),
                      p50=float(np.median(x)), p99=float(np.percentile(x, 99)), max=float(x.max()),
                      hist=h.tolist(), edges=[round(float(v), 4) for v in e])
    out["fraction_ICC_le_6mA"] = float((A[:, 6] <= 6.0).mean())
    out["fraction_mu_above_1"] = float((A[:, 5] > 1).mean())
    out["yield_S21ge17_S11le-10_S22le-10"] = float(((A[:, 0] >= 17) & (A[:, 1] <= -10) & (A[:, 2] <= -10)).mean())
    return out


R["monte_carlo_27C"] = monte(2000, (27, 27), 1)
R["monte_carlo_-40_85C"] = monte(2000, (-40, 85), 2)

# ---------------- MOSFET, HEMT, Johnson: illustrative numbers ----------------
eps0 = 8.8541878128e-12
W, L, Cox, mun, vsat, Vov = 200e-6, 130e-9, 1.2e-2, 0.025, 8e4, 0.2
Esat = 2 * vsat / mun
Id = lambda v: W * Cox * vsat * v ** 2 / (v + Esat * L)
gm_vs = W * Cox * vsat * Vov * (Vov + 2 * Esat * L) / (Vov + Esat * L) ** 2
mos = dict(W_um=200, L_nm=130, Cox_F_m2=Cox, mun_m2_Vs=mun, vsat_m_s=vsat, Vov=Vov, Esat_V_m=Esat,
           ID_mA=Id(Vov) * 1e3, gm_mS=err(gm_vs * 1e3, (Id(Vov + 1e-6) - Id(Vov - 1e-6)) / 2e-6 * 1e3),
           gm_square_law_mS=mun * Cox * W / L * Vov * 1e3, gm_full_saturation_limit_mS=W * Cox * vsat * 1e3,
           fT_intrinsic_GHz=gm_vs / (2 * np.pi * (2 / 3) * W * L * Cox) / 1e9)
eps_b, d_eff, vs_h, Wh, Lg, Voff, Vg = 12.2 * eps0, 25e-9, 2e5, 100e-6, 150e-9, -0.8, -0.4
ns = eps_b * (Vg - Voff) / (Q_E * d_eff)
hemt = dict(eps_r=12.2, d_eff_nm=25, vsat_m_s=vs_h, W_um=100, Lg_nm=150, Voff=Voff, Vg=Vg, ns_cm2=ns / 1e4,
            ID_mA=Q_E * ns * vs_h * Wh * 1e3, gm_mS=eps_b * vs_h * Wh / d_eff * 1e3, fT_GHz=vs_h / (2 * np.pi * Lg) / 1e9)
john = {k: dict(Ec_V_m=e, vs_m_s=v, fT_V_THz=e * v / (2 * np.pi) / 1e12) for k, e, v in (("Si", 3e7, 1e5), ("GaAs", 3e7, 1.2e5), ("GaN", 3e8, 2e5))}
R["mosfet_example"], R["hemt_example"], R["johnson"] = mos, hemt, john
R["device_parameters"] = P
R["versions"] = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return float("%.7g" % o)
    return o


json.dump(clean(R), open("results.json", "w"), separators=(",", ":"))
for k in ("closed_vs_numeric", "miller", "device", "stage_unstabilised_915", "stage_stabilised_915", "simultaneous_match",
          "amplifier_915", "noise_min_stage", "bandwidth", "stability_1MHz_20GHz", "emitter_bypass_sweep", "ideal_parts_915", "topologies_915",
          "mosfet_example", "hemt_example", "johnson", "bias_vs_temperature_beta", "supply_corner", "nf_3GHz", "poles_max_real_rad_s"):
    print("\n##", k); print(json.dumps(clean(R[k])) if k not in ("closed_vs_numeric",) else "\n".join("%s %s" % kv for kv in clean(R[k]).items()))
for k in ("monte_carlo_27C", "monte_carlo_-40_85C"):
    m = R[k]
    print("\n##", k, {q: {a: round(m[q][a], 3) for a in ("mean", "std", "p1", "p99", "min")} for q in "S21_dB S11_dB S22_dB NF_dB IC_mA min_mu ICC_mA".split()}, m["fraction_ICC_le_6mA"], m["fraction_mu_above_1"], m["yield_S21ge17_S11le-10_S22le-10"])
