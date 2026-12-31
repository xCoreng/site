//! Peak position by Poisson maximum likelihood (Fisher scoring with damping).

use crate::pipeline::{Histogram, BINS};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Model {
    /// Flat background plus a symmetric Gaussian.
    Gaussian,
    /// Flat background plus a Gaussian convolved with an exponential tail.
    TailedGaussian,
}

#[derive(Clone, Copy, Debug)]
pub struct Fit {
    /// Peak position parameter, angstrom.
    pub d: f64,
    /// One standard deviation of `d` from the inverse Fisher information.
    pub d_err: f64,
    pub sigma: f64,
    pub tau: f64,
    pub signal: f64,
    pub background_per_bin: f64,
    pub iterations: u32,
}

/// Natural log of erfc(z), stable for large positive z (rational Chebyshev approximation).
pub fn ln_erfc(z: f64) -> f64 {
    let x = z.abs();
    let t = 1.0 / (1.0 + 0.5 * x);
    let p = -1.265_512_23
        + t * (1.000_023_68
            + t * (0.374_091_96
                + t * (0.096_784_18
                    + t * (-0.186_288_06
                        + t * (0.278_868_07
                            + t * (-1.135_203_98
                                + t * (1.488_515_87 + t * (-0.822_152_23 + t * 0.170_872_77))))))));
    let ln_pos = t.ln() - x * x + p;
    if z >= 0.0 {
        ln_pos
    } else {
        (2.0 - ln_pos.exp()).ln()
    }
}

/// Above this sigma / tau the tailed density is evaluated as its Gaussian limit.
pub const SHORT_TAIL: f64 = 1e3;

/// Unit-area peak density. Parameters in angstrom.
pub fn density(model: Model, x: f64, mu: f64, s: f64, tau: f64) -> f64 {
    let z = (x - mu) / s;
    match model {
        Model::Gaussian => (-0.5 * z * z).exp() / (s * std::f64::consts::TAU.sqrt()),
        Model::TailedGaussian => {
            let r = s / tau;
            if r > SHORT_TAIL {
                // The two large terms below would cancel badly; the limit is a shifted, slightly wider Gaussian.
                return density(Model::Gaussian, x, mu + tau, s.hypot(tau), tau);
            }
            let arg = (r - z) / std::f64::consts::SQRT_2;
            (0.5 * r * r - (x - mu) / tau + ln_erfc(arg)).exp() / (2.0 * tau)
        }
    }
}

/// Smallest gain in log-likelihood over a flat background that counts as a peak.
pub const MIN_LOG_LIKELIHOOD_GAIN: f64 = 25.0;

// parameters: [mu, ln sigma, ln tau, ln signal, ln background per bin]
fn expected(model: Model, p: &[f64; 5], out: &mut [f64]) {
    let w = Histogram::bin_width();
    let (mu, s, tau, a, b) = (p[0], p[1].exp(), p[2].exp(), p[3].exp(), p[4].exp());
    for (i, m) in out.iter_mut().enumerate() {
        *m = b + a * w * density(model, Histogram::centre(i), mu, s, tau);
    }
}

fn log_likelihood(n: &[u32], m: &[f64]) -> f64 {
    n.iter().zip(m).map(|(&n, &m)| n as f64 * m.ln() - m).sum()
}

fn solve(mut a: Vec<Vec<f64>>, mut b: Vec<f64>) -> Option<Vec<f64>> {
    let n = b.len();
    for c in 0..n {
        let p = (c..n).max_by(|&i, &j| a[i][c].abs().total_cmp(&a[j][c].abs()))?;
        if a[p][c].abs() < 1e-30 {
            return None;
        }
        a.swap(c, p);
        b.swap(c, p);
        for r in c + 1..n {
            let f = a[r][c] / a[c][c];
            for k in c..n {
                a[r][k] -= f * a[c][k];
            }
            b[r] -= f * b[c];
        }
    }
    let mut x = vec![0.0; n];
    for r in (0..n).rev() {
        let s: f64 = (r + 1..n).map(|k| a[r][k] * x[k]).sum();
        x[r] = (b[r] - s) / a[r][r];
    }
    Some(x)
}

/// Returns None when there are too few counts or the optimiser cannot settle on a peak.
pub fn fit(h: &Histogram, model: Model) -> Option<Fit> {
    let total = h.total() as f64;
    if total < 100.0 {
        return None;
    }
    let peak = (2..BINS - 2).max_by_key(|&i| h.counts[i - 2..=i + 2].iter().sum::<u32>())?;
    let bg = (h.counts.iter().take(30).sum::<u32>() as f64 / 30.0).max(0.1);
    let mut p = [
        Histogram::centre(peak) - 0.001,
        0.0022f64.ln(),
        0.0017f64.ln(),
        (total - bg * BINS as f64).max(total * 0.3).ln(),
        bg.ln(),
    ];
    let free: &[usize] = match model {
        Model::Gaussian => &[0, 1, 3, 4],
        Model::TailedGaussian => &[0, 1, 2, 3, 4],
    };
    let np = free.len();
    let steps = [1e-6, 1e-5, 1e-5, 1e-5, 1e-5];
    let mut m = vec![0.0; BINS];
    let mut lo = vec![0.0; BINS];
    let mut deriv = vec![vec![0.0; BINS]; np];
    let mut lambda = 1e-3;
    expected(model, &p, &mut m);
    let mut ll = log_likelihood(&h.counts, &m);
    let mut fisher = vec![vec![0.0; np]; np];
    let mut converged = false;
    let mut iterations = 0;
    while iterations < 100 {
        iterations += 1;
        for (j, &k) in free.iter().enumerate() {
            let mut q = p;
            q[k] += steps[k];
            expected(model, &q, &mut deriv[j]);
            q[k] -= 2.0 * steps[k];
            expected(model, &q, &mut lo);
            for i in 0..BINS {
                deriv[j][i] = (deriv[j][i] - lo[i]) / (2.0 * steps[k]);
            }
        }
        let mut grad = vec![0.0; np];
        for a in 0..np {
            grad[a] = (0..BINS).map(|i| (h.counts[i] as f64 / m[i] - 1.0) * deriv[a][i]).sum();
            for b in 0..np {
                fisher[a][b] = (0..BINS).map(|i| deriv[a][i] * deriv[b][i] / m[i]).sum();
            }
        }
        let mut damped = fisher.clone();
        for (a, row) in damped.iter_mut().enumerate() {
            row[a] *= 1.0 + lambda;
        }
        let delta = solve(damped, grad)?;
        let mut q = p;
        for (j, &k) in free.iter().enumerate() {
            q[k] += delta[j];
        }
        expected(model, &q, &mut lo);
        let ll_new = log_likelihood(&h.counts, &lo);
        if ll_new.is_finite() && ll_new >= ll {
            let gain = ll_new - ll;
            p = q;
            ll = ll_new;
            m.copy_from_slice(&lo);
            lambda = (lambda * 0.3).max(1e-9);
            if gain < 1e-7 {
                converged = true;
                break;
            }
        } else {
            lambda *= 10.0;
            if lambda > 1e8 {
                converged = true; // no uphill step left
                break;
            }
        }
    }
    if !converged || !(crate::instrument::D_MIN..crate::instrument::D_MAX).contains(&p[0]) {
        return None;
    }
    // A peak must beat a flat line by a wide margin, otherwise noise gets a position and an error bar.
    let flat = vec![total / BINS as f64; BINS];
    if ll - log_likelihood(&h.counts, &flat) < MIN_LOG_LIKELIHOOD_GAIN {
        return None;
    }
    let mut unit = vec![0.0; np];
    unit[0] = 1.0;
    let var = solve(fisher, unit)?[0];
    if var.is_nan() || var <= 0.0 {
        return None;
    }
    // A position known worse than the fitted peak is wide is not a measurement.
    if var.sqrt() > p[1].exp() {
        return None;
    }
    Some(Fit {
        d: p[0],
        d_err: var.sqrt(),
        sigma: p[1].exp(),
        tau: if model == Model::Gaussian { 0.0 } else { p[2].exp() },
        signal: p[3].exp(),
        background_per_bin: p[4].exp(),
        iterations,
    })
}
