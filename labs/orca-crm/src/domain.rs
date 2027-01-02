//! The funnel as a state machine. The CRM owns this; no agent can bypass it.
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Stage {
    New,
    Qualified,
    Engaged,
    Proposed,
    ControlApproved,
    HumanApproved,
    ContractSent,
    Signed,
    Blocked,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Role {
    Qualifier,
    Attendant,
    Proposer,
    Control,
    Signer,
    /// A person. No agent is given this token (the shared OS user can still read it).
    Human,
    /// The e-signature provider, authenticated by HMAC, not by token.
    Provider,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Qualify,
    Reply,
    Propose,
    ControlCheck,
    Approve,
    SendContract,
    RecordSignature,
}

/// The only legal moves. Anything not listed is refused.
pub fn transition(from: Stage, action: Action, role: Role) -> Result<Stage, Refusal> {
    use Action::*;
    use Stage::*;
    let (need_role, need_stage, to) = match action {
        Qualify => (Role::Qualifier, New, Qualified),
        Reply => (Role::Attendant, Qualified, Engaged),
        Propose => (Role::Proposer, Engaged, Proposed),
        ControlCheck => (Role::Control, Proposed, ControlApproved),
        Approve => (Role::Human, ControlApproved, HumanApproved),
        SendContract => (Role::Signer, HumanApproved, ContractSent),
        RecordSignature => (Role::Provider, ContractSent, Signed),
    };
    if role != need_role {
        return Err(Refusal::WrongRole);
    }
    if from != need_stage {
        return Err(Refusal::WrongStage);
    }
    Ok(to)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Refusal {
    WrongRole,
    WrongStage,
    NoConsent,
    DiscountOverPolicy,
    UnknownPlan,
    SeatsOutOfRange,
    ForbiddenContent,
    BadSignature,
    UnknownLead,
    UnknownToken,
}

pub const MAX_DISCOUNT_PCT: u32 = 10;

/// List price per seat per month, in cents. Agents never send a price.
pub fn list_price_cents(plan: &str) -> Option<u64> {
    match plan {
        "starter" => Some(4_900),
        "business" => Some(9_900),
        "enterprise" => Some(19_900),
        _ => None,
    }
}

pub fn quote_cents(plan: &str, seats: u32, discount_pct: u32) -> Result<u64, Refusal> {
    if discount_pct > MAX_DISCOUNT_PCT {
        return Err(Refusal::DiscountOverPolicy);
    }
    if !(1..=5_000).contains(&seats) {
        return Err(Refusal::SeatsOutOfRange);
    }
    let unit = list_price_cents(plan).ok_or(Refusal::UnknownPlan)?;
    let gross = unit * u64::from(seats);
    Ok(gross - gross * u64::from(discount_pct) / 100)
}

/// A deny list for drafts. It catches the obvious cases only (see the article).
pub fn reply_is_forbidden(text: &str) -> bool {
    let t = text.to_lowercase();
    [
        "%",
        "discount",
        "desconto",
        "free of charge",
        "guarantee",
        "garant",
        "r$",
        "us$",
        "$",
    ]
    .iter()
    .any(|w| t.contains(w))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_listed_moves_exist() {
        assert_eq!(
            transition(Stage::New, Action::Qualify, Role::Qualifier),
            Ok(Stage::Qualified)
        );
        assert_eq!(
            transition(Stage::Proposed, Action::SendContract, Role::Signer),
            Err(Refusal::WrongStage)
        );
        assert_eq!(
            transition(Stage::ControlApproved, Action::Approve, Role::Control),
            Err(Refusal::WrongRole)
        );
    }

    #[test]
    fn price_is_computed_and_capped() {
        assert_eq!(quote_cents("business", 40, 10), Ok(356_400));
        assert_eq!(
            quote_cents("business", 40, 11),
            Err(Refusal::DiscountOverPolicy)
        );
        assert_eq!(quote_cents("gold", 1, 0), Err(Refusal::UnknownPlan));
        assert_eq!(quote_cents("starter", 0, 0), Err(Refusal::SeatsOutOfRange));
    }
}
