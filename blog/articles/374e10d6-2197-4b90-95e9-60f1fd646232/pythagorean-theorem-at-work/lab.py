"""Checks every computed number in the article. Run: python3 lab.py  (writes results.txt and results.json).
All market inputs are hypothetical teaching values; all random data are simulated with fixed seeds."""
import json, math, random
from fractions import Fraction
from itertools import product
from math import gcd, sqrt
import numpy as np

R, checks = {}, []
def check(name, cond):
    assert cond, name
    checks.append(name)

# 1. YBC 7289 and Plimpton 322, row 1
v = Fraction(1) + Fraction(24, 60) + Fraction(51, 3600) + Fraction(10, 216000)
d = 30 * v
check('30 x 1;24,51,10 equals 42;25,35', d == 42 + Fraction(25, 60) + Fraction(35, 3600))
R['ybc'] = dict(value=float(v), error=float(v) - sqrt(2), rel=(float(v) - sqrt(2)) / sqrt(2), square=float(v * v), diag=float(d))
check('Plimpton 322 row 1: 119, 120, 169', 119**2 + 120**2 == 169**2)

# 2. Triples from Euclid's formula against brute force
def prim_brute(N):
    return {(a, b, c) for c in range(1, N + 1) for a in range(1, c) for b in [math.isqrt(c*c - a*a)] if b >= a and a*a + b*b == c*c and gcd(a, b) == 1}
def prim_formula(N):
    s = set()
    for m in range(2, int(sqrt(N)) + 1):
        for n in range(1, m):
            c = m*m + n*n
            if c <= N and (m - n) % 2 == 1 and gcd(m, n) == 1:
                a, b = sorted((m*m - n*n, 2*m*n)); s.add((a, b, c))
    return s
for N in (100, 1000):
    check(f'Euclid formula equals brute force up to c={N}', prim_brute(N) == prim_formula(N))
    R[f'triples_{N}'] = len(prim_formula(N))
R['triples_first'] = sorted(prim_formula(100), key=lambda t: t[2])[:6]

# 3. Proof identities on random rationals
rng = random.Random(7)
for _ in range(2000):
    a, b = Fraction(rng.randint(1, 999), rng.randint(1, 99)), Fraction(rng.randint(1, 999), rng.randint(1, 99))
    c2 = a*a + b*b
    assert (a + b)**2 - 4 * (a*b/2) == c2                      # rearrangement
    assert Fraction(1, 2)*(a + b)*(a + b) == a*b + c2/2        # Garfield trapezium
    # altitude foot from coordinates: C=(0,0), P=(a,0), Q=(0,b); CF is perpendicular to PQ, so F = s*(b,a)
    s = a*b / (a*a + b*b)
    fx, fy = s*b, s*a
    assert fx/a + fy/b == 1 and fx*(-a) + fy*b == 0            # F lies on PQ and CF is normal to PQ
    assert ((fx - a)**2 + fy**2) * c2 == (a*a)**2              # (p*c)^2 = (a^2)^2
    assert (fx**2 + (fy - b)**2) * c2 == (b*b)**2              # (q*c)^2 = (b^2)^2
checks.append('algebra of the rearrangement, Garfield and altitude-foot proofs on 2000 rational pairs')

# 3b. Orthogonality test: the norm-sum comparison accepts parallel vectors, the normalised inner product does not
u1, u2 = np.array([1., 0]), np.array([1e-9, 0])
check('comparing squared norms accepts two parallel vectors', math.isclose(np.sum((u1 + u2)**2), np.sum(u1**2) + np.sum(u2**2), rel_tol=1e-7))
check('normalised inner product rejects them', not abs(u1 @ u2) <= 1e-7*np.linalg.norm(u1)*np.linalg.norm(u2))

# 4. Distance, box diagonal, law of cosines, Parseval
R['box'] = sqrt(3**2 + 4**2 + 12**2); check('box 3,4,12 has diagonal 13', R['box'] == 13)
R['loc'] = sqrt(7**2 + 8**2 - 2*7*8*math.cos(math.radians(60))); check('law of cosines 7,8,60deg', abs(R['loc']**2 - 57) < 1e-9)
g = np.random.default_rng(1)
x = g.standard_normal(64); Q, _ = np.linalg.qr(g.standard_normal((64, 64))); coef = Q.T @ x
check('Parseval in 64 dimensions', abs(np.sum(coef**2) - np.sum(x**2)) < 1e-9)
tail = [float(np.sqrt(max(x @ x - np.sum(np.sort(coef**2)[::-1][:k]), 0))) for k in (8, 16, 32)]
check('projection residual equals norm of dropped coefficients', abs(np.linalg.norm(x - Q[:, :8] @ (Q[:, :8].T @ x))**2 - np.sum(coef[8:]**2)) < 1e-9)

# 5. Two-asset portfolio (hypothetical)
w1, s1, w2, s2 = .6, .20, .4, .225
a, b = w1*s1, w2*s2
port = {r: sqrt(a*a + b*b + 2*r*a*b) for r in (-1, -.5, 0, .5, 1)}
R['portfolio'] = dict(leg1=a, leg2=b, vol={str(k): v for k, v in port.items()})
check('uncorrelated case is the 9-12-15 triangle', abs(port[0] - .15) < 1e-12)
cov = np.array([[s1*s1, 0], [0, s2*s2]]); w = np.array([w1, w2]); check('matrix form agrees', abs(sqrt(w @ cov @ w) - .15) < 1e-12)
R['ten_names'] = {str(n): {str(r): .20 * sqrt(1/n + (1 - 1/n)*r) for r in (0, .3)} for n in (1, 10, 100)}

check('equal-correlation variance is negative below -1/(n-1)', 1/10 + (1 - 1/10)*-.5 < 0 and abs(1/10 + (1 - 1/10)*(-1/9)) < 1e-12)
gap = lambda x: x*x/(x*x + (1 - x)**2) - x          # variance share minus standalone share, two uncorrelated legs
xs_ = [i/10000 for i in range(5000, 10001)]; peak = max(xs_, key=gap)
R['share_gap'] = dict(at_example=gap(12/21), peak_share=peak, peak=gap(peak), at_099=gap(.99))
check('share gap rises then falls', gap(.5) == 0 and .7 < peak < .8 and .14 < gap(peak) < .16 and gap(.99) < .02 and gap(1.0) == 0)

# 6. Square root of time
daily = .01
R['sqrt10'] = daily*sqrt(10); R['sqrt252'] = daily*sqrt(252)
def ar1_factor(h, phi): return h + 2*sum((h - k)*phi**k for k in range(1, h))
def ar1_brute(h, phi):
    C = np.array([[phi**abs(i - j) for j in range(h)] for i in range(h)]); return C.sum()
for phi in (-.2, 0, .2):
    check(f'AR(1) closed sum phi={phi}', abs(ar1_factor(10, phi) - ar1_brute(10, phi)) < 1e-9)
R['ar1'] = {str(p): {str(h): daily*sqrt(ar1_factor(h, p)) for h in (1, 5, 10, 21, 63, 252)} for p in (-.2, 0, .2)}
def garch_vol(h, s0, V=daily**2, ab=.98): return sqrt(sum(V + ab**k*(s0**2 - V) for k in range(h)))
R['garch'] = {name: {str(h): dict(exact=garch_vol(h, s0), rule=s0*sqrt(h)) for h in (1, 10, 21, 63, 252)} for name, s0 in (('calm', .005), ('stressed', .02))}
# Monte Carlo check of the GARCH variance sum
om, al, be = daily**2*.02, .08, .90
gg = np.random.default_rng(3); n = 400000; h = np.full(n, .02**2); tot = np.zeros(n)
for k in range(10):
    r = np.sqrt(h)*gg.standard_normal(n); tot += r; h = om + al*r*r + be*h
R['garch_mc_10'] = float(tot.std())
check('Monte Carlo GARCH 10-day volatility within 1% of the analytic sum', abs(tot.std()/garch_vol(10, .02) - 1) < .01)

# 7. Regression geometry on simulated returns
gg = np.random.default_rng(2026); T = 250
m = gg.normal(0, .01, T); y = .0001 + 1.2*m + gg.normal(0, .008, T)
X = np.column_stack([np.ones(T), m]); beta = np.linalg.lstsq(X, y, rcond=None)[0]; fit = X @ beta; e = y - fit
yc, fc = y - y.mean(), fit - y.mean()
SST, SSR, SSE = yc @ yc, fc @ fc, e @ e
check('SST = SSR + SSE', abs(SST - SSR - SSE) < 1e-12)
check('residual orthogonal to constant and market', abs(e.sum()) < 1e-12 and abs(e @ m) < 1e-12)
R2 = SSR/SST; r = np.corrcoef(y, m)[0, 1]; check('R squared equals squared correlation', abs(R2 - r*r) < 1e-12)
R['reg'] = dict(beta=float(beta[1]), alpha=float(beta[0]), R2=float(R2), SST=float(SST), SSR=float(SSR), SSE=float(SSE),
                angle=float(math.degrees(math.acos(sqrt(R2)))), vol_y=float(y.std(ddof=1)*sqrt(252)), vol_fit=float(fit.std(ddof=1)*sqrt(252)), vol_e=float(e.std(ddof=1)*sqrt(252)))
# no-intercept-free counterexample: without a constant the centred decomposition fails
b0 = float(m @ y / (m @ m)); f0 = b0*m; e0 = y - f0
y2 = y + .01; b2 = float(m @ y2/(m @ m)); f2 = b2*m
R['noconst'] = dict(sst=float(((y2 - y2.mean())**2).sum()), ssr_sse=float(((f2 - y2.mean())**2).sum() + ((y2 - f2)**2).sum()))
R['noconst'].update(r2_ssr=R['noconst']['ssr_sse']-float(((y2-f2)**2).sum()), sse=float(((y2-f2)**2).sum()))
R['noconst']['r2_a']=R['noconst']['r2_ssr']/R['noconst']['sst']; R['noconst']['r2_b']=1-R['noconst']['sse']/R['noconst']['sst']
check('wrong R squared exceeds one or is negative without intercept', R['noconst']['r2_a'] > 1 or R['noconst']['r2_b'] < 0)
check('without intercept the centred identity fails', abs(R['noconst']['sst'] - R['noconst']['ssr_sse']) > 1e-4)
# tracking error
te = lambda bt, sm, se: sqrt(((bt - 1)*sm)**2 + se**2)
R['te_beta'] = te(1.1, .16, .03)
R['te_cos'] = {str(rho): sqrt(.16**2 + .16**2 - 2*rho*.16*.16) for rho in (.99, .98, .95, .90)}

# 8. Vectors
def unit(M): return M/np.linalg.norm(M, axis=1, keepdims=True)
gg = np.random.default_rng(5); D = unit(gg.standard_normal((10000, 768))); q = unit(gg.standard_normal((1, 768)))[0]
cos = D @ q; dist = np.linalg.norm(D - q, axis=1)
check('|a-b|^2 = 2 - 2cos for unit vectors', np.max(np.abs(dist**2 - (2 - 2*cos))) < 1e-9)
check('same full ranking by cosine and Euclidean distance on unit vectors', np.array_equal(np.argsort(-cos, kind='stable'), np.argsort(dist, kind='stable')))
qq, A, B = np.array([1., 0]), np.array([10., 1]), np.array([.9, .6])
cs = lambda u, v: float(u @ v/np.linalg.norm(u)/np.linalg.norm(v))
R['disagree'] = dict(cosA=cs(qq, A), cosB=cs(qq, B), dA=float(np.linalg.norm(qq - A)), dB=float(np.linalg.norm(qq - B)))
check('raw vectors: cosine prefers A, distance prefers B', R['disagree']['cosA'] > R['disagree']['cosB'] and R['disagree']['dA'] > R['disagree']['dB'])
conc = {}
for dim in (2, 10, 100, 1000):
    vals = []
    for seed in range(20):
        gg = np.random.default_rng(100 + seed); P = gg.random((1000, dim)); z = gg.random(dim)
        dd = np.linalg.norm(P - z, axis=1); vals.append((dd.max() - dd.min())/dd.min())
    conc[str(dim)] = float(np.median(vals))
R['concentration'] = conc

# 9. Sphere
RE = 6371.0
def sph(a, b): return RE*math.acos(math.cos(a/RE)*math.cos(b/RE))
R['sphere'] = {str(k): dict(flat=sqrt(2)*k, sphere=sph(k, k), gap=sqrt(2)*k - sph(k, k)) for k in (10, 100, 1000, 5000)}
quarter = RE*math.pi/2; R['octant'] = dict(leg=quarter, flat=sqrt(2)*quarter, sphere=sph(quarter, quarter))
check('octant triangle: hypotenuse equals leg', abs(sph(quarter, quarter) - quarter) < 1e-6)
k = 10; hav = 2*RE*math.asin(sqrt(math.sin(k/RE/2)**2 + math.cos(k/RE)*math.sin(k/RE/2)**2)); check('haversine agrees at 10 km', abs(hav - sph(10, 10)) < 1e-3)

# 10. Uncorrelated is not enough for quantiles: two independent bonds (exact enumeration)
p, loss, level = .04, 100, .95
def var(dist, lv):
    acc = 0
    for v_, pr in sorted(dist.items()):
        acc += pr
        if acc >= lv - 1e-12: return v_
one = {0: 1 - p, loss: p}; two = {0: (1-p)**2, loss: 2*p*(1-p), 2*loss: p*p}
R['bonds'] = dict(var1=var(one, level), var2=var(two, level), quad=sqrt(2*var(one, level)**2), sd1=loss*sqrt(p*(1-p)), sd2=loss*sqrt(2*p*(1-p)), p_any=1-(1-p)**2)
check('standalone 95% VaR is 0, combined is 100', R['bonds']['var1'] == 0 and R['bonds']['var2'] == 100)
check('standard deviations still add in quadrature', abs(R['bonds']['sd2'] - sqrt(2)*R['bonds']['sd1']) < 1e-9)

# 11. FRTB liquidity-horizon formula (hypothetical ES inputs) and a two-bucket aggregation
lh = [10, 20, 40, 60, 120]; es = [100, 80, 50, 30, 10]
terms = [es[0]**2] + [es[j]**2*(lh[j] - lh[j-1])/10 for j in range(1, 5)]
R['frtb'] = dict(terms=terms, total=sqrt(sum(terms)))
K1, K2, S1, S2 = 30, 40, 30, 40
R['buckets'] = {str(gm): sqrt(K1**2 + K2**2 + 2*gm*S1*S2) for gm in (0, .15, .1875, .5, 1)}
check('1.25 x 0.15 = 0.1875', abs(.15*1.25 - .1875) < 1e-12)

# 12. Risk contributions, sub-vector distances, units in a distance
contrib = [a*a/port[0], b*b/port[0]]; R['contrib'] = contrib
check('contributions add to the uncorrelated volatility', abs(sum(contrib) - .15) < 1e-12)
gg = np.random.default_rng(11); u, v_ = gg.standard_normal(768), gg.standard_normal(768)
parts = sum(np.sum((u[i:i+96] - v_[i:i+96])**2) for i in range(0, 768, 96))
check('squared distance is the sum over 8 sub-vectors', abs(parts - np.sum((u - v_)**2)) < 1e-9)
pts = dict(q=(30, 5000), A=(60, 5100), B=(31, 7000))
raw = {k: math.dist(pts['q'], pts[k]) for k in 'AB'}
std = {k: math.hypot((pts[k][0]-pts['q'][0])/10, (pts[k][1]-pts['q'][1])/2000) for k in 'AB'}
R['units'] = dict(raw=raw, std=std)
check('the nearest neighbour changes with the units', raw['A'] < raw['B'] and std['A'] > std['B'])

R['checks'] = checks
json.dump(R, open('results.json', 'w'), indent=1, default=float)
txt = json.dumps(R, indent=1, default=float)
open('results.txt', 'w').write(txt + f'\n{len(checks)} checks passed\n')
print(txt); print(len(checks), 'checks passed')
