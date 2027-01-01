import numpy as np
import pytest

import analysis as a
import hydrogen as h
import laguerre_lsm as l


def test_orthonormal():
    res = a.orthonormality()
    assert res["radial_max_error"] < 1e-8 and res["angular_max_error"] < 1e-8


def test_finite_difference_recovers_levels():
    assert all(row["rel_error"] < 1e-4 for row in a.eigen_table())


def test_node_rule():
    for (n, ell), row in zip(h.GRID, a.node_table()):
        assert (row["radial"], row["angular"]) == (n - ell - 1, ell)


def test_mean_radius():
    for row in a.radial_facts()["table"]:
        assert row["mean_r_numeric"] == pytest.approx(row["mean_r_formula"], rel=1e-6)


def test_extent_of_1s_and_4s():
    assert a.extent(1, 0)["iso_max_radius"] == pytest.approx(2.66, abs=0.02)
    assert a.extent(4, 0)["iso_max_radius"] == pytest.approx(33.8, abs=0.2)


def test_reduced_mass():
    assert h.energy_ev(1, reduced=True) == pytest.approx(-13.5983, abs=1e-4)


def test_invalid_quantum_numbers():
    with pytest.raises(ValueError):
        h.radial(2, 2, np.array([1.0]))
    with pytest.raises(ValueError):
        h.angular_real(1, 2, 0.3)


def test_lsm_close_to_tree():
    ref = l.binomial_put(exercise_dates=50)
    price, se = l.lsm_put(paths=50_000, seed=11)
    assert abs(price - ref) < 0.05 and se < 0.02
