"""Build labelled examples by simulation."""
import numpy as np
from features import T, H, PAIRS, KINDS, encode, crosses_within
from world import World, simulate


def make(n, seed, world=None, chunk=20000, keep_counts=False):
    w = world or World()
    rng = np.random.default_rng(seed)
    out = {k: [] for k in ("tok", "level", "pair", "kind", "trend", "cross", "data", "y")}
    for start in range(0, n, chunk):
        m = min(chunk, n - start)
        y, s, _, a = simulate(w, m, T + H, rng)
        pair, kind = rng.integers(0, 3, m), rng.integers(0, 2, m)
        cross = np.zeros(m, np.int64)
        for p in range(3):
            for q in range(2):
                i = (pair == p) & (kind == q)
                cross[i] = crosses_within(y[i], T, PAIRS[p], KINDS[q])
        tok, level = encode(y[:, :T])
        out["tok"].append(tok.astype(np.uint8))
        out["level"].append(level.astype(np.uint8))
        out["pair"].append(pair.astype(np.uint8))
        out["kind"].append(kind.astype(np.uint8))
        out["trend"].append(s[:, T - 1].astype(np.uint8))
        out["cross"].append(cross.astype(np.uint8))
        out["data"].append(a[:, T - 1].astype(np.uint8))
        if keep_counts:
            out["y"].append(y)
    return {k: np.concatenate(v) for k, v in out.items() if v}
