import numpy as np
from data import make
from features import T, anscombe, sma, ema, encode, crosses_within
from world import World, simulate, forward_filter


def test_sma_matches_a_direct_mean():
    x = np.random.default_rng(1).random((3, 60))
    assert np.allclose(sma(x, 14)[:, -1], x[:, -14:].mean(1))


def test_ema_of_a_constant_is_the_constant():
    assert np.allclose(ema(np.full((1, 50), 7.0), 34), 7.0)


def test_filter_is_a_probability_distribution():
    y = simulate(World(), 8, 120, np.random.default_rng(2))[0]
    post, art = forward_filter(World(), y)
    assert np.allclose(post.sum((1, 2)), 1) and np.allclose(art.sum(1), 1)


def test_filter_recognises_an_obvious_dropout():
    y = np.full((1, 60), 400)
    y[0, -1] = 100
    assert forward_filter(World(), y)[1][0, 2] > 0.9


def test_encoding_does_not_look_ahead():
    y = simulate(World(), 4, T + 10, np.random.default_rng(3))[0]
    changed = y.copy()
    changed[:, T - 20:] += 500          # alter the last 20 samples of the window
    a, b = encode(y[:, :T])[0], encode(changed[:, :T])[0]
    assert (a[:, :-20] == b[:, :-20]).all() and (a[:, -20:] != b[:, -20:]).any()


def test_crossover_label_uses_only_the_horizon():
    x = np.linspace(900, 100, T + 10).astype(int)[None]
    assert not crosses_within(x, T, (14, 34), "sma")[0]
    y = np.concatenate([np.linspace(600, 100, T).astype(int), np.full(10, 3000)])[None]
    assert crosses_within(y, T, (14, 34), "sma")[0]


def test_labels_are_reproducible():
    a, b = make(200, 5), make(200, 5)
    assert all((a[k] == b[k]).all() for k in a)
