"""Hydrogen atom in the non-relativistic Coulomb model, atomic units (a0 = 1, E in hartree)."""
from math import factorial, sqrt, pi

import numpy as np
from scipy.special import eval_genlaguerre, lpmv

HARTREE_EV = 27.211386245981          # CODATA 2022
RYDBERG_EV = HARTREE_EV / 2           # infinite nuclear mass
PROTON_ELECTRON_MASS = 1836.152673426  # CODATA 2022
LETTERS = "spdf"


def radial(n, l, r):
    """Normalised radial function R_nl(r), integral of R^2 r^2 dr = 1."""
    if not (n >= 1 and 0 <= l < n):
        raise ValueError("require n >= 1 and 0 <= l < n")
    rho = 2.0 * np.asarray(r, dtype=float) / n
    norm = sqrt((2.0 / n) ** 3 * factorial(n - l - 1) / (2 * n * factorial(n + l)))
    return norm * np.exp(-rho / 2) * rho**l * eval_genlaguerre(n - l - 1, 2 * l + 1, rho)


def angular_real(l, m, theta, phi=0.0):
    """Real spherical harmonic, unit norm on the sphere. m>0 cosine type, m<0 sine type."""
    am = abs(m)
    if am > l:
        raise ValueError("require |m| <= l")
    k = sqrt((2 * l + 1) / (4 * pi) * factorial(l - am) / factorial(l + am))
    p = (-1) ** am * lpmv(am, l, np.cos(theta))  # remove the Condon-Shortley sign
    if m == 0:
        return k * p * np.ones_like(np.asarray(phi, dtype=float) + np.asarray(theta, dtype=float))
    trig = np.cos(am * np.asarray(phi)) if m > 0 else np.sin(am * np.asarray(phi))
    return sqrt(2) * k * p * trig


def psi(n, l, m, r, theta, phi=0.0):
    return radial(n, l, r) * angular_real(l, m, theta, phi)


def energy(n):
    return -0.5 / n**2


def reduced_mass_factor():
    return PROTON_ELECTRON_MASS / (1 + PROTON_ELECTRON_MASS)


def energy_ev(n, reduced=False):
    return -RYDBERG_EV / n**2 * (reduced_mass_factor() if reduced else 1.0)


def mean_radius(n, l):
    return 0.5 * (3 * n * n - l * (l + 1))


def name(n, l):
    return f"{n}{LETTERS[l]}"


GRID = [(n, l) for n in range(1, 5) for l in range(n)]  # the ten m = 0 panels
