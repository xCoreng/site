"""Plausibility check on a real counting series (no accuracy claim).

Data: Neutron Monitor at Lomnicky Stit, Institute of Experimental Physics,
Slovak Academy of Sciences, https://zenodo.org/records/10790916 (CC BY 4.0).

The published values are processed rates, not raw counts. They are multiplied
by one constant so that their short-lag noise matches a Poisson count
(mean / (variance of first differences / 2)). This is an assumption of this
check, and no ground truth exists for trend or artifacts.

  python realdata.py LMKS_NM_2001-2023_m.csv

Only the one minute file is used: scaled this way, hourly values would fall far
outside the count rates the model was trained on.
"""
import csv, json, sys
import numpy as np
from features import T, H, PAIRS, encode, spreads, anscombe
from model import QUESTIONS
from train import predict
from evaluate import slm


def read(path, start, end):
    ts, v = [], []
    with open(path) as f:
        rd = csv.reader(f)
        next(rd)
        for row in rd:
            d = row[0]
            if d < start:
                continue
            if d >= end:
                break
            ts.append(d)
            v.append(float(row[1]) if row[1] else np.nan)
    return ts, np.array(v)


def run(path, start, end, stride, name):
    ts, v = read(path, start, end)
    ok = ~np.isnan(v)
    v = np.interp(np.arange(len(v)), np.where(ok)[0], v[ok])
    d = np.diff(v[:2000])
    c = float(v[:2000].mean() / (np.median(np.abs(d - np.median(d))) * 1.4826) ** 2 * 2)
    counts = np.rint(v * c).astype(np.int64)
    ends = np.arange(T, len(v), stride)
    y = np.stack([counts[e - T:e] for e in ends])
    tok, level = encode(y)
    level = np.minimum(level, 34)    # the highest level bin seen in training
    n = len(ends)
    batch = {"tok": tok, "level": level, "pair": np.full(n, 2), "kind": np.zeros(n, int),
             "trend": np.zeros(n, int), "cross": np.zeros(n, int), "data": np.zeros(n, int)}
    m, temps, p, _ = slm("../results/model_s1.pt", batch)
    spread = spreads(anscombe(counts[None, :]), PAIRS[2], "sma")[0]
    crossed = np.array([((spread[e:e + H] > 0) != (spread[e - 1] > 0)).any()
                        if e + H <= len(v) else False for e in ends])
    pred_cross = p["cross"][:, 1]
    valid = ends + H <= len(v)
    bins = [{"bin": f"{lo:.1f}-{lo + .2:.1f}", "n": int(s.sum()),
             "mean_p": float(pred_cross[s].mean()), "observed": float(crossed[s].mean())}
            for lo in (0, .2, .4, .6, .8)
            for s in [valid & (pred_cross >= lo) & (pred_cross < lo + .2001)] if s.sum()]
    return {"name": name, "start": start, "end": end, "scale": c, "scaled_mean": float(counts.mean()), "samples": len(v),
            "missing": int((~ok).sum()), "windows": n, "cross_reliability": bins,
            "mean_probs": {q: p[q].mean(0).tolist() for q in QUESTIONS},
            "series": {"time": [ts[e - 1] for e in ends], "value": v[ends - 1].tolist(),
                       "trend": p["trend"].round(4).tolist(), "p_cross": pred_cross.round(4).tolist(),
                       "p_artifact": (1 - p["data"][:, 0]).round(4).tolist()}}


if __name__ == "__main__":
    out = [run(sys.argv[1], "2003-10-27", "2003-11-03", 10, "minute_forbush_2003")]
    json.dump(out, open("../results/real.json", "w"))
    for r in out:
        print(r["name"], r["scale"], r["scaled_mean"], r["windows"], r["mean_probs"], r["cross_reliability"])
