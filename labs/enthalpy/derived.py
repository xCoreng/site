"""Arithmetic used in the article that is not a thermodynamic model run.

Inputs are published values (reference numbers refer to the article's sources)
or hypothetical prices, flagged as such.
"""
from datetime import date, timedelta

import rocket
from common import hf, molar_mass

# NIST WebBook formation enthalpies at 298.15 K, kJ/mol
DHF = dict(CH4=-74.6, CO2=-393.51, H2O_g=-241.826, H2O_l=-285.830)
M_CH4 = 16.043  # g/mol
G0 = 9.80665
# AFDC / GREET heating values
LHV_GASOLINE, HHV_GASOLINE = 43.448, 46.536  # MJ/kg
LHV_DIESEL = 42.6  # MJ/kg
E0_LHV, E0_HHV = 116090.0, 124340.0  # Btu/gal, upper AFDC bound
E100_LHV, E100_HHV = 76330.0, 84530.0


def methane():
    liquid = DHF["CO2"] + 2 * DHF["H2O_l"] - DHF["CH4"]
    vapour = DHF["CO2"] + 2 * DHF["H2O_g"] - DHF["CH4"]
    return dict(dH_liquid_water_kJ_mol=liquid, dH_vapour_water_kJ_mol=vapour,
                HHV_MJ_kg=-liquid / M_CH4, LHV_MJ_kg=-vapour / M_CH4,
                difference_kJ_mol=vapour - liquid, HHV_over_LHV=liquid / vapour)


def engines():
    def bsfc(eta, lhv):
        return 3600.0 / (eta * lhv)

    return dict(bsfc_gasoline_eta035_g_kWh=bsfc(0.35, LHV_GASOLINE),
                bsfc_diesel_eta05309_g_kWh=bsfc(0.5309, LHV_DIESEL),
                efficiency_ratio_hhv_over_lhv_basis=LHV_GASOLINE / HHV_GASOLINE,
                reported_efficiency_drop_if_hhv_pct=100 * (1 - LHV_GASOLINE / HHV_GASOLINE))


def rs25():
    c = 452.3 * G0
    of = 6.03
    stoich_of = molar_mass(dict(O=2)) / (2 * molar_mass(dict(H=2)))  # kg O2 per kg H2
    burnable = of / stoich_of  # share of the hydrogen the oxygen can burn
    per_kg = burnable * 120.21 / (1 + of)  # gaseous reactants, MJ per kg propellant
    # same balance from the liquid propellants to gaseous products at 298.15 K
    n_o2 = of / (1 + of) / molar_mass(dict(O=2)) * 1000  # mol per kg propellant
    h_products = 2 * n_o2 * hf("H2O")  # the excess H2 has zero enthalpy of formation
    cryogenic = (rocket.mixture_enthalpy("H2(L)", of) - h_products) / 1e6
    return dict(sea_level_over_vacuum_thrust=418000.0 / 512300.0,
                effective_exhaust_velocity_m_s=c, kinetic_MJ_kg=c * c / 2 / 1e6,
                stoich_of=stoich_of, burnable_H2_fraction=burnable,
                available_heat_per_kg_propellant_MJ=per_kg,
                available_heat_cryogenic_MJ=cryogenic,
                kinetic_share_pct=100 * (c * c / 2 / 1e6) / per_kg)


def power():
    eta_lhv = 0.643  # GE 9HA.02 2x1 vendor rating
    eta_hhv = eta_lhv * 0.9  # IEA gas NCV = 0.9 GCV
    return dict(eta_hhv_pct=100 * eta_hhv, heat_rate_hhv_btu_kWh=3412 / eta_hhv,
                mmbtu_per_MWh=3.412)


def spark_spread():
    """Hypothetical prices, not market data."""
    power_price, gas_price, hr = 60.0, 4.0, 7000.0
    fuel = gas_price * hr / 1000.0
    return dict(hypothetical=True, gas_USD_MWh_thermal=gas_price * 3.412,
                power_USD_MWh=power_price, gas_USD_MMBtu=gas_price,
                heat_rate_btu_kWh=hr, fuel_cost_USD_MWh=fuel,
                spark_spread_USD_MWh=power_price - fuel,
                spread_if_lhv_heat_rate_used_USD_MWh=power_price - gas_price * hr * 0.9 / 1000.0,
                sensitivity=[dict(gas_USD_MMBtu=g, heat_rate=h, spread=power_price - g * h / 1000.0)
                             for g in (3.0, 4.0, 6.0, 8.0) for h in (6000.0, 7000.0, 10000.0)])


def blend(e):
    lhv = e * E100_LHV + (1 - e) * E0_LHV
    hhv = e * E100_HHV + (1 - e) * E0_HHV
    return dict(ethanol_fraction=e, LHV_btu_gal=lhv, HHV_btu_gal=hhv,
                E100_over_blend_pct=100 * E100_LHV / lhv)


def brazil():
    return dict(
        estimate="ideal volumetric mixing; E0 taken at the upper AFDC bound",
        blends={f"E{int(e * 100)}": blend(e) for e in (0.27, 0.30, 0.32)},
        anp_6_12_dec_2026=dict(gasoline_c_BRL_L=6.46, ethanol_BRL_L=4.37,
                               ratio_pct=100 * 4.37 / 6.46),
        e32_180_days_end=str(date(2026, 8, 1) + timedelta(days=180)))


def run():
    return dict(methane=methane(), engines=engines(), rs25=rs25(), power=power(),
                spark_spread=spark_spread(), brazil=brazil())
