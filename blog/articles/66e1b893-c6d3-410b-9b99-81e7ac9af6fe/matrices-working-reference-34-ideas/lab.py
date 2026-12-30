"""Lab for "Matrices: A Working Reference in 34 Ideas" (xCoreng Technologies).

Run:  python3 lab.py
Writes output.txt and results.json next to this file. All data are synthetic or invented.
Needs NumPy and SciPy. Seed fixed below. Exit status is non-zero if any check fails.
"""
import json
import math
import os
import sys
import time

import numpy as np
import scipy
import scipy.linalg as sla
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261230
rng = np.random.default_rng(SEED)
R = {"seed": SEED, "data": "synthetic or invented", "numpy": np.__version__, "scipy": scipy.__version__}
LOG, FAIL = [], []


def say(text=""):
    LOG.append(str(text))


def check(name, ok):
    say(f"[{'PASS' if ok else 'FAIL'}] {name}")
    if not ok:
        FAIL.append(name)


def close(a, b, tol=1e-9):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=tol, atol=tol)


def put(key, value):
    def conv(v):
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, (np.floating, np.integer, np.bool_)):
            return v.item()
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [conv(x) for x in v]
        return v
    R[key] = conv(value)
    if len(json.dumps(R[key])) < 300:
        say(f"    {key} = {R[key]}")


def head(n, name):
    say()
    say(f"== {n}. {name}")


I2, I3 = np.eye(2), np.eye(3)
M = np.array([[1, 2, 3], [4, 5, 6]])
N = np.array([[1, 0], [0, 1], [1, 1]])
X = np.array([[1, 2], [3, 4]])
Y = np.array([[5, 0], [-1, 2]])
Z = np.array([[2, -1], [0, 3]])
A = np.array([[2.0, 1.0], [1.0, 3.0]])
B = np.array([[2.0, 0.0, 1.0], [1.0, 3.0, 2.0], [1.0, 1.0, 4.0]])

head("1-4", "definition, order, types, equality")
check("order of M is 2x3 and a_23 = 6", M.shape == (2, 3) and M[1, 2] == 6)
D = np.diag([4, 0, 7])
check("diagonal matrix may have zero diagonal entries (diag(4,0,7))", close(D, np.diag(np.diag(D))))
S = np.array([[2, 7], [7, 5]])
K = np.array([[0, 3], [-3, 0]])
check("symmetric / skew examples", close(S.T, S) and close(K.T, -K) and np.all(np.diag(K) == 0))
Sq = np.array([[1, 4], [2, 3]])
sym, skew = (Sq + Sq.T) / 2, (Sq - Sq.T) / 2
check("A = sym + skew split", close(sym + skew, Sq) and close(sym, [[1, 3], [3, 3]]) and close(skew, [[0, 1], [-1, 0]]))
check("skew matrix of odd order has zero determinant",
      abs(np.linalg.det(np.array([[0, 2, -1], [-2, 0, 4], [1, -4, 0]]))) < 1e-9)
a1, b1 = 0.1 + 0.2, 0.3
check("0.1+0.2 != 0.3 exactly but allclose", a1 != b1 and np.isclose(a1, b1))
put("float_sum", a1)

head("5-9", "transpose, addition, scalar, product, properties")
check("transpose of M", close(M.T, [[1, 4], [2, 5], [3, 6]]))
check("X+Y and X-Y", close(X + Y, [[6, 2], [2, 6]]) and close(X - Y, [[-4, 2], [4, 2]]))
check("3X", close(3 * X, [[3, 6], [9, 12]]))
check("MN", close(M @ N, [[4, 5], [10, 11]]))
check("NM is 3x3", close(N @ M, [[1, 2, 3], [4, 5, 6], [5, 7, 9]]))
check("XY, YX differ", close(X @ Y, [[3, 4], [11, 8]]) and close(Y @ X, [[5, 10], [5, 6]]))
for name, ok in {
    "commutative addition": close(X + Y, Y + X),
    "associative addition": close((X + Y) + Z, X + (Y + Z)),
    "scalar distributes": close(3 * (X + Y), 3 * X + 3 * Y),
    "associative product": close((X @ Y) @ Z, X @ (Y @ Z)),
    "distributive product": close(X @ (Y + Z), X @ Y + X @ Z),
    "(A+B)^T": close((X + Y).T, X.T + Y.T),
    "(AB)^T": close((M @ N).T, N.T @ M.T),
    "(A^T)^T": close(M.T.T, M),
}.items():
    check(name, ok)
P1, P2 = np.diag([1, 0]), np.diag([0, 1])
check("nonzero matrices with zero product", close(P1 @ P2, np.zeros((2, 2))))
check("float addition is not associative", (1e16 + -1e16) + 1.0 == 1.0 and 1e16 + (-1e16 + 1.0) != 1.0)
put("float_assoc", [(1e16 + -1e16) + 1.0, 1e16 + (-1e16 + 1.0)])
# chain order: (10x1000)(1000x5)(5x800)
d0, d1, d2, d3 = 10, 1000, 5, 800
put("chain_left", d0 * d1 * d2 + d0 * d2 * d3)
put("chain_right", d1 * d2 * d3 + d0 * d1 * d3)
check("chain order costs", R["chain_left"] == 90000 and R["chain_right"] == 12000000)

head("10-14", "inverse, determinants, adjugate, results")
Ai = np.array([[0.6, -0.2], [-0.2, 0.4]])
check("2x2 inverse formula", close(np.linalg.inv(A), Ai) and close(A @ Ai, I2))
check("det A = 5", close(np.linalg.det(A), 5.0))
# Leontief: invented two-sector economy
T = np.array([[0.2, 0.3], [0.4, 0.1]])
d = np.array([100.0, 200.0])
q = np.linalg.solve(np.eye(2) - T, d)
check("Leontief balance q = Tq + d", close(T @ q + d, q))
put("leontief_q", q)
put("leontief_inverse", np.linalg.inv(np.eye(2) - T))


def det3(m):
    a, b, c, dd, e, f, g, h, i = m.ravel()
    return a * (e * i - f * h) - b * (dd * i - f * g) + c * (dd * h - e * g)


check("3x3 expansion on B = 18", close(det3(B), 18.0) and close(np.linalg.det(B), 18.0))
for _ in range(100):
    m = rng.integers(-9, 10, (3, 3)).astype(float)
    assert abs(det3(m) - np.linalg.det(m)) < 1e-8
check("3x3 formula equals LAPACK determinant on 100 random integer matrices", True)


def cofactors(m):
    n = m.shape[0]
    return np.array([[(-1) ** (i + j) * np.linalg.det(np.delete(np.delete(m, i, 0), j, 1))
                      for j in range(n)] for i in range(n)])


adjB = cofactors(B).T
put("cofactors_B", np.rint(cofactors(B)))
put("adj_B", np.rint(adjB))
check("adj B values", close(adjB, [[10, 1, -3], [-2, 7, -3], [-2, -2, 6]]))
check("B adj B = det I", close(B @ adjB, 18 * I3) and close(adjB @ B, 18 * I3))
check("inverse = adj/det", close(np.linalg.inv(B), adjB / 18))
sing = np.array([[1.0, 2, 3], [4, 5, 6], [7, 8, 9]])
check("A adj A = 0 for a singular matrix", close(sing @ cofactors(sing).T, np.zeros((3, 3)), 1e-8))
check("det A^T = det A", close(np.linalg.det(B.T), 18.0))
check("det kA = k^n det A", close(np.linalg.det(2 * B), 8 * 18.0))
check("det AB = det A det B", close(np.linalg.det(B @ sing + B), np.linalg.det(B) * np.linalg.det(sing + I3)))
C3 = np.array([[1.0, 1, 0], [0, 2, 1], [1, 0, 1]])
check("det product", close(np.linalg.det(B @ C3), 18 * np.linalg.det(C3)))
put("det_C3", np.linalg.det(C3))
small = 0.1 * np.eye(100)
put("det_small", np.linalg.det(small))
put("cond_small", np.linalg.cond(small))
check("tiny determinant, perfectly conditioned", R["det_small"] < 1e-99 and close(R["cond_small"], 1.0))
put("factorial_20", math.factorial(20))
# figure: unit cube mapped by B
cube = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)], float)
put("fig_determinant", {"matrix": B, "cube_vertices": cube, "image_vertices": cube @ B.T, "det": 18.0})
put("fig_types", {"row": [[1, 2, 3]], "column": [[1], [2], [3]], "square": [[1, 2], [3, 4]], "zero": [[0, 0], [0, 0]],
                  "identity": np.eye(3), "diagonal": D, "scalar": 5 * np.eye(3), "symmetric": S, "skew": K})
put("fig_product", {"A": M, "B": N, "C": M @ N, "highlight": "c21 = 4*1 + 5*0 + 6*1 = 10"})

head(15, "trace")
check("tr(XY)=tr(YX)=11", np.trace(X @ Y) == 11 and np.trace(Y @ X) == 11)
w = np.array([0.6, 0.4])
Sig = np.array([[0.04, 0.006], [0.006, 0.09]])
var = w @ Sig @ w
put("port_var", var)
put("port_vol", math.sqrt(var))
check("portfolio variance equals trace form", close(var, np.trace(Sig @ np.outer(w, w))) and close(var, 0.03168))

head(16, "Hadamard and Kronecker")
check("Hadamard", close(X * Y, [[5, 0], [-3, 8]]))
check("Kronecker X (x) I2", close(np.kron(X, I2), [[1, 0, 2, 0], [0, 1, 0, 2], [3, 0, 4, 0], [0, 3, 0, 4]]))
vec = lambda m: m.reshape(-1, order="F")
check("vec(AXB) = (B^T (x) A) vec X", close(vec(X @ Y @ Z), np.kron(Z.T, X) @ vec(Y)))
check("Schur product theorem instance",
      np.all(np.linalg.eigvalsh(A * np.array([[1, 0.5], [0.5, 1]])) > 0))

head(17, "block matrices and Sherman-Morrison-Woodbury")
u = np.array([1.0, 0.0])
Au = Ai @ u
upd = Ai - np.outer(Au, u @ Ai) / (1 + u @ Au)
check("Sherman-Morrison small example", close(upd, [[0.375, -0.125], [-0.125, 0.375]]) and close(upd, np.linalg.inv(A + np.outer(u, u))))
put("sm_denominator", 1 + u @ Au)
# factor model: Sigma = diag + B F B^T
n, k = 2000, 5
Bf = rng.normal(0, 1, (n, k))
F = np.diag(np.linspace(0.04, 0.01, k))
dvec = rng.uniform(0.01, 0.09, n)
rhs = rng.normal(0, 1, n)
dense = np.diag(dvec) + Bf @ F @ Bf.T
x_dense = np.linalg.solve(dense, rhs)
Di_r, Di_B = rhs / dvec, Bf / dvec[:, None]
x_wood = Di_r - Di_B @ np.linalg.solve(np.linalg.inv(F) + Bf.T @ Di_B, Bf.T @ Di_r)
err = np.linalg.norm(x_wood - x_dense) / np.linalg.norm(x_dense)
put("woodbury_rel_diff", err)
check("Woodbury equals dense solve (n=2000, k=5)", err < 1e-9)
M4 = np.block([[B, np.ones((3, 1))], [np.ones((1, 3)), np.array([[5.0]])]])
schur = 5 - np.ones(3) @ np.linalg.solve(B, np.ones(3))
check("block determinant via Schur complement", close(np.linalg.det(M4), np.linalg.det(B) * schur))
put("schur_value", schur)

head(18, "norms")
s = np.linalg.svd(X, compute_uv=False)
norms = {"one": np.linalg.norm(X, 1), "inf": np.linalg.norm(X, np.inf), "fro": np.linalg.norm(X), "two": s[0], "nuclear": s.sum()}
put("norms_X", norms)
check("norm values", norms["one"] == 6 and norms["inf"] == 7 and close(norms["fro"], math.sqrt(30))
      and close(norms["two"], math.sqrt(15 + math.sqrt(221))) and close(norms["nuclear"], math.sqrt(34)))

head(19, "rank and four subspaces")
check("rank of 1..9 matrix is 2", np.linalg.matrix_rank(sing) == 2)
nv = np.array([1.0, -2, 1])
check("null and left null vector (1,-2,1)", close(sing @ nv, np.zeros(3)) and close(nv @ sing, np.zeros(3)))
check("row space orthogonal to null space", close(sing[:2] @ nv, np.zeros(2)))
put("sing_det_float", np.linalg.det(sing))
put("sing_sv", np.linalg.svd(sing, compute_uv=False))
put("fig_subspaces", {"matrix": sing, "m": 3, "n": 3, "rank": 2, "row_space_basis": sing[:2],
                      "column_space_basis": sing[:, :2].T, "null_basis": nv, "left_null_basis": nv})

head("20-21", "elimination and LU")
E = np.array([[2.0, 1, 1], [4, -6, 0], [-2, 7, 2]])
b = np.array([5.0, -2, 9])
L = np.array([[1.0, 0, 0], [2, 1, 0], [-1, -1, 1]])
U = np.array([[2.0, 1, 1], [0, -8, -2], [0, 0, 1]])
y = sla.solve_triangular(L, b, lower=True)
x = sla.solve_triangular(U, y)
check("LU = E", close(L @ U, E))
check("forward and back substitution", close(y, [5, -12, 2]) and close(x, [1, 1, 2]))
check("det E = product of pivots = -16", close(np.prod(np.diag(U)), -16) and close(np.linalg.det(E), -16))
Pm, Lp, Up = sla.lu(E)
check("pivoted PA=LU", close(Pm @ Lp @ Up, E) and np.all(np.abs(Lp) <= 1 + 1e-12))
tiny = np.array([[1e-20, 1.0], [1.0, 1.0]])
tb = np.array([1.0, 2.0])
m21 = tiny[1, 0] / tiny[0, 0]
x2 = (tb[1] - m21 * tb[0]) / (tiny[1, 1] - m21 * tiny[0, 1])
x1 = (tb[0] - x2) / tiny[0, 0]
put("nopivot_solution", [x1, x2])
put("pivot_solution", np.linalg.solve(tiny, tb))
check("no pivoting fails, pivoting succeeds", abs(x1 - 1) > 0.5 and close(R["pivot_solution"], [1, 1]))

head(22, "positive definite and Cholesky")
Sp = np.array([[4.0, 2, 2], [2, 5, 3], [2, 3, 6]])
Lc = np.array([[2.0, 0, 0], [1, 2, 0], [1, 1, 2]])
check("Cholesky factor", close(np.linalg.cholesky(Sp), Lc) and close(Lc @ Lc.T, Sp))
check("det from Cholesky = 64", close(np.linalg.det(Sp), 64))
bad = np.array([[1.0, 0.9, 0.7], [0.9, 1.0, 0.3], [0.7, 0.3, 1.0]])
ev = np.linalg.eigvalsh(bad)
put("bad_corr_eigs", ev)
put("bad_corr_det", np.linalg.det(bad))
try:
    np.linalg.cholesky(bad)
    failed = False
except np.linalg.LinAlgError:
    failed = True
check("plausible-looking correlation matrix is not PSD", ev[0] < 0 and failed)
# MAR21.6 scenarios on an invented correlation matrix
rho = np.array([[1.0, 0.9, 0.9], [0.9, 1.0, 0.65], [0.9, 0.65, 1.0]])
high = np.minimum(1.25 * rho, 1.0)
low = np.maximum(2 * rho - 1.0, 0.75 * rho)
for m in (high, low):
    np.fill_diagonal(m, 1.0)
put("basel", {"medium": rho, "high": high, "low": low,
              "min_eig": [np.linalg.eigvalsh(m)[0] for m in (rho, high, low)]})
check("medium scenario is PD, high scenario is not PSD",
      np.linalg.eigvalsh(rho)[0] > 0 and np.linalg.eigvalsh(high)[0] < 0)
C = np.array([[1.0, 0.8], [0.8, 1.0]])
L2 = np.linalg.cholesky(C)
z = rng.standard_normal((200000, 2))
sim = np.corrcoef((z @ L2.T).T)[0, 1]
put("sim_corr", sim)
check("Cholesky simulation reproduces correlation 0.8", abs(sim - 0.8) < 0.005 and close(L2, [[1, 0], [0.8, 0.6]]))

head("23-24", "orthogonal and QR")
Qr = np.array([[0.6, -0.8], [0.8, 0.6]])
check("Q orthogonal, det 1, preserves length",
      close(Qr.T @ Qr, I2) and close(np.linalg.det(Qr), 1) and close(np.linalg.norm(Qr @ [3, 4]), 5))
G = np.array([[3.0, 1], [4, 2]])
Rr = np.array([[5.0, 2.2], [0, 0.4]])
check("QR by Gram-Schmidt", close(Qr @ Rr, G))
qh, rh = np.linalg.qr(G)
sg = np.sign(np.diag(rh))
check("Householder QR agrees up to signs", close(qh * sg, Qr) and close(rh * sg[:, None], Rr))
# loss of orthogonality: classical vs modified Gram-Schmidt on an ill-conditioned basis
H = sla.hilbert(10)


def gram_schmidt(V, modified):
    Qm = np.zeros_like(V)
    for j in range(V.shape[1]):
        v = V[:, j].copy()
        for i in range(j):
            v -= (Qm[:, i] @ (v if modified else V[:, j])) * Qm[:, i]
        Qm[:, j] = v / np.linalg.norm(v)
    return Qm


loss = {name: np.linalg.norm(Qx.T @ Qx - np.eye(10)) for name, Qx in
        [("classical_gs", gram_schmidt(H, False)), ("modified_gs", gram_schmidt(H, True)), ("householder", np.linalg.qr(H)[0])]}
put("orth_loss", loss)
check("orthogonality loss ordering", loss["classical_gs"] > loss["modified_gs"] > loss["householder"] and loss["householder"] < 1e-13)

head(25, "least squares and pseudo-inverse")
V = np.array([[1.0, 0], [1, 1], [1, 2]])
yy = np.array([1.0, 2, 4])
beta = np.linalg.lstsq(V, yy, rcond=None)[0]
res = yy - V @ beta
check("normal equations", close(V.T @ V, [[3, 3], [3, 5]]) and close(V.T @ yy, [7, 10]))
check("fit 5/6 + 3/2 x", close(beta, [5 / 6, 1.5]) and close(res, [1 / 6, -1 / 3, 1 / 6]) and close(V.T @ res, [0, 0]))
check("pinv gives the same", close(np.linalg.pinv(V) @ yy, beta))
Vp = np.linalg.pinv(sing)
check("four Penrose conditions", close(sing @ Vp @ sing, sing) and close(Vp @ sing @ Vp, Vp)
      and close((sing @ Vp).T, sing @ Vp) and close((Vp @ sing).T, Vp @ sing))
put("fig_leastsquares", {"col1": V[:, 0], "col2": V[:, 1], "y": yy, "projection": V @ beta, "residual": res, "beta": beta})
# normal equations vs QR on a polynomial fit
tt = np.linspace(0, 1, 100)
Vd = np.vander(tt, 12, increasing=True)
truth = np.ones(12)
yv = Vd @ truth
e_ne = np.linalg.norm(np.linalg.solve(Vd.T @ Vd, Vd.T @ yv) - truth) / np.linalg.norm(truth)
qq, rr = np.linalg.qr(Vd)
e_qr = np.linalg.norm(sla.solve_triangular(rr, qq.T @ yv) - truth) / np.linalg.norm(truth)
put("poly_cond", np.linalg.cond(Vd))
put("poly_cond_normal", np.linalg.cond(Vd.T @ Vd))
put("poly_err_normal", e_ne)
put("poly_err_qr", e_qr)
check("QR beats normal equations", e_qr < e_ne / 100)

head("26-27", "eigenvalues and spectral theorem")
lam, Vec = np.linalg.eigh(A)
check("eigenvalues (5 -+ sqrt5)/2", close(lam, [(5 - 5 ** .5) / 2, (5 + 5 ** .5) / 2]))
put("eig_A", lam)
put("eigvec_A", Vec.T)
check("trace and det from eigenvalues", close(lam.sum(), 5) and close(lam.prod(), 5))
check("A = Q L Q^T", close(Vec @ np.diag(lam) @ Vec.T, A) and close(Vec.T @ Vec, I2))
check("sqrt of A via spectrum", close((Vec * np.sqrt(lam)) @ (Vec.T @ (Vec * np.sqrt(lam))) @ Vec.T, A))
J = np.array([[2.0, 1], [0, 2]])
check("Jordan block has one eigenvector", np.linalg.matrix_rank(J - 2 * I2) == 1)
v = np.array([1.0, 0])
steps = []
for it in range(12):
    v = A @ v
    v /= np.linalg.norm(v)
    steps.append(v @ A @ v)
put("power_iter", steps)
check("power iteration converges", abs(steps[-1] - lam[1]) < 1e-8)
th = np.linspace(0, 2 * np.pi, 121)
circle = np.c_[np.cos(th), np.sin(th)]
put("fig_eigen", {"matrix": A, "circle": circle, "image": circle @ A.T, "eigenvalues": lam, "eigenvectors_rows": Vec.T})

head(28, "SVD")
W = np.array([[3.0, 0], [4, 5]])
Us, ss, Vt = np.linalg.svd(W)
check("singular values sqrt45, sqrt5", close(ss, [45 ** .5, 5 ** .5]) and close(ss.prod(), 15))
check("reconstruction", close(Us @ np.diag(ss) @ Vt, W))
W1 = ss[0] * np.outer(Us[:, 0], Vt[0])
check("best rank-1 approximation", close(W1, [[1.5, 1.5], [4.5, 4.5]]) and close(np.linalg.norm(W - W1, 2), ss[1]))
put("svd_W", {"sigma": ss, "U": Us, "Vt": Vt, "rank1": W1, "energy_rank1": ss[0] ** 2 / (ss ** 2).sum()})
put("fig_svd", {"matrix": W, "circle": circle, "image": circle @ W.T, "U_columns": Us.T, "V_columns": Vt, "sigma": ss})

head(29, "condition number")
Kc = np.array([[1.0, 1], [1, 1.0001]])
xa = np.linalg.solve(Kc, [2, 2.0001])
xb = np.linalg.solve(Kc, [2, 2.0002])
check("perturbation example", close(xa, [1, 1], 1e-8) and close(xb, [0, 2], 1e-8))
put("cond_K", np.linalg.cond(Kc))
put("rel_change_b", 0.0001 / np.linalg.norm([2, 2.0001]))
put("rel_change_x", np.linalg.norm(xb - xa) / np.linalg.norm(xa))
check("kappa(W) = 3", close(np.linalg.cond(W), 3))
hil = []
for m in (4, 8, 12):
    h = sla.hilbert(m)
    one = np.ones(m)
    rhs_h = h @ one
    x_s = np.linalg.solve(h, rhs_h)
    x_i = np.linalg.inv(h) @ rhs_h
    hil.append({"n": m, "cond": np.linalg.cond(h),
                "err_solve": np.linalg.norm(x_s - one) / np.linalg.norm(one),
                "err_inv": np.linalg.norm(x_i - one) / np.linalg.norm(one),
                "res_solve": np.linalg.norm(h @ x_s - rhs_h) / np.linalg.norm(rhs_h),
                "res_inv": np.linalg.norm(h @ x_i - rhs_h) / np.linalg.norm(rhs_h)})
put("hilbert", hil)
for r in hil:
    say("    hilbert " + ", ".join(f"{a}={b:.3g}" for a, b in r.items()))
check("solve has smaller residual than explicit inverse at n=12", hil[-1]["res_solve"] < hil[-1]["res_inv"] / 100)
put("fig_conditioning", {"matrix": Kc, "line1": "x1 + x2 = 2", "line2_a": "x1 + 1.0001 x2 = 2.0001",
                         "line2_b": "x1 + 1.0001 x2 = 2.0002", "solution_a": xa, "solution_b": xb,
                         "cond": R["cond_K"], "hilbert": hil})
put("fig_systems", [["symmetric positive definite", "Cholesky", "n^3/3"],
                    ["general square", "LU with partial pivoting", "2n^3/3"],
                    ["tall, full column rank (least squares)", "Householder QR", "2mn^2 - 2n^3/3"],
                    ["rank deficient or nearly so", "SVD", "O(mn^2)"],
                    ["large sparse, symmetric positive definite", "conjugate gradient or sparse Cholesky", "depends on sparsity"]])

head(30, "Markov")
P = np.array([[0.95, 0.04, 0.01], [0.10, 0.85, 0.05], [0.05, 0.25, 0.70]])
check("rows sum to 1", close(P.sum(1), [1, 1, 1]) and np.all(P >= 0))
system = np.vstack([(P.T - I3)[:2], np.ones(3)])
pi = np.linalg.solve(system, [0, 0, 1])
check("stationary distribution", close(pi @ P, pi))
put("markov_pi", pi)
mods = np.sort(np.abs(np.linalg.eigvals(P)))[::-1]
put("markov_eig_moduli", mods)
dist = np.array([0.0, 0, 1])
path = [dist]
for t in range(60):
    dist = dist @ P
    path.append(dist)
put("markov_after_1", path[1])
put("markov_after_10", path[10])
check("converges to pi", np.abs(path[-1] - pi).max() < 2e-3)
put("fig_markov", {"states": ["calm", "stressed", "crisis"], "P": P, "stationary": pi, "path_from_crisis": np.array(path[:41])})

head(31, "matrix exponential")
Qg = np.array([[-0.1, 0.1], [0.5, -0.5]])
E1 = sla.expm(Qg)
p12 = 0.1 / 0.6 * (1 - math.exp(-0.6))
check("two-state closed form", close(E1[0, 1], p12) and close(E1.sum(1), [1, 1]))
put("expm_Q", E1)
Nn = np.array([[0.0, 1], [0, 0]])
check("nilpotent exponential I+N", close(sla.expm(Nn), I2 + Nn))
check("exp(A+B) != exp A exp B when they do not commute", not np.allclose(sla.expm(Nn + Nn.T), sla.expm(Nn) @ sla.expm(Nn.T)))
# annual matrix whose principal logarithm is not a generator (embeddability)
Pa = np.array([[0.90, 0.10, 0.00], [0.05, 0.85, 0.10], [0.00, 0.00, 1.00]])
lg = sla.logm(Pa).real
off = lg[~np.eye(3, dtype=bool)]
put("logm_min_offdiag", off.min())
put("logm_P", lg)
check("principal log has a negative off-diagonal rate", off.min() < -1e-4)

head(32, "sparse")
ns = 1_000_000
T3 = sp.diags([-np.ones(ns - 1), 2 * np.ones(ns), -np.ones(ns - 1)], [-1, 0, 1], format="csr")
bytes_csr = T3.data.nbytes + T3.indices.nbytes + T3.indptr.nbytes
put("sparse", {"n": ns, "nnz": T3.nnz, "csr_MB": bytes_csr / 1e6, "dense_TB": ns * ns * 8 / 1e12})
xs = spla.spsolve(T3.tocsc()[:1000, :1000], np.ones(1000))
check("tridiagonal count and size", T3.nnz == 3 * ns - 2 and close(ns * ns * 8 / 1e12, 8.0))
check("sparse solve", np.linalg.norm(T3[:1000, :1000] @ xs - 1) < 1e-6)
arrow = sp.lil_matrix(sp.eye(200) * 4.0)
arrow[0, 1:] = 1
arrow[1:, 0] = 1
arrow = arrow.tocsc()
bad_fill = spla.splu(arrow, permc_spec="NATURAL", diag_pivot_thresh=0)
perm = np.arange(199, -1, -1)
good_fill = spla.splu(arrow[perm][:, perm].tocsc(), permc_spec="NATURAL", diag_pivot_thresh=0)
put("arrow", {"n": 200, "nnz_A": arrow.nnz, "nnz_LU_bad": bad_fill.L.nnz + bad_fill.U.nnz,
              "nnz_LU_good": good_fill.L.nnz + good_fill.U.nnz})
check("ordering controls fill-in", R["arrow"]["nnz_LU_bad"] > 40000 and R["arrow"]["nnz_LU_good"] < 800)

head(33, "fast multiplication")


def strassen2(a, c):
    (a11, a12), (a21, a22) = a
    (b11, b12), (b21, b22) = c
    m1 = (a11 + a22) * (b11 + b22)
    m2 = (a21 + a22) * b11
    m3 = a11 * (b12 - b22)
    m4 = a22 * (b21 - b11)
    m5 = (a11 + a12) * b22
    m6 = (a21 - a11) * (b11 + b12)
    m7 = (a12 - a22) * (b21 + b22)
    return np.array([[m1 + m4 - m5 + m7, m3 + m5], [m2 + m4, m1 - m2 + m3 + m6]])


check("Strassen 7 products on X, Y", close(strassen2(X, Y), X @ Y))
ok = all(np.array_equal(strassen2(a, c), a @ c) for a, c in (rng.integers(-99, 100, (2, 2, 2)) for _ in range(1000)))
check("Strassen exact on 1000 random integer 2x2 pairs", ok)
put("strassen_counts", {"n": 1024, "classical": 8 ** 10, "strassen_full": 7 ** 10, "ratio": 7 ** 10 / 8 ** 10,
                        "log2_7": math.log2(7)})
nb = 200
a_, c_ = rng.random((nb, nb)), rng.random((nb, nb))
al, cl = a_.tolist(), c_.tolist()
t0 = time.perf_counter()
naive = [[sum(al[i][k_] * cl[k_][j] for k_ in range(nb)) for j in range(nb)] for i in range(nb)]
t1 = time.perf_counter()
best = 1e9
for _ in range(7):
    s0 = time.perf_counter()
    fast = a_ @ c_
    best = min(best, time.perf_counter() - s0)
check("BLAS equals triple loop", close(naive, fast))
check("BLAS more than 1000 times faster than the pure Python loop", (t1 - t0) / best > 1000)
put("timing", {"n": nb, "python_loop_s": t1 - t0, "numpy_blas_s": best, "ratio": (t1 - t0) / best,
               "cpus": os.cpu_count(), "note": "machine dependent, one run"})

head(34, "random matrix theory")


def mp_edges(q):
    return (1 - math.sqrt(q)) ** 2, (1 + math.sqrt(q)) ** 2


def clip_correlation(C, q):
    """Keep eigenvalues above the Marchenko-Pastur edge, flatten the rest."""
    lam, V = np.linalg.eigh(C)
    bulk = lam <= (1 + np.sqrt(q)) ** 2
    if bulk.any():
        lam[bulk] = lam[bulk].mean()          # trace preserved
    K = (V * lam) @ V.T
    d = np.sqrt(np.diag(K))
    return K / np.outer(d, d)                 # unit diagonal again


def ledoit_wolf(Z):
    """Linear shrinkage of Ledoit and Wolf (2004) toward a multiple of I."""
    T, N = Z.shape
    S = Z.T @ Z / T
    m = np.trace(S) / N
    d2 = np.sum((S - m * np.eye(N)) ** 2) / N
    b2 = sum(np.sum((np.outer(z, z) - S) ** 2) for z in Z) / (N * T * T)
    a = min(b2, d2) / d2
    return a * m * np.eye(N) + (1 - a) * S, a


Na, Ta = 200, 500
qa = Na / Ta
lo, hi = mp_edges(qa)
beta_mkt = rng.uniform(0.3, 0.7, Na)
sector = np.arange(Na) % 4
load = np.zeros((Na, 5))
load[:, 0] = beta_mkt
load[np.arange(Na), 1 + sector] = 0.35
idio = 1 - (load ** 2).sum(1)
Ctrue = load @ load.T + np.diag(idio)
assert np.all(idio > 0) and np.allclose(np.diag(Ctrue), 1)
Lt = np.linalg.cholesky(Ctrue)


def sample_corr(T_, L_):
    z_ = rng.standard_normal((T_, L_.shape[0])) @ L_.T
    z_ = (z_ - z_.mean(0)) / z_.std(0)
    return z_.T @ z_ / T_, z_


noise_C, _ = sample_corr(Ta, np.eye(Na))
noise_eig = np.linalg.eigvalsh(noise_C)
put("noise_range", [noise_eig[0], noise_eig[-1]])
C_s, Zs = sample_corr(Ta, Lt)
eig_s = np.linalg.eigvalsh(C_s)
n_out = int((eig_s > hi).sum())
put("rmt", {"N": Na, "T": Ta, "q": qa, "lambda_minus": lo, "lambda_plus": hi, "n_above": n_out,
            "top_eigs": eig_s[::-1][:8], "share_top": eig_s[-1] / Na, "share_above": eig_s[eig_s > hi].sum() / Na,
            "min_eig_sample": eig_s[0]})
check("noise eigenvalues lie close to the MP support", noise_eig[0] > lo - 0.05 and noise_eig[-1] < hi + 0.1)
pop = np.linalg.eigvalsh(Ctrue)[::-1]
put("population_top_eigs", pop[:6])
check("sample spikes above the edge match the population spikes above it", n_out == int((pop > hi).sum()) == 4)
ones = np.ones(Na)


def minvar(K_):
    w_ = np.linalg.solve(K_, ones)
    return w_ / (ones @ w_)


trials = {k_: [] for k_ in ("sample", "clipped", "ledoit_wolf")}
pred = {k_: [] for k_ in trials}
alphas, conds = [], {k_: [] for k_ in trials}
opt = math.sqrt(minvar(Ctrue) @ Ctrue @ minvar(Ctrue))
for trial in range(100):
    Cs_, Z_ = sample_corr(Ta, Lt)
    lw, alpha = ledoit_wolf(Z_)
    alphas.append(alpha)
    for name, K_ in (("sample", Cs_), ("clipped", clip_correlation(Cs_, qa)), ("ledoit_wolf", lw)):
        w_ = minvar(K_)
        trials[name].append(math.sqrt(w_ @ Ctrue @ w_) / opt)
        pred[name].append(math.sqrt(w_ @ K_ @ w_) / opt)
        conds[name].append(np.linalg.cond(K_))
summary = {k_: {"true_risk_vs_optimal": np.mean(trials[k_]), "min": np.min(trials[k_]), "max": np.max(trials[k_]),
                "predicted_vs_optimal": np.mean(pred[k_]), "median_cond": np.median(conds[k_])} for k_ in trials}
put("minvar", summary)
put("lw_alpha_mean", np.mean(alphas))
for k_, v_ in summary.items():
    say(f"    minvar {k_}: " + ", ".join(f"{a}={b:.4g}" for a, b in v_.items()))
check("cleaning lowers true risk in every trial",
      all(c < s for c, s in zip(trials["clipped"], trials["sample"]))
      and all(c < s for c, s in zip(trials["ledoit_wolf"], trials["sample"])))
check("sample matrix understates its own risk", summary["sample"]["predicted_vs_optimal"] < summary["sample"]["true_risk_vs_optimal"])
edges = np.linspace(0, 3.6, 73)
hist, _ = np.histogram(eig_s, bins=edges)
hist_noise, _ = np.histogram(noise_eig, bins=edges)
grid = np.linspace(lo, hi, 200)
dens = np.sqrt(np.maximum((hi - grid) * (grid - lo), 0)) / (2 * np.pi * qa * grid)
fine = np.linspace(lo, hi, 200001)
integral = np.trapezoid(np.sqrt(np.maximum((hi - fine) * (fine - lo), 0)) / (2 * np.pi * qa * fine), fine)
check("MP density integrates to 1", abs(integral - 1) < 1e-3)
put("fig_rmt", {"bin_edges": edges, "count_structured": hist, "count_noise": hist_noise, "mp_x": grid, "mp_density": dens,
                "bin_width": edges[1] - edges[0], "N": Na, "eigs_beyond_axis": eig_s[eig_s > edges[-1]]})
put("fig_map", {
    "The objects": [1, 2, 3, 4], "Arithmetic": [5, 6, 7, 8, 9], "Determinants and inverses": [10, 11, 12, 13, 14],
    "Structure and size": [15, 16, 17, 18], "Linear systems": [19, 20, 21, 22],
    "Orthogonality and least squares": [23, 24, 25], "Spectra": [26, 27, 28, 29], "Dynamics and scale": [30, 31, 32, 33, 34]})

say()
total = sum(1 for line in LOG if line.startswith(("[PASS]", "[FAIL]")))
say(f"{total - len(FAIL)} of {total} checks passed" + (f"; FAILED: {FAIL}" if FAIL else ""))
R["checks"] = {"total": total, "passed": total - len(FAIL), "failed": FAIL}
open(os.path.join(HERE, "output.txt"), "w").write("\n".join(LOG) + "\n")
json.dump(R, open(os.path.join(HERE, "results.json"), "w"), indent=1)
print("\n".join(LOG))
sys.exit(1 if FAIL else 0)
