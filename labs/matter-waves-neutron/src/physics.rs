//! De Broglie, Bragg and Hooke. SI units unless a name says otherwise.

/// Planck constant, J s (exact in the SI since 2019).
pub const H: f64 = 6.626_070_15e-34;
/// Neutron mass, kg (CODATA 2022).
pub const M_NEUTRON: f64 = 1.674_927_500_56e-27;
/// Electron mass, kg (CODATA 2022).
pub const M_ELECTRON: f64 = 9.109_383_713_9e-31;
/// Elementary charge, C (exact).
pub const E_CHARGE: f64 = 1.602_176_634e-19;
/// Boltzmann constant, J/K (exact).
pub const K_B: f64 = 1.380_649e-23;
/// Speed of light in vacuum, m/s (exact).
pub const C: f64 = 299_792_458.0;

/// lambda = h / p, with the relativistic momentum pc = sqrt(T (T + 2 m c^2)).
pub fn wavelength_from_kinetic(t_joule: f64, mass: f64) -> f64 {
    let pc = (t_joule * (t_joule + 2.0 * mass * C * C)).sqrt();
    H * C / pc
}

/// lambda = h / (m v). Valid only for v much smaller than c.
pub fn wavelength_classical(mass: f64, v: f64) -> f64 {
    H / (mass * v)
}

/// Neutron wavelength from a time of flight over a known path: lambda = h t / (m L).
pub fn wavelength_from_tof(t_s: f64, path_m: f64) -> f64 {
    H * t_s / (M_NEUTRON * path_m)
}

/// First-order Bragg law solved for the plane spacing: d = lambda / (2 sin theta).
pub fn d_spacing(lambda_m: f64, two_theta_rad: f64) -> f64 {
    lambda_m / (2.0 * (two_theta_rad / 2.0).sin())
}

/// Elastic lattice strain against a stress-free reference spacing.
pub fn strain(d: f64, d0: f64) -> f64 {
    (d - d0) / d0
}

/// Isotropic Hooke law: the three normal strains produced by three normal stresses.
pub fn strain_from_stress(s: [f64; 3], e: f64, nu: f64) -> [f64; 3] {
    let tr = s[0] + s[1] + s[2];
    [0, 1, 2].map(|i| ((1.0 + nu) * s[i] - nu * tr) / e)
}

/// Inverse of `strain_from_stress`.
pub fn stress_from_strain(eps: [f64; 3], e: f64, nu: f64) -> [f64; 3] {
    let tr = eps[0] + eps[1] + eps[2];
    [0, 1, 2].map(|i| e / (1.0 + nu) * (eps[i] + nu / (1.0 - 2.0 * nu) * tr))
}
