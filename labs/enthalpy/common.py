"""Shared thermodynamic data.

Gas species: NASA Glenn polynomials shipped with Cantera (nasa_gas.yaml).
Liquid water: nasa_condensed.yaml. n-C12H26 gas is not in nasa_gas.yaml, so it
comes from nDodecane_Reitz.yaml (also shipped with Cantera).
"""
from functools import lru_cache

import cantera as ct

T_REF = 298.15  # K
P_REF = ct.one_atm
G0 = 9.80665  # m/s^2


@lru_cache(maxsize=None)
def species_table(filename):
    return {s.name: s for s in ct.Species.list_from_file(filename)}


def species(name):
    if name == "c12h26":
        return species_table("nDodecane_Reitz.yaml")[name]
    if name == "H2O(L)":
        return species_table("nasa_condensed.yaml")[name]
    return species_table("nasa_gas.yaml")[name]


def hf(name):
    """Standard enthalpy of formation at 298.15 K, J/mol."""
    return species(name).thermo.h(T_REF) / 1000.0


def molar_mass(composition):
    """g/mol from an element dictionary."""
    return sum(ct.Element(e).weight * n for e, n in composition.items())


def gas(names):
    return ct.Solution(thermo="ideal-gas", species=[species(n) for n in names])


AIR = "O2:1, N2:3.76"  # argon neglected
PRODUCTS = ["N2", "O2", "H2O", "CO2", "CO", "H2", "H", "O", "OH", "NO", "N",
            "HO2", "H2O2", "N2O", "NO2", "CH4", "CH3", "C2H2,acetylene",
            "C2H4", "HCO", "HCHO,formaldehy", "HCN", "NH3"]
