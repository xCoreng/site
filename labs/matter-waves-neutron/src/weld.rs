//! The known answer: a synthetic butt weld in ferritic steel, scanned across the weld line.

use crate::physics::strain_from_stress;

/// Lattice spacing of the Fe (211) planes used as stress-free reference, angstrom (a = 2.8664 / sqrt 6).
pub const D0: f64 = 1.170_202;
/// Diffraction elastic constants assumed for Fe (211). Measured values depend on the steel.
pub const E_211: f64 = 220e9;
pub const NU_211: f64 = 0.28;

/// True stresses at transverse position x (mm), Pa: [longitudinal, transverse, through thickness].
/// Illustrative profile (tension at the weld, compression beside it), not a welding simulation.
pub fn true_stress(x_mm: f64) -> [f64; 3] {
    let u = x_mm / 12.0;
    let long = 350e6 * (1.0 - u * u) * (-0.5 * u * u).exp();
    let v = x_mm / 15.0;
    let trans = 120e6 * (-0.5 * v * v).exp();
    [long, trans, 0.0]
}

/// True spacing seen along each of the three measurement directions.
pub fn true_d(x_mm: f64, d0: f64) -> [f64; 3] {
    strain_from_stress(true_stress(x_mm), E_211, NU_211).map(|e| d0 * (1.0 + e))
}

pub fn scan_positions() -> Vec<f64> {
    (-16..=16).map(|i| i as f64 * 2.5).collect()
}
