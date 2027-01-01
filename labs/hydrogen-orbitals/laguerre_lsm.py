"""The same polynomial family in finance: Longstaff-Schwartz American put with weighted Laguerre basis.

Simulated geometric Brownian motion only, no market data.
"""
import json

import numpy as np
from scipy.special import eval_laguerre

S0, K, RATE, SIGMA, T = 36.0, 40.0, 0.06, 0.20, 1.0


def basis(x, order, weighted):
    w = np.exp(-x / 2) if weighted else np.ones_like(x)
    return np.column_stack([np.ones_like(x)] + [w * eval_laguerre(k, x) for k in range(order)])


def lsm_put(paths=100_000, steps=50, order=3, seed=1, weighted=True):
    rng = np.random.default_rng(seed)
    dt = T / steps
    half = rng.standard_normal((paths // 2, steps))
    z = np.vstack([half, -half])  # antithetic pairs
    s = S0 * np.exp(np.cumsum((RATE - SIGMA**2 / 2) * dt + SIGMA * np.sqrt(dt) * z, axis=1))
    disc = np.exp(-RATE * dt)
    cash = np.maximum(K - s[:, -1], 0.0)
    for t in range(steps - 2, -1, -1):
        cash *= disc
        x = s[:, t]
        itm = np.flatnonzero(x < K)
        if itm.size <= order + 1:
            continue
        a = basis(x[itm] / K, order, weighted)
        cont = a @ np.linalg.lstsq(a, cash[itm], rcond=None)[0]
        exercise = K - x[itm]
        now = exercise > cont
        cash[itm[now]] = exercise[now]
    cash *= disc
    pairs = (cash[: paths // 2] + cash[paths // 2:]) / 2
    return float(pairs.mean()), float(pairs.std(ddof=1) / np.sqrt(pairs.size))


def binomial_put(steps=5000, exercise_dates=None):
    """CRR tree. exercise_dates=None allows exercise at every node, else that many equally spaced dates."""
    dt = T / steps
    u = np.exp(SIGMA * np.sqrt(dt))
    p = (np.exp(RATE * dt) - 1 / u) / (u - 1 / u)
    disc = np.exp(-RATE * dt)
    every = 1 if exercise_dates is None else steps // exercise_dates
    s = S0 * u ** np.arange(steps, -steps - 1, -2.0)
    v = np.maximum(K - s, 0.0)
    for i in range(steps - 1, -1, -1):
        v = disc * (p * v[:-1] + (1 - p) * v[1:])
        s = s[:-1] / u
        if i > 0 and i % every == 0:
            v = np.maximum(v, K - s)
    return float(v[0])


def run():
    ref_bermudan = binomial_put(exercise_dates=50)
    rows = []
    for order in (1, 2, 3, 4):
        for seed in (1, 2, 3, 4, 5):
            price, se = lsm_put(order=order, seed=seed)
            rows.append({"basis_terms": order, "seed": seed, "price": price, "std_error": se})
    many = [lsm_put(order=3, seed=s) for s in range(1, 101)]
    four = [lsm_put(order=4, seed=s)[0] for s in range(1, 101)]
    prices = np.array([p for p, _ in many])
    spread = {"seeds": 100, "mean_3_terms": float(prices.mean()), "std_across_seeds_3_terms": float(prices.std(ddof=1)),
              "mean_std_error_3_terms": float(np.mean([e for _, e in many])), "mean_4_terms": float(np.mean(four))}
    return {"seed_study": spread, "parameters": {"S0": S0, "K": K, "r": RATE, "sigma": SIGMA, "T": T, "paths": 100_000, "dates": 50},
            "binomial_bermudan_50": ref_bermudan, "binomial_american": binomial_put(), "lsm": rows}


if __name__ == "__main__":
    res = run()
    with open("results_lsm.json", "w") as f:
        json.dump(res, f, indent=1)
    print("bermudan", res["binomial_bermudan_50"], "american", res["binomial_american"])
    print(res["seed_study"])
    for order in (1, 2, 3, 4):
        p = [r["price"] for r in res["lsm"] if r["basis_terms"] == order]
        print(order, np.mean(p), np.std(p, ddof=1), min(p), max(p))
