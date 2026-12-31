//! Experiments reported in the article. Every number is printed by this binary.

use matter_wave_strain::fit::{fit, Fit, Model};
use matter_wave_strain::instrument::*;
use matter_wave_strain::physics::*;
use matter_wave_strain::pipeline::{accumulate_parallel, Histogram};
use matter_wave_strain::rng::Rng;
use matter_wave_strain::weld::*;
use std::time::Instant;

const N: usize = 40_000;
const SEED: u64 = 20261231;

fn measure(rng: &mut Rng, n: usize, d_true: f64, shape: Shape, model: Model) -> Fit {
    try_measure(rng, n, d_true, shape, model).expect("fit declined")
}

fn try_measure(rng: &mut Rng, n: usize, d_true: f64, shape: Shape, model: Model) -> Option<Fit> {
    let mut ev = Vec::new();
    simulate(&mut ev, rng, n, d_true, shape);
    let (k, t0) = calibration(L1, L2, 0.0);
    let mut h = Histogram::default();
    h.accumulate(&ev, &k, t0);
    fit(&h, model)
}

fn mean_std(v: &[f64]) -> (f64, f64) {
    let m = v.iter().sum::<f64>() / v.len() as f64;
    let s = (v.iter().map(|x| (x - m).powi(2)).sum::<f64>() / (v.len() - 1) as f64).sqrt();
    (m, s)
}

fn de_broglie() {
    println!("== 0. de Broglie ==");
    let v = 2200.0;
    println!("thermal neutron at 2200 m/s: lambda = {:.4} A", wavelength_classical(M_NEUTRON, v) * 1e10);
    let t300 = 1.5 * K_B * 293.0;
    println!("neutron with kinetic energy 3/2 kT at 293 K: {:.4} A", wavelength_from_kinetic(t300, M_NEUTRON) * 1e10);
    let l54 = wavelength_from_kinetic(54.0 * E_CHARGE, M_ELECTRON) * 1e10;
    println!("54 eV electron (Davisson-Germer): {:.4} A", l54);
    let d = D0;
    let lambda = 2.0 * d * 1e-10 * std::f64::consts::FRAC_PI_4.sin();
    let speed = H / (M_NEUTRON * lambda);
    println!("Fe(211) at 2theta = 90 deg: lambda = {:.4} A, speed = {:.1} m/s", lambda * 1e10, speed);
    println!("time of flight over {:.2} m: {:.4} ms", L1 + L2, (L1 + L2) / speed * 1e3);
    let gamma = 1.0 / (1.0 - (speed / C).powi(2)).sqrt();
    println!("relativistic correction to lambda at that speed: {:.1e}", gamma - 1.0);
}

fn scan() {
    println!("\n== 1. Weld scan, {N} events per direction, tailed-Gaussian fit ==");
    let mut rng = Rng::new(SEED);
    let refs: Vec<Fit> = (0..1).map(|_| measure(&mut rng, 4 * N, D0, SHAPE, Model::TailedGaussian)).collect();
    let d0 = refs[0];
    println!("reference: d0 = {:.6} +- {:.6} A ({} events)", d0.d, d0.d_err, 4 * N);
    println!("x_mm,sL_true,sL,sL_err,sT_true,sT,sT_err,sN_true,sN,sN_err");
    let (mut sq, mut n, mut within) = (0.0, 0, 0);
    for x in scan_positions() {
        let truth = true_stress(x);
        let mut eps = [0.0; 3];
        let mut var = [0.0; 3];
        for (i, d) in true_d(x, D0).into_iter().enumerate() {
            let f = measure(&mut rng, N, d, SHAPE, Model::TailedGaussian);
            eps[i] = strain(f.d, d0.d);
            var[i] = (f.d_err / d0.d).powi(2);
        }
        let s = stress_from_strain(eps, E_211, NU_211);
        let e0var = (d0.d_err / d0.d).powi(2);
        let k = E_211 / (1.0 + NU_211);
        let c = NU_211 / (1.0 - 2.0 * NU_211);
        let mut row = format!("{x}");
        for i in 0..3 {
            // independent errors on the three directions plus the shared reference error
            let v: f64 = (0..3).map(|j| (k * (c + f64::from(u8::from(i == j)))).powi(2) * var[j]).sum::<f64>()
                + (k * (1.0 + 3.0 * c)).powi(2) * e0var;
            let err = v.sqrt();
            row += &format!(",{:.1},{:.1},{:.1}", truth[i] / 1e6, s[i] / 1e6, err / 1e6);
            sq += (s[i] - truth[i]).powi(2);
            within += u32::from((s[i] - truth[i]).abs() <= 1.96 * err);
            n += 1;
        }
        println!("{row}");
    }
    println!("RMS stress error: {:.1} MPa; true value inside the 95% interval: {within}/{n}", (sq / n as f64).sqrt() / 1e6);
}

fn counting() {
    println!("\n== 2. Precision against number of events (200 replicates each) ==");
    println!("events,std_microstrain,median_reported_microstrain,bias_microstrain,covered95,declined");
    let mut rng = Rng::new(SEED + 1);
    for n in [1_000, 4_000, 16_000, 64_000, 256_000] {
        let mut d = Vec::new();
        let mut rep = Vec::new();
        let mut cover = 0;
        let mut declined = 0;
        for _ in 0..200 {
            let Some(f) = try_measure(&mut rng, n, D0, SHAPE, Model::TailedGaussian) else {
                declined += 1;
                continue;
            };
            d.push((f.d - D0) / D0 * 1e6);
            rep.push(f.d_err / D0 * 1e6);
            cover += u32::from((f.d - D0).abs() <= 1.96 * f.d_err);
        }
        let (m, s) = mean_std(&d);
        rep.sort_by(f64::total_cmp);
        let k = rep.len();
        println!("{n},{s:.1},{:.1},{m:.1},{cover}/{k},{declined}", (rep[(k - 1) / 2] + rep[k / 2]) / 2.0);
    }
}

fn estimators() {
    println!("\n== 3. Estimators (100 replicates, {N} events), true strain 500 microstrain ==");
    println!("peak_width,estimator,d0_bias_ue,strain_bias_ue,strain_std_ue");
    for (label, broad) in [("as reference", 1.0), ("broadened 1.5x", 1.5)] {
        let wide = Shape { sigma: SHAPE.sigma * broad, ..SHAPE };
        for est in 0..4 {
            let mut rng = Rng::new(SEED + 2);
            let (mut bias0, mut e) = (Vec::new(), Vec::new());
            for _ in 0..100 {
                let run = |rng: &mut Rng, d_true: f64, shape: Shape| -> f64 {
                    let mut ev = Vec::new();
                    simulate(&mut ev, rng, N, d_true, shape);
                    let (k, t0) = calibration(L1, L2, 0.0);
                    let mut h = Histogram::default();
                    h.accumulate(&ev, &k, t0);
                    match est {
                        0 => centroid(&h),
                        1 => fit(&h, Model::Gaussian).expect("fit").d,
                        2 => fit(&h, Model::TailedGaussian).expect("fit").d,
                        _ => mode(&h),
                    }
                };
                let a = run(&mut rng, D0, SHAPE);
                let b = run(&mut rng, D0 * 1.0005, wide);
                bias0.push((a - D0) / D0 * 1e6);
                e.push(strain(b, a) * 1e6 - 500.0);
            }
            let name = ["window centroid", "Gaussian ML", "tailed Gaussian ML", "tallest bin"][est];
            let (m, s) = mean_std(&e);
            println!("{label},{name},{:.0},{m:.0},{s:.0}", mean_std(&bias0).0);
        }
    }
}

fn centroid(h: &Histogram) -> f64 {
    let n: f64 = h.total() as f64;
    h.counts.iter().enumerate().map(|(i, &c)| Histogram::centre(i) * c as f64).sum::<f64>() / n
}

fn mode(h: &Histogram) -> f64 {
    let i = (0..h.counts.len()).max_by_key(|&i| h.counts[i]).expect("bins");
    Histogram::centre(i)
}

fn systematics() {
    println!("\n== 4. Systematic errors at x = 0, noise removed by 4,000,000 events ==");
    let mut rng = Rng::new(SEED + 3);
    let n = 4_000_000;
    let truth = true_stress(0.0);
    let ds = true_d(0.0, D0);
    let events: Vec<Vec<u8>> = ds.iter().map(|&d| { let mut v = Vec::new(); simulate(&mut v, &mut rng, n, d, SHAPE); v }).collect();
    let mut r = Vec::new();
    simulate(&mut r, &mut rng, n, D0, SHAPE);
    let peak = |ev: &[u8], l2: f64, t_off: f64| {
        let (k, t0) = calibration(L1, l2, t_off);
        fit(&accumulate_parallel(ev, &k, t0, 4), Model::TailedGaussian).expect("fit").d
    };
    println!("case,sL_error_MPa,sT_error_MPa,sN_error_MPa");
    // (label, sample L2, sample clock offset, d0 factor, reference L2, reference clock offset)
    let cases = [
        ("none", L2, 0.0, 1.0, L2, 0.0),
        ("d0 too high by 100 microstrain", L2, 0.0, 1.0001, L2, 0.0),
        ("clock offset 1 us in sample run only", L2, 1e-6, 1.0, L2, 0.0),
        ("clock offset 1 us in both runs", L2, 1e-6, 1.0, L2, 1e-6),
        ("path 1 mm wrong in sample run only", L2 + 0.001, 0.0, 1.0, L2, 0.0),
        ("path 1 mm wrong in both runs", L2 + 0.001, 0.0, 1.0, L2 + 0.001, 0.0),
    ];
    for (name, l2, off, f0, l2r, offr) in cases {
        let d0 = peak(&r, l2r, offr) * f0;
        let eps = [0, 1, 2].map(|i| strain(peak(&events[i], l2, off), d0));
        let s = stress_from_strain(eps, E_211, NU_211);
        println!("{name},{:.1},{:.1},{:.1}", (s[0] - truth[0]) / 1e6, (s[1] - truth[1]) / 1e6, (s[2] - truth[2]) / 1e6);
    }
}

fn geometry() {
    println!("\n== 5. Per-pixel angle against one angle for the whole bank ==");
    let mut rng = Rng::new(SEED + 4);
    let mut ev = Vec::new();
    simulate(&mut ev, &mut rng, 200_000, D0, SHAPE);
    let (k, t0) = calibration(L1, L2, 0.0);
    let flat = vec![H * TICK / (M_NEUTRON * (L1 + L2) * 2.0 * std::f64::consts::FRAC_PI_4.sin()) * 1e10; k.len()];
    for (name, k) in [("per pixel", &k), ("single 90 deg", &flat)] {
        let mut h = Histogram::default();
        h.accumulate(&ev, k, t0);
        let max = *h.counts.iter().max().expect("bins");
        println!("{name}: tallest bin {max}, events outside window {}", h.rejected);
    }
}

fn throughput() {
    println!("\n== 6. Throughput, decode + convert + bin ==");
    let mut rng = Rng::new(SEED + 5);
    let n = 20_000_000;
    let mut ev = Vec::new();
    simulate(&mut ev, &mut rng, n, D0, SHAPE);
    let (k, t0) = calibration(L1, L2, 0.0);
    let cores = std::thread::available_parallelism().map_or(1, |c| c.get());
    println!("logical cores: {cores}; {n} events, {} MB, best of 7", ev.len() / 1_000_000);
    let mut reference: Option<Vec<u32>> = None;
    for t in [1, 2, 4] {
        let mut best = f64::MAX;
        let mut out = Histogram::default();
        for _ in 0..7 {
            let s = Instant::now();
            out = accumulate_parallel(&ev, &k, t0, t);
            best = best.min(s.elapsed().as_secs_f64());
        }
        match &reference {
            None => reference = Some(out.counts.clone()),
            Some(r) => assert_eq!(r, &out.counts, "parallel result differs"),
        }
        println!("threads {t}: {:.1} million events/s", n as f64 / best / 1e6);
    }
    let mut h = Histogram::default();
    h.accumulate(&ev, &k, t0);
    let s = Instant::now();
    let f = fit(&h, Model::TailedGaussian).expect("fit");
    println!("one tailed-Gaussian fit: {:.1} ms, {} iterations", s.elapsed().as_secs_f64() * 1e3, f.iterations);
}

fn export() {
    // histogram of one gauge point, used to draw the figure
    let mut rng = Rng::new(SEED + 6);
    let mut ev = Vec::new();
    simulate(&mut ev, &mut rng, N, true_d(0.0, D0)[0], SHAPE);
    let (k, t0) = calibration(L1, L2, 0.0);
    let mut h = Histogram::default();
    h.accumulate(&ev, &k, t0);
    let f = fit(&h, Model::TailedGaussian).expect("fit");
    let counts: Vec<String> = h.counts.iter().map(u32::to_string).collect();
    std::fs::write(
        "results/peak.json",
        format!("{{\"d\":{},\"d_err\":{},\"sigma\":{},\"tau\":{},\"signal\":{},\"bg\":{},\"d0\":{},\"counts\":[{}]}}\n",
            f.d, f.d_err, f.sigma, f.tau, f.signal, f.background_per_bin, D0, counts.join(",")),
    )
    .expect("write results/peak.json");
}

fn main() {
    let only = std::env::args().nth(1);
    let want = |n: &str| only.as_deref().is_none_or(|o| o == n);
    if want("broglie") { de_broglie(); }
    if want("scan") { scan(); }
    if want("counting") { counting(); }
    if want("estimators") { estimators(); }
    if want("systematics") { systematics(); }
    if want("geometry") { geometry(); }
    if want("throughput") { throughput(); }
    if want("export") { std::fs::create_dir_all("results").expect("results dir"); export(); }
}
