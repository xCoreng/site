"""Find the L-section matching networks: continuous optimisation, then E24 snapping."""
import itertools, json
import numpy as np
from scipy.optimize import minimize
import amp, twoport as tp

E24 = [1.0,1.1,1.2,1.3,1.5,1.6,1.8,2.0,2.2,2.4,2.7,3.0,3.3,3.6,3.9,4.3,4.7,5.1,5.6,6.2,6.8,7.5,8.2,9.1]
LIM = {"C": (0.3e-12, 30e-12), "L": (1e-9, 47e-9)}
ALL = {k: np.array([m * 10.0 ** e for e in range(-13, -6) for m in E24
                    if LIM[k][0] * 0.99 <= m * 10.0 ** e <= LIM[k][1] * 1.01]) for k in "CL"}
dc, ss = amp.nominal_ss()


def build(top, vals):
    (ki, oi, ko, oo) = top
    mi = [(ki[0], oi[0], vals[0]), (ki[1], oi[1], vals[1])]
    mo = [(ko[0], oo[0], vals[2]), (ko[1], oo[1], vals[3])]
    return mi, mo


def s_at(top, vals, f=amp.F0):
    mi, mo = build(top, vals)
    return amp.amplifier(ss, mi, mo).s_params(f)


def search():
    orders = [("shunt", "series"), ("series", "shunt")]
    kinds = list(itertools.product("LC", repeat=2))
    out = []
    for ki, oi, ko, oo in itertools.product(kinds, orders, kinds, orders):
        top = (ki, oi, ko, oo)
        k = ki + ko
        start = [4e-12 if c == "C" else 8e-9 for c in k]

        def cost(x):
            v = np.exp(x)
            if any(not LIM[c][0] <= a <= LIM[c][1] for c, a in zip(k, v)):
                return 100
            return -20 * np.log10(abs(s_at(top, v)[1, 0]))

        r = minimize(cost, np.log(start), method="Nelder-Mead", options=dict(maxiter=500, xatol=1e-4, fatol=1e-5))
        out.append((r.fun, top, np.exp(r.x)))
    out.sort(key=lambda t: t[0])
    finals = []
    for fun, top, x in out[:10]:
        k = top[0] + top[2]
        near = [ALL[c][np.argsort(abs(np.log(ALL[c] / v)))[:4]] for c, v in zip(k, x)]
        best = max(itertools.product(*near), key=lambda v: abs(s_at(top, v)[1, 0]))
        S = s_at(top, best)
        finals.append(dict(top=top, values=[float(a) for a in best], ideal_gain_db=-float(fun),
                           gain_db=float(20 * np.log10(abs(S[1, 0]))),
                           s11_db=float(20 * np.log10(abs(S[0, 0]))),
                           s22_db=float(20 * np.log10(abs(S[1, 1]))),
                           nf_db=float(amp.amplifier(ss, *build(top, best)).noise_figure(amp.F0))))
    return finals


if __name__ == "__main__":
    finals = search()
    assert finals
    for f in finals:
        print(f)
    json.dump(finals, open("matching_candidates.json", "w"), indent=1)
