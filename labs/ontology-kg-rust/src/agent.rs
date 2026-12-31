//! The agent boundary: typed tools, a deterministic rebooking planner and an approval gate.
//! An LLM may choose a tool and its arguments. It never writes SPARQL and never commits.
use crate::AIR;
use crate::access::Label;
use crate::reason::Graph;
use crate::store::{construct, row, select, store_of};
use crate::validate;
use anyhow::{Result, bail, ensure};
use oxigraph::model::{NamedNode, Triple};
use oxigraph::store::Store;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

pub const SEATS: &str = include_str!("../queries/seats.rq");
pub const AFFECTED: &str = include_str!("../queries/affected.rq");
pub const CONNECTIONS: &str = include_str!("../rules/connections.rq");
pub const SHAPES: &str = include_str!("../shapes/airline.ttl");
/// Minimum connection time in minutes (a policy of this lab, not an industry constant).
pub const MCT: i64 = 45;

pub fn export(g: &Graph) -> Result<Store> {
    let triples: Vec<Triple> = g.keys().map(|&k| g.triple(k)).collect::<Result<_>>()?;
    store_of(&triples)
}

/// A SPARQL rule and the access label of what it reads. The label is declared by the rule
/// author: review it like code.
pub type Rule<'a> = (&'a str, Label);

pub const AIRLINE_RULES: [Rule<'static>; 1] = [(CONNECTIONS, Label::Personal)];

/// OWL closure, then SPARQL rules, until neither adds a triple.
pub fn infer(g: &mut Graph, rules: &[Rule]) -> Result<usize> {
    let mut total = g.materialise();
    loop {
        let store = export(g)?;
        let before = g.len();
        for (rule, label) in rules {
            let new = construct(&store, rule)?;
            g.assert_derived(&new, "sparql-rule", *label as u8);
        }
        total += g.len() - before;
        total += g.materialise();
        if g.len() == before {
            return Ok(total);
        }
    }
}

fn conforms(data: &[Triple]) -> Result<()> {
    let found = validate::validate(SHAPES, data)?;
    ensure!(
        found.is_empty(),
        "{} SHACL violations, first: {:?}",
        found.len(),
        found.first()
    );
    Ok(())
}

/// The gate: validate, infer, validate what was inferred, check consistency. Fails closed.
/// `propose` accepts any store, so callers that act on a plan must build the store here.
pub fn pipeline(ontology: &[Triple], facts: &[Triple]) -> Result<Graph> {
    conforms(&[ontology, facts].concat())?;
    let mut g = Graph::new(ontology)?;
    g.assert(facts);
    infer(&mut g, &AIRLINE_RULES)?;
    // an inferred triple can break a shape too: an inverse can give a booking a second passenger
    let all: Vec<Triple> = g.keys().map(|&k| g.triple(k)).collect::<Result<_>>()?;
    conforms(&all)?;
    ensure!(
        g.inconsistencies().is_empty(),
        "inconsistent graph (disjoint classes share a member)"
    );
    Ok(g)
}

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct Assignment {
    pub booking: String,
    pub passenger: String,
    pub flight: String,
    /// Booking group planned and committed together (the booking itself if it travels alone).
    pub party: String,
    /// The passenger chose re-routing and accepted this very flight.
    pub accepted: bool,
    pub reason: String,
}

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct Proposal {
    pub cancelled: String,
    pub assignments: Vec<Assignment>,
    pub unassigned: Vec<(String, String)>,
}

impl Proposal {
    /// Content address: an approval is valid for exactly this plan and no other.
    pub fn id(&self) -> String {
        let bytes = serde_json::to_vec(self).unwrap_or_default();
        Sha256::digest(&bytes)
            .iter()
            .take(8)
            .map(|b| format!("{b:02x}"))
            .collect()
    }
}

struct Member {
    booking: String,
    passenger: String,
    tier: u8,
    assist: bool,
    onward: Option<i64>,
    /// Flight the passenger accepted, if the answer was re-routing.
    consent: Option<String>,
}

fn count(store: &Store, query: &str) -> Result<i64> {
    Ok(select(store, query)?.len() as i64)
}

fn flight_id(s: &str) -> Result<()> {
    let digits = s.strip_prefix("FL").unwrap_or("");
    ensure!(
        !digits.is_empty() && digits.len() <= 4 && digits.bytes().all(|b| b.is_ascii_digit()),
        "invalid flight id"
    );
    Ok(())
}

/// Builds an offer for each travelling party. Priority: special assistance, then the earliest
/// onward departure, then loyalty tier, then booking id. Seats already accepted are held first.
/// A party is planned together.
pub fn propose(store: &Store, cancelled: &str) -> Result<Proposal> {
    flight_id(cancelled)?;
    let status = format!("ASK {{ <{AIR}{cancelled}> <{AIR}flightStatus> <{AIR}Cancelled> }}");
    let is_cancelled = matches!(
        oxigraph::sparql::SparqlEvaluator::new()
            .parse_query(&status)?
            .on_store(store)
            .execute()?,
        oxigraph::sparql::QueryResults::Boolean(true)
    );
    ensure!(is_cancelled, "{cancelled} is not a cancelled flight");

    let route = select(
        store,
        &format!(
            "SELECT ?f ?t ?d WHERE {{ <{AIR}{cancelled}> <{AIR}from> ?f ; <{AIR}to> ?t ; <{AIR}departs> ?d }}"
        ),
    )?;
    let Some(route) = route.first().map(|r| row(r)) else {
        bail!("flight without a route")
    };

    // candidates: same origin and destination, not earlier than the cancelled flight
    let mut free: Vec<(String, i64, i64)> = Vec::new();
    let mut listed = BTreeSet::new();
    for r in select(store, SEATS)? {
        let r = row(&r);
        ensure!(
            listed.insert(r[0].clone()),
            "flight {} has conflicting data",
            r[0]
        );
        if r[1] == route[0]
            && r[2] == route[1]
            && r[3].parse::<i64>()? >= route[2].parse::<i64>()?
        {
            // seats already given to rebooked passengers are taken
            let moved = count(
                store,
                &format!("SELECT ?b WHERE {{ ?b <{AIR}rebookedOn> <{AIR}{}> }}", r[0]),
            )?;
            free.push((r[0].clone(), r[4].parse()?, r[5].parse::<i64>()? - moved));
        }
    }

    let mut aboard = BTreeSet::new();
    for r in select(
        store,
        &format!(
            "SELECT ?p ?f WHERE {{ ?b <{AIR}hasPassenger> ?p ; <{AIR}bookingStatus> <{AIR}Active> . \
             {{ ?b <{AIR}onFlight> ?f }} UNION {{ ?b <{AIR}rebookedOn> ?f }} }}"
        ),
    )? {
        let r = row(&r);
        aboard.insert((r[0].clone(), r[1].clone()));
    }
    // the passenger's answer, what was already done, and the booking status today
    let mut state = BTreeMap::new();
    for r in select(
        store,
        &format!(
            "SELECT ?b ?c ?f ?r ?s WHERE {{ ?b a <{AIR}AffectedBooking> . \
             OPTIONAL {{ ?b <{AIR}passengerChoice> ?c }} OPTIONAL {{ ?b <{AIR}acceptedFlight> ?f }} \
             OPTIONAL {{ ?b <{AIR}rebookedOn> ?r }} OPTIONAL {{ ?b <{AIR}bookingStatus> ?s }} }}"
        ),
    )? {
        let r = row(&r);
        state.insert(
            r[0].clone(),
            (
                r[1].clone(),
                r[2].clone(),
                !r[3].is_empty(),
                r[4] == "Active",
            ),
        );
    }
    let mut unassigned = Vec::new();
    let mut travellers = BTreeMap::new();

    let mut parties: BTreeMap<String, BTreeMap<String, Member>> = BTreeMap::new();
    for r in select(
        store,
        &AFFECTED.replace("?booking ?passenger", "?flight ?booking ?passenger"),
    )? {
        let r = row(&r);
        if r[0] != cancelled {
            continue;
        }
        let (booking, passenger) = (r[1].clone(), r[2].clone());
        let (choice, chosen, rebooked, active) = state.get(&booking).cloned().unwrap_or_default();
        if !active {
            let why = "booking no longer active: review by hand".to_owned();
            if !unassigned.iter().any(|(b, _)| b == &booking) {
                unassigned.push((booking, why));
            }
            continue;
        }
        ensure!(
            travellers
                .insert(passenger.clone(), booking.clone())
                .is_none_or(|other| other == booking),
            "{passenger} has two affected bookings on {cancelled}: check the data"
        );
        if rebooked || choice == "Refund" {
            continue;
        }
        let key = if r[4].is_empty() {
            booking.clone()
        } else {
            r[4].clone()
        };
        let onward = r[7].parse::<i64>().ok();
        let m = parties
            .entry(key)
            .or_default()
            .entry(booking.clone())
            .or_insert(Member {
                booking,
                passenger,
                tier: 0,
                assist: false,
                onward: None,
                consent: (choice == "Reroute" && !chosen.is_empty()).then_some(chosen),
            });
        m.tier = m.tier.max(r[3].parse().unwrap_or(0));
        m.assist |= r[5] == "true";
        m.onward = match (m.onward, onward) {
            (Some(a), Some(b)) => Some(a.min(b)),
            (a, b) => a.or(b),
        };
    }

    let mut order: Vec<(&String, Vec<&Member>)> = parties
        .iter()
        .map(|(k, v)| (k, v.values().collect()))
        .collect();
    order.sort_by_key(|(key, members)| {
        (
            !members.iter().any(|m| m.assist),
            members
                .iter()
                .filter_map(|m| m.onward)
                .min()
                .unwrap_or(i64::MAX),
            u8::MAX - members.iter().map(|m| m.tier).max().unwrap_or(0),
            (*key).clone(),
        )
    });

    let mut proposal = Proposal {
        cancelled: cancelled.to_owned(),
        assignments: vec![],
        unassigned,
    };
    // first pass: keep accepted seats, one party at a time, while the flight still has room.
    // second pass: everybody else, including those whose accepted seat is gone, by priority.
    let mut placed = BTreeSet::new();
    let turns = [true, false]
        .into_iter()
        .flat_map(|hold| order.iter().map(move |party| (hold, party)));
    for (hold, (party, members)) in turns {
        let held = members.iter().find_map(|m| m.consent.clone());
        if placed.contains(party) || (hold && held.is_none()) {
            continue;
        }
        let onward = members.iter().filter_map(|m| m.onward).min();
        let mut why = "no seats left on any candidate flight".to_owned();
        let slot = (0..free.len()).find(|&i| {
            let (flight, arrives, seats) = &free[i];
            let fits = *seats >= members.len() as i64;
            let connects = onward.is_none_or(|d| *arrives + MCT <= d);
            if fits && !connects {
                why = format!(
                    "remaining seats arrive too late for the onward flight (min {MCT} min)"
                );
            }
            // never give a second seat to someone who already holds one on that flight
            let double = members
                .iter()
                .any(|m| aboard.contains(&(m.passenger.clone(), flight.clone())));
            fits && connects && !double && (!hold || Some(flight) == held.as_ref())
        });
        match slot {
            Some(i) => {
                placed.insert(*party);
                let (flight, arrives, seats) = &mut free[i];
                *seats -= members.len() as i64;
                for m in members {
                    let mut reason = vec![format!("arrives at minute {arrives}")];
                    if let Some(d) = m.onward {
                        reason.push(format!("onward departs at {d}"));
                    }
                    if members.len() > 1 {
                        reason.push(format!("party of {} kept together", members.len()));
                    }
                    if m.assist {
                        reason.push("priority handling".into());
                    }
                    proposal.assignments.push(Assignment {
                        booking: m.booking.clone(),
                        passenger: m.passenger.clone(),
                        flight: flight.clone(),
                        party: (*party).clone(),
                        accepted: m.consent.as_ref() == Some(flight),
                        reason: reason.join("; "),
                    });
                }
            }
            None if hold => {}
            None => proposal
                .unassigned
                .extend(members.iter().map(|m| (m.booking.clone(), why.clone()))),
        }
    }
    let mut unique = BTreeSet::new();
    ensure!(
        proposal
            .assignments
            .iter()
            .all(|a| unique.insert(&a.booking)),
        "a booking was planned twice: check the data"
    );
    Ok(proposal)
}

#[derive(Serialize, Deserialize)]
pub struct Approval {
    pub approver: String,
    pub proposal_id: String,
}

/// The only write path. It validates and recomputes the plan from the facts it is given, then
/// records `rebookedOn` for parties whose members all accepted the offered flight. Original bookings are never rewritten.
/// The function is pure: persisting the result and consuming the approval are the caller's job.
pub fn commit(
    ontology: &[Triple],
    facts: &[Triple],
    proposal: &Proposal,
    approval: &Approval,
) -> Result<Vec<Triple>> {
    ensure!(
        !approval.approver.trim().is_empty(),
        "approval without a named approver"
    );
    ensure!(
        approval.proposal_id == proposal.id(),
        "approval does not match this proposal"
    );
    let g = pipeline(ontology, facts)?;
    ensure!(
        propose(&export(&g)?, &proposal.cancelled)? == *proposal,
        "facts changed since the proposal was made: propose again"
    );
    // a party moves together: one member still pending holds the others back
    let pending: BTreeSet<&str> = proposal
        .assignments
        .iter()
        .filter(|a| !a.accepted)
        .map(|a| a.party.as_str())
        .collect();
    let mut after = facts.to_vec();
    for a in proposal
        .assignments
        .iter()
        .filter(|a| !pending.contains(a.party.as_str()))
    {
        after.push(Triple::new(
            NamedNode::new(format!("{AIR}{}", a.booking))?,
            NamedNode::new(format!("{AIR}rebookedOn"))?,
            NamedNode::new(format!("{AIR}{}", a.flight))?,
        ));
    }
    ensure!(
        after.len() > facts.len(),
        "no party has fully accepted its offer: nothing to commit"
    );
    Ok(after)
}

#[derive(Deserialize)]
#[serde(tag = "tool", rename_all = "snake_case", deny_unknown_fields)]
pub enum ToolCall {
    AffectedPassengers { flight: String },
    ProposeRebooking { flight: String },
}

pub fn call_tool(store: &Store, json: &str) -> Result<serde_json::Value> {
    Ok(match serde_json::from_str::<ToolCall>(json)? {
        ToolCall::AffectedPassengers { flight } => {
            flight_id(&flight)?;
            ensure!(
                count(
                    store,
                    &format!("SELECT ?t WHERE {{ <{AIR}{flight}> <{AIR}flightStatus> ?t }}")
                )? > 0,
                "unknown flight {flight}"
            );
            let q = format!(
                "PREFIX : <{AIR}> SELECT (COUNT(DISTINCT ?p) AS ?affected) (COUNT(DISTINCT ?c) AS ?connecting) \
                 WHERE {{ ?b a :AffectedBooking ; :onFlight :{flight} ; :hasPassenger ?p . \
                 OPTIONAL {{ ?b :connectsTo ?n ; :hasPassenger ?c }} }}"
            );
            let r = row(&select(store, &q)?[0]);
            serde_json::json!({"flight": flight, "affected": r[0].parse::<u64>()?, "connecting": r[1].parse::<u64>()?})
        }
        ToolCall::ProposeRebooking { flight } => {
            let p = propose(store, &flight)?;
            serde_json::json!({"proposal_id": p.id(), "assigned": p.assignments.len(),
                "unassigned": p.unassigned.len(), "requires_approval": true})
        }
    })
}
