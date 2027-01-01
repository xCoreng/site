"""LHV and HHV at 298.15 K from enthalpies of formation."""
from common import hf, molar_mass

FUELS = {
    # name: (species, composition, liquid dHf J/mol or None, source)
    "hydrogen": ("H2", dict(H=2), None, None),
    "methane": ("CH4", dict(C=1, H=4), None, None),
    "iso-octane": ("C8H18,isooctane", dict(C=8, H=18), -259.3e3,
                   "https://webbook.nist.gov/cgi/cbook.cgi?ID=C540841&Mask=2"),
    "ethanol": ("C2H5OH", dict(C=2, H=6, O=1), -276e3,
                "https://webbook.nist.gov/cgi/cbook.cgi?ID=C64175&Mask=2"),
    "n-dodecane": ("c12h26", dict(C=12, H=26), -352.1e3,
                   "https://webbook.nist.gov/cgi/cbook.cgi?ID=C112403&Mask=2FF"),
}

# Published (LHV, HHV) in MJ/kg and what they refer to.
TOOLBOX = "https://www.engineeringtoolbox.com/fuels-higher-calorific-values-d_169.html"
PUBLISHED = {
    "hydrogen": dict(LHV=120.0, HHV=141.7, source=TOOLBOX),
    "methane": dict(LHV=50.0, HHV=55.5, source=TOOLBOX),
    "ethanol": dict(LHV=26.7, HHV=29.7, source=TOOLBOX),
    # NIST measured liquid combustion enthalpy (-kJ/mol) gives HHV only
    "iso-octane": dict(HHV=5461.3 / 114.229, source=FUELS["iso-octane"][3]),
    "n-dodecane": dict(HHV=8086.0 / 170.335,
                       source=FUELS["n-dodecane"][3]),
}


def heating_value(name, liquid_fuel=False, liquid_water=False):
    """MJ per kg of fuel."""
    sp, comp, hf_liq, _ = FUELS[name]
    h_fuel = hf_liq if liquid_fuel else hf(sp)
    c, h = comp.get("C", 0), comp.get("H", 0)
    h_water = hf("H2O(L)") if liquid_water else hf("H2O")
    dh = c * hf("CO2") + h / 2 * h_water - h_fuel  # O2 has dHf = 0
    return -dh / molar_mass(comp) / 1000.0


def run():
    out = {}
    for name, (sp, comp, hf_liq, src) in FUELS.items():
        row = dict(M_g_mol=molar_mass(comp), dHf_gas_kJ_mol=hf(sp) / 1000,
                   LHV_gas_fuel=heating_value(name),
                   HHV_gas_fuel=heating_value(name, liquid_water=True),
                   published=PUBLISHED[name])
        if hf_liq is not None:
            row.update(dHf_liquid_kJ_mol=hf_liq / 1000,
                       LHV_liquid_fuel=heating_value(name, True),
                       HHV_liquid_fuel=heating_value(name, True, True))
        out[name] = row
    return out
