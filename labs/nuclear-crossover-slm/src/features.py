"""Moving averages, crossovers, and the token encoding of a window."""
import numpy as np

L = 96          # tokens of history the model reads
WARM = 68       # extra samples so that averages are settled at token 0
T = L + WARM    # samples per example
H = 10          # horizon of the crossover question, in samples
PAIRS = ((1, 14), (1, 34), (14, 34))   # (fast, slow); 1 means the value itself
KINDS = ("sma", "ema")


def anscombe(y):
    """Variance stabilising transform: Poisson counts to unit variance."""
    return 2.0 * np.sqrt(np.asarray(y, np.float64) + 0.375)


def sma(x, n):
    if n == 1:
        return x.copy()
    c = np.cumsum(np.concatenate([np.zeros((len(x), 1)), x], 1), 1)
    out = np.empty_like(x)
    out[:, n - 1:] = (c[:, n:] - c[:, :-n]) / n
    for i in range(n - 1):
        out[:, i] = c[:, i + 1] / (i + 1)
    return out


def ema(x, n):
    if n == 1:
        return x.copy()
    a = 2.0 / (n + 1)
    out = np.empty_like(x)
    out[:, 0] = x[:, 0]
    for t in range(1, x.shape[1]):
        out[:, t] = out[:, t - 1] + a * (x[:, t] - out[:, t - 1])
    return out


def average(x, n, kind):
    return sma(x, n) if kind == "sma" else ema(x, n)


def spreads(x, pair, kind):
    fast, slow = pair
    return average(x, fast, kind) - average(x, slow, kind)


def crosses_within(y_all, t_end, pair, kind, h=H):
    """True where the sign of fast - slow changes in (t_end, t_end + h]."""
    d = spreads(anscombe(y_all[:, : t_end + h]), pair, kind)
    sign = d[:, t_end - 1:] > 0
    return (sign[:, 1:] != sign[:, :1]).any(1)


# ---- tokens ---------------------------------------------------------------
NB = 49                               # bins per token part, centred on zero


def _bin(v, width=0.25):
    return np.clip(np.round(v / width), -(NB // 2), NB // 2).astype(np.int64) + NB // 2


def encode(y):
    """y: (n, T) counts. Returns tokens (n, L, 4) and level bin (n,).

    Each time step becomes one token with four parts: value minus SMA34,
    value minus SMA14, SMA14 minus SMA34 (all in Poisson sigmas) and the
    first difference. Nothing here looks past the sample being encoded.
    """
    x = anscombe(y)
    m14, m34 = sma(x, 14), sma(x, 34)
    diff = np.diff(x, axis=1, prepend=x[:, :1])
    tok = np.stack([_bin(x - m34, 0.4), _bin(x - m14, 0.4),
                    _bin(m14 - m34, 0.2), _bin(diff, 0.4)], -1)[:, -L:]
    level = np.clip((np.log(y[:, -34:].mean(1) + 1) * 4).astype(np.int64), 0, 39)
    return tok, level


def hand_features(y, pair_id, kind_id):
    """Features for the classical baselines (same information, by hand)."""
    x = anscombe(y)
    pair, kind = PAIRS[pair_id], KINDS[kind_id]
    d = spreads(x, pair, kind)
    cols = [d[:, -1], np.abs(d[:, -1]), d[:, -1] - d[:, -4], d[:, -1] - d[:, -11]]
    for n in (14, 34):
        m = average(x, n, kind)
        cols += [x[:, -1] - m[:, -1], (m[:, -1] - m[:, -6]) / 5, (m[:, -1] - m[:, -15]) / 14]
    for w in (8, 16, 34, 64):
        seg = x[:, -w:]
        t = np.arange(w) - (w - 1) / 2
        cols += [seg @ t / (t @ t), seg.std(1), np.median(seg, 1) - x[:, -1]]
    cols += [x[:, -1] - x[:, -2], x[:, -2] - x[:, -3], np.log1p(y[:, -34:].mean(1))]
    return np.stack(cols, 1)
