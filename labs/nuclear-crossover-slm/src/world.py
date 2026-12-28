"""Generative model of a counting channel, and its exact Bayesian filter.

One sample is one counting interval of a detector. The latent state is
  s_t in {0: lateral, 1: up, 2: down}   trend regime (Markov chain)
  k_t in {0..G-1}                        log count rate on a grid
The observation y_t is Poisson(rate[k_t]), except for instrument artifacts:
a spike (electrical noise, rate multiplied) or a dropout (beam trip, DAQ gap).
Because the model is fully specified, P(state | y_1..y_t) is computable
exactly by forward filtering. That posterior is the ceiling for any learner.
"""
import numpy as np
from dataclasses import dataclass

G = 161                    # rate grid points
LR_MIN, LR_MAX = np.log(20.0), np.log(5000.0)
GRID = np.linspace(LR_MIN, LR_MAX, G)
STEP = GRID[1] - GRID[0]   # about 3.5 % in rate
REG = ("lateral", "up", "down")
ART = ("clean", "spike", "dropout")


@dataclass
class World:
    stay: float = 0.98        # probability a regime persists one interval
    drift: float = 0.35       # P(one grid step in the trend direction)
    jitter: float = 0.04      # P(random step each way), any regime
    p_spike: float = 0.01
    p_drop: float = 0.006
    spike_gain: float = 1.6
    drop_gain: float = 0.25

    def regime_matrix(self):
        o = (1 - self.stay) / 2
        return np.full((3, 3), o) + np.eye(3) * (self.stay - o)

    def move_probs(self):
        """P(delta = -1, 0, +1) for each regime, shape (3, 3)."""
        j, d = self.jitter, self.drift
        lat = [j, 1 - 2 * j, j]
        up = [j, 1 - 2 * j - d, j + d]
        down = [j + d, 1 - 2 * j - d, j]
        return np.array([lat, up, down])

    def art_probs(self):
        return np.array([1 - self.p_spike - self.p_drop, self.p_spike, self.p_drop])

    def gains(self):
        return np.array([1.0, self.spike_gain, self.drop_gain])


def _step_levels(k, move):
    return np.clip(k + move, 0, G - 1)


def simulate(w, n, T, rng, k0=None, s0=None):
    """Simulate n independent channels of length T. Returns y, s, k, a."""
    A = w.regime_matrix().cumsum(1)
    M = w.move_probs().cumsum(1)
    s = np.empty((n, T), np.int8)
    k = np.empty((n, T), np.int16)
    cur_s = rng.integers(0, 3, n) if s0 is None else s0.copy()
    cur_k = rng.integers(30, G - 30, n) if k0 is None else k0.copy()
    for t in range(T):
        if t or s0 is not None:
            cur_s = (rng.random(n)[:, None] > A[cur_s]).sum(1)
            move = (rng.random(n)[:, None] > M[cur_s]).sum(1) - 1
            cur_k = _step_levels(cur_k, move)
        s[:, t], k[:, t] = cur_s, cur_k
    a = (rng.random((n, T))[..., None] > w.art_probs().cumsum()).sum(-1).astype(np.int8)
    y = rng.poisson(np.exp(GRID[k]) * w.gains()[a]).astype(np.int32)
    return y, s, k, a


def forward_filter(w, y):
    """Exact filtering for a batch y of shape (n, T).

    Returns (post, art): post[n, 3, G] is P(s_T, k_T | y), and art[n, 3] is
    P(a_T | y), the probability that the latest sample is an artifact.
    """
    n, T = y.shape
    A = w.regime_matrix()
    M = w.move_probs()
    lam = np.exp(GRID)[None, :] * w.gains()[:, None]          # (3, G)
    loglam, pa = np.log(lam), w.art_probs()
    f = np.full((n, 3, G), 1.0 / (3 * G))
    art = None
    for t in range(T):
        if t:
            pred = np.einsum("nik,ij->njk", f, A, optimize=True)
            f = np.empty_like(pred)
            for j in range(3):
                d, z, u = M[j]
                p = pred[:, j, :]
                q = z * p
                q[:, 1:] += u * p[:, :-1]
                q[:, :-1] += d * p[:, 1:]
                q[:, 0] += d * p[:, 0]          # clipped at the edges
                q[:, -1] += u * p[:, -1]
                f[:, j, :] = q
        ll = y[:, t][:, None, None] * loglam[None] - lam[None]  # (n, 3, G)
        ll = ll - ll.max(axis=(1, 2), keepdims=True)
        lik_a = np.exp(ll) * pa[None, :, None]                  # per artifact
        lik = lik_a.sum(1)                                      # (n, G)
        if t == T - 1:
            joint = f.sum(1)[:, None, :] * lik_a                # (n, 3, G)
            art = joint.sum(2)
            art /= art.sum(1, keepdims=True)
        f *= lik[:, None, :]
        f /= f.sum(axis=(1, 2), keepdims=True)
    return f, art
