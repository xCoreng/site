//! Webhook signing: HMAC-SHA256 over "timestamp.body".
use hmac::{Hmac, Mac};
use sha2::Sha256;

pub const MAX_SKEW_SECS: u64 = 300;

fn mac(secret: &str, ts: u64, body: &[u8]) -> Hmac<Sha256> {
    let mut m = Hmac::<Sha256>::new_from_slice(secret.as_bytes()).expect("any key length");
    m.update(ts.to_string().as_bytes());
    m.update(b".");
    m.update(body);
    m
}

pub fn sign(secret: &str, ts: u64, body: &[u8]) -> String {
    hex::encode(mac(secret, ts, body).finalize().into_bytes())
}

/// Constant-time signature check plus a replay window.
pub fn verify(secret: &str, ts: u64, now: u64, body: &[u8], signature: &str) -> bool {
    if now.abs_diff(ts) > MAX_SKEW_SECS {
        return false;
    }
    let Ok(raw) = hex::decode(signature) else {
        return false;
    };
    mac(secret, ts, body).verify_slice(&raw).is_ok()
}

pub fn now() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn accepts_good_and_rejects_tampered_or_stale() {
        let s = sign("k", 1000, b"{}");
        assert!(verify("k", 1000, 1010, b"{}", &s));
        assert!(!verify("k", 1000, 1010, b"{ }", &s));
        assert!(!verify("x", 1000, 1010, b"{}", &s));
        assert!(!verify("k", 1000, 1000 + MAX_SKEW_SECS + 1, b"{}", &s));
    }
}
