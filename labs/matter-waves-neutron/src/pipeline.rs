//! Events to histogram: one pass, constant memory per gauge point.

use crate::instrument::{D_MAX, D_MIN, RECORD};

pub const BINS: usize = 250;

#[derive(Clone)]
pub struct Histogram {
    pub counts: Vec<u32>,
    pub rejected: u64,
}

impl Default for Histogram {
    fn default() -> Self {
        Histogram { counts: vec![0; BINS], rejected: 0 }
    }
}

impl Histogram {
    pub fn bin_width() -> f64 {
        (D_MAX - D_MIN) / BINS as f64
    }

    pub fn centre(i: usize) -> f64 {
        D_MIN + (i as f64 + 0.5) * Self::bin_width()
    }

    /// Decode records and bin them in d. `k` and `t0` come from `instrument::calibration`.
    /// A trailing partial record, an unknown pixel or a d outside the window is counted as rejected.
    pub fn accumulate(&mut self, bytes: &[u8], k: &[f64], t0: f64) {
        let (records, tail) = bytes.as_chunks::<RECORD>();
        if !tail.is_empty() {
            self.rejected += 1;
        }
        let inv = 1.0 / Self::bin_width();
        for r in records {
            let pixel = u16::from_le_bytes([r[0], r[1]]) as usize;
            let ticks = u32::from_le_bytes([r[6], r[7], r[8], r[9]]);
            let Some(&kp) = k.get(pixel) else {
                self.rejected += 1;
                continue;
            };
            let d = kp * (ticks as f64 + 0.5 - t0);
            let x = (d - D_MIN) * inv;
            if x >= 0.0 && x < BINS as f64 {
                self.counts[x as usize] += 1;
            } else {
                self.rejected += 1;
            }
        }
    }

    pub fn merge(&mut self, other: &Histogram) {
        for (a, b) in self.counts.iter_mut().zip(&other.counts) {
            *a += b;
        }
        self.rejected += other.rejected;
    }

    pub fn total(&self) -> u64 {
        self.counts.iter().map(|&c| c as u64).sum()
    }
}

/// Same result as `accumulate`, split across `threads` on record boundaries.
pub fn accumulate_parallel(bytes: &[u8], k: &[f64], t0: f64, threads: usize) -> Histogram {
    let n = bytes.len() / RECORD;
    let per = n.div_ceil(threads.max(1)).max(1) * RECORD;
    std::thread::scope(|s| {
        let handles: Vec<_> = bytes
            .chunks(per)
            .map(|c| {
                s.spawn(move || {
                    let mut h = Histogram::default();
                    h.accumulate(c, k, t0);
                    h
                })
            })
            .collect();
        let mut total = Histogram::default();
        for h in handles {
            total.merge(&h.join().expect("worker panicked"));
        }
        total
    })
}
