"""Two-port formulas (Pozar / Gonzalez conventions), z0 = 50 ohm."""
import numpy as np


def s2y(S, z0=50.0):
    I = np.eye(2)
    return (I - S) @ np.linalg.inv(I + S) / z0


def delta(S):
    return S[0, 0] * S[1, 1] - S[0, 1] * S[1, 0]


def rollett_k(S):
    return (1 - abs(S[0, 0]) ** 2 - abs(S[1, 1]) ** 2 + abs(delta(S)) ** 2) / (2 * abs(S[0, 1] * S[1, 0]))


def mu(S):
    return (1 - abs(S[0, 0]) ** 2) / (abs(S[1, 1] - delta(S) * np.conj(S[0, 0])) + abs(S[0, 1] * S[1, 0]))


def msg(S):
    return abs(S[1, 0] / S[0, 1])


def mag(S):
    k = rollett_k(S)
    if k < 1 or abs(delta(S)) >= 1:
        return msg(S)
    return msg(S) * (k - np.sqrt(k * k - 1))


def mason_u(S):
    Y = s2y(S)
    g = Y.real
    return abs(Y[1, 0] - Y[0, 1]) ** 2 / (4 * (g[0, 0] * g[1, 1] - g[0, 1] * g[1, 0]))


def h21(S):
    Y = s2y(S)
    return Y[1, 0] / Y[0, 0]


def source_circle(S):
    d, a, b = delta(S), S[0, 0], S[1, 1]
    den = abs(a) ** 2 - abs(d) ** 2
    return np.conj(a - d * np.conj(b)) / den, abs(S[0, 1] * S[1, 0] / den)


def load_circle(S):
    d, a, b = delta(S), S[1, 1], S[0, 0]
    den = abs(a) ** 2 - abs(d) ** 2
    return np.conj(a - d * np.conj(b)) / den, abs(S[0, 1] * S[1, 0] / den)


def sim_match(S):
    d, s11, s22 = delta(S), S[0, 0], S[1, 1]
    B1 = 1 + abs(s11) ** 2 - abs(s22) ** 2 - abs(d) ** 2
    B2 = 1 + abs(s22) ** 2 - abs(s11) ** 2 - abs(d) ** 2
    C1 = s11 - d * np.conj(s22)
    C2 = s22 - d * np.conj(s11)
    gs = (B1 - np.sqrt(B1 ** 2 - 4 * abs(C1) ** 2 + 0j).real) / (2 * C1)
    gl = (B2 - np.sqrt(B2 ** 2 - 4 * abs(C2) ** 2 + 0j).real) / (2 * C2)
    return gs, gl


def gt(S, gs, gl):
    """Transducer gain for arbitrary source and load reflection coefficients."""
    num = (1 - abs(gs) ** 2) * abs(S[1, 0]) ** 2 * (1 - abs(gl) ** 2)
    den = abs((1 - S[0, 0] * gs) * (1 - S[1, 1] * gl) - S[0, 1] * S[1, 0] * gs * gl) ** 2
    return num / den
