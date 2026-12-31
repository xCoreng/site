//! A simplified time-of-flight diffractometer and its event format.
//! The geometry is inspired by long-path engineering instruments; it is not a model of any one of them.

use crate::physics::{H, M_NEUTRON};
use crate::rng::Rng;

/// Moderator to sample, m.
pub const L1: f64 = 50.0;
/// Sample to detector, m.
pub const L2: f64 = 1.53;
/// Number of detector pixels, spread evenly over the scattering angle range.
pub const PIXELS: u16 = 1024;
pub const TWO_THETA_MIN_DEG: f64 = 83.0;
pub const TWO_THETA_MAX_DEG: f64 = 97.0;
/// Clock tick of the event time stamp, s.
pub const TICK: f64 = 100e-9;
/// Size of one encoded event, bytes: pixel (u16), pulse (u32), time of flight in ticks (u32).
pub const RECORD: usize = 10;

/// d-spacing window kept around the reflection, angstrom.
pub const D_MIN: f64 = 1.145;
pub const D_MAX: f64 = 1.195;

/// Relative peak shape of the simulated instrument plus specimen.
#[derive(Clone, Copy)]
pub struct Shape {
    /// Gaussian standard deviation, as a fraction of d.
    pub sigma: f64,
    /// Exponential tail constant (late arrivals), as a fraction of d.
    pub tau: f64,
    /// Fraction of events that are flat background.
    pub background: f64,
}

pub const SHAPE: Shape = Shape { sigma: 0.0018, tau: 0.0015, background: 0.20 };

pub fn two_theta(pixel: u16) -> f64 {
    let f = (pixel as f64 + 0.5) / PIXELS as f64;
    (TWO_THETA_MIN_DEG + f * (TWO_THETA_MAX_DEG - TWO_THETA_MIN_DEG)).to_radians()
}

/// Per-pixel factor k such that d[angstrom] = k * ticks. Computed once, so decoding needs no division or trigonometry.
pub fn calibration(l1: f64, l2: f64, t_offset_s: f64) -> (Vec<f64>, f64) {
    let k = (0..PIXELS)
        .map(|p| H * TICK / (M_NEUTRON * (l1 + l2) * 2.0 * (two_theta(p) / 2.0).sin()) * 1e10)
        .collect();
    (k, t_offset_s / TICK)
}

/// Append `n` events from a reflection whose true spacing is `d_true` (angstrom).
pub fn simulate(out: &mut Vec<u8>, rng: &mut Rng, n: usize, d_true: f64, shape: Shape) {
    out.reserve(n * RECORD);
    for i in 0..n {
        let pixel = (rng.next_u64() % PIXELS as u64) as u16;
        let d = if rng.f64() < shape.background {
            D_MIN + (D_MAX - D_MIN) * rng.f64()
        } else {
            d_true * (1.0 + shape.sigma * rng.normal() + shape.tau * rng.exp())
        };
        let lambda = 2.0 * d * 1e-10 * (two_theta(pixel) / 2.0).sin();
        let t = lambda * M_NEUTRON * (L1 + L2) / H;
        // Floor to the clock tick; the half tick is added back at decoding.
        let ticks = (t / TICK) as u32;
        out.extend_from_slice(&pixel.to_le_bytes());
        out.extend_from_slice(&((i / 64) as u32).to_le_bytes());
        out.extend_from_slice(&ticks.to_le_bytes());
    }
}
