// norm.rs: two ways to compute a two-leg length, three ways to sum squares. Build: rustc -O norm.rs ; tests: rustc --test norm.rs

/// Textbook form: the squares can overflow or underflow although the result is representable.
pub fn naive(a: f64, b: f64) -> f64 {
    (a * a + b * b).sqrt()
}

/// Scale by the larger leg, so that the only square is of a number in [0, 1].
/// A teaching version: the standard library's `hypot` is what production code should call.
pub fn scaled(a: f64, b: f64) -> f64 {
    let (a, b) = (a.abs(), b.abs());
    if a.is_infinite() || b.is_infinite() {
        return f64::INFINITY;
    }
    if a.is_nan() || b.is_nan() {
        return f64::NAN; // `a >= b` is false for NaN, so it must not reach the comparison
    }
    let (big, small) = if a >= b { (a, b) } else { (b, a) };
    if big == 0.0 {
        return 0.0;
    }
    let r = small / big;
    big * (1.0 + r * r).sqrt()
}

// The three functions below return a sum of squares, not a length, and do not scale:
// the two f32 accumulators overflow or underflow when the squares leave the f32 range.

/// Sum of squares with a plain single-precision accumulator.
pub fn sum_sq_plain(xs: impl Iterator<Item = f32>) -> f32 {
    xs.fold(0.0, |s, x| s + x * x)
}

/// Neumaier compensated sum of squares: the lost low-order part is carried in `c`.
/// `c` is itself an f32, so this is not exact for arbitrarily long inputs (see `accumulation`).
pub fn sum_sq_compensated(xs: impl Iterator<Item = f32>) -> f32 {
    let (mut s, mut c) = (0.0f32, 0.0f32);
    for x in xs {
        let v = x * x;
        let t = s + v;
        c += if s.abs() >= v.abs() {
            (s - t) + v
        } else {
            (v - t) + s
        };
        s = t;
    }
    // Once the sum is infinite, `c` is NaN (inf - inf): return the sum alone.
    if s.is_finite() {
        s + c
    } else {
        s
    }
}

/// Accumulate in double precision and stay in double precision, so the caller takes the
/// square root before any rounding to f32. The square of any finite f32 fits in an f64.
pub fn sum_sq_wide(xs: impl Iterator<Item = f32>) -> f64 {
    xs.map(|x| f64::from(x) * f64::from(x)).sum()
}

fn main() {
    for (a, b) in [(3.0, 4.0), (3e200, 4e200), (3e-200, 4e-200)] {
        println!(
            "a={a:e} b={b:e}  naive={:e}  scaled={:e}  hypot={:e}",
            naive(a, b),
            scaled(a, b),
            f64::hypot(a, b)
        );
    }
    let n = 100_000_000usize;
    let ones = || std::iter::repeat(1.0f32).take(n);
    println!(
        "length of {n} ones: plain={}  compensated={}",
        sum_sq_plain(ones()).sqrt(),
        sum_sq_compensated(ones()).sqrt()
    );
    println!(
        "length of {n} ones: f64 accumulator={}",
        sum_sq_wide(ones()).sqrt()
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ordinary_values() {
        assert_eq!(naive(3.0, 4.0), 5.0);
        assert!((scaled(3.0, 4.0) - 5.0).abs() < 1e-15);
        assert_eq!(scaled(0.0, 0.0), 0.0);
        assert_eq!(scaled(-3.0, 0.0), 3.0);
    }

    #[test]
    fn extremes() {
        assert!(naive(3e200, 4e200).is_infinite());
        assert_eq!(naive(3e-200, 4e-200), 0.0);
        assert!((scaled(3e200, 4e200) / 5e200 - 1.0).abs() < 1e-15);
        assert!((scaled(3e-200, 4e-200) / 5e-200 - 1.0).abs() < 1e-15);
        assert!((f64::hypot(3e200, 4e200) / 5e200 - 1.0).abs() < 1e-15);
        assert!(scaled(f64::INFINITY, f64::NAN).is_infinite());
        assert!(scaled(f64::NAN, 1.0).is_nan());
        assert!(scaled(1.0, f64::NAN).is_nan());
        assert!(scaled(f64::NAN, 0.0).is_nan());
        assert!(scaled(0.0, f64::NAN).is_nan());
    }

    #[test]
    fn long_vector_extremes() {
        for xs in [vec![f32::INFINITY], vec![1e20], vec![3e19, 4e19]] {
            assert!(sum_sq_plain(xs.iter().copied()).is_infinite());
            assert!(sum_sq_compensated(xs.into_iter()).is_infinite());
        }
        assert_eq!(sum_sq_plain(std::iter::once(1e-30f32)), 0.0);
        for x in [1e20f32, 1e-30] {
            let length = sum_sq_wide(std::iter::once(x)).sqrt();
            assert!((length / f64::from(x) - 1.0).abs() < 1e-15);
        }
    }

    #[test]
    fn accumulation() {
        let n = 20_000_000usize;
        let ones = || std::iter::repeat(1.0f32).take(n);
        assert_eq!(sum_sq_plain(ones()), 16_777_216.0);
        assert_eq!(sum_sq_compensated(ones()), 20_000_000.0);
        // Known limit: past 2^25 terms the f32 compensation term saturates as well.
        let long = || std::iter::repeat(1.0f32).take(100_000_000);
        assert_eq!(sum_sq_compensated(long()), 33_554_432.0);
        assert_eq!(sum_sq_wide(long()), 100_000_000.0);
    }
}
