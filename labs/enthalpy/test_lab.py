import pytest

import cycles
import derived
import flame
import heating_values
import piston
import profiles
import rocket


def test_piston_first_law_closes():
    r = piston.run()
    assert r["dH_J"] == pytest.approx(r["dU_J"] + r["p_dV_J"], rel=1e-9)


@pytest.mark.parametrize("fuel", ["hydrogen", "methane", "ethanol"])
def test_lhv_matches_published(fuel):
    liquid = fuel == "ethanol"
    got = heating_values.heating_value(fuel, liquid_fuel=liquid)
    assert got == pytest.approx(heating_values.PUBLISHED[fuel]["LHV"], rel=0.01)


def test_constant_volume_flame_is_hotter():
    assert flame.flame("ethanol", 1.0, "UV")[0] > flame.flame("ethanol", 1.0, "HP")[0]


def test_variable_properties_lower_otto_efficiency():
    assert (cycles.cycle("otto", 10)["efficiency"]
            < cycles.textbook("otto", 10)["efficiency"])


def test_rocket_matches_cea():
    ref = rocket.CEA_CASE
    got = rocket.performance(ref)
    assert got["shifting"]["T_chamber_K"] == pytest.approx(ref["T_chamber_K"], rel=0.005)
    assert got["shifting"]["isp_vac_s"] == pytest.approx(ref["isp_vac_shifting_s"], rel=0.005)
    assert got["frozen_throat"]["isp_vac_s"] == pytest.approx(ref["isp_vac_frozen_throat_s"], rel=0.005)
    assert got["shifting"]["isp_vac_s"] > got["frozen_throat"]["isp_vac_s"] > got["frozen"]["isp_vac_s"]


def test_profiles_end_points_match_the_models():
    rows = profiles.nozzle_stations()
    ref = rocket.performance(rocket.ENGINES["RS-25 (LOX/LH2)"])["shifting"]
    assert rows[-1]["u_m_s"] == pytest.approx(ref["u_exit_m_s"], rel=1e-3)
    assert rows[-1]["T_K"] == pytest.approx(ref["T_exit_K"], rel=1e-3)
    assert all(a["u_m_s"] < b["u_m_s"] for a, b in zip(rows[1:], rows[2:]))
    otto = profiles.pv("otto", 10)
    assert otto["heat_addition"][-1][1] == pytest.approx(cycles.cycle("otto", 10)["p3_bar"], rel=1e-6)


def test_derived_arithmetic():
    d = derived.run()
    assert d["methane"]["HHV_MJ_kg"] == pytest.approx(55.5, abs=0.05)
    assert d["methane"]["LHV_MJ_kg"] == pytest.approx(50.0, abs=0.05)
    assert d["spark_spread"]["spark_spread_USD_MWh"] == pytest.approx(32.0)
    assert d["brazil"]["e32_180_days_end"] == "2027-01-28"


def test_article_listing_matches_the_lab():
    import runpy
    from pathlib import Path

    ns = runpy.run_path(str(Path(__file__).with_name("enthalpy_piston.py")))
    assert ns["Q"] == pytest.approx(piston.run()["Q_J"], rel=1e-6)


def test_compressor_starts_at_one_bar():
    assert cycles.turbo()["compressor_work_J_kg_air"] == pytest.approx(65.8e3, rel=0.005)


def test_rs25_share_counts_only_burnable_hydrogen():
    r = derived.rs25()
    assert r["burnable_H2_fraction"] == pytest.approx(0.76, abs=0.005)
    assert r["kinetic_share_pct"] == pytest.approx(75.7, abs=0.5)
