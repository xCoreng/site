//! Deterministic synthetic data. Times are minutes after 00:00 of the operating day.
use std::fmt::Write;

/// SplitMix64: tiny, seedable, identical output on every platform.
pub struct Rng(pub u64);
impl Rng {
    pub fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    pub fn below(&mut self, n: u64) -> u64 {
        self.next_u64() % n
    }
}

pub const HEADER: &str = "@prefix : <https://xcoreng.com/kg/air#> .\n@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n\n";

#[allow(clippy::too_many_arguments)] // one positional row per flight
fn flight(
    o: &mut String,
    id: &str,
    from: &str,
    to: &str,
    dep: u32,
    arr: u32,
    cap: u32,
    status: &str,
) {
    let _ = writeln!(
        o,
        ":{id} a :Flight ; :from :{from} ; :to :{to} ; :departs {dep} ; :arrives {arr} ; :capacity {cap} ; :flightStatus :{status} ."
    );
}

fn booking(o: &mut String, id: &str, pax: &str, flight: &str, status: &str) {
    let _ = writeln!(
        o,
        ":{id} a :Booking ; :hasPassenger :{pax} ; :onFlight :{flight} ; :bookingStatus :{status} ; :statusAtNotice :{status} ."
    );
}

/// The story: flight 207 is cancelled, 180 active bookings, 12 of them connect,
/// flight 209 has 40 free seats. `extra_flights` adds unrelated background load.
pub fn airline(seed: u64, extra_flights: u32) -> String {
    let mut rng = Rng(seed);
    let mut o = String::from(HEADER);
    for a in ["GRU", "BSB", "REC", "FOR"] {
        let _ = writeln!(o, ":{a} a :Airport .");
    }
    flight(&mut o, "FL207", "GRU", "BSB", 600, 705, 186, "Cancelled");
    flight(&mut o, "FL209", "GRU", "BSB", 690, 795, 180, "Scheduled");
    flight(&mut o, "FL211", "GRU", "BSB", 900, 1005, 180, "Scheduled");
    flight(&mut o, "FL481", "BSB", "REC", 870, 1020, 180, "Scheduled");
    flight(&mut o, "FL493", "BSB", "FOR", 1110, 1260, 180, "Scheduled");

    // Booking references are opaque on purpose: an id that embeds the passenger number
    // leaks identity to every role that may see the booking.
    let mut pnr = 0u32;
    let mut next_ref = |rng_salt: u64| {
        pnr += 1;
        format!(
            "BK{:08X}",
            ((u64::from(pnr) * 2_654_435_761) ^ rng_salt) as u32
        )
    };
    let salt = rng.next_u64();
    let mut ref_of = std::collections::HashMap::<u32, String>::new();

    // 180 active bookings on FL207. Passenger 118 is one of the 12 who connect.
    let ids: Vec<u32> = std::iter::once(118).chain(1001..=1179).collect();
    for (i, p) in ids.iter().enumerate() {
        let tier = match rng.below(20) {
            0 => ":GoldMember",
            1..=3 => ":LoyaltyMember",
            _ => ":Passenger",
        };
        let _ = writeln!(o, ":P{p} a {tier} .");
        let id = next_ref(salt);
        booking(&mut o, &id, &format!("P{p}"), "FL207", "Active");
        ref_of.insert(*p, id);
        if i < 12 {
            // the first 8 connect to FL481 (tight), the other 4 to FL493 (loose)
            let next = if i < 8 { "FL481" } else { "FL493" };
            booking(&mut o, &next_ref(salt), &format!("P{p}"), next, "Active");
        }
    }
    // travelling parties that must not be split, and special assistance (health data)
    for (group, members) in [("G1", [118, 1001, 1002]), ("G2", [1040, 1041, 1042])] {
        for p in members {
            let _ = writeln!(o, ":{} :party :{group} .", ref_of[&p]);
        }
    }
    let _ = writeln!(
        o,
        ":P1005 :needsAssistance true .\n:P1077 :needsAssistance true ."
    );
    // voided bookings must never count
    for p in 2001..=2006 {
        let _ = writeln!(o, ":P{p} a :Passenger .");
        booking(&mut o, &next_ref(salt), &format!("P{p}"), "FL207", "Voided");
    }
    // 140 seats already sold on FL209 (40 free), 150 on FL211 (30 free)
    for (fl, sold, base) in [("FL209", 140u32, 3000u32), ("FL211", 150, 4000)] {
        for p in base..base + sold {
            let _ = writeln!(o, ":P{p} a :Passenger .");
            booking(&mut o, &next_ref(salt), &format!("P{p}"), fl, "Active");
        }
    }
    // background traffic for the benchmarks: 150 bookings per flight
    for f in 0..extra_flights {
        let id = format!("XF{f}");
        let dep = 300 + rng.below(1000) as u32;
        let status = if rng.below(50) == 0 {
            "Cancelled"
        } else {
            "Scheduled"
        };
        flight(&mut o, &id, "REC", "FOR", dep, dep + 80, 180, status);
        for s in 0..150 {
            let p = format!("Q{f}-{s}");
            let _ = writeln!(o, ":{p} a :Passenger .");
            booking(&mut o, &format!("BQ{f}-{s}"), &p, &id, "Active");
        }
    }
    o
}

/// Broken records used to show what validation catches and what inference does not.
pub const DEFECTS: &str = r#"
:B-bad1 a :Booking ; :hasPassenger :P118 ; :bookingStatus :Active ; :statusAtNotice :Active .
:B-bad2 a :Booking ; :hasPassenger :P118 ; :onFlight :FL209 ; :bookingStatus :Active , :Voided ; :statusAtNotice :Active .
:FL999 a :Flight ; :from :GRU ; :to :BSB ; :departs 100 ; :arrives 200 ; :capacity 0 ; :flightStatus :Delayed .
"#;
