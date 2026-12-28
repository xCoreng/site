"""Train the decision SLM from random weights.

  python train.py --seed 1
  python train.py --seed 1 --train 20000 --steps 2500 --pretrain 3000   (ablation)
"""
import argparse, json, math, time
import numpy as np
import torch
import torch.nn.functional as F
from data import make
from model import DecisionSLM, SLICES, QUESTIONS


def batch(d, i):
    g = lambda k: torch.from_numpy(d[k][i].astype(np.int64))
    return (g("tok"), g("level"), g("pair"), g("kind")), {q: g(q) for q in QUESTIONS}


def loss_fn(logits, y):
    """Sum of cross entropies, one softmax per question."""
    return sum(F.cross_entropy(logits[:, SLICES[q]], y[q]) for q in QUESTIONS)


@torch.no_grad()
def predict(model, d, temps=None, bs=1024):
    model.eval()
    n = len(d["pair"])
    out = {q: [] for q in QUESTIONS}
    for s in range(0, n, bs):
        x, _ = batch(d, slice(s, s + bs))
        z = model(*x)
        for q in QUESTIONS:
            t = 1.0 if temps is None else temps[q]
            out[q].append(F.softmax(z[:, SLICES[q]] / t, -1))
    return {q: torch.cat(v).numpy() for q, v in out.items()}


def fit_temperature(model, val):
    """One temperature per question, fitted on validation (Guo et al., 2017)."""
    with torch.no_grad():
        p = predict(model, val)
    temps = {}
    grid = np.exp(np.linspace(math.log(0.5), math.log(3), 121))
    for q in QUESTIONS:
        z = torch.log(torch.from_numpy(p[q]) + 1e-12)
        y = torch.from_numpy(val[q].astype(np.int64))
        temps[q] = float(min(grid, key=lambda t: F.cross_entropy(z / t, y).item()))
    return temps


def schedule(step, total, base, warm=300):
    if step < warm:
        return base * (step + 1) / warm
    c = (step - warm) / max(1, total - warm)
    return base * (0.05 + 0.95 * 0.5 * (1 + math.cos(math.pi * c)))


def run_stage(model, d, steps, bs, lr, rng, fn, log, name):
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.05, betas=(0.9, 0.95))
    n, t0, acc = len(d["pair"]), time.time(), 0.0
    order, p = rng.permutation(n), 0
    model.train()
    for step in range(steps):
        if p + bs > n:
            order, p = rng.permutation(n), 0
        i = np.sort(order[p:p + bs])
        p += bs
        for g in opt.param_groups:
            g["lr"] = schedule(step, steps, lr)
        loss = fn(model, d, i)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        acc += loss.item()
        if step % 200 == 199:
            log.append({"stage": name, "step": step + 1, "loss": acc / 200,
                        "sec": round(time.time() - t0, 1)})
            print(log[-1], flush=True)
            acc = 0.0


def supervised(model, d, i):
    x, y = batch(d, i)
    return loss_fn(model(*x), y)


def pretraining(model, d, i):
    tok = torch.from_numpy(d["tok"][i].astype(np.int64))
    logits = model.pretrain_logits(tok[:, :-1])
    return F.cross_entropy(logits.flatten(0, 1), tok[:, 1:, 0].flatten())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--train", type=int, default=1_024_000, help="labelled examples")
    ap.add_argument("--steps", type=int, default=8000)
    ap.add_argument("--bs", type=int, default=128)
    ap.add_argument("--lr", type=float, default=1.5e-3)
    ap.add_argument("--pretrain", type=int, default=0, help="pretraining steps")
    ap.add_argument("--out", default="../results/model")
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    log = []
    train = make(a.train, seed=100 + a.seed)
    val = make(20000, seed=7)
    model = DecisionSLM()
    n_par = sum(p.numel() for p in model.parameters())
    print("parameters", n_par, flush=True)
    t0 = time.time()
    if a.pretrain:
        unlabelled = make(400_000, seed=55)
        run_stage(model, unlabelled, a.pretrain, a.bs, a.lr, rng, pretraining, log, "pretrain")
    run_stage(model, train, a.steps, a.bs, a.lr, rng, supervised, log, "supervised")
    temps = fit_temperature(model, val)
    torch.save({"state": model.state_dict(), "temps": temps}, a.out + ".pt")
    json.dump({"args": vars(a), "parameters": n_par, "temps": temps, "log": log,
               "train_seconds": round(time.time() - t0, 1)}, open(a.out + ".json", "w"), indent=1)
    print("done", temps, time.time() - t0)
