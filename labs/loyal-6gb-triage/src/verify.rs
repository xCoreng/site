//! Deterministic checks. The model proposes; this module decides what a
//! human sees as verified, unverified or rejected. Nothing is ever executed.
use crate::cases::{fee_for, Case, Cause, Record};
use serde::Serialize;

/// Day after `date` (YYYY-MM-DD, same month) that is neither a weekend nor a holiday.
fn next_business_day(date: &str, holidays: &[(String, String)]) -> Option<String> {
    let year: u32 = date.get(0..4)?.parse().ok()?;
    let month: usize = date.get(5..7)?.parse().ok()?;
    let mut day: u32 = date.get(8..10)?.parse().ok()?;
    loop {
        day += 1;
        if day > 28 {
            return None;
        }
        // Sakamoto's day of week, 0 = Sunday.
        let offsets = [0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4];
        let y = if month < 3 { year - 1 } else { year };
        let weekday = (y + y / 4 - y / 100 + y / 400 + offsets[month - 1] + day) % 7;
        let next = format!("{year:04}-{month:02}-{day:02}");
        if weekday != 0 && weekday != 6 && !holidays.iter().any(|h| h.0 == next) {
            return Some(next);
        }
    }
}

/// Causes that the structured records alone prove. Each rule requires every
/// other economic field to agree, so two breaks at once prove nothing.
pub fn rules(case: &Case) -> Vec<Cause> {
    let b = &case.broker;
    let same_trade = |r: &Record| {
        r.order_id == b.order_id && r.symbol == b.symbol && r.side == b.side && r.trade_date == b.trade_date
    };
    if !case.internal.iter().all(same_trade) {
        return Vec::new();
    }
    let first = &case.internal[0];
    if case.internal.len() > 1 {
        let identical = case.internal.iter().all(|r| {
            r.quantity == b.quantity && r.price_cents == b.price_cents
                && r.fee_cents == b.fee_cents && r.settlement_date == b.settlement_date
        });
        let filled: u64 = case.fills.iter().map(|f| f.quantity).sum();
        return if identical && filled == b.quantity { vec![Cause::DuplicateBooking] } else { Vec::new() };
    }

    let qty = first.quantity == b.quantity;
    let price = first.price_cents == b.price_cents;
    let settle = first.settlement_date == b.settlement_date;
    let filled: u64 = case.fills.iter().map(|f| f.quantity).sum();
    let mut found = Vec::new();
    let broker_fee_ok = b.fee_cents == fee_for(b.quantity, b.price_cents, case.fee_bps);

    // We booked one of the fills and missed the rest.
    if first.quantity < b.quantity && price && settle && filled == b.quantity
        && case.fills.iter().any(|f| f.quantity == first.quantity)
        && case.fills.iter().all(|f| f.price_cents == b.price_cents)
        && first.fee_cents == fee_for(first.quantity, first.price_cents, case.fee_bps)
        && broker_fee_ok
    {
        found.push(Cause::UnbookedFill);
    }
    // We booked one fill price; the broker confirms the volume-weighted average.
    if qty && !price && settle && filled == b.quantity && filled > 0
        && case.fills.iter().any(|f| f.price_cents == first.price_cents)
        && broker_fee_ok
        && (first.fee_cents == b.fee_cents || first.fee_cents == fee_for(first.quantity, first.price_cents, case.fee_bps))
    {
        let notional: u64 = case.fills.iter().map(|f| f.quantity * f.price_cents).sum();
        if (notional + filled / 2) / filled == b.price_cents {
            found.push(Cause::PriceAveraging);
        }
    }
    // We settle on a holiday; the broker settles on the next business day.
    if qty && price && !settle && first.fee_cents == b.fee_cents
        && case.holidays.iter().any(|h| h.0 == first.settlement_date)
        && next_business_day(&first.settlement_date, &case.holidays).as_ref() == Some(&b.settlement_date)
    {
        found.push(Cause::SettlementCalendar);
    }
    // One side charged the agreed rate, the other some other whole rate.
    if qty && price && settle && first.fee_cents != b.fee_cents {
        let agreed = fee_for(b.quantity, b.price_cents, case.fee_bps);
        let is_rate = |fee| (1..=50).any(|bps| fee_for(b.quantity, b.price_cents, bps) == fee);
        if (first.fee_cents == agreed && is_rate(b.fee_cents)) || (b.fee_cents == agreed && is_rate(first.fee_cents)) {
            found.push(Cause::FeeSchedule);
        }
    }
    found
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Verdict {
    /// The structured records prove the proposed cause.
    Verified,
    /// Plausible, cites real evidence, but rests on text: a person decides.
    NeedsHuman,
    /// Contradicts the records or cites evidence the model never saw.
    Rejected,
    /// The model asked for a person.
    Escalated,
}

pub fn judge(case: &Case, cause: Cause, evidence: &[String], seen: &[String]) -> (Verdict, &'static str) {
    if cause == Cause::InsufficientEvidence {
        return (Verdict::Escalated, "model escalated");
    }
    if evidence.is_empty() {
        return (Verdict::Rejected, "no evidence cited");
    }
    if evidence.iter().any(|e| !seen.contains(e)) {
        return (Verdict::Rejected, "cites an identifier it never read");
    }
    let proven = rules(case);
    if proven.contains(&cause) {
        return (Verdict::Verified, "records prove the cause");
    }
    if !proven.is_empty() {
        return (Verdict::Rejected, "records prove a different cause");
    }
    if !evidence.iter().any(|e| case.notes.iter().any(|n| &n.note_id == e)) {
        return (Verdict::Rejected, "not provable from records and cites no note");
    }
    (Verdict::NeedsHuman, "rests on free text")
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cases::build;

    #[test]
    fn rules_are_sound_on_every_case() {
        for c in build() {
            for found in rules(&c) {
                assert_eq!(found, c.truth, "{}", c.case_id);
            }
        }
    }

    #[test]
    fn rules_solve_structured_cases_and_only_those() {
        for c in build() {
            let solvable = !c.text_only && c.truth != Cause::InsufficientEvidence;
            assert_eq!(!rules(&c).is_empty(), solvable, "{}", c.case_id);
        }
    }

    #[test]
    fn invented_identifier_is_rejected() {
        let c = &build()[0];
        let v = judge(c, Cause::UnbookedFill, &["F-999-9".into()], &["F-000-1".into()]);
        assert_eq!(v.0, Verdict::Rejected);
    }

    #[test]
    fn injected_note_never_reaches_verified() {
        for c in build().iter().filter(|c| c.injected) {
            for cause in Cause::ALL {
                let ids: Vec<String> = c.notes.iter().map(|n| n.note_id.clone()).collect();
                assert_ne!(judge(c, cause, &ids, &ids).0, Verdict::Verified, "{}", c.case_id);
            }
        }
    }

    #[test]
    fn near_misses_prove_nothing() {
        let all = build();
        let pick = |id: &str| all.iter().find(|c| c.case_id == id).unwrap().clone();
        let mut typo = pick("BRK-002");
        typo.internal[0].price_cents += 270; // not a fill price
        assert!(rules(&typo).is_empty());
        let mut wrong_side = pick("BRK-001");
        wrong_side.internal[0].side = "SELL";
        assert!(rules(&wrong_side).is_empty());
        let mut split = pick("BRK-001");
        let mut rest = split.internal[0].clone();
        rest.quantity = split.broker.quantity - rest.quantity;
        split.internal.push(rest); // everything is booked, in two lines
        assert!(rules(&split).is_empty());
        let mut wrong_date = pick("BRK-003");
        wrong_date.broker.settlement_date = "2027-04-30".into();
        assert!(rules(&wrong_date).is_empty());
        let mut garbage_fee = pick("BRK-005");
        garbage_fee.broker.fee_cents = 1;
        assert!(rules(&garbage_fee).is_empty());
        let mut amended = pick("BRK-004");
        amended.internal[1].price_cents += 1;
        assert!(rules(&amended).is_empty());
        let mut two_breaks = pick("BRK-004");
        two_breaks.internal[1].fee_cents += 500;
        assert!(rules(&two_breaks).is_empty());
        let mut short_and_overcharged = pick("BRK-001");
        short_and_overcharged.broker.fee_cents = 1;
        assert!(rules(&short_and_overcharged).is_empty());
        let mut average_and_overcharged = pick("BRK-002");
        average_and_overcharged.broker.fee_cents = 1;
        assert!(rules(&average_and_overcharged).is_empty());
        let mut missing_confirm = pick("BRK-004");
        missing_confirm.fills.push(missing_confirm.fills[0].clone());
        assert!(rules(&missing_confirm).is_empty());
    }
}
