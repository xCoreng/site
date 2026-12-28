"""Compare the SLM with the exact Bayesian posterior and classical baselines.

Writes ../results/metrics.json and ../results/predictions.npz.
"""
import json, sys, time, os
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from data import make
from features import T, H, PAIRS, KINDS, anscombe, spreads, hand_features
from model import DecisionSLM, QUESTIONS
from train import predict
from world import World, GRID, G, simulate, forward_filter

N_TEST, N_ORACLE, M_PATHS, N_BASE = 20000, 4000, 400, 200_000


def oracle(w, d, idx, rng, chunk=500):
    """Exact posterior for trend and artifact; Monte Carlo for the crossover."""
    out = {q: np.zeros((len(idx), len(o))) for q, o in QUESTIONS.items()}
    A, M = w.regime_matrix().cumsum(1), w.move_probs().cumsum(1)
    for c in range(0, len(idx), chunk):
        ids = idx[c:c + chunk]
        y = d["y"][ids][:, :T]
        post, art = forward_filter(w, y)
        out["trend"][c:c + len(ids)] = post.sum(2)
        out["data"][c:c + len(ids)] = art
        flat = post.reshape(len(ids), -1).cumsum(1)
        for j, i in enumerate(ids):
            z = np.searchsorted(flat[j], rng.random(M_PATHS) * flat[j, -1])
            s, k = np.divmod(z, G)
            fut = np.empty((M_PATHS, H), np.int64)
            for h in range(H):
                s = (rng.random(M_PATHS)[:, None] > A[s]).sum(1)
                k = np.clip(k + (rng.random(M_PATHS)[:, None] > M[s]).sum(1) - 1, 0, G - 1)
                a = (rng.random(M_PATHS)[:, None] > w.art_probs().cumsum()).sum(1)
                fut[:, h] = rng.poisson(np.exp(GRID[k]) * w.gains()[a])
            full = np.concatenate([np.repeat(y[j:j + 1], M_PATHS, 0), fut], 1)
            sp = spreads(anscombe(full), PAIRS[d["pair"][i]], KINDS[d["kind"][i]])
            sign = sp[:, T - 1:] > 0
            hits = (sign[:, 1:] != sign[:, :1]).any(1).sum()
            p = (hits + 0.5) / (M_PATHS + 1)     # never exactly 0 or 1
            out["cross"][c + j] = (1 - p, p)
    return out


def features(d, idx=None):
    idx = np.arange(len(d["pair"])) if idx is None else idx
    X = None
    for p in range(3):
        for q in range(2):
            i = np.where((d["pair"][idx] == p) & (d["kind"][idx] == q))[0]
            f = hand_features(d["y"][idx[i]][:, :T], p, q)
            if X is None:
                X = np.zeros((len(idx), f.shape[1] + 5))
            X[i, :f.shape[1]] = f
            X[i, f.shape[1] + p] = 1
            X[i, f.shape[1] + 3 + q] = 1
    return X


def rule_probs(tr, te):
    """The bench rule: the crossover sign and its size, turned into the
    empirical frequencies seen in training for that (sign, size) cell."""
    def cell(d):
        out = np.zeros(len(d["pair"]), int)
        for p in range(3):
            for q in range(2):
                i = np.where((d["pair"] == p) & (d["kind"] == q))[0]
                sp = spreads(anscombe(d["y"][i][:, :T]), PAIRS[p], KINDS[q])[:, -1]
                mag = np.digitize(np.abs(sp), [0.25, 0.5, 1, 1.5, 2, 3, 4, 6])
                out[i] = (p * 2 + q) * 18 + (sp > 0) * 9 + mag
        return out
    a, b = cell(tr), cell(te)
    res = {}
    for q, opts in QUESTIONS.items():
        tab = np.ones((108, len(opts)))
        np.add.at(tab, (a, tr[q].astype(int)), 1)
        tab /= tab.sum(1, keepdims=True)
        res[q] = tab[b]
    return res


def ece(p, y, bins=15):
    conf, pred = p.max(1), p.argmax(1)
    b = np.minimum((conf * bins).astype(int), bins - 1)
    return float(sum(abs((pred[b == k] == y[b == k]).sum() - conf[b == k].sum())
                     for k in range(bins)) / len(y))


def macro_f1(pred, y, k):
    f = []
    for c in range(k):
        tp = ((pred == c) & (y == c)).sum()
        f.append(2 * tp / max(1, (pred == c).sum() + (y == c).sum()))
    return float(np.mean(f))


def scores(p, y, ref=None):
    k = p.shape[1]
    out = {"log_loss": float(-np.log(p[np.arange(len(y)), y] + 1e-12).mean()),
           "brier": float(((p - np.eye(k)[y]) ** 2).sum(1).mean()),
           "accuracy": float((p.argmax(1) == y).mean()),
           "macro_f1": macro_f1(p.argmax(1), y, k), "ece": ece(p, y)}
    if ref is not None:
        out["mae_vs_oracle"] = float(np.abs(p - ref).mean() * 1)
        out["kl_from_oracle"] = float((ref * np.log((ref + 1e-12) / (p + 1e-12))).sum(1).mean())
    return out


def slm(path, d):
    ck = torch.load(path, weights_only=False)
    m = DecisionSLM()
    m.load_state_dict(ck["state"])
    return m, ck["temps"], predict(m, d, ck["temps"]), predict(m, d)


def table(preds, te, ora, idx):
    return {name: {q: {"all": scores(p[q], te[q].astype(int)),
                       "oracle_subset": scores(p[q][idx], te[q][idx].astype(int), ora[q])}
                   for q in QUESTIONS} for name, p in preds.items()}


if __name__ == "__main__":
    rng = np.random.default_rng(3)
    te = make(N_TEST, seed=999, keep_counts=True)
    tr = make(N_BASE, seed=101, keep_counts=True)
    idx = np.arange(N_ORACLE)
    t0 = time.time()
    ora = oracle(World(), te, idx, rng)
    print("oracle", time.time() - t0, flush=True)

    preds = {"rule": rule_probs(tr, te)}
    Xtr, Xte = features(tr), features(te)
    sc = StandardScaler().fit(Xtr)
    lr, gb = {}, {}
    for q in QUESTIONS:
        y = tr[q].astype(int)
        lr[q] = LogisticRegression(max_iter=2000).fit(sc.transform(Xtr), y).predict_proba(sc.transform(Xte))
        gb[q] = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, random_state=1
                                               ).fit(Xtr, y).predict_proba(Xte)
        print("baselines", q, time.time() - t0, flush=True)
    preds["logistic"], preds["boosting"] = lr, gb

    raw, temps, seeds = {}, {}, []
    for s in (1, 2, 3):
        _, temps[s], p, p_raw = slm(f"../results/model_s{s}.pt", te)
        preds[f"slm_s{s}"] = p
        raw[s] = {q: ece(p_raw[q], te[q].astype(int)) for q in QUESTIONS}
    for name in ("small_scratch", "small_pretrained"):
        if os.path.exists(f"../results/{name}.pt"):
            preds[name] = slm(f"../results/{name}.pt", te)[2]

    result = {"n_test": N_TEST, "n_oracle": N_ORACLE, "mc_paths": M_PATHS,
              "scores": table(preds, te, ora, idx),
              "oracle": {q: scores(ora[q], te[q][idx].astype(int)) for q in QUESTIONS},
              "ece_before_temperature": raw, "temperatures": temps}

    # Selective prediction: answer only when the top probability is high.
    cov = {}
    for q in QUESTIONS:
        p, y = preds["slm_s1"][q], te[q].astype(int)
        cov[q] = [{"threshold": t, "coverage": float((p.max(1) >= t).mean()),
                   "accuracy": float((p.argmax(1) == y)[p.max(1) >= t].mean())}
                  for t in (0.0, 0.6, 0.7, 0.8, 0.9, 0.95) if (p.max(1) >= t).any()]
    result["coverage"] = cov

    # Artifact detection: precision and recall of P(not clean) >= 0.5.
    art = {}
    # The model and boosting on all test windows; the oracle on its subset.
    for name, p, truth in (("slm_s1", preds["slm_s1"]["data"], te["data"] > 0),
                           ("oracle", ora["data"], te["data"][idx] > 0),
                           ("boosting", preds["boosting"]["data"], te["data"] > 0)):
        hit = 1 - p[:, 0] >= 0.5
        art[name] = {"precision": float((hit & truth).sum() / max(1, hit.sum())),
                     "recall": float((hit & truth).sum() / truth.sum()), "events": int(truth.sum())}
    result["artifact"] = art

    # Latency of one decision, one thread.
    torch.set_num_threads(1)
    m = slm("../results/model_s1.pt", {k: v[:2] for k, v in te.items()})[0]
    ms = []
    for i in range(500):
        one = {k: v[i:i + 1] for k, v in te.items()}
        t = time.perf_counter()
        predict(m, one)
        ms.append((time.perf_counter() - t) * 1000)
    result["latency_ms"] = {"p50": float(np.percentile(ms, 50)), "p99": float(np.percentile(ms, 99))}
    result["parameters"] = sum(p.numel() for p in m.parameters())
    torch.set_num_threads(4)

    # Out of distribution: worlds the model never saw.
    ood = {}
    for name, w in (("faster_trends", World(drift=0.60)), ("slower_trends", World(drift=0.15)),
                    ("noisy_instrument", World(p_spike=0.05, p_drop=0.02)),
                    ("frequent_turns", World(stay=0.94))):
        d = make(4000, seed=1234, world=w, keep_counts=True)
        o = oracle(w, d, np.arange(1000), rng)
        p = slm("../results/model_s1.pt", d)[2]
        ood[name] = {q: {"slm": scores(p[q][:1000], d[q][:1000].astype(int)),
                         "slm_kl": scores(p[q][:1000], d[q][:1000].astype(int), o[q])["kl_from_oracle"],
                         "oracle_log_loss": scores(o[q], d[q][:1000].astype(int))["log_loss"]}
                     for q in QUESTIONS}
    result["ood"] = ood
    json.dump(result, open("../results/metrics.json", "w"), indent=1)
    np.savez_compressed("../results/predictions.npz", y=te["y"][:N_ORACLE], pair=te["pair"][:N_ORACLE],
                        kind=te["kind"][:N_ORACLE],
                        **{f"true_{q}": te[q][:N_ORACLE] for q in QUESTIONS},
                        **{f"oracle_{q}": ora[q] for q in QUESTIONS},
                        **{f"slm_{q}": preds["slm_s1"][q][:N_ORACLE] for q in QUESTIONS})
    print("done", time.time() - t0)
