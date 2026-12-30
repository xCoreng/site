"""xCoreng lab: four coordinate systems in the nuclear physics laboratory.

Every number quoted in the article comes from this file. Inputs that are not measured
values from a cited source are synthetic and are marked SYNTHETIC below.
Requires numpy only.  Run:  python3 lab.py  (writes results.json and prints the checks)
"""
import json, math
import numpy as np

CHECKS = []
def check(name, ok):
    CHECKS.append((name, bool(ok)))

# ------------------------------------------------------------------ conversions
# Convention (ISO 80000-2 and physics): spherical (r, theta, phi), theta from +z, phi about z.
def cyl_from_cart(x, y, z):
    return np.hypot(x, y), np.arctan2(y, x), z
def cart_from_cyl(rho, phi, z):
    return rho * np.cos(phi), rho * np.sin(phi), z
def sph_from_cart(x, y, z):
    r = np.sqrt(x * x + y * y + z * z)
    return r, np.arctan2(np.hypot(x, y), z), np.arctan2(y, x)
def cart_from_sph(r, th, ph):
    return r * np.sin(th) * np.cos(ph), r * np.sin(th) * np.sin(ph), r * np.cos(th)

rng = np.random.default_rng(2026)
P = rng.normal(size=(3, 10000))
for name, f, g in (('cylindrical', cyl_from_cart, cart_from_cyl), ('spherical', sph_from_cart, cart_from_sph)):
    back = np.array(g(*f(*P)))
    check(f'round trip cartesian <-> {name}', np.max(np.abs(back - P)) < 1e-12)

def numdet(f, q, h=1e-6):
    J = np.zeros((len(q), len(q)))
    for j in range(len(q)):
        dq = np.zeros(len(q)); dq[j] = h
        J[:, j] = (np.array(f(*(q + dq))) - np.array(f(*(q - dq)))) / (2 * h)
    return np.linalg.det(J)
q = np.array([1.7, 0.6])
check('polar jacobian = r', abs(numdet(lambda r, t: (r * math.cos(t), r * math.sin(t)), q) - 1.7) < 1e-6)
check('cylindrical jacobian = rho', abs(numdet(cart_from_cyl, np.array([1.7, 0.6, 0.3])) - 1.7) < 1e-6)
check('spherical jacobian = r^2 sin(theta)', abs(numdet(cart_from_sph, np.array([1.7, 0.6, 2.1])) - 1.7 ** 2 * math.sin(0.6)) < 1e-6)

# worked point used in the text
x0, y0, z0 = 3.0, 4.0, 12.0
rho, ph, _ = cyl_from_cart(x0, y0, z0); r, th, _ = sph_from_cart(x0, y0, z0)
point = dict(x=x0, y=y0, z=z0, rho=float(rho), phi_deg=math.degrees(ph), r=float(r), theta_deg=math.degrees(th))

# isotropic sampling pitfall: fraction of directions within 30 degrees of the z axis
N = 1_000_000
u = rng.random(N)
th_wrong = math.pi * u                    # uniform in theta (wrong)
th_right = np.arccos(1 - 2 * u)           # uniform in cos(theta)
cap = math.radians(30)
iso = dict(expected=(1 - math.cos(cap)) / 2,
           wrong=float(np.mean(th_wrong < cap)), right=float(np.mean(th_right < cap)))
check('isotropic sampling matches solid angle', abs(iso['right'] - iso['expected']) < 2e-3)
check('uniform-theta sampling is wrong by more than a factor 2', iso['wrong'] / iso['expected'] > 2)

# ------------------------------------------------------------------ use case 1: Cartesian pixels
# Geometry from [DGFRS-2]: one stop detector of 128 mm x 48 mm with 1 mm strips on both faces.
NX, NY, PITCH = 128, 48, 1.0
NPIX = NX * NY
RATE = 5.0        # s^-1, SYNTHETIC: alpha-like background events in the whole detector
DT = 10.0         # s, SYNTHETIC: correlation window after the implant
def p_any(rate, dt):
    return -math.expm1(-rate * dt)
cart = dict(nx=NX, ny=NY, npix=NPIX, rate=RATE, dt=DT,
            p_pixel=p_any(RATE / NPIX, DT),
            p_pixel3x3=p_any(9 * RATE / NPIX, DT),
            p_xstrip=p_any(RATE / NX, DT),     # only the x strip (NX strips) known
            p_whole=p_any(RATE, DT),
            sigma_mm=PITCH / math.sqrt(12))
# Monte Carlo check of the Poisson expression for one pixel
trials = 400_000
n = rng.poisson(RATE * DT, trials)
hit = 1 - (1 - 1 / NPIX) ** n
check('pixel chance probability matches Monte Carlo', abs(hit.mean() - cart['p_pixel']) / cart['p_pixel'] < 0.01)
# non-uniform illumination: SYNTHETIC Gaussian background centred on the detector
SX, SY = 25.0, 12.0
xe = np.arange(NX + 1) - NX / 2; ye = np.arange(NY + 1) - NY / 2
cdf = lambda e, s: np.array([0.5 * (1 + math.erf(v / (s * math.sqrt(2)))) for v in e])
px = np.diff(cdf(xe, SX)); px /= px.sum(); py = np.diff(cdf(ye, SY)); py /= py.sum()
W = np.outer(py, px)
pmap = -np.expm1(-RATE * DT * W)
cart.update(p_centre=float(pmap.max()), p_average_over_events=float((W * pmap).sum()), sx=SX, sy=SY)
check('non-uniform background raises the event-weighted chance', cart['p_average_over_events'] > cart['p_pixel'])

# ------------------------------------------------------------------ use case 2: polar orbit
E2 = 1.439964  # MeV fm, e^2/(4 pi eps0) (CODATA)
Z1, A1, Z2, A2 = 62, 140, 42, 94          # 140Sm on 94Mo [Klintefjord]
ELAB_PER_U = 2.85
R0, MARGIN = 1.25, 5.0                     # fm, safe-distance rule [Cline]
ELAB = ELAB_PER_U * A1
ECM = ELAB * A2 / (A1 + A2)
a = Z1 * Z2 * E2 / (2 * ECM)               # half distance of closest approach, head on
def dmin(th_cm):
    return a * (1 + 1 / math.sin(th_cm / 2))
def orbit(psi, th_cm):
    eps = 1 / math.sin(th_cm / 2)
    return a * (eps ** 2 - 1) / (eps * np.cos(psi) - 1)
contact = R0 * (A1 ** (1 / 3) + A2 ** (1 / 3))
dsafe = contact + MARGIN
def safe_elab(th_cm):
    ecm = Z1 * Z2 * E2 / (2 * dsafe) * (1 + 1 / math.sin(th_cm / 2))
    return ecm * (A1 + A2) / A2
rows = []
for deg in (30, 60, 90, 120, 146, 180):
    t = math.radians(deg)
    rows.append(dict(theta_cm=deg, dmin=dmin(t), separation=dmin(t) - contact,
                     safe_elab=safe_elab(t), safe_per_u=safe_elab(t) / A1))
polar = dict(elab=ELAB, ecm=ECM, a=a, contact=contact, dsafe=dsafe, rows=rows,
             eta_note='non-relativistic, point charges, no screening')
check('head-on closest approach = 2a', abs(dmin(math.pi) - 2 * a) < 1e-9)
check('orbit minimum equals dmin', abs(orbit(0.0, math.radians(90)) - dmin(math.radians(90))) < 1e-9)
# independent check: integrate u'' + u = -k (u = 1/r, repulsive) with RK4
for deg in (60, 120):
    t = math.radians(deg); eps = 1 / math.sin(t / 2)
    k = 1 / (a * (eps ** 2 - 1))
    s = np.array([1 / dmin(t), 0.0]); psi = 0.0; h = 1e-3; err = 0.0
    f = lambda s: np.array([s[1], -s[0] - k])
    psi_inf = math.pi / 2 - t / 2
    while psi + h < 0.9 * psi_inf:
        k1 = f(s); k2 = f(s + h / 2 * k1); k3 = f(s + h / 2 * k2); k4 = f(s + h * k3)
        s = s + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4); psi += h
        err = max(err, abs(1 / s[0] / orbit(psi, t) - 1))
    check(f'analytic polar orbit matches numerical integration at {deg} deg', err < 1e-8)

# ------------------------------------------------------------------ use case 3: cylindrical
U = 931.49410  # MeV/c^2 per u (CODATA)
MP, MD, M28, M29 = 1.007276, 2.013553, 27.98388, 28.98862   # u, nuclear/atomic to the precision used
B = 2.5                                   # tesla [MacGregor]
EBEAM_U = 9.47                            # MeV/u [MacGregor]
SN29, BD = 3.655, 2.2246                  # MeV, AME2020 neutron separation energy, deuteron binding
Q0 = SN29 - BD
QE, AMU, C = 1.602176634e-19, 1.66053906660e-27, 2.99792458e8
T = 2 * math.pi * MP * AMU / (QE * B)     # s
beamE = EBEAM_U * M28
vbeam = math.sqrt(2 * beamE / (M28 * U)) * C
V = vbeam * M28 / (M28 + MD)              # centre-of-mass velocity
def ep_cm(ex):
    etot = beamE * MD / (M28 + MD) + Q0 - ex
    return etot * M29 / (M29 + MP)
half_mV2 = 0.5 * MP * U * (V / C) ** 2
slope = MP * U * (V / C ** 2) / T         # MeV per metre
def elab_of_z(ex, z):
    return ep_cm(ex) - half_mV2 + slope * z
def forward(ex, th_cm):
    """proton lab energy, z at first return, max radius; th_cm measured from the beam (+z) direction."""
    v = math.sqrt(2 * ep_cm(ex) / (MP * U)) * C
    vz = V + v * math.cos(th_cm); vp = v * math.sin(th_cm)
    e = 0.5 * MP * U * (vz ** 2 + vp ** 2) / C ** 2
    rad = MP * AMU * vp / (QE * B)
    return e, vz * T, 2 * rad
states = [0.0, 1.092, 1.432, 2.501]      # MeV, 29Mg levels [MacGregor]
err = 0
for ex in states:
    for t in np.linspace(0.1, 3.0, 60):
        e, z, _ = forward(ex, t)
        err = max(err, abs(e - elab_of_z(ex, z)))
check('energy versus z is linear and matches the direct kinematics', err < 1e-10)
# numerical orbit in the field: Boris pusher, then read back in cylindrical coordinates
def boris(vx, vz, steps=4000):
    w = QE * B / (MP * AMU); dt = T / steps
    x = np.zeros(3); v = np.array([vx, 0.0, vz]); rmax = 0.0
    t = w * dt / 2; tv = np.array([0, 0, math.tan(t)]); sv = 2 * tv / (1 + tv @ tv)
    for _ in range(steps):
        vm = v + np.cross(v, tv); v = v + np.cross(vm, sv); x = x + v * dt
        rmax = max(rmax, math.hypot(x[0], x[1]))
    return x, rmax
th = math.radians(150)
v = math.sqrt(2 * ep_cm(0) / (MP * U)) * C
e, zret, rmax = forward(0, th)
x, rm = boris(v * math.sin(th), V + v * math.cos(th))
check('integrated proton returns to the axis after one period', math.hypot(x[0], x[1]) < 1e-3 * rmax)
check('integrated z and radius match the formulae', abs(x[2] - zret) < 1e-6 and abs(rm - rmax) / rmax < 1e-4)

def lab_energy_at_angle(ex, th_lab):
    v2 = 2 * ep_cm(ex) / (MP * U) * C ** 2
    vv = V * math.cos(th_lab) + math.sqrt(v2 - (V * math.sin(th_lab)) ** 2)
    return 0.5 * MP * U * vv ** 2 / C ** 2
# level spacing seen in proton energy: fixed z versus fixed laboratory angle (backward angle)
th_cm_ref = math.radians(20)             # centre-of-mass angle from the beam reversed
e_ref, z_ref, _ = forward(1.092, math.pi - th_cm_ref)
v = math.sqrt(2 * ep_cm(1.092) / (MP * U)) * C
th_lab = math.atan2(v * math.sin(math.pi - th_cm_ref), V + v * math.cos(math.pi - th_cm_ref))
de_z = elab_of_z(1.092, z_ref) - elab_of_z(1.432, z_ref)
de_th = lab_energy_at_angle(1.092, th_lab) - lab_energy_at_angle(1.432, th_lab)
cylr = dict(B=B, T_ns=T * 1e9, V_over_c=V / C, Q0=Q0, half_mV2=half_mV2, slope_MeV_per_m=slope,
            ecm0=ep_cm(0), states=[dict(ex=s, ecm=ep_cm(s), intercept=ep_cm(s) - half_mV2) for s in states],
            example=dict(theta_from_beam_deg=150, e_lab=e, z_m=zret, rho_max_m=rmax),
            spacing=dict(levels_keV=340, at_fixed_z_keV=de_z * 1e3, at_fixed_angle_keV=de_th * 1e3,
                         z_m=z_ref, theta_lab_deg=math.degrees(th_lab)))
check('example proton lands upstream of the target (negative z)', zret < 0)
check('fixed-angle spacing is compressed relative to fixed-z spacing', de_th < de_z)

# ------------------------------------------------------------------ use case 4: spherical
def cos_alpha(th, ph, thv, phv):
    return np.cos(th) * np.cos(thv) + np.sin(th) * np.sin(thv) * np.cos(ph - phv)
def doppler_rest(eg, beta, ca):
    return eg * (1 - beta * ca) / math.sqrt(1 - beta ** 2)
def resolution_fwhm(beta, th_deg, dpos_mm, R_mm):
    t = math.radians(th_deg)
    dth = dpos_mm / R_mm
    return beta * math.sin(t) * dth / (1 - beta * math.cos(t))
R = 200.0                                 # mm, SYNTHETIC target-to-interaction distance
beta = 0.30
table = [dict(label=l, d=d, frac=resolution_fwhm(beta, 90, d, R)) for l, d in
         (('segment-free 70 mm crystal face', 70 / math.sqrt(12) * 2.355), ('single 20 mm segment', 20 / math.sqrt(12) * 2.355),
          ('tracking, 8.5 mm at 250 keV', 8.5), ('tracking, 4 mm at 1.5 MeV', 4.0))]
# Monte Carlo in Cartesian space, evaluated in spherical coordinates
E0 = 1000.0
th_d, ph_d = math.radians(90), math.radians(30)
p = np.array(cart_from_sph(R, th_d, ph_d))
sig = 4.0 / 2.355
q3 = p[:, None] + rng.normal(0, sig, (3, 200_000))
_, t_s, f_s = sph_from_cart(*q3)
ca_true = cos_alpha(th_d, ph_d, 0.0, 0.0)
eg = E0 * math.sqrt(1 - beta ** 2) / (1 - beta * ca_true)
rec = doppler_rest(eg, beta, cos_alpha(t_s, f_s, 0.0, 0.0))
mc = float(2.355 * np.std(rec) / E0)
an = resolution_fwhm(beta, 90, 4.0, R)
check('analytic Doppler width matches Monte Carlo', abs(mc - an) / an < 0.02)
check('perfect position recovers rest energy', abs(doppler_rest(eg, beta, ca_true) - E0) < 1e-9)
# the infographic-style mistake: phi ignored (recoil tilted by 3 degrees)
thv, phv = math.radians(3), math.radians(30)
ca = cos_alpha(th_d, ph_d, thv, phv)
eg_t = E0 * math.sqrt(1 - beta ** 2) / (1 - beta * ca)
ignore = doppler_rest(eg_t, beta, cos_alpha(th_d, ph_d, 0, 0))
sphr = dict(R=R, beta=beta, E0=E0, eg_90=eg, table=table, mc_fwhm=mc, analytic_fwhm=an,
            tilt_deg=3, tilt_shift_keV=ignore - E0,
            beta_slow=0.06, frac_slow_4mm=resolution_fwhm(0.06, 90, 4.0, R))


# ------------------------------------------------------------------ independent checks (values not derived from the formulas under test)
def near(a, b, tol):
    return abs(a - b) <= tol
check('known point (3, 4, 12): rho 5, r 13, angles 53.130 and 22.620 deg',
      near(point['rho'], 5, 1e-12) and near(point['r'], 13, 1e-12) and near(point['phi_deg'], 53.130102, 1e-5) and near(point['theta_deg'], 22.619865, 1e-5))

# Coulomb repulsion integrated in Cartesian x, y: deflection angle and closest distance must match the polar formulae
def coulomb(th_cm, x_start=-20000.0):
    b = a / math.tan(th_cm / 2)                       # impact parameter, fm
    k = 2 * a                                          # acceleration = k * r_vec / (2 r^3) for unit speed at infinity
    r0 = math.hypot(x_start, b)
    v0 = math.sqrt(1 - 2 * a / r0)                     # energy conservation at the start point
    s = np.array([x_start, b / v0, v0, 0.0]); rmin = r0       # angular momentum = b * v(infinity)
    def f(s):
        r3 = math.hypot(s[0], s[1]) ** 3
        return np.array([s[2], s[3], a * s[0] / r3, a * s[1] / r3])
    while True:
        r = math.hypot(s[0], s[1]); h = 0.002 * r
        k1 = f(s); k2 = f(s + h / 2 * k1); k3 = f(s + h / 2 * k2); k4 = f(s + h * k3)
        s = s + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4); r = math.hypot(s[0], s[1]); rmin = min(rmin, r)
        if r > -x_start and s[0] * s[2] + s[1] * s[3] > 0:
            return math.atan2(s[3], s[2]), rmin
for deg in (60, 120):
    t = math.radians(deg); defl, rmin = coulomb(t)
    check(f'Cartesian Coulomb integration reproduces the deflection and d_min at {deg} deg',
          near(math.degrees(defl), deg, 0.15) and near(rmin / dmin(t), 1, 2e-4))
check('head-on closest approach is 23.394 fm (hand value)', near(2 * a, 23.394, 0.005))
check('Q value agrees with the mass difference', near(Q0, (M28 + MD - M29 - MP) * U, 0.005))
check('contact distance of 140Sm and 94Mo is 12.17 fm', near(contact, 1.25 * (5.19249 + 4.54684), 1e-3))

# laboratory angle <-> centre-of-mass angle for elastic scattering, checked against the ranges printed by the experiment
x_ratio = A1 / A2
def lab_projectile(th_cm):
    return math.atan2(math.sin(th_cm), math.cos(th_cm) + x_ratio)
def cm_from_projectile(th_lab):                       # the smaller of the two solutions
    return th_lab + math.asin(x_ratio * math.sin(th_lab))
def cm_from_recoil(th_lab):
    return math.pi - 2 * th_lab
ring = []
for d in (19.7, 30.0, 40.0):
    t = math.radians(d); c1 = cm_from_projectile(t)
    c2 = t + math.pi - math.asin(x_ratio * math.sin(t))
    check(f'both projectile solutions map back to {d} deg', near(lab_projectile(c1), t, 1e-12) and near(lab_projectile(c2), t, 1e-12))
    ring.append(dict(lab=d, cm_first=math.degrees(c1), cm_second=math.degrees(c2), cm_if_recoil=math.degrees(cm_from_recoil(t))))
kin = dict(ratio=x_ratio, max_projectile_lab=math.degrees(math.asin(A2 / A1)), rows=ring,
           recoil_range=[math.degrees(cm_from_recoil(math.radians(58.4))), math.degrees(cm_from_recoil(math.radians(19.7)))],
           projectile_low=math.degrees(cm_from_projectile(math.radians(19.7))))
check('computed angle ranges match the published 63.1 to 140.7 and 49.7 deg',
      near(kin['recoil_range'][0], 63.1, 0.15) and near(kin['recoil_range'][1], 140.7, 0.15) and near(kin['projectile_low'], 49.7, 0.15))

# (d,p): momentum and energy conservation with the residual treated explicitly
for ex, t in ((0.0, 1.0), (1.432, 2.4)):
    e, z, _ = forward(ex, t)
    v = math.sqrt(2 * ep_cm(ex) / (MP * U))
    pp = MP * U * np.array([v * math.sin(t), V / C + v * math.cos(t)])          # MeV/c
    pbeam = np.array([0.0, M28 * U * vbeam / C])
    res_e = np.sum((pbeam - pp) ** 2) / (2 * M29 * U)
    check(f'momentum and energy balance for the {ex} MeV state', near(e + res_e, beamE + Q0 - ex, 0.02))

# finite silicon radius: the proton is stopped before it completes the orbit
RA = 0.0115                                  # m, SYNTHETIC half-width of the array from the axis
e150, z150, rmax150 = forward(0, math.radians(150))
frac = 1 - math.asin(RA / rmax150) / math.pi
finite = dict(ra_mm=RA * 1e3, time_fraction=frac, z_full_m=z150, z_hit_m=z150 * frac,
              dz_mm=abs(z150 * (1 - frac)) * 1e3, dE_keV=slope * abs(z150) * (1 - frac) * 1e3)
# end points of the allowed lines: z cannot lie below (V - v) T
for st in cylr['states']:
    st['z_min'] = (V - math.sqrt(2 * st['ecm'] / (MP * U)) * C) * T

# accidental chain: three later decays, each in its own window, same pixel, independent events
windows = [10.0, 30.0, 60.0]                 # s, SYNTHETIC
steps = [p_any(RATE / NPIX, w) for w in windows]
chain3 = dict(windows=windows, steps=steps, two=steps[0] * steps[1], three=steps[0] * steps[1] * steps[2])

# Doppler width against angle and velocity, 4 mm at 200 mm, 1 MeV
dtab = [dict(alpha=al, keV=[1000 * resolution_fwhm(b, al, 4.0, R) for b in (0.06, 0.30, 0.50)]) for al in (30, 72.5, 90, 150)]
check('Doppler sensitivity peaks at cos(alpha) = beta', max(range(1, 180), key=lambda d: resolution_fwhm(0.3, d, 4, R)) in (72, 73))

# Lorentz boost of the photon four-momentum, away from 90 deg and with non-zero azimuths
def boost(bvec):
    b2 = bvec @ bvec; g = 1 / math.sqrt(1 - b2)
    L = np.eye(4); L[0, 0] = g; L[0, 1:] = -g * bvec; L[1:, 0] = -g * bvec
    L[1:, 1:] += (g - 1) * np.outer(bvec, bvec) / b2
    return L
tg, pg, tv_, pv_ = 2.2, 1.1, 0.5, -0.7
n = np.array(cart_from_sph(1.0, tg, pg)); bv = 0.3 * np.array(cart_from_sph(1.0, tv_, pv_))
four = np.concatenate(([1.0], n))
check('Doppler formula agrees with a four-vector boost', near(doppler_rest(1.0, 0.3, cos_alpha(tg, pg, tv_, pv_)), (boost(bv) @ four)[0], 1e-12))

# one worked event through four coordinate systems (geometry of the germanium crystal is SYNTHETIC)
loc = dict(rho=18.0, phi_deg=40.0, z=25.0)                   # mm, local cylindrical frame of a crystal
p_loc = np.array(cart_from_cyl(loc['rho'], math.radians(loc['phi_deg']), loc['z']))
tilt, az, dist = math.radians(100), math.radians(35), 185.0  # crystal axis direction and front-face distance
ez_ = np.array(cart_from_sph(1.0, tilt, az))
ex_ = np.array([math.cos(tilt) * math.cos(az), math.cos(tilt) * math.sin(az), -math.sin(tilt)])
ey_ = np.cross(ez_, ex_)
Rm = np.column_stack([ex_, ey_, ez_])
p_lab = Rm @ p_loc + dist * ez_
rg, tg, pg = sph_from_cart(*p_lab)
check('crystal rotation is proper and orthogonal', near(np.linalg.det(Rm), 1, 1e-12) and np.allclose(Rm.T @ Rm, np.eye(3)))
DISC = 25.2                                                   # mm, target to silicon disc [Klintefjord]
rho_hit, phi_hit = 14.55, math.radians(210)                   # mm, SYNTHETIC ring radius and sector azimuth
th_p = math.atan2(rho_hit, DISC)
beta_beam = math.sqrt(2 * ELAB_PER_U / U)
v_cm, V_cm = beta_beam * A2 / (A1 + A2), beta_beam * A1 / (A1 + A2)
def sm_speed(thcm):
    return math.sqrt(V_cm ** 2 + v_cm ** 2 + 2 * V_cm * v_cm * math.cos(thcm))
thcm = cm_from_projectile(th_p)                               # hit identified as the scattered 140Sm
beta_p = sm_speed(thcm)
E2PLUS = 531.0                                                # keV, first excited state of 140Sm
ca = cos_alpha(tg, pg, th_p, phi_hit)
egam = E2PLUS * math.sqrt(1 - beta_p ** 2) / (1 - beta_p * ca)
# the same hit wrongly identified as the recoiling 94Mo: the 140Sm then goes elsewhere
thcm_w = cm_from_recoil(th_p)
vx, vz = v_cm * math.sin(thcm_w), V_cm + v_cm * math.cos(thcm_w)
beta_w, th_w, ph_w = math.hypot(vx, vz), math.atan2(vx, vz), phi_hit - math.pi
wrong = doppler_rest(egam, beta_w, cos_alpha(tg, pg, th_w, ph_w))
event = dict(local=loc, lab_mm=[float(v) for v in p_lab], r=float(rg), theta_deg=math.degrees(tg), phi_deg=math.degrees(pg),
             ring_mm=rho_hit, sector_deg=210, theta_p_deg=math.degrees(th_p), theta_cm_deg=math.degrees(thcm), beta=beta_p,
             alpha_deg=math.degrees(math.acos(ca)), egamma=egam, corrected=doppler_rest(egam, beta_p, ca),
             wrong_theta_deg=math.degrees(th_w), wrong_beta=beta_w, wrong=wrong)
check('worked event returns the 531 keV rest energy', near(event['corrected'], E2PLUS, 1e-9))
res = dict(point=point, iso=iso, cart=cart, polar=polar, cyl=cylr, sph=sphr, kin=kin, finite=finite, chain3=chain3, dtab=dtab, event=event,
           checks=[dict(name=n, ok=o) for n, o in CHECKS])
json.dump(res, open(__file__.rsplit('/', 1)[0] + '/results.json' if '/' in __file__ else 'results.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'checks'}, indent=1))
for n, o in CHECKS:
    print('PASS' if o else 'FAIL', n)
print(sum(o for _, o in CHECKS), 'of', len(CHECKS), 'checks passed')
