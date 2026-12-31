use matter_wave_strain::fit::{density, fit, ln_erfc, Model};
use matter_wave_strain::instrument::*;
use matter_wave_strain::physics::*;
use matter_wave_strain::pipeline::{accumulate_parallel, Histogram};
use matter_wave_strain::rng::Rng;
use matter_wave_strain::weld::*;

fn close(a: f64, b: f64, tol: f64) {
    assert!((a - b).abs() <= tol, "{a} differs from {b} by more than {tol}");
}

fn hist(seed: u64, n: usize, d: f64, shape: Shape) -> Histogram {
    let mut ev = Vec::new();
    simulate(&mut ev, &mut Rng::new(seed), n, d, shape);
    let (k, t0) = calibration(L1, L2, 0.0);
    let mut h = Histogram::default();
    h.accumulate(&ev, &k, t0);
    h
}

#[test]
fn reference_wavelengths() {
    close(wavelength_classical(M_NEUTRON, 2200.0) * 1e10, 1.7982, 1e-4);
    close(wavelength_from_kinetic(54.0 * E_CHARGE, M_ELECTRON) * 1e10, 1.6689, 1e-4);
    // h / m_n in m^2/s, the constant behind lambda = 3956 t / L
    close(wavelength_from_tof(1.0, 1.0), 3.956_034e-7, 1e-12);
}

#[test]
fn relativistic_momentum_matters_for_fast_electrons() {
    let t = 200e3 * E_CHARGE;
    let relativistic = wavelength_from_kinetic(t, M_ELECTRON);
    let classical = wavelength_classical(M_ELECTRON, (2.0 * t / M_ELECTRON).sqrt());
    close(relativistic * 1e12, 2.508, 1e-3);
    assert!(classical / relativistic > 1.09);
}

#[test]
fn hooke_round_trip() {
    let s = [350e6, 120e6, -20e6];
    let back = stress_from_strain(strain_from_stress(s, E_211, NU_211), E_211, NU_211);
    for i in 0..3 {
        close(back[i], s[i], 1e-3);
    }
}

#[test]
fn erfc_reference_values() {
    close(ln_erfc(0.0).exp(), 1.0, 1e-6);
    close(ln_erfc(1.0).exp(), 0.157_299_207, 1e-6);
    close(ln_erfc(-1.0).exp(), 1.842_700_793, 1e-6);
    assert!(ln_erfc(40.0).is_finite());
}

#[test]
fn tailed_fit_recovers_the_true_spacing() {
    let h = hist(1, 400_000, D0 * 1.0004, SHAPE);
    let f = fit(&h, Model::TailedGaussian).expect("fit");
    close(f.d, D0 * 1.0004, 4.0 * f.d_err);
}

#[test]
fn gaussian_fit_is_offset_by_about_the_tail() {
    let h = hist(2, 400_000, D0, SHAPE);
    let f = fit(&h, Model::Gaussian).expect("fit");
    assert!((f.d - D0) / D0 > 0.5 * SHAPE.tau);
}

#[test]
fn no_peak_means_no_answer() {
    let flat = Shape { background: 1.0, ..SHAPE };
    for seed in 0..40 {
        for n in [200, 2_000, 40_000] {
            let h = hist(seed, n, D0, flat);
            for m in [Model::Gaussian, Model::TailedGaussian] {
                assert!(fit(&h, m).is_none(), "invented a peak: seed {seed}, n {n}, {m:?}");
            }
        }
    }
}

#[test]
fn too_few_events_means_no_answer() {
    assert!(fit(&hist(3, 50, D0, SHAPE), Model::TailedGaussian).is_none());
    assert!(fit(&Histogram::default(), Model::Gaussian).is_none());
}

#[test]
fn damaged_input_is_counted_not_binned() {
    let (k, t0) = calibration(L1, L2, 0.0);
    let mut bytes = Vec::new();
    bytes.extend_from_slice(&u16::MAX.to_le_bytes()); // unknown pixel
    bytes.extend_from_slice(&[0; 8]);
    bytes.extend_from_slice(&0u16.to_le_bytes()); // time of flight outside the window
    bytes.extend_from_slice(&[0; 4]);
    bytes.extend_from_slice(&u32::MAX.to_le_bytes());
    bytes.extend_from_slice(&[1, 2, 3]); // truncated record
    let mut h = Histogram::default();
    h.accumulate(&bytes, &k, t0);
    assert_eq!((h.total(), h.rejected), (0, 3));
}

#[test]
fn parallel_equals_serial() {
    let mut ev = Vec::new();
    simulate(&mut ev, &mut Rng::new(4), 100_003, D0, SHAPE);
    ev.push(0); // truncated tail
    let (k, t0) = calibration(L1, L2, 0.0);
    let mut serial = Histogram::default();
    serial.accumulate(&ev, &k, t0);
    for t in [1, 2, 3, 7, 16] {
        let p = accumulate_parallel(&ev, &k, t0, t);
        assert_eq!(p.counts, serial.counts);
        assert_eq!(p.rejected, serial.rejected);
    }
}

#[test]
fn same_seed_same_events() {
    let (mut a, mut b) = (Vec::new(), Vec::new());
    simulate(&mut a, &mut Rng::new(9), 1_000, D0, SHAPE);
    simulate(&mut b, &mut Rng::new(9), 1_000, D0, SHAPE);
    assert_eq!(a, b);
}

#[test]
fn a_vanishing_tail_is_a_gaussian() {
    let (x, mu, s) = (1.1712, 1.17, 0.002);
    let g = density(Model::Gaussian, x, mu, s, 0.0);
    for tau in [1e-5, 1e-8, 1e-10, 1e-12] {
        let t = density(Model::TailedGaussian, x, mu, s, tau);
        close(t / density(Model::Gaussian, x, mu + tau, s, 0.0), 1.0, 2e-3);
        close(t / g, 1.0, 1e-2);
    }
}

#[test]
fn accepted_fits_have_a_usable_error_bar() {
    let symmetric = Shape { tau: 0.0, ..SHAPE };
    for seed in 0..60 {
        for (n, shape) in [(1_000, SHAPE), (40_000, symmetric)] {
            if let Some(f) = fit(&hist(seed, n, D0, shape), Model::TailedGaussian) {
                assert!(f.d_err <= f.sigma, "seed {seed}: {f:?}");
            }
        }
    }
}
